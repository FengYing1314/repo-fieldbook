from __future__ import annotations

import datetime as dt
import os
import re
import stat
from pathlib import Path
from typing import Iterable, Iterator


SHORT_TERM_TTL_DAYS = 7
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")


def parse_frontmatter(lines: Iterable[str]) -> tuple[dict[str, object] | None, list[str], str | None]:
    lines = iter(lines)
    if next(lines, "").strip() != "---":
        return None, [], None

    fm_lines = []
    for line in lines:
        if line.strip() == "---":
            break
        fm_lines.append(line.rstrip("\n"))
    else:
        return None, [], "unclosed"

    data: dict[str, object] = {}
    errors: list[str] = []
    current_key: str | None = None
    mode: str | None = None

    i = 0
    while i < len(fm_lines):
        line = fm_lines[i]
        stripped = line.strip()

        if mode == "block":
            if line.startswith((" ", "\t")) or not stripped:
                if stripped:
                    prev = data.get(current_key or "", "")
                    assert isinstance(prev, str)
                    data[current_key or ""] = (prev + "\n" if prev else "") + line.lstrip()
                i += 1
                continue
            mode = None
            current_key = None
            continue

        if mode == "list":
            if line.lstrip().startswith("- "):
                item = line.split("- ", 1)[1].strip().strip('"').strip("'")
                items = data.get(current_key or "")
                if not isinstance(items, list):
                    errors.append(f"malformed list item: {line}")
                elif item:
                    items.append(item)
                i += 1
                continue
            if line.startswith((" ", "\t")):
                errors.append(f"malformed list item: {line}")
                i += 1
                continue
            mode = None
            current_key = None
            continue

        if not stripped or stripped.startswith("#"):
            i += 1
            continue

        if ":" not in line:
            errors.append(f"malformed line: {line}")
            i += 1
            continue

        key, value = map(str.strip, line.split(":", 1))
        if not key:
            errors.append(f"empty key line: {line}")
            i += 1
            continue
        if key in data:
            errors.append(f"duplicate key: {key}")
            i += 1
            continue

        current_key = key
        if value in {"|", ">", "|-", ">-", "|+", ">+"}:
            data[key] = ""
            mode = "block"
        elif not value:
            data[key] = []
            mode = "list"
        elif value.startswith("[") and value.endswith("]"):
            items = [item.strip().strip('"').strip("'") for item in value[1:-1].split(",")]
            data[key] = [item for item in items if item]
        else:
            data[key] = value.strip('"').strip("'")
        i += 1

    return data, errors, None


def parse_date(value: object) -> dt.date | None:
    if not isinstance(value, str) or not DATE_RE.fullmatch(value):
        return None
    try:
        return dt.date.fromisoformat(value)
    except ValueError:
        return None


CATEGORIES = ("maxims", "decisions", "knowledge", "pipelines")


def _directory(path: Path) -> bool:
    try:
        return stat.S_ISDIR(path.lstat().st_mode)
    except FileNotFoundError:
        return False


def note_paths(data_root: Path, *, drafts_only: bool = False) -> Iterator[Path]:
    """目录、图谱和提醒统一识别原文，跳过附件、派生文件和链接。"""
    if not _directory(data_root):
        return
    draft_root = data_root / "short-term"
    for layer in ((draft_root,) if drafts_only else (data_root, draft_root)):
        if not _directory(layer):
            continue
        for category in CATEGORIES:
            base = layer / category
            if not _directory(base):
                continue
            for folder, children, files in os.walk(base, onerror=_raise_scan_error):
                parent = Path(folder)
                if category == "knowledge" and parent.parent == base and "source" in children:
                    children.remove("source")
                children.sort()
                for name in sorted(files):
                    path = parent / name
                    if name.endswith(".md") and stat.S_ISREG(path.lstat().st_mode):
                        yield path


def _raise_scan_error(error: OSError) -> None:
    raise error


def short_term_dates(data_root: Path) -> Iterator[tuple[Path, dt.date]]:
    """读取有可用创建日期且未标记为 seed 的短期条目。"""
    for path in note_paths(data_root, drafts_only=True):
        with path.open(encoding="utf-8", errors="replace") as stream:
            metadata, _, _ = parse_frontmatter(stream)
        if metadata is None:
            continue
        tags = metadata.get("tags")
        if isinstance(tags, list) and any(tag.casefold() == "seed" for tag in tags):
            continue
        created = parse_date(metadata.get("created"))
        if created is not None:
            yield path, created


def short_term_cutoff(today: dt.date | None = None, ttl_days: int = SHORT_TERM_TTL_DAYS) -> dt.date:
    current = today if today is not None else dt.datetime.now(dt.timezone.utc).date()
    return current - dt.timedelta(days=ttl_days)


def count_due_short_term(
    data_root: Path, *, today: dt.date | None = None, ttl_days: int = SHORT_TERM_TTL_DAYS
) -> tuple[int, int]:
    cutoff = short_term_cutoff(today, ttl_days)
    total = 0
    due = 0
    for _, created in short_term_dates(data_root):
        total += 1
        due += created <= cutoff
    return total, due
