#!/bin/bash
# Install RepoFieldbook hooks into ~/.claude/settings.json.
# Idempotent — safe to run repeatedly.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/lib.sh"

SKILL_ROOT="$(skill_root_from_script "$SCRIPT_DIR")"
ensure_home || { echo "Cannot determine home directory" >&2; exit 1; }
CLAUDE_SETTINGS_ROOT="$(claude_config_root)"
SETTINGS_FILE="$CLAUDE_SETTINGS_ROOT/settings.json"

ensure_python_env
[[ -n "${PYTHON_BIN:-}" ]] || { echo "Python not found" >&2; exit 1; }

mkdir -p "$(dirname "$SETTINGS_FILE")"

"$PYTHON_BIN" - "$SETTINGS_FILE" "$SKILL_ROOT" <<'PY'
from __future__ import annotations

import json
import shlex
import sys
from pathlib import Path, PurePosixPath

settings_file = Path(sys.argv[1])
skill_root = sys.argv[2]
sys.path.insert(0, str(Path(skill_root) / ".src" / "core"))
from hook_runtime import write_text_atomic_if_changed

run_hook = f"{skill_root}/.src/scripts/run-hook.sh"

# Hook definitions for RepoFieldbook
repo_fieldbook_hooks = {
    "SessionStart": [
        {
            "matcher": "startup|resume|clear|compact",
            "hooks": [
                {
                    "type": "command",
                    "command": f'bash "{run_hook}" run-client-hook.py --client claude --event session-start',
                    "timeout": 10,
                }
            ]
        }
    ],
    "SubagentStart": [
        {
            "matcher": "Explore|Plan",
            "hooks": [
                {
                    "type": "command",
                    "command": f'bash "{run_hook}" run-client-hook.py --client claude --event subagent-start',
                    "timeout": 10,
                }
            ],
        }
    ],
    "PostToolUse": [
        {
            "matcher": "Write|Edit|MultiEdit",
            "hooks": [
                {
                    "type": "command",
                    "command": f'bash "{run_hook}" run-client-hook.py --client claude --event post-tool-use',
                    "timeout": 30,
                    "async": True,
                }
            ],
        }
    ],
}

# Load existing settings
settings: dict = {}
if settings_file.exists():
    try:
        settings = json.loads(settings_file.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        print(f"Error: {settings_file} contains invalid JSON: {e}", file=sys.stderr)
        sys.exit(1)
    except OSError as e:
        print(f"Error reading {settings_file}: {e}", file=sys.stderr)
        sys.exit(1)

if not isinstance(settings, dict):
    print(f"Error: {settings_file} must contain a JSON object", file=sys.stderr)
    sys.exit(1)

hooks = settings.get("hooks")
if hooks is None:
    hooks = {}
    settings["hooks"] = hooks
elif not isinstance(hooks, dict):
    print(f"Error: {settings_file} hooks must be a JSON object", file=sys.stderr)
    sys.exit(1)


known_hook_arguments = {
    tuple(shlex.split(hook["command"])[2:])
    for groups in repo_fieldbook_hooks.values()
    for group in groups
    for hook in group["hooks"]
}


def is_repo_fieldbook_hook(handler: object) -> bool:
    if not isinstance(handler, dict) or handler.get("type") != "command":
        return False
    command = handler.get("command")
    if not isinstance(command, str):
        return False
    try:
        shell, launcher, *arguments = shlex.split(command)
    except ValueError:
        return False
    if shell != "bash" or tuple(arguments) not in known_hook_arguments:
        return False
    if launcher == run_hook:
        return True
    path = PurePosixPath(launcher.replace("\\", "/"))
    return path.match("repo-fieldbook/.src/scripts/run-hook.sh")


def remove_owned_handlers(groups: list) -> list:
    remaining_groups = []
    for group in groups:
        handlers = group.get("hooks") if isinstance(group, dict) else None
        if not isinstance(handlers, list):
            remaining_groups.append(group)
            continue
        remaining = [handler for handler in handlers if not is_repo_fieldbook_hook(handler)]
        if remaining == handlers:
            remaining_groups.append(group)
        elif remaining:
            remaining_groups.append({**group, "hooks": remaining})
    return remaining_groups


changed = False
for event_name in sorted(repo_fieldbook_hooks):
    new_entries = repo_fieldbook_hooks[event_name]
    existing = hooks.get(event_name, [])
    if not isinstance(existing, list):
        print(f"Error: {settings_file} hooks.{event_name} must be a JSON array", file=sys.stderr)
        sys.exit(1)

    updated = remove_owned_handlers(existing) + new_entries

    if updated != existing:
        hooks[event_name] = updated
        changed = True

if changed:
    write_text_atomic_if_changed(
        settings_file,
        json.dumps(settings, ensure_ascii=False, indent=2) + "\n",
    )
    print(f"✅ Hooks installed to {settings_file}")
else:
    print(f"✅ Hooks already up to date in {settings_file}")
PY
