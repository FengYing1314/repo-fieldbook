#!/bin/bash
# Maintain generated RepoFieldbook project state and graph.
#
# Usage:
#   maintain-project-state.sh --event <init|doctor|self-improve|sync> [--note "..."]

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/lib.sh"

EVENT=""
NOTE=""
PROJECT_ONLY=0
PRINT_GRAPH=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --print-graph)
      PRINT_GRAPH=1
      shift
      ;;
    --project-only)
      PROJECT_ONLY=1
      shift
      ;;
    --event)
      [[ $# -ge 2 ]] || { echo "Missing value for --event" >&2; exit 1; }
      EVENT="$2"
      shift 2
      ;;
    --note)
      [[ $# -ge 2 ]] || { echo "Missing value for --note" >&2; exit 1; }
      NOTE="$2"
      shift 2
      ;;
    -h|--help)
      cat <<'USAGE'
Usage:
  maintain-project-state.sh --event <init|doctor|self-improve|sync> [--note "..."]

Options:
  --event <name>   Lifecycle event to record
  --note <text>    Optional one-line note
  --project-only  Refresh existing project state only and reject redirected outputs
  --print-graph   Return the generated Markdown instead of progress messages
  -h, --help       Show help
USAGE
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      exit 1
      ;;
  esac
done

if [[ -z "$EVENT" ]]; then
  echo "--event is required" >&2
  exit 1
fi

case "$EVENT" in
  init|doctor|self-improve|sync)
    ;;
  *)
    echo "Unsupported --event: $EVENT" >&2
    exit 1
    ;;
esac

PROJECT_ROOT="$(project_root)" || exit 1
PROJECT_ROOT="$(to_posix_path "$PROJECT_ROOT")"
validate_project_root "$PROJECT_ROOT"
USER_DATA_ROOT="$(user_data_root)"
STATE_ROOT="$(REPO_FIELDBOOK_DATA_ROOT="$USER_DATA_ROOT" state_root)"
STATE_FILE="$USER_DATA_ROOT/state.md"
GRAPH_FILE="$STATE_ROOT/repo-fieldbook-user-data-graph.md"
SKILL_ROOT="$(skill_root_from_script "$SCRIPT_DIR")"
GRAPH_SCRIPT="$SKILL_ROOT/.src/scripts/generate-user-data-graph.sh"

ensure_python_env
[[ -n "${PYTHON_BIN:-}" ]] || { echo "Python not found" >&2; exit 1; }

[[ -x "$GRAPH_SCRIPT" ]] || { echo "Refresh refused before writing: graph generator is missing or not executable" >&2; exit 1; }
if [[ "$PROJECT_ONLY" -eq 1 ]]; then
  "$PYTHON_BIN" - "$PROJECT_ROOT" "$USER_DATA_ROOT" "$STATE_ROOT" "$SKILL_ROOT/.src/core" <<'CHECK_PATHS'
from pathlib import Path
import sys

sys.path.insert(0, sys.argv[4])
from hook_runtime import validate_project_state_paths

try:
    validate_project_state_paths(*(Path(raw) for raw in sys.argv[1:4]))
except (OSError, ValueError, RuntimeError) as exc:
    sys.exit(f"Project-only refresh refused before writing: {exc}")
CHECK_PATHS
else
  guard_lifecycle_paths "$SKILL_ROOT" "$USER_DATA_ROOT" "$STATE_ROOT" \
    "$STATE_FILE" "$GRAPH_FILE" "$STATE_ROOT/.maintain.lock"
fi
STATE_ROOT="$(ensure_state_dir "$STATE_ROOT")"

exec "$PYTHON_BIN" - "$STATE_FILE" "$GRAPH_FILE" "$EVENT" "$PROJECT_ROOT" "$USER_DATA_ROOT" "$STATE_ROOT" "$NOTE" "$SKILL_ROOT" "$GRAPH_SCRIPT" "$PRINT_GRAPH" <<'PY'
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

skill_root = Path(sys.argv[8])
sys.path.insert(0, str(skill_root / ".src" / "core"))
from hook_runtime import acquire_file_lock, write_text_atomic_if_changed
from note_metadata import SHORT_TERM_TTL_DAYS, count_due_short_term

state_file = Path(sys.argv[1])
graph_file = Path(sys.argv[2])
event = sys.argv[3].strip()
project_root = Path(sys.argv[4])
user_data_root = Path(sys.argv[5])
state_root = Path(sys.argv[6])
note = sys.argv[7].strip().replace("\n", " ")
graph_script = Path(sys.argv[9])
print_graph = sys.argv[10] == "1"


def project_relative(path: Path) -> str:
    try:
        return path.relative_to(project_root).as_posix()
    except ValueError:
        return "(outside project)"


def replace_section(lines: list[str], header: str, new_body: list[str]) -> list[str]:
    start = None
    end = len(lines)
    for i, line in enumerate(lines):
        if start is None and line.rstrip() == header:
            start = i
        elif start is not None and i > start and line.startswith("## "):
            end = i
            break
    if start is None:
        return lines + ["", header] + new_body
    return lines[: start + 1] + new_body + lines[end:]


def update_state() -> None:
    st_total, st_due = count_due_short_term(user_data_root)
    sections = {
        "## Lifecycle State": [
            f"- Last Event: {'auto-sync' if event == 'sync' else event}",
            f"- Last Note: {note or '(none)'}",
            "",
        ],
        "## Project Paths": [
            f"- User Data: `{project_relative(user_data_root)}/`",
            f"- Runtime State: `{project_relative(state_root)}/`",
            "",
        ],
        "## Short-Term": [
            f"- Total: {st_total}",
            f"- Due for refine: {st_due} (created {SHORT_TERM_TTL_DAYS}+ days ago)",
            "",
        ],
        "## Graph": [
            "",
            f"See `{project_relative(graph_file)}` (loaded on demand)",
            "",
        ],
    }
    if state_file.exists():
        lines = state_file.read_text(encoding="utf-8", errors="replace").split("\n")
        for header, body in sections.items():
            lines = replace_section(lines, header, body)
    else:
        lines = ["# RepoFieldbook Project State", ""]
        for header, body in sections.items():
            lines.extend([header, *body])
    write_text_atomic_if_changed(state_file, "\n".join(lines).rstrip() + "\n")


with (state_root / ".maintain.lock").open("a+b") as lock:
    lock.seek(0)
    acquire_file_lock(lock.fileno())
    # POSIX 子进程继续持锁，直到它完成写入或随父进程一起终止。
    pass_fds = (lock.fileno(),) if os.name == "posix" else ()

    command = ["bash", str(graph_script), "--root", str(user_data_root), "--output", str(graph_file)]
    if print_graph:
        command.append("--print-graph")
    result = subprocess.run(
        command,
        stdout=None if print_graph else subprocess.DEVNULL,
        pass_fds=pass_fds,
    )
    if result.returncode:
        raise SystemExit(result.returncode)

    update_state()
    if not print_graph:
        print("✅ RepoFieldbook project state updated", flush=True)
        print(f"  - state: {state_file}", flush=True)
        print(f"  - graph: {graph_file}", flush=True)

PY
