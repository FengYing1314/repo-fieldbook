#!/bin/bash
# 将流程入口同步到项目指令文件。

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/lib.sh"

TARGETS=()
CLIENT=codex

usage() {
  cat <<'USAGE'
Usage:
  sync-instructions.sh [options]

Options:
  --antigravity | --dsh   Sync only the project's root AGENTS.md, ignoring Codex overrides.
  --file <path>     Update AGENTS.md or AGENTS.override.md in the project.
                    May be repeated. Defaults to the active root instruction file.
  -h, --help        Show help
USAGE
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --antigravity|--dsh)
      [[ "$CLIENT" == codex ]] || { echo "Select only one host" >&2; exit 1; }
      CLIENT="${1#--}"
      shift
      ;;
    --file)
      [[ $# -ge 2 ]] || { echo "Missing value for --file" >&2; exit 1; }
      [[ -n "$2" ]] || { echo "Empty value for --file" >&2; exit 1; }
      TARGETS+=("$2")
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      usage
      exit 1
      ;;
  esac
done

PROJECT_ROOT="$(project_root)" || exit 1
PROJECT_ROOT="$(to_posix_path "$PROJECT_ROOT")"
validate_project_root "$PROJECT_ROOT"
export REPO_FIELDBOOK_PROJECT_ROOT="$PROJECT_ROOT"

DATA_ROOT="$(user_data_root)"
DATA_ROOT="$(to_posix_path "$DATA_ROOT")"
PIPELINES_DIR="$DATA_ROOT/pipelines"

if [[ ! -d "$PIPELINES_DIR" ]]; then
  echo "Missing RepoFieldbook pipelines directory: $PIPELINES_DIR" >&2
  echo "Run init before syncing instruction files." >&2
  exit 1
fi

ensure_python_env
[[ -n "${PYTHON_BIN:-}" ]] || { echo "Python not found" >&2; exit 1; }

SYNC_ARGS=("-" "$SCRIPT_DIR" "$DATA_ROOT" "$PROJECT_ROOT" "$CLIENT")
for i in "${!TARGETS[@]}"; do
  target="$(to_posix_path "${TARGETS[$i]}")"
  if [[ "$target" != /* ]]; then
    target="$PROJECT_ROOT/$target"
  fi
  SYNC_ARGS+=("$target")
done

"$PYTHON_BIN" -B "${SYNC_ARGS[@]}" <<'SYNC_PY'
from pathlib import Path
import sys

script_dir = Path(sys.argv[1])
data_root = Path(sys.argv[2])
project_root = Path(sys.argv[3])
sys.path.insert(0, str(script_dir.parent / "core"))
from repo_fieldbook_core import sync_instruction_targets, InstructionSyncError


try:
    results = sync_instruction_targets(
        data_root, [Path(raw) for raw in sys.argv[5:]], project_root, shared_only=sys.argv[4] != "codex",
    )
except InstructionSyncError as exc:
    sys.exit(str(exc))


print("RepoFieldbook instruction sync completed")
for target, status in results:
    print(f"  - {target.name}: {status}")
SYNC_PY
