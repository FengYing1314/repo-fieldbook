#!/bin/bash
# End-to-end doctor runner: execute scanners, merge findings, and emit fixed-format report.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/lib.sh"

usage() {
  cat <<'USAGE'
Usage:
  run-doctor.sh [options]

Options:
  --antigravity | --dsh     Check the shared AGENTS.md, ignoring Codex overrides
  --root <path>             Scan root. Default: current user data root
  --state-dir <path>        Runtime state dir. Default: REPO_FIELDBOOK_STATE_ROOT or <root>/.state
  --require-integration     Treat missing AGENTS.md integration as MUST_FIX
  --skip-maintain-state     Generate the graph and report without updating state.md
  --strict                  Exit 3 when final status is FAIL
  -h, --help                Show help
USAGE
}

ROOT=""
STATE_DIR=""
SKIP_MAINTAIN_STATE=0
STRICT_MODE=0
REQUIRE_INTEGRATION=0
CLIENT=codex

while [[ $# -gt 0 ]]; do
  case "$1" in
    --antigravity|--dsh)
      [[ "$CLIENT" == codex ]] || { echo "Select only one host" >&2; exit 1; }
      CLIENT="${1#--}"
      shift
      ;;
    --root)
      [[ $# -ge 2 ]] || { echo "Missing value for --root" >&2; exit 1; }
      ROOT="$2"
      shift 2
      ;;
    --state-dir)
      [[ $# -ge 2 ]] || { echo "Missing value for --state-dir" >&2; exit 1; }
      STATE_DIR="$2"
      shift 2
      ;;
    --skip-maintain-state)
      SKIP_MAINTAIN_STATE=1
      shift
      ;;
    --require-integration)
      REQUIRE_INTEGRATION=1
      shift
      ;;
    --strict)
      STRICT_MODE=1
      shift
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
ROOT="$(resolve_output_path "$ROOT" "$(user_data_root)" "$PWD")"
export REPO_FIELDBOOK_DATA_ROOT="$ROOT"
STATE_DIR="$(resolve_output_path "$STATE_DIR" "$(state_root)" "$PROJECT_ROOT")"
export REPO_FIELDBOOK_STATE_ROOT="$STATE_DIR"

# 各客户端共享原文，独立保存结构扫描和检查结论。
PREFIX="$STATE_DIR/repo-fieldbook"
if [[ "$CLIENT" != codex ]]; then
  PREFIX+="-$CLIENT"
fi
REPORT="$PREFIX-doctor-report.md"
SUMMARY_JSON="$PREFIX-doctor-summary.json"
SCAN_OUTPUT="$PREFIX-structure-scan.json"
FRONTMATTER_OUTPUT="$PREFIX-frontmatter-scan.json"
GRAPH_OUTPUT="$STATE_DIR/repo-fieldbook-user-data-graph.md"

SKILL_ROOT="$(skill_root_from_script "$SCRIPT_DIR")"
MAINTAIN_SCRIPT="$SCRIPT_DIR/maintain-project-state.sh"
OUTPUTS=("$STATE_DIR/.doctor.lock" "$REPORT" "$SUMMARY_JSON" "$SCAN_OUTPUT" "$FRONTMATTER_OUTPUT" "$GRAPH_OUTPUT")
if [[ "$SKIP_MAINTAIN_STATE" -eq 0 ]]; then
  [[ -x "$MAINTAIN_SCRIPT" ]] || { echo "Missing executable: $MAINTAIN_SCRIPT" >&2; exit 1; }
  OUTPUTS+=("$ROOT/state.md" "$STATE_DIR/.maintain.lock"
    --directories "$ROOT"/{maxims,decisions,knowledge,pipelines} "$ROOT"/short-term/{maxims,decisions,knowledge,pipelines})
fi
guard_lifecycle_paths "$SKILL_ROOT" "$ROOT" "$STATE_DIR" "${OUTPUTS[@]}"

ensure_state_dir "$STATE_DIR" >/dev/null

ensure_python_env
export PYTHONIOENCODING=utf-8
exec "$PYTHON_BIN" -B "$SKILL_ROOT/.src/core/doctor_engine.py" \
  "$SCAN_OUTPUT" "$FRONTMATTER_OUTPUT" "$GRAPH_OUTPUT" "$REPORT" "$SUMMARY_JSON" \
  "$PROJECT_ROOT" "$ROOT" "$CLIENT" "$REQUIRE_INTEGRATION" "$SKIP_MAINTAIN_STATE" "$STRICT_MODE"
