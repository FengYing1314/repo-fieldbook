# RepoFieldbook

Project memory and reusable workflows for Codex.

[![GitHub Stars](https://img.shields.io/github/stars/FengYing1314/repo-fieldbook?color=ffcb47&labelColor=black&style=flat-square)](https://github.com/FengYing1314/repo-fieldbook/stargazers)
[![License](https://img.shields.io/badge/license-MIT-white?labelColor=black&style=flat-square)](LICENSE)

RepoFieldbook keeps memory in each project's `.repo-fieldbook/` directory. One Skill checks past decisions, recurring failures and hidden constraints against current evidence. It can reconsider history when a promising explanation fails mid-task. Ordinary code questions go directly to source.

## Use RepoFieldbook

- Ask about a prior decision, fix, or project workflow in natural language. Use `$repo-fieldbook` for explicit recall or maintenance.
- Ask for `$repo-fieldbook init` to create an empty project store, or `$repo-fieldbook doctor` to check an existing project and write its derived report.
- Use the [maintenance workflows](.src/references/tool-boundaries.md) for initialization, diagnosis, refinement, capture, and synchronizing `AGENTS.md`.

| Directory | What it stores |
|---|---|
| `knowledge/` | Source-backed facts, entry points, and call chains |
| `decisions/` | Choices and their rationale |
| `maxims/` | Engineering constraints and their scope |
| `pipelines/` | Repeatable task procedures |
| `short-term/` | Drafts awaiting review in the same four categories |

Project-owned Markdown and links are the memory. The generated graph and `state.md` can help locate a note. When a note informs an answer, cite it with current evidence. See the [recall workflow](.src/references/recall-workflow.md).

## Install in Codex

The installation and maintenance commands use Git, Bash, and Python 3.8+. Recall itself uses Codex's file tools.

```bash
git clone -b main https://github.com/FengYing1314/repo-fieldbook.git "$HOME/plugins/repo-fieldbook"
```

Register the checkout in your local marketplace. For a marketplace rooted at your home directory, the entry in `~/.agents/plugins/marketplace.json` can look like this. Add the entry to the existing list.

```json
{
  "name": "personal",
  "interface": {"displayName": "Personal"},
  "plugins": [
    {
      "name": "repo-fieldbook",
      "source": {"source": "local", "path": "./plugins/repo-fieldbook"},
      "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
      "category": "Productivity"
    }
  ]
}
```

```bash
codex plugin add repo-fieldbook@personal
codex plugin list
```

Start a new Codex conversation and verify that `$repo-fieldbook` is available. Review the optional Hook definitions in **Settings → Hooks** or `/hooks`. Existing project memory can be used immediately. To provision a new project's directory, run `$repo-fieldbook init` from that project.

After updating the registered checkout, reinstall from the same marketplace and start a new Codex conversation. Review the Hooks when Codex marks their definitions changed.

| Hook | Purpose |
|---|---|
| `SessionStart` | Report missing or stale check records or aged drafts. Healthy sessions with no due drafts stay quiet. |
| `SubagentStart` | Remind subagents to use verified project notes when history matters. |
| `PostToolUse` | Refresh derived state after a recognized Codex note edit, including `apply_patch`. |

## Project maintenance

Automatic capture requires explicit project opt-in and verified implementation. Save only facts that prevent a likely mistake or costly rediscovery. [A draft](.src/references/knowledge.md) includes evidence, scope, a check and invalidation conditions. A seven-day reminder leaves the original visible. Only requested maintenance may edit, merge or promote records.

Init creates empty categories and ignores derived state in a new store. Existing notes and ignore rules are preserved. If the project ignores the store, its drafts remain local. To share knowledge, review the originals and choose which files to version explicitly.

The following commands are independent. Run Sync only when integrating [supported project workflows](.src/tools/sync-instructions.md).

```bash
# Run from the intended project directory.
bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/init-project-data.sh"
bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/run-doctor.sh" --strict
bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/sync-instructions.sh"
```

Set `REPO_FIELDBOOK_SKILL_ROOT` to the checkout or installed plugin root for these commands. Doctor checks project data and managed Codex instruction routes and writes a report. Sync updates those routes in the active root `AGENTS.md` or `AGENTS.override.md` while preserving surrounding instructions.

## Repository layout

- `skills/repo-fieldbook/` contains the single Codex Skill.
- `.codex-plugin/plugin.json` and `hooks/hooks.json` package the Skill and optional lifecycle handlers.
- `.src/references/` and `.src/tools/` hold the guidance loaded for the task.
- `.src/core/` and `.src/scripts/` implement deterministic maintenance, path validation, locking, and atomic file updates.

Run `bash .src/scripts/check-repository.sh` for the checks used by CI. See the [maintainer guide](docs/maintaining.md) for source changes and native verification.

## License

RepoFieldbook is independently maintained and builds on [Pensieve by kingkongshot](https://github.com/kingkongshot/Pensieve) and the earlier [Pensieve-Codex integration](https://github.com/FengYing1314/Pensieve-Codex). It uses the [MIT license](LICENSE), including the original copyright and permission notice.
