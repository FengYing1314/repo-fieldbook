#!/bin/bash
# Initialize the current project's RepoFieldbook user data directory.
#
# User data (maxims/decisions/knowledge/pipelines) lives at <project>/.repo-fieldbook/.
# Runtime state lives at <project>/.repo-fieldbook/.state/.
#
# Idempotent — safe to run repeatedly.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/lib.sh"

while [[ $# -gt 0 ]]; do
  case "$1" in
    -h|--help)
      cat <<'USAGE'
Usage: init-project-data.sh
USAGE
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      exit 1
      ;;
  esac
done

# Guard against running from outside a real project directory.
_PROJECT_ROOT="$(project_root)"
validate_project_root "$_PROJECT_ROOT" || exit 1

DATA_ROOT="$(user_data_root)"
STATE_ROOT="$(state_root)"
SKILL_ROOT="$(skill_root_from_script "$SCRIPT_DIR")"
PROJECT_STATE_SCRIPT="$SKILL_ROOT/.src/scripts/maintain-project-state.sh"
REPO_FIELDBOOK_GITIGNORE="$DATA_ROOT/.gitignore"
DIRECTORIES=("$DATA_ROOT"/{maxims,decisions,knowledge,pipelines} "$DATA_ROOT"/short-term/{maxims,decisions,knowledge,pipelines})
OUTPUTS=("$REPO_FIELDBOOK_GITIGNORE" "$DATA_ROOT/state.md" "$STATE_ROOT/.maintain.lock"
  "$STATE_ROOT/repo-fieldbook-user-data-graph.md")

guard_lifecycle_paths "$SKILL_ROOT" "$DATA_ROOT" "$STATE_ROOT" \
  "${OUTPUTS[@]}" --directories "${DIRECTORIES[@]}"
ensure_state_dir "$STATE_ROOT" >/dev/null
mkdir -p "${DIRECTORIES[@]}"

# 新项目只忽略派生状态，保留已有项目的规则。
if [[ ! -f "$REPO_FIELDBOOK_GITIGNORE" ]]; then
  cat > "$REPO_FIELDBOOK_GITIGNORE" <<'EOF'
# Generated state and local reports
/.state/
/state.md
EOF
fi

bash "$PROJECT_STATE_SCRIPT" --event init --note "Initialized project memory structure"
bash "$SKILL_ROOT/.src/scripts/repo-fieldbook-session-marker.sh" --event init
echo "✅ Initialization complete: $DATA_ROOT"
