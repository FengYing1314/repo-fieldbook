from __future__ import annotations

import math
import re
import stat
import unicodedata
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator
from urllib.parse import unquote

from hook_runtime import DATA_CATEGORIES, file_mode, find_repo_fieldbook_project, project_data_root_path
from note_metadata import parse_frontmatter


NOTE_CATEGORIES = tuple(sorted(DATA_CATEGORIES - {"short-term"}))
HAN = r"\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0002fa1f"
WORD_RE = re.compile(rf"(?:[{HAN}]+)|(?:[^\W_{HAN}]+)")
HAN_RE = re.compile(rf"[{HAN}]+")
CAMEL_BOUNDARY = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
REFERENCE_RE = re.compile(r"[\w./\\-]+")
QUOTED_RE = re.compile(
    r'`([^`\n]+)`|"([^"\n]+)"|<([^>\n]+)>|\]\(\s*([^()<>\s]+)(?:\s+"[^"\n]*")?\s*\)'
)
PATH_RE = re.compile(r"(?:[\w. -]+/)+[\w. -]+(?::\d+(?::\d+)?)?(?:#[\w.%+-]+)?")
FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
LIST_ITEM_RE = re.compile(r"^(?:[-*+]|\d+[.)])\s+")
STOP_WORDS = frozenset({
    "about", "and", "are", "for", "from", "how", "should", "that", "the",
    "this", "use", "what", "when", "where", "which", "with",
    "什么", "么样", "为什么", "为什", "怎么", "怎么样", "如何", "是否", "哪个",
})
SUMMARY_HEADINGS = frozenset({"summary", "摘要", "概述", "when to use", "适用范围"})
EVIDENCE_HEADINGS = frozenset({"source", "sources", "evidence", "来源", "证据"})
FIELD_WEIGHTS = {
    "path": 4.0,
    "title": 3.5,
    "metadata": 2.5,
    "summary": 2.5,
    "evidence": 3.0,
    "content": 1.0,
}
FIELD_PRIORITY = tuple(sorted(FIELD_WEIGHTS, key=FIELD_WEIGHTS.__getitem__))


@dataclass(frozen=True)
class RecallEntry:
    path: str
    data_path: str
    title: str
    category: str
    layer: str
    status: str
    text: str
    evidence: tuple[str, ...]
    term_fields: dict[str, str]
    references: set[str]
    note_references: set[str]


def query_terms(text: str) -> set[str]:
    """保留代码标识符，同时用重叠的字组匹配无空格中文。"""
    terms: set[str] = set()
    for word in WORD_RE.findall(unicodedata.normalize("NFKC", text)):
        if HAN_RE.fullmatch(word):
            terms.update(word[start:start + size] for size in (2, 3) for start in range(len(word) - size + 1))
        else:
            terms.update(part.casefold() for part in (word, *CAMEL_BOUNDARY.split(word)) if len(part) > 1)
    return terms - STOP_WORDS


def path_reference(text: str) -> str | None:
    path = text.strip().replace("\\", "/")
    if not PATH_RE.fullmatch(path):
        return None
    path = path.split("#", 1)[0].split(":", 1)[0].rstrip()
    return path[2:] if path.startswith("./") else path


def reference_terms(text: str, *, allow_bare_paths: bool = True) -> set[str]:
    """完整路径按原拼写匹配，路径片段仍参与普通分词。"""
    references: set[str] = set()

    def take_quoted_path(match: re.Match[str]) -> str:
        literal = match.group(1) or match.group(2)
        target = literal or unquote(match.group(3) or match.group(4))
        if path := path_reference(target):
            references.add(path)
        # 无法识别的完整引用也不应拆成貌似精确的短路径。
        return " " if "/" in target or "\\" in target else match.group()

    # 排除已识别的引用之后再处理普通文本，避免重复取到含空格路径的片段。
    plain = QUOTED_RE.sub(take_quoted_path, text)
    # 中文行文常紧贴 ASCII 标识符；额外保留按汉字边界拆分的普通文本视图。
    tokens = set(REFERENCE_RE.findall(plain)) | set(REFERENCE_RE.findall(HAN_RE.sub(" ", plain)))
    for token in tokens:
        if allow_bare_paths and (path := path_reference(token.rstrip("."))):
            references.add(path)
        elif "/" not in token and "\\" not in token:
            symbol = token.strip(".-")
            if "." in symbol or "_" in symbol or CAMEL_BOUNDARY.search(symbol):
                references.add(symbol.casefold())
    return references


def query_references(entries: list[RecallEntry], query: str) -> tuple[set[str], set[str]]:
    query = query.replace("\\", "/")
    parsed = reference_terms(query)
    if "/" not in query:
        return parsed, set()
    complete = path_reference(query)
    if complete:
        if any(complete in entry.references for entry in entries):
            return {complete}, set()
        # 句首路径后接说明时，文件扩展名结束处可作为引用边界。
        filename = complete.rsplit("/", 1)[-1]
        if " " in complete and not re.search(r"\.[\w-]+\s", filename):
            # 未加引号的句末路径也可能是含空格路径的后缀，只给模糊排序加权。
            return {complete}, {reference for reference in parsed if "/" in reference}
    if HAN_RE.search(query):
        # 汉字紧贴路径时，保留原文中实际存在的最长完整引用。
        possible = {path for entry in entries for path in entry.references if "/" in path and path in query}
        occurrences = [
            (match.start(), match.end(), path)
            for path in possible
            for match in re.finditer(rf"(?<![A-Za-z0-9_./-]){re.escape(path)}(?![A-Za-z0-9_./-])", query)
        ]
        parsed.difference_update(path for _, _, path in occurrences)
        end = -1
        for left, right, path in sorted(occurrences, key=lambda item: (item[0], -item[1], item[2])):
            if right > end:
                parsed.add(path)
                end = right
    return parsed, set()


def note_paths(layer_root: Path, category: str) -> Iterator[Path]:
    directory = layer_root / category
    if not stat.S_ISDIR(file_mode(directory)):
        return
    for child in sorted(directory.iterdir()):
        if child.name.startswith("."):
            continue
        # 知识主题只索引正文，归档、原始材料和附件不参与召回。
        mode = file_mode(child)
        if category == "knowledge" and stat.S_ISDIR(mode):
            path = child / "content.md"
            mode = file_mode(path)
        else:
            path = child
        if stat.S_ISREG(mode) and path.suffix.lower() == ".md" and path.name.casefold() != "readme.md":
            yield path


def read_entry(path: Path, project: Path, data_root: Path, category: str, layer: str) -> RecallEntry | None:
    if path.resolve(strict=True) != path:
        return None
    text = path.read_text(encoding="utf-8", errors="replace")

    remaining = iter(text.splitlines())
    metadata, errors, _ = parse_frontmatter(remaining)
    body = list(remaining) if metadata is not None else text.splitlines()
    metadata = metadata if metadata is not None and not errors else {}
    title = str(metadata.get("title") or metadata.get("name") or path.stem)
    if title == "content":
        title = path.parent.name
    summary: list[str] = []
    evidence = [metadata["source"]] if isinstance(metadata.get("source"), str) else []
    source_lines: set[str] = set()
    section: list[str] | None = None
    found_title = False
    fence = ""
    for line in body:
        marker = FENCE_RE.match(line)
        if marker:
            mark = marker.group(1)
            if not fence:
                fence = mark
            elif mark.startswith(fence) and not line.strip()[len(mark):].strip():
                fence = ""
            continue
        if fence:
            continue
        heading = HEADING_RE.match(line)
        if heading:
            level, name = heading.groups()
            if level == "#" and not found_title:
                title = name
                found_title = True
            label = re.split(r"[（(:：]", name, maxsplit=1)[0].strip().casefold()
            section = evidence if label in EVIDENCE_HEADINGS else summary if label in SUMMARY_HEADINGS else None
        elif section is not None and line.strip():
            section.append(line.strip())
            if section is evidence:
                source_lines.add(line)

    raw_tags = metadata.get("tags", [])
    tags = raw_tags if isinstance(raw_tags, list) else [str(raw_tags)]
    path_label = path.relative_to(project).as_posix()
    data_relative_path = path.relative_to(data_root).as_posix()
    body_text = "\n".join(body)
    labels = " ".join([str(metadata.get("name", "")), str(metadata.get("description", "")), *tags])
    fields = {
        "path": query_terms(data_relative_path),
        "title": query_terms(title),
        "metadata": query_terms(labels),
        "summary": query_terms(" ".join(summary)),
        "evidence": query_terms(" ".join(evidence)),
        "content": query_terms(body_text),
    }
    # 预先保留每个词权重最高的字段，避免查询时重复扫描笔记字段。
    term_fields = {term: field for field in FIELD_PRIORITY for term in fields[field]}
    note_refs = {path_label, data_relative_path}
    reference_text = "\n".join((title, labels, *(line for line in body if line not in source_lines)))
    references = note_refs | reference_terms(reference_text)
    for source in evidence:
        source = LIST_ITEM_RE.sub("", source)
        path = path_reference(source)
        references.update({path} if path else reference_terms(source, allow_bare_paths=False))
    status = str(metadata.get("status") or ("draft" if layer == "short-term" else "unknown"))
    return RecallEntry(
        path_label, data_relative_path, title[:200], category, layer, status[:40], text,
        tuple(value[:240] for value in evidence[:3]), term_fields, references, note_refs,
    )


def load_entries(
    cwd: Path, *, project_root: Path | None = None, data_root: Path | None = None,
) -> tuple[Path | None, Path | None, list[RecallEntry]]:
    """读取当前项目的记忆正文，不使用或更新派生索引。"""
    cwd = cwd.expanduser().resolve()
    if not cwd.is_dir():
        raise ValueError(f"Working directory does not exist: {cwd}")
    expected = project_root.expanduser().resolve() if project_root is not None else None
    if data_root is None:
        project = find_repo_fieldbook_project(cwd, strict=True)
        if expected is not None and project != expected:
            raise ValueError(f"RepoFieldbook project mismatch: expected {expected}, found {project}")
        if project is not None:
            data_root = project_data_root_path(project)
    else:
        if expected is None:
            raise ValueError("An explicit data directory requires --project-root.")
        project = expected
        data_root = project / data_root.expanduser()
        for boundary in (cwd, data_root):
            if boundary != project and project not in boundary.parents:
                raise ValueError(f"Directory is outside the requested project: {boundary}")
            for directory in (boundary, *boundary.parents):
                if directory == project:
                    break
                marker = directory / ".git"
                nested_data = project_data_root_path(directory)
                mode = file_mode(nested_data)
                if file_mode(marker) or stat.S_ISDIR(mode) or stat.S_ISLNK(mode):
                    raise ValueError(f"Directory is in a nested project: {boundary}")
    if project is None:
        return None, None, []
    if data_root == project:
        raise ValueError("RepoFieldbook data directory must be inside the project.")
    if data_root.is_symlink() or data_root.resolve() != data_root:
        raise ValueError(f"RepoFieldbook data directory is redirected: {data_root}")
    if not data_root.is_dir():
        raise ValueError(f"RepoFieldbook data directory does not exist: {data_root}")

    entries = []
    for layer, root in (("long-term", data_root), ("short-term", data_root / "short-term")):
        if root.is_symlink():
            continue
        for category in NOTE_CATEGORIES:
            for path in note_paths(root, category):
                entry = read_entry(path, project, data_root, category, layer)
                if entry is not None:
                    entries.append(entry)
    entries.sort(key=lambda entry: entry.path)
    return project, data_root, entries


def one_han_span(query: str, matched: set[str]) -> bool:
    if not all(HAN_RE.fullmatch(term) for term in matched):
        return False
    spans = sorted(
        (start, start + len(term))
        for term in matched
        if (start := query.find(term)) != -1
    )
    if not spans:
        return False
    end = spans[0][1]
    for left, right in spans[1:]:
        if left >= end:
            return False
        end = max(end, right)
    return True


def rank_entries(entries: list[RecallEntry], query: str, limit: int = 3) -> list[dict[str, object]]:
    if not 1 <= limit <= 5:
        raise ValueError("Recall limit must be between 1 and 5.")
    terms = query_terms(query)
    references, partial_references = query_references(entries, query)
    if (not terms and not references and not partial_references) or not entries:
        return []
    normalized_query = unicodedata.normalize("NFKC", query)

    frequency: Counter[str] = Counter()
    matches = [(entry, entry.term_fields.keys() & terms) for entry in entries]
    for _, matched in matches:
        frequency.update(matched)
    rarity = {
        term: math.log1p((len(entries) - count + 0.5) / (count + 0.5))
        for term, count in frequency.items()
    }
    ranked = []
    for entry, matched in matches:
        exact = entry.references & references
        partial = entry.references & partial_references
        if not matched and not exact and not partial:
            continue
        # 多词查询只命中一个普通词时避免给出貌似相关的笔记。
        if not exact and not partial and len(terms) > 1:
            strongest = max(matched, key=len)
            if len(matched) == 1 and (entry.term_fields[strongest] == "content" or len(strongest) < 4):
                continue
            # 同一个词的重叠汉字片段不能在长查询中算作多份证据。
            if len(terms) >= 2 * len(matched) and one_han_span(normalized_query, matched):
                title = unicodedata.normalize("NFKC", entry.title).strip()
                if len(title) < 3 or title not in normalized_query:
                    continue
        score = sum(rarity[term] * FIELD_WEIGHTS[entry.term_fields[term]] for term in sorted(matched))
        explicit_note = not entry.note_references.isdisjoint(references)
        older = entry.status.casefold() == "archived"
        order = (not explicit_note, -len(exact), -len(partial), older, -score, entry.path)
        ranked.append((order, entry, matched, exact, partial))

    ranked.sort(key=lambda item: item[0])
    return [
        {
            "path": entry.path,
            "title": entry.title,
            "category": entry.category,
            "layer": entry.layer,
            "status": entry.status,
            "matched": (
                [{"term": term, "field": "exact_reference"} for term in sorted(exact, key=lambda ref: (-len(ref), ref))[:5]]
                + [{"term": term, "field": "partial_reference"} for term in sorted(partial)[:5]]
                + [
                    {"term": term, "field": entry.term_fields[term]}
                    for term in sorted(matched - exact, key=lambda token: (-rarity[token], -len(token), token))[:5]
                ]
            )[:5],
            "evidence": entry.evidence,
        }
        for _, entry, matched, exact, partial in ranked[:limit]
    ]
