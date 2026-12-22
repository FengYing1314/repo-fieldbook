#!/bin/bash
# Record the RepoFieldbook lifecycle marker after Init or Doctor.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/lib.sh"

USAGE='Usage: repo-fieldbook-session-marker.sh --event <init|doctor|doctor-failed> [--antigravity]'
if [[ $# -eq 1 && ( "$1" == -h || "$1" == --help ) ]]; then
  printf '%s\n' "$USAGE"
  exit 0
fi
[[ "$#" -eq 2 || ( "$#" -eq 3 && "$3" == --antigravity ) ]] && [[ "$1" == --event ]] || {
  printf '%s\n' "$USAGE" >&2; exit 1
}
EVENT="$2"
case "$EVENT" in
  init|doctor|doctor-failed) ;;
  *) echo "Unsupported marker event: $EVENT" >&2; exit 1 ;;
esac

ensure_python_env
[[ -n "${PYTHON_BIN:-}" ]] || { echo "Python not found" >&2; exit 1; }

SKILL_ROOT="$(skill_root_from_script "$SCRIPT_DIR")"
PROJECT_ROOT="$(project_root)" || exit 1
PROJECT_ROOT="$(to_posix_path "$PROJECT_ROOT")"
validate_project_root "$PROJECT_ROOT"
DATA_ROOT="$(user_data_root)"
STATE_ROOT="$(REPO_FIELDBOOK_DATA_ROOT="$DATA_ROOT" state_root)"

NOW_UTC="$(runtime_now_utc)"

"$PYTHON_BIN" -B - "$EVENT" "$PROJECT_ROOT" "$SKILL_ROOT" "$NOW_UTC" "$DATA_ROOT" "$STATE_ROOT" "${3:-}" <<'PY'
from __future__ import annotations

import contextlib
import sys
import time
from pathlib import Path

event, project, skill, now_utc, data, state_dir, host_flag = sys.argv[1:]
project_root, skill_root, data_root, state_root = map(Path, (project, skill, data, state_dir))

sys.path.insert(0, str(skill_root / ".src" / "core"))
import hook_runtime

skill_version = str(hook_runtime.read_json_object(skill_root / ".src" / "manifest.json").get("version") or "unknown")
marker_file = state_root / hook_runtime.SESSION_MARKER


@contextlib.contextmanager
def marker_lock(state_dir: Path):
    lock_file = state_dir / ".marker.lock"
    stream = lock_file.open("a+")
    try:
        try:
            import fcntl
        except ImportError:
            fcntl = None
        if fcntl is not None:
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
            yield
        else:
            lock_dir = state_dir / ".marker.lock.d"
            for _ in range(600):
                try:
                    lock_dir.mkdir()
                    break
                except FileExistsError:
                    time.sleep(0.05)
            else:
                raise TimeoutError("timed out waiting for marker lock")
            try:
                yield
            finally:
                try:
                    lock_dir.rmdir()
                except OSError:
                    pass
    finally:
        stream.close()


try:
    hook_runtime.validate_lifecycle_paths(data_root, state_root)
    if not data_root.is_dir() or not state_root.is_dir():
        raise ValueError("expected existing memory and state directories")
except (OSError, ValueError) as exc:
    sys.exit(f"Refused lifecycle write: {exc}")

with marker_lock(marker_file.parent):
    state = hook_runtime.read_json_object(marker_file)
    if state.get("schema_version") != 1:
        state = {}
    state = {
        "schema_version": 1,
        "project_root": str(project_root),
        "skill_root": str(skill_root),
        "skill_version": skill_version,
        "initialized": bool(state.get("initialized")),
        "self_check_version": str(state.get("self_check_version") or ""),
        "self_check_at": str(state.get("self_check_at") or ""),
        "antigravity_self_check_version": str(state.get("antigravity_self_check_version") or ""),
        "antigravity_self_check_at": str(state.get("antigravity_self_check_at") or ""),
        "last_event": event,
        "updated_at": now_utc,
    }

    if event == "init":
        state["initialized"] = True
    elif state["initialized"]:
        # 初始化共享，检查结果只适用于本次检查的客户端和插件版本。
        prefix = "antigravity_" if host_flag else ""
        state[prefix + "self_check_version"] = skill_version if event == "doctor" else ""
        state[prefix + "self_check_at"] = now_utc if event == "doctor" else ""

    ignore_file = marker_file.parent / ".gitignore"
    if not ignore_file.exists() and not ignore_file.is_symlink():
        hook_runtime.write_text_atomic_if_changed(ignore_file, "*\n")
    hook_runtime.write_json_atomic_if_changed(marker_file, state)
PY
