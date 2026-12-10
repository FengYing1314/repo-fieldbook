#!/bin/bash
# Initialize the current project's RepoFieldbook user data directory.
#
# The Codex plugin contains its Skill, runtime, and templates.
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

is_readme_file() {
  case "$(basename "$1")" in
    [Rr][Ee][Aa][Dd][Mm][Ee]|[Rr][Ee][Aa][Dd][Mm][Ee].md)
      return 0
      ;;
    *)
      return 1
      ;;
  esac
}

# Guard against running from outside a real project directory.
_PROJECT_ROOT="$(project_root)"
validate_project_root "$_PROJECT_ROOT" || exit 1

DATA_ROOT="$(user_data_root)"
STATE_ROOT="$(state_root)"
SKILL_ROOT="$(skill_root_from_script "$SCRIPT_DIR")"
TEMPLATES_ROOT="$SKILL_ROOT/.src/templates"
SYSTEM_KNOWLEDGE_ROOT="$SKILL_ROOT/.src/templates/knowledge"
PROJECT_STATE_SCRIPT="$SKILL_ROOT/.src/scripts/maintain-project-state.sh"
REPO_FIELDBOOK_GITIGNORE="$DATA_ROOT/.gitignore"
DIRECTORIES=("$DATA_ROOT"/{maxims,decisions,knowledge,pipelines} "$DATA_ROOT"/short-term/{maxims,decisions,knowledge,pipelines})
OUTPUTS=("$REPO_FIELDBOOK_GITIGNORE" "$DATA_ROOT/state.md" "$STATE_ROOT/.maintain.lock"
  "$STATE_ROOT/repo-fieldbook-user-data-graph.md")
SEED_SOURCES=()
SEED_TARGETS=()

plan_seed() {
  SEED_SOURCES+=("$1")
  SEED_TARGETS+=("$2")
  OUTPUTS+=("$2")
}

TEMPLATE_MAXIMS_DIR="$TEMPLATES_ROOT/maxims"
if [[ -d "$TEMPLATE_MAXIMS_DIR" ]]; then
  for template_maxim in "$TEMPLATE_MAXIMS_DIR"/*.md; do
    [[ -f "$template_maxim" ]] || continue
    is_readme_file "$template_maxim" && continue
    plan_seed "$template_maxim" "$DATA_ROOT/maxims/$(basename "$template_maxim")"
  done
fi

if [[ -d "$SYSTEM_KNOWLEDGE_ROOT" ]]; then
  while IFS= read -r source_file; do
    [[ -f "$source_file" ]] || continue
    is_readme_file "$source_file" && continue
    rel_path="${source_file#$SYSTEM_KNOWLEDGE_ROOT/}"
    plan_seed "$source_file" "$DATA_ROOT/knowledge/$rel_path"
  done < <(find "$SYSTEM_KNOWLEDGE_ROOT" -type f | LC_ALL=C sort)
fi

TEMPLATE_PIPELINES_DIR="$TEMPLATES_ROOT/pipelines"
if [[ -d "$TEMPLATE_PIPELINES_DIR" ]]; then
  for template_pipeline in "$TEMPLATE_PIPELINES_DIR"/run-when-*.md; do
    [[ -f "$template_pipeline" ]] || continue
    is_readme_file "$template_pipeline" && continue
    plan_seed "$template_pipeline" "$DATA_ROOT/pipelines/$(basename "$template_pipeline")"
  done
fi

guard_lifecycle_paths "$SKILL_ROOT" "$DATA_ROOT" "$STATE_ROOT" \
  "${OUTPUTS[@]}" --directories "${DIRECTORIES[@]}"
ensure_state_dir "$STATE_ROOT" >/dev/null
mkdir -p "${DIRECTORIES[@]}"

# Create .repo-fieldbook/.gitignore (only ignore .state/)
if [[ ! -f "$REPO_FIELDBOOK_GITIGNORE" ]]; then
  cat > "$REPO_FIELDBOOK_GITIGNORE" <<'EOF'
# Runtime state (reports, markers, caches, graph snapshots)
.state/
EOF
fi

KNOWLEDGE_SEEDED_COUNT=0
PIPELINE_SEEDED_COUNT=0
for i in "${!SEED_SOURCES[@]}"; do
  target="${SEED_TARGETS[$i]}"
  if [[ ! -f "$target" ]]; then
    mkdir -p "$(dirname "$target")"
    cp "${SEED_SOURCES[$i]}" "$target"
    case "$target" in
      "$DATA_ROOT/knowledge/"*) ((KNOWLEDGE_SEEDED_COUNT+=1)) ;;
      "$DATA_ROOT/pipelines/"*) ((PIPELINE_SEEDED_COUNT+=1)) ;;
    esac
  fi
done

echo "✅ Initialization complete: $DATA_ROOT"
echo "  - client: codex"
MAXIM_COUNT=0
if [[ -d "$DATA_ROOT/maxims" ]]; then
  MAXIM_COUNT="$(find "$DATA_ROOT/maxims" -maxdepth 1 -type f -name '*.md' | wc -l | tr -d ' ')"
fi
echo "  - maxims/*.md: $MAXIM_COUNT files present"
echo "  - knowledge/*: seeded $KNOWLEDGE_SEEDED_COUNT new file(s)"
echo "  - pipelines/*: seeded $PIPELINE_SEEDED_COUNT new file(s)"
echo "  - runtime state: $STATE_ROOT"

if [[ -f "$PROJECT_STATE_SCRIPT" ]]; then
  if ! bash "$PROJECT_STATE_SCRIPT" --event init --note "seeded project data via init-project-data.sh"; then
    echo "⚠️  Generated state update skipped: failed to run maintain-project-state.sh" >&2
  fi
fi

MARKER_SCRIPT="$SKILL_ROOT/.src/scripts/repo-fieldbook-session-marker.sh"
if [[ -f "$MARKER_SCRIPT" ]]; then
  bash "$MARKER_SCRIPT" --event init || true
fi
