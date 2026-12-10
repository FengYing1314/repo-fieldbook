#!/bin/bash
# Maintain Claude Code auto memory guidance block for using the RepoFieldbook skill.
#
# Usage:
#   maintain-auto-memory.sh [--event <name>]

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/lib.sh"

EVENT=""
CLIENT_REQUEST="${REPO_FIELDBOOK_CLIENT:-auto}"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --event)
      [[ $# -ge 2 ]] || { echo "Missing value for --event" >&2; exit 1; }
      EVENT="$2"
      shift 2
      ;;
    --client)
      [[ $# -ge 2 ]] || { echo "Missing value for --client" >&2; exit 1; }
      CLIENT_REQUEST="$2"
      shift 2
      ;;
    -h|--help)
      cat <<'USAGE'
Usage:
  maintain-auto-memory.sh [--event <name>] [--client auto|codex|claude|both|generic]

Options:
  --event <name>   Optional lifecycle event label for logging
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

CLIENT="$(repo_fieldbook_client "$CLIENT_REQUEST" "$SCRIPT_DIR")"
if ! client_includes "$CLIENT" claude; then
  exit 0
fi

SKILL_ROOT="$(skill_root_from_script "$SCRIPT_DIR")"
MEMORY_FILE="$(auto_memory_file)"
SYSTEM_SKILL_FILE="$SKILL_ROOT/SKILL.md"
SCHEMA_FILE="$SKILL_ROOT/.src/core/schema.json"

ensure_python_env
[[ -n "${PYTHON_BIN:-}" ]] || { echo "Python not found" >&2; exit 1; }

"$PYTHON_BIN" - "$MEMORY_FILE" "$SYSTEM_SKILL_FILE" "$EVENT" "$SCHEMA_FILE" "$SKILL_ROOT" <<'PY'
from __future__ import annotations

import json
import sys
from pathlib import Path

memory_file = Path(sys.argv[1])
system_skill_file = Path(sys.argv[2])
event = (sys.argv[3] or "").strip()
schema_file = Path(sys.argv[4])
skill_root = Path(sys.argv[5])
sys.path.insert(0, str(skill_root / ".src" / "core"))
from hook_runtime import write_text_atomic_if_changed
from repo_fieldbook_core import instruction_target_snapshot, load_skill_description, replace_managed_block

# Read marker/guidance config from schema.json (single source of truth).
_FALLBACK_START = "<!-- repo-fieldbook:auto-memory:start -->"
_FALLBACK_END = "<!-- repo-fieldbook:auto-memory:end -->"
_FALLBACK_GUIDANCE = "- Guidance: When a request involves knowledge retention, structural checks, version migration, or complex task decomposition, prefer invoking the `repo-fieldbook` skill."

try:
    schema = json.loads(schema_file.read_text(encoding="utf-8", errors="replace"))
    memory_cfg = schema.get("memory", {}) if isinstance(schema.get("memory"), dict) else {}
except Exception:
    memory_cfg = {}

start_marker = str(memory_cfg.get("start_marker", _FALLBACK_START))
end_marker = str(memory_cfg.get("end_marker", _FALLBACK_END))
guidance_line = str(memory_cfg.get("guidance_line", _FALLBACK_GUIDANCE))

description = load_skill_description(system_skill_file)
if description is None:
    raise SystemExit(f"Missing or invalid skill description in: {system_skill_file}")

block = "\n".join([start_marker, "## RepoFieldbook", description, guidance_line, end_marker, ""])
try:
    snapshot = instruction_target_snapshot(memory_file)
    original = snapshot[1]
    updated = replace_managed_block(original, block, start_marker, end_marker)
    action = "unchanged"
    if updated != original:
        if instruction_target_snapshot(memory_file) != snapshot:
            raise ValueError("file changed during maintenance")
        write_text_atomic_if_changed(memory_file, updated.decode("utf-8"))
        action = "created" if original is None else "updated"
except (OSError, RuntimeError, ValueError) as exc:
    sys.exit(f"Claude auto memory was not updated: {memory_file}: {exc}")

event_label = event if event else "unknown"
print(f"✅ RepoFieldbook auto memory {action}: {memory_file} (event={event_label})")
PY
