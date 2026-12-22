# Sync instructions

Only for requested integration. From the owning project, bind the plugin root and run only the command for the requested host. Antigravity and DeepSeek Harness manage only the shared root `AGENTS.md`, leaving other instructions untouched.

| Host | Command |
| --- | --- |
| Antigravity | `bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/sync-instructions.sh" --antigravity` |
| DeepSeek Harness | `bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/sync-instructions.sh" --dsh` |
| Codex | `bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/sync-instructions.sh"` |

The managed block links existing project workflows named `run-when-committing.md`, `run-when-refactoring.md` and `run-when-reviewing-code.md` in `pipelines/`. Without a supported route the command exits unsuccessfully and leaves instructions untouched.

In Codex an existing root `AGENTS.override.md` takes precedence, even when empty. Use repeated `--file` only for expressly selected Codex instruction files. Preflight errors leave all files untouched. A later write failure can leave earlier updates in place. Report affected paths and preserve unrelated edits.
