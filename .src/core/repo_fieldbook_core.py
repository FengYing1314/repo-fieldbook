from __future__ import annotations

import json
import os
import re
import stat
from pathlib import Path
from typing import Any


INSTRUCTION_START = "<!-- repo-fieldbook:instructions:start -->"
INSTRUCTION_END = "<!-- repo-fieldbook:instructions:end -->"
INSTRUCTION_ROUTES = (
    ("run-when-committing.md", "When the user requests executing a Git commit"),
    ("run-when-refactoring.md", "When the user requests implementing a refactor"),
    ("run-when-reviewing-code.md", "When the user requests a code review within the supplied scope"),
)


def instruction_routes(data_root: Path, project_root: Path | None = None) -> list[str]:
    if project_root is None:
        data_path = data_root.name
    else:
        try:
            data_path = Path(os.path.relpath(data_root, project_root)).as_posix()
        except ValueError:
            data_path = data_root.as_posix()
    return [
        f"- {condition}: use `{data_path}/pipelines/{name}`."
        for name, condition in INSTRUCTION_ROUTES
        if (data_root / "pipelines" / name).is_file()
    ]


def instruction_block(routes: list[str], start: str = INSTRUCTION_START, end: str = INSTRUCTION_END) -> str:
    return "\n".join([start, "## How To Use RepoFieldbook", "", *routes, end, ""])


def managed_block_span(content: bytes, start: str, end: str) -> tuple[int, int] | None:
    """Locate one ordered pair of standalone markers without normalizing bytes."""
    content.decode("utf-8")
    markers = (start.encode("utf-8"), end.encode("utf-8"))
    counts = tuple(content.count(marker) for marker in markers)
    if counts == (0, 0):
        return None
    if counts != (1, 1):
        raise ValueError("expected one matching pair of RepoFieldbook managed markers")
    positions = {}
    offset = 0
    for line in content.splitlines(keepends=True):
        bare = line.rstrip(b"\r\n")
        for marker in markers:
            if marker in line:
                if bare != marker:
                    raise ValueError("RepoFieldbook managed markers must occupy standalone lines")
                if line.endswith(b"\r"):
                    raise ValueError("RepoFieldbook marker lines must use LF or CRLF, not a bare CR")
                positions[marker] = (offset, offset + len(line))
        offset += len(line)
    if len(positions) != 2 or positions[markers[0]][0] >= positions[markers[1]][0]:
        raise ValueError("RepoFieldbook instruction start marker must precede its end marker")
    return positions[markers[0]][0], positions[markers[1]][1]


def replace_managed_block(content: bytes | None, block: str, start: str, end: str) -> bytes:
    """Replace only the managed region; preserve the surrounding bytes and EOF style."""
    if not content:
        return block.encode("utf-8")
    span = managed_block_span(content, start, end)
    region = content[span[0]:span[1]] if span is not None else content
    first_lf = region.find(b"\n")
    newline = b"\r\n" if first_lf > 0 and region[first_lf - 1:first_lf] == b"\r" else b"\n"
    replacement = block.encode("utf-8").replace(b"\n", newline)
    if not region.endswith(b"\n"):
        replacement = replacement.rstrip(b"\r\n")
    if span is not None:
        return content[:span[0]] + replacement + content[span[1]:]
    separator = newline if content.endswith(b"\n") else newline * 2
    return content + separator + replacement


class SchemaError(RuntimeError):
    pass


def _read_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except Exception as exc:  # noqa: BLE001
        raise SchemaError(f"failed to parse schema: {path} ({exc})") from exc
    if not isinstance(data, dict):
        raise SchemaError(f"schema root must be object: {path}")
    return data


def load_schema(schema_file: Path) -> dict[str, Any]:
    if not schema_file.is_file():
        raise SchemaError(f"schema file missing: {schema_file}")

    schema = _read_json(schema_file)

    required_top = {
        "required_dirs",
        "doctor",
    }
    missing = sorted(k for k in required_top if k not in schema)
    if missing:
        raise SchemaError(f"schema missing keys: {', '.join(missing)}")

    version = schema.get("schema_version")
    if version != 2:
        raise SchemaError(f"unsupported schema_version: {version!r} (expected 2)")

    return schema


def classify_state(
    *,
    has_missing_root: bool,
    has_missing_directories: bool,
    must_fix_count: int,
) -> str:
    # Explicit state machine for project data lifecycle.
    if has_missing_root or has_missing_directories:
        return "EMPTY"
    if must_fix_count == 0:
        return "ALIGNED"
    return "DRIFTED"


# ---------------------------------------------------------------------------
# 扫描结构时验证 Skill 的 frontmatter。
# ---------------------------------------------------------------------------

_FRONTMATTER_RE = re.compile(r"^---\n(.*?)\n---\n?", flags=re.MULTILINE | re.DOTALL)


def load_skill_description(path: Path) -> str | None:
    """Extract the ``description`` value from a SKILL.md frontmatter block.

    Returns the description string, or ``None`` if the file is missing,
    has no valid frontmatter, or has no ``description`` field.
    """
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    m = _FRONTMATTER_RE.search(text)
    if not m:
        return None
    lines = m.group(1).splitlines()
    for i, line in enumerate(lines):
        if not line.startswith("description:"):
            continue
        value = line.split(":", 1)[1].strip()
        if value in (">-", ">", "|", "|-"):
            parts: list[str] = []
            for cont in lines[i + 1 :]:
                if cont and cont[0] in (" ", "\t"):
                    parts.append(cont.strip())
                else:
                    break
            if parts:
                sep = " " if value.startswith(">") else "\n"
                return sep.join(parts)
            return None
        return value if value else None
    return None


class InstructionSyncError(RuntimeError):
    pass


def _validate_instruction_target(target: Path, project_root: Path) -> None:
    if project_root not in target.parents:
        raise ValueError(f"target is outside the owning project: {target}")
    if target.name not in {"AGENTS.md", "AGENTS.override.md"}:
        raise ValueError(f"target must be AGENTS.md or AGENTS.override.md: {target}")
    for parent in target.parents:
        if parent == project_root:
            break
        for name in (".git", ".repo-fieldbook"):
            try:
                (parent / name).lstat()
            except (FileNotFoundError, NotADirectoryError):
                continue
            raise ValueError(f"target is inside a nested project: {parent}")


def _resolve_instruction_target(target: Path, project_root: Path, *, shared_only: bool = False) -> Path:
    _validate_instruction_target(Path(os.path.abspath(target)), project_root)
    resolved = target.resolve(strict=target.is_symlink())
    _validate_instruction_target(resolved, project_root)
    if shared_only and (target != project_root / "AGENTS.md" or resolved != target):
        raise ValueError("Shared instruction sync requires an unredirected root AGENTS.md")
    return resolved


def _instruction_target_snapshot(resolved: Path):
    # 只读取已通过项目范围校验的常规文件，保留权限和文件指纹供写入前核对。
    try:
        info = resolved.lstat()
    except FileNotFoundError:
        return resolved, None, None
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("target must resolve to a regular file")
    fingerprint = (info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns)
    return resolved, resolved.read_bytes(), fingerprint


def project_instruction_file(project_root: Path, *, shared_only: bool = False) -> Path:
    """各宿主共用 AGENTS.md，只有 Codex 识别覆盖文件。"""
    project_root = project_root.resolve(strict=True)
    if shared_only:
        return _resolve_instruction_target(project_root / "AGENTS.md", project_root, shared_only=True)
    override = project_root / "AGENTS.override.md"
    resolved = _resolve_instruction_target(override, project_root)
    try:
        mode = resolved.lstat().st_mode
    except FileNotFoundError:
        mode = 0
    if stat.S_ISREG(mode):
        return override
    if override.is_symlink():
        raise ValueError(f"target must resolve to a regular file: {override}")
    target = project_root / "AGENTS.md"
    resolved = _resolve_instruction_target(target, project_root)
    if target.is_symlink() and not resolved.is_file():
        raise ValueError(f"target must resolve to a regular file: {target}")
    return target


def sync_instruction_targets(
    data_root: Path, targets: list[Path], project_root: Path | None = None, *, shared_only: bool = False
) -> list[tuple[Path, str]]:
    """Preflight every target, then atomically replace each unchanged snapshot."""
    from hook_runtime import write_text_atomic_if_changed

    project_root = (project_root if project_root is not None else data_root.parent).resolve(strict=True)
    if not targets:
        try:
            targets = [project_instruction_file(project_root, shared_only=shared_only)]
        except (OSError, ValueError, RuntimeError) as exc:
            raise InstructionSyncError(f"Preflight failed: {exc}. No instruction files were written.") from exc
    routes = instruction_routes(data_root, project_root)
    if not routes:
        raise InstructionSyncError("No supported pipeline files found; no instruction files were written.")
    block = instruction_block(routes)
    resolved_targets = []
    for raw in targets:
        target = Path(raw)
        try:
            resolved_targets.append((target, _resolve_instruction_target(target, project_root, shared_only=shared_only)))
        except (OSError, ValueError, RuntimeError) as exc:
            raise InstructionSyncError(f"Preflight failed for {target}: {exc}. No instruction files were written.") from exc

    prepared = []
    seen = set()
    for target, resolved in resolved_targets:
        try:
            if resolved in seen:
                continue
            snapshot = _instruction_target_snapshot(resolved)
            _, original, _ = snapshot
            candidate = replace_managed_block(original, block, INSTRUCTION_START, INSTRUCTION_END)
            seen.add(resolved)
            prepared.append((target, snapshot, candidate))
        except (OSError, ValueError, RuntimeError) as exc:
            raise InstructionSyncError(f"Preflight failed for {target}: {exc}. No instruction files were written.") from exc

    for target, (resolved, original, _), candidate in prepared:
        try:
            conflicting_parent = next((parent for parent in resolved.parents if parent in seen), None)
            if conflicting_parent is not None:
                raise ValueError(f"another instruction target is required as a parent directory: {conflicting_parent}")
            if candidate != original:
                ancestor = resolved.parent
                while not ancestor.exists():
                    ancestor = ancestor.parent
                if not ancestor.is_dir() or not os.access(ancestor, os.W_OK | os.X_OK):
                    raise ValueError("target parent must be a writable directory")
        except (OSError, ValueError, RuntimeError) as exc:
            raise InstructionSyncError(f"Preflight failed for {target}: {exc}. No instruction files were written.") from exc

    written = []
    results = []
    for index, (target, snapshot, candidate) in enumerate(prepared):
        try:
            resolved = _resolve_instruction_target(target, project_root, shared_only=shared_only)
            if resolved != snapshot[0] or _instruction_target_snapshot(resolved) != snapshot:
                raise ValueError("target changed after preflight; refusing to overwrite it")
            changed = write_text_atomic_if_changed(resolved, candidate.decode("utf-8"))
            status = "unchanged" if not changed else ("created" if snapshot[1] is None else "updated")
            results.append((target, status))
            if changed:
                written.append(target)
        except (OSError, ValueError, RuntimeError) as exc:
            raise InstructionSyncError(
                f"Instruction sync failed for {target}: {exc}\n"
                + "Written: " + (", ".join(map(str, written)) or "none") + "\n"
                + "Not written: " + ", ".join(str(item[0]) for item in prepared[index:])
            ) from exc
    return results
