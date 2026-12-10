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
  --root <path>             Scan root. Default: current user data root
  --state-dir <path>        Runtime state dir. Default: REPO_FIELDBOOK_STATE_ROOT or <root>/.state
  --require-integration     Treat missing AGENTS.md integration as MUST_FIX
  --skip-maintain-state     Skip maintain-project-state after report generation
  --strict                  Exit 3 when final status is FAIL
  -h, --help                Show help
USAGE
}

ROOT=""
STATE_DIR=""
SKIP_MAINTAIN_STATE=0
STRICT_MODE=0
REQUIRE_INTEGRATION=0

while [[ $# -gt 0 ]]; do
  case "$1" in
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

REPORT="$STATE_DIR/repo-fieldbook-doctor-report.md"
SUMMARY_JSON="$STATE_DIR/repo-fieldbook-doctor-summary.json"
SCAN_OUTPUT="$STATE_DIR/repo-fieldbook-structure-scan.json"
FRONTMATTER_OUTPUT="$STATE_DIR/repo-fieldbook-frontmatter-scan.json"
GRAPH_OUTPUT="$STATE_DIR/repo-fieldbook-user-data-graph.md"

SKILL_ROOT="$(skill_root_from_script "$SCRIPT_DIR")"
MAINTAIN_SCRIPT="$SCRIPT_DIR/maintain-project-state.sh"
OUTPUTS=("$REPORT" "$SUMMARY_JSON" "$SCAN_OUTPUT" "$FRONTMATTER_OUTPUT" "$GRAPH_OUTPUT")
if [[ "$SKIP_MAINTAIN_STATE" -eq 0 && -x "$MAINTAIN_SCRIPT" ]]; then
  OUTPUTS+=("$ROOT/state.md" "$STATE_DIR/.maintain.lock"
    --directories "$ROOT"/{maxims,decisions,knowledge,pipelines} "$ROOT"/short-term/{maxims,decisions,knowledge,pipelines})
fi
guard_lifecycle_paths "$SKILL_ROOT" "$ROOT" "$STATE_DIR" "${OUTPUTS[@]}"

ensure_state_dir "$STATE_DIR" >/dev/null

SCAN_SCRIPT="$SCRIPT_DIR/scan-structure.sh"
FRONTMATTER_SCRIPT="$SCRIPT_DIR/check-frontmatter.sh"
GRAPH_SCRIPT="$SCRIPT_DIR/generate-user-data-graph.sh"
SCHEMA_FILE="$SKILL_ROOT/.src/core/schema.json"
DOCTOR_ENGINE="$SKILL_ROOT/.src/core/doctor_engine.py"

[[ -x "$SCAN_SCRIPT" ]] || { echo "Missing executable: $SCAN_SCRIPT" >&2; exit 1; }
[[ -x "$FRONTMATTER_SCRIPT" ]] || { echo "Missing executable: $FRONTMATTER_SCRIPT" >&2; exit 1; }
[[ -x "$GRAPH_SCRIPT" ]] || { echo "Missing executable: $GRAPH_SCRIPT" >&2; exit 1; }
[[ -f "$DOCTOR_ENGINE" ]] || { echo "Missing core engine: $DOCTOR_ENGINE" >&2; exit 1; }

SCAN_ARGS=(--root "$ROOT" --format json --output "$SCAN_OUTPUT")
if [[ "$REQUIRE_INTEGRATION" -eq 1 ]]; then
  SCAN_ARGS+=(--require-integration)
fi
bash "$SCAN_SCRIPT" "${SCAN_ARGS[@]}"
bash "$FRONTMATTER_SCRIPT" --root "$ROOT" --format json > "$FRONTMATTER_OUTPUT"
bash "$GRAPH_SCRIPT" --root "$ROOT" --output "$GRAPH_OUTPUT" >/dev/null

ensure_python_env
[[ -n "${PYTHON_BIN:-}" ]] || { echo "Python not found" >&2; exit 1; }

CHECK_TIME="$(date '+%Y-%m-%d %H:%M:%S')"
"$PYTHON_BIN" "$DOCTOR_ENGINE" "$SCAN_OUTPUT" "$FRONTMATTER_OUTPUT" "$GRAPH_OUTPUT" "$REPORT" "$SUMMARY_JSON" "$PROJECT_ROOT" "$ROOT" "$CHECK_TIME" "$SCHEMA_FILE"

SUMMARY_STATUS="$(json_get_value "$SUMMARY_JSON" "status" "UNKNOWN")"
SUMMARY_MUST_FIX="$(json_get_value "$SUMMARY_JSON" "must_fix" "0")"
SUMMARY_SHOULD_FIX="$(json_get_value "$SUMMARY_JSON" "should_fix" "0")"
SUMMARY_INFO="$(json_get_value "$SUMMARY_JSON" "info" "0")"
SUMMARY_NEXT="$(json_get_value "$SUMMARY_JSON" "next_step" "none")"

if [[ "$SKIP_MAINTAIN_STATE" -eq 0 && -x "$MAINTAIN_SCRIPT" ]]; then
  bash "$MAINTAIN_SCRIPT" --event doctor --note "doctor summary: status=$SUMMARY_STATUS, must_fix=$SUMMARY_MUST_FIX, should_fix=$SUMMARY_SHOULD_FIX, info=$SUMMARY_INFO, next=$SUMMARY_NEXT" >/dev/null || true
fi

echo "✅ Doctor completed"
echo "  - client: codex"
echo "  - status: $SUMMARY_STATUS"
echo "  - must_fix: $SUMMARY_MUST_FIX"
echo "  - should_fix: $SUMMARY_SHOULD_FIX"
echo "  - info: $SUMMARY_INFO"
echo "  - report: $REPORT"
echo "  - summary: $SUMMARY_JSON"

MARKER_SCRIPT="$SCRIPT_DIR/repo-fieldbook-session-marker.sh"
if [[ "$SUMMARY_STATUS" != "FAIL" && -f "$MARKER_SCRIPT" ]]; then
  bash "$MARKER_SCRIPT" --event doctor || true
fi

if [[ "$STRICT_MODE" -eq 1 && "$SUMMARY_STATUS" == "FAIL" ]]; then
  exit 3
fi

exit 0
