from __future__ import annotations

import datetime as dt
import errno
import json
import os
import re
import stat
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional, Tuple

from note_metadata import CATEGORIES, SHORT_TERM_TTL_DAYS, count_due_short_term


DATA_CATEGORIES = {"maxims", "decisions", "knowledge", "pipelines", "short-term"}
DATA_DIRECTORY = ".repo-fieldbook"
SESSION_MARKER = "repo-fieldbook-session-marker.json"
PATCH_PATH_RE = re.compile(
    r"^\*\*\* (?:Add|Update|Delete) File:\s*(.+?)\s*$|^\*\*\* Move to:\s*(.+?)\s*$",
    re.MULTILINE,
)
DIFF_PATH_RE = re.compile(r"^(?:---|\+\+\+)\s+(?:[ab]/)?(.+?)\s*$", re.MULTILINE)


@dataclass(frozen=True)
class HookSemantics:
    event: str
    additional_context: str = ""
    system_message: str = ""
    changed_paths: Tuple[str, ...] = ()


def project_data_root_path(project_root: Path) -> Path:
    return project_root / DATA_DIRECTORY


def find_repo_fieldbook_project(cwd: Path, *, boundary: Optional[Path] = None) -> Optional[Path]:
    try:
        current = cwd.expanduser().resolve(strict=True)
        mode = current.stat().st_mode
        if stat.S_ISREG(mode):
            current = current.parent
        elif not stat.S_ISDIR(mode):
            return None

        for directory in (current, *current.parents):
            try:
                data_mode = project_data_root_path(directory).lstat().st_mode
            except FileNotFoundError:
                pass
            else:
                return directory if stat.S_ISDIR(data_mode) else None

            if directory == boundary:
                return None
            # 子模块和链接工作树也有独立边界，其 .git 是文件。
            try:
                (directory / ".git").lstat()
            except FileNotFoundError:
                continue
            return None
    except (OSError, RuntimeError, ValueError):
        # 归属无法确认时停止，避免把父项目记忆带进当前会话。
        return None
    return None


def workspace_project(payload: Mapping[str, Any]) -> Optional[Path]:
    """只在包含会话 cwd 的最内层宿主工作区查找记忆。"""
    raw = payload.get("cwd")
    workspaces = payload.get("workspacePaths")
    if not isinstance(raw, str) or not Path(raw).is_absolute() or not isinstance(workspaces, list):
        return None
    try:
        cwd = Path(raw).resolve(strict=True)
        if not cwd.is_dir():
            return None
        roots = set()
        for item in workspaces:
            if not isinstance(item, str) or not Path(item).is_absolute():
                return None
            roots.add(Path(item).resolve(strict=True))
        boundary = next((p for p in (cwd, *cwd.parents) if p in roots), None)
        return find_repo_fieldbook_project(cwd, boundary=boundary) if boundary else None
    except (OSError, RuntimeError, ValueError):
        return None


def antigravity_note(payload: Mapping[str, Any], project: Path) -> Optional[str]:
    """原生写入事件只处理当前项目中已成功落盘的笔记。"""
    call = payload.get("toolCall")
    if payload.get("error", "") != "" or not isinstance(call, Mapping):
        return None
    if call.get("name") not in ("write_file", "edit_file"):
        return None
    args = call.get("args")
    raw = args.get("Path") if isinstance(args, Mapping) else None
    return edited_note(raw, payload["cwd"], project)


def edited_note(raw: object, cwd: str, project: Path) -> Optional[str]:
    if not isinstance(raw, str) or not raw:
        return None
    candidate = Path(cwd) / raw
    try:
        relative = candidate.relative_to(project_data_root_path(project))
        parts = relative.parts[1:] if relative.parts[:1] == ("short-term",) else relative.parts
        if ".." in parts or len(parts) < 2 or parts[0] not in CATEGORIES:
            return None
        if parts[0] == "knowledge" and parts[2:3] == ("source",):
            return None
        if candidate.suffix != ".md" or candidate.resolve(strict=True) != candidate or not candidate.is_file():
            return None
        return relative.as_posix()
    except (OSError, RuntimeError, ValueError):
        return None


def read_json_object(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def validate_project_state_paths(project_root: Path, data_root: Path, state_root: Path) -> None:
    """Reject redirected automatic outputs before creating directories or locks."""
    project = project_root.resolve(strict=True)
    if not project.is_dir():
        raise ValueError("project root must be an existing directory")
    expected_data = project_data_root_path(project)
    expected_state = expected_data / ".state"
    for path, expected in ((data_root, expected_data), (state_root, expected_state)):
        if path.resolve(strict=True) != expected or not path.is_dir():
            raise ValueError(f"project-only refresh requires an existing, unredirected {expected}")
    outputs = (
        expected_data / "state.md",
        expected_state / "repo-fieldbook-user-data-graph.md",
        expected_state / ".gitignore",
        expected_state / ".maintain.lock",
    )
    for path in outputs:
        if path.resolve(strict=False) != path or path.is_symlink():
            raise ValueError(f"project-only output is redirected: {path}")
        if path.exists() and not path.is_file():
            raise ValueError(f"project-only output must be a regular file: {path}")
        if path.name in {".gitignore", ".maintain.lock"} and path.exists() and path.stat().st_nlink > 1:
            raise ValueError(f"project-only in-place output must not share a hard link: {path}")
    lock_dir = expected_state / ".maintain.lock.d"
    if lock_dir.is_symlink() or (lock_dir.exists() and not lock_dir.is_dir()):
        raise ValueError(f"project-only lock directory is redirected or invalid: {lock_dir}")


def validate_lifecycle_paths(
    data_root: Path,
    state_root: Path,
    outputs: Iterable[Path] = (),
    directories: Iterable[Path] = (),
) -> None:
    """允许显式指定实体目录，拒绝生命周期输出路径中的重定向。"""
    for path in (data_root, state_root):
        if ".." in path.parts:
            raise ValueError(f"lifecycle directory must not contain '..': {path}")
    files = (
        state_root / SESSION_MARKER,
        state_root / ".marker.lock",
        state_root / ".gitignore",
        *outputs,
    )
    directories_to_check = (data_root, state_root / ".marker.lock.d", *directories, *(path.parent for path in files))
    checked = set()
    for directory in directories_to_check:
        for part in reversed((directory, *directory.parents)):
            if part in checked:
                continue
            checked.add(part)
            try:
                entry = part.lstat()
            except FileNotFoundError:
                continue
            if not stat.S_ISDIR(entry.st_mode):
                raise ValueError(f"redirected or invalid directory: {part}")
    directory_paths = {path.resolve() for path in checked}
    for path in files:
        try:
            entry = path.lstat()
        except FileNotFoundError:
            pass
        else:
            if not stat.S_ISREG(entry.st_mode) or entry.st_nlink > 1:
                raise ValueError(f"redirected or invalid output: {path}")
        if path.resolve() in directory_paths:
            raise ValueError(f"output is also required as a directory: {path}")


def acquire_file_lock(fd: int) -> None:
    # 使用系统文件锁。维护进程即使被强制终止，系统也会释放锁。
    deadline = time.monotonic() + 30
    while True:
        try:
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return
        except OSError as exc:
            if exc.errno not in (errno.EACCES, errno.EAGAIN):
                raise
            if time.monotonic() >= deadline:
                raise SystemExit("Timed out waiting for RepoFieldbook file lock")
            time.sleep(0.05)


def write_text_atomic_if_changed(path: Path, content: str) -> bool:
    if path.is_symlink():
        path = path.resolve(strict=True)
    try:
        if path.read_bytes() == content.encode("utf-8"):
            return False
    except FileNotFoundError:
        pass
    try:
        target_mode = path.stat().st_mode & 0o777
    except FileNotFoundError:
        current_umask = os.umask(0)
        os.umask(current_umask)
        target_mode = 0o666 & ~current_umask

    path.parent.mkdir(parents=True, exist_ok=True)
    fd, raw_tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    tmp = Path(raw_tmp)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(tmp, target_mode)
        os.replace(str(tmp), str(path))
    finally:
        try:
            tmp.unlink()
        except FileNotFoundError:
            pass
    return True


def write_json_atomic_if_changed(path: Path, payload: Mapping[str, Any]) -> bool:
    return write_text_atomic_if_changed(
        path,
        json.dumps(dict(payload), ensure_ascii=False, indent=2) + "\n",
    )


def session_semantics(
    project_root: Path,
    skill_version: str,
    *,
    today: Optional[dt.date] = None,
    client: str = "codex",
    data_root: Optional[Path] = None,
    state_root: Optional[Path] = None,
) -> Optional[HookSemantics]:
    data_root = data_root if data_root is not None else project_data_root_path(project_root)
    if not data_root.is_dir():
        return None

    state_root = state_root if state_root is not None else data_root / ".state"
    marker = read_json_object(state_root / SESSION_MARKER)
    initialized = bool(marker.get("initialized"))

    if not initialized:
        return HookSemantics(
            event="session-start",
            additional_context=(
                "[RepoFieldbook] Project memory exists without an initialization record. "
                "Continue the current task and consult notes when relevant. Setup and health checks require authorized maintenance."
            ),
            system_message="RepoFieldbook initialization record is missing.",
        )

    # 旧版 Codex 写回初始化文件时会丢弃未知字段。其他宿主直接查各自的 Doctor 摘要。
    if client == "codex":
        checked_version = marker.get("self_check_version")
    else:
        report = state_root / f"repo-fieldbook-{client}-doctor-summary.json"
        summary = read_json_object(report) if not report.is_symlink() and report.is_file() else {}
        checked_version = summary.get("skill_version") if (
            summary.get("client") == client and summary.get("status") in ("PASS", "PASS_WITH_WARNINGS")
            and summary.get("project_root") == str(project_root) and summary.get("data_root") == str(data_root)
        ) else None
    if not checked_version:
        return HookSemantics(
            event="session-start",
            additional_context=(
                "[RepoFieldbook] Health check is incomplete for this client. Continue the task. "
                "Run Doctor only within authorized maintenance."
            ),
            system_message="RepoFieldbook health check incomplete.",
        )

    if checked_version != skill_version:
        return HookSemantics(
            event="session-start",
            additional_context=(
                f"[RepoFieldbook] Health check is stale for version {skill_version}. "
                "Continue the current task and consult notes when relevant. Run Doctor only within authorized maintenance."
            ),
            system_message="RepoFieldbook health check record is stale.",
        )

    try:
        total, due = count_due_short_term(data_root, today=today)
    except OSError:
        return HookSemantics(
            event="session-start",
            system_message="RepoFieldbook could not check all drafts.",
            additional_context="[RepoFieldbook] Draft check incomplete. Continue the current task.",
        )
    if due == 0:
        return None
    return HookSemantics(
        event="session-start",
        additional_context=(
            f"[RepoFieldbook] {due} of {total} short-term item(s) are at least {SHORT_TERM_TTL_DAYS} days old. "
            "Continue the current task. Review aged notes when the user requests memory maintenance."
        ),
        system_message=f"RepoFieldbook: {due} short-term item(s) have reached review age.",
    )


def subagent_semantics(project_root: Path) -> Optional[HookSemantics]:
    if not project_data_root_path(project_root).is_dir():
        return None
    context = (
        "[RepoFieldbook] Use read-only recall for relevant history or recurring failures. "
        f"Check the owning project's {DATA_DIRECTORY}/ originals against current evidence."
    )
    return HookSemantics(event="subagent-start", additional_context=context)


def _successful_tool_response(payload: Mapping[str, Any]) -> bool:
    response = payload.get("tool_response")
    if not isinstance(response, Mapping):
        return True
    if response.get("success") is False or response.get("isError") is True:
        return False
    return True


def _patch_paths(command: str) -> Iterable[str]:
    for match in PATCH_PATH_RE.finditer(command):
        raw = next((group for group in match.groups() if group is not None), "")
        if raw:
            yield raw
    for match in DIFF_PATH_RE.finditer(command):
        raw = match.group(1)
        if raw and raw != "/dev/null":
            yield raw


def extract_changed_paths(payload: Mapping[str, Any]) -> Tuple[str, ...]:
    if payload.get("tool_name") != "apply_patch" or not _successful_tool_response(payload):
        return ()
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, Mapping):
        return ()
    command = tool_input.get("command")
    if not isinstance(command, str):
        return ()
    return tuple(dict.fromkeys(path.strip() for path in _patch_paths(command) if path.strip()))


def repo_fieldbook_changed_paths(
    raw_paths: Iterable[str],
    *,
    cwd: Path,
    project_root: Path,
) -> Tuple[str, ...]:
    data_root = project_data_root_path(project_root).resolve()
    resolved = []
    for raw in raw_paths:
        candidate = Path(raw).expanduser()
        if not candidate.is_absolute():
            candidate = cwd / candidate
        try:
            candidate = candidate.resolve(strict=False)
            relative = candidate.relative_to(data_root)
        except (OSError, ValueError):
            continue
        if not relative.parts or relative.parts[0] not in DATA_CATEGORIES:
            continue
        resolved.append(relative.as_posix())
    return tuple(sorted(dict.fromkeys(resolved)))


def post_tool_semantics(
    payload: Mapping[str, Any],
    *,
    cwd: Path,
    project_root: Path,
) -> Optional[HookSemantics]:
    changed = repo_fieldbook_changed_paths(
        extract_changed_paths(payload),
        cwd=cwd,
        project_root=project_root,
    )
    if not changed:
        return None
    return HookSemantics(event="post-tool-use", changed_paths=changed)


def render_context_output(semantics: HookSemantics) -> dict[str, Any]:
    if semantics.event == "session-start":
        event_name = "SessionStart"
    elif semantics.event == "subagent-start":
        event_name = "SubagentStart"
    else:
        event_name = "PostToolUse"

    output: dict[str, Any] = {
        "hookSpecificOutput": {
            "hookEventName": event_name,
            "additionalContext": semantics.additional_context,
        }
    }
    if semantics.system_message:
        output["systemMessage"] = semantics.system_message
    return output
