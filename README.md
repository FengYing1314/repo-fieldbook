<div align="center">

# RepoFieldbook

**Project memory and reusable workflows for coding agents.**

[![GitHub Stars](https://img.shields.io/github/stars/FengYing1314/repo-fieldbook?color=ffcb47&labelColor=black&style=flat-square)](https://github.com/FengYing1314/repo-fieldbook/stargazers)
[![License](https://img.shields.io/badge/license-MIT-white?labelColor=black&style=flat-square)](LICENSE)

</div>

RepoFieldbook supports Codex, Claude Code, and other skill-capable clients. It keeps project-owned memory in `.repo-fieldbook/` so an agent can retrieve the relevant facts, decisions, maxims, pipelines, and drafts on demand.

## Why use it

| Without RepoFieldbook | With RepoFieldbook |
|---|---|
| Re-explain project boundaries each session | Reuse cached locations, call chains, and module boundaries |
| Revisit settled trade-offs | Read active decisions and maxims before changing code |
| Reconstruct commit/review/refactor procedures | Find the project procedure that applies to the task |
| Lose useful conclusions in chat history | Stage them in `short-term/`, then refine or promote them |
| Inject one large instruction file | Route to a small set of relevant entries on demand |

## Knowledge model

| Layer | Meaning | Answers |
|---|---|---|
| `maxims/` | MUST | Which engineering rules must not be violated? |
| `decisions/` | WANT | Why was this project trade-off selected? |
| `pipelines/` | HOW | How should a recurring workflow run? |
| `knowledge/` | IS | What verified facts, paths, and call chains are known? |
| `short-term/` | STAGING | Which new conclusions still need triage? |

Entries can link through `based-on`, `leads-to`, and `related`. RepoFieldbook generates a project graph without copying the full graph into model context.

Example knowledge graphs:

<img src="docs/graph-overview.png" width="100%" alt="RepoFieldbook knowledge graph overview" />
<img src="docs/graph-detail.png" width="100%" alt="RepoFieldbook knowledge graph detail" />

## Seven tools

| Tool | Purpose |
|---|---|
| `init` | Initialize project data and install missing default seeds without overwriting existing data |
| `upgrade` | Update a clean source checkout with `git pull --ff-only` |
| `migrate` | Provision missing project data and import runtime state from a project-root `.state/` |
| `doctor` | Check project data and the selected client integration |
| `self-improve` | Capture reusable evidence-backed conclusions |
| `refine` | Triage, merge, promote, or remove staged knowledge |
| `sync-instructions` | Add compact routes to `AGENTS.md` and/or `CLAUDE.md` |

Detailed contracts live in [`.src/tools/`](.src/tools/) and [tool-boundaries.md](.src/references/tool-boundaries.md).

## Codex and Claude Code parity

The two clients share one semantic engine and project data format. Each client uses its own native lifecycle events.

The packaging follows OpenAI's [Claude plugin migration guidance](https://developers.openai.com/plugins/guides/submit-claude-plugin), and the lifecycle adapter follows the current [Codex Hooks contract](https://learn.chatgpt.com/docs/hooks).

| Purpose | Claude Code | Codex | Shared result |
|---|---|---|---|
| Skill entry | Root `SKILL.md` | `repo-fieldbook-recall` for recall and `repo-fieldbook` for maintenance | Shared recall and maintenance guidance under `.src/` |
| Session reminder | `SessionStart` | `SessionStart` | Same health/version/short-term decision |
| Subagent recall | native `SubagentStart` + optional `repo-fieldbook-recall` agent | native `SubagentStart` + `repo-fieldbook-recall` Skill | Same compact recall guidance |
| Edit synchronization | `Write/Edit/MultiEdit` file paths | `apply_patch` command paths | Same five data directories and state refresh |
| Instruction entry | `CLAUDE.md` + optional `MEMORY.md` | `AGENTS.md` + native Skill | Client-specific files never leak across modes |
| Hooks unavailable | Skill and file tools | Skill and file tools | Recall and maintenance remain available |

Healthy projects with no due short-term entries receive no session context. Hooks skip projects without a `.repo-fieldbook/` directory. Hook context is capped at 500 tokens.

## Installation

Read-only recall uses the client's file search and read tools. The installation, Hooks, and lifecycle scripts below use `git`, `bash`, and Python 3.8+.

For the lifecycle commands below, set `REPO_FIELDBOOK_SKILL_ROOT` to the source checkout or installed plugin root you are using.

### Codex native plugin

Clone the maintained `main` branch as the source checkout used by a personal marketplace:

```bash
git clone -b main https://github.com/FengYing1314/repo-fieldbook.git "$HOME/plugins/repo-fieldbook"
```

Register the existing checkout in your personal marketplace, preserving all existing entries. The default layout uses `~/.agents/plugins/marketplace.json` with the following entry; treat this as a format example, not a replacement for an existing marketplace file:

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

Install and verify discovery:

```bash
codex plugin add repo-fieldbook@personal
codex plugin list
```

Start a new Codex task, open `/hooks`, review the bundled definitions, and trust them if they match this checkout. RepoFieldbook does not bypass Codex hook trust. The plugin remains usable through `$repo-fieldbook` while hooks are untrusted or disabled.

Initialize a project through `$repo-fieldbook init`, or run the shared script directly:

```bash
cd <your-project>
REPO_FIELDBOOK_CLIENT=codex REPO_FIELDBOOK_SKILL_ROOT="$HOME/plugins/repo-fieldbook" \
  bash "$HOME/plugins/repo-fieldbook/.src/scripts/init-project-data.sh" --client codex
```

### Claude Code skill

The installer uses Claude's native `SubagentStart`. It updates RepoFieldbook Hook handlers and preserves other handlers, including those in the same matcher group.

```bash
git clone -b main https://github.com/FengYing1314/repo-fieldbook.git "$HOME/.claude/skills/repo-fieldbook"
bash "$HOME/.claude/skills/repo-fieldbook/.src/scripts/install-hooks.sh"

cd <your-project>
bash "$HOME/.claude/skills/repo-fieldbook/.src/scripts/init-project-data.sh" --client claude
```

### Generic skill-capable clients

Clone to the client-specific skill directory, set `REPO_FIELDBOOK_SKILL_ROOT`, and pass `--client generic`. Hooks are optional; run state maintenance manually after edits.

## Client isolation

Commands accept `--client auto|codex|claude|both|generic`. `agents` and `agent` remain compatibility aliases for `codex` where an instruction target is accepted.

- `codex` reads or writes `AGENTS.md` integration only and never creates Claude `MEMORY.md`.
- `claude` reads or writes `CLAUDE.md` and an optional Claude routing index. The project data directory remains the sole knowledge authority.
- `both` explicitly enables both integrations.
- `generic` checks only provider-neutral project data.
- `auto` uses Hook-provided identity, client environment variables, and the installation path; Codex's native `PLUGIN_ROOT` wins its `CLAUDE_PLUGIN_ROOT` compatibility alias, and auto never silently chooses `both`.

Doctor reports missing client integration as `SHOULD_FIX` by default. Use `--require-integration` when CI or rollout policy requires it to fail:

```bash
bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/run-doctor.sh" --client codex --strict
bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/run-doctor.sh" --client codex --strict --require-integration
```

`sync-instructions` defaults to the selected client's file. Use explicit targets when repairing a particular integration:

```bash
bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/sync-instructions.sh" --client codex --target codex
bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/sync-instructions.sh" --client claude --target claude
```

## Project data maintenance

Run `migrate` to provision missing directories and default seeds under `.repo-fieldbook/`. When a project has a top-level `.state/`, the command imports its runtime files into the active state directory and retains the source by default.

```bash
# Preview with zero filesystem writes
bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/run-migrate.sh" --client codex --dry-run

# Provision missing project data and import eligible runtime state
bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/run-migrate.sh" --client codex

# Update existing managed Codex routes
bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/sync-instructions.sh" --client codex --target codex
```

Existing seeds remain project-owned even when they differ from bundled templates. The [migration tool contract](.src/tools/migrate.md) covers explicit destinations and cleanup of the imported state directory after backup verification.

## Safe upgrades

The upgrade tool requires the exact root of a clean, structurally valid RepoFieldbook Git checkout and only runs `git pull --ff-only`. Dirty, unrelated, nested, non-Git, and non-fast-forward states stop safely; it never resets or rewrites local history.

```bash
bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/run-upgrade.sh" --client claude
```

An installed Codex plugin snapshot is not updated in place. Update its source checkout, reinstall from the configured marketplace, then start a new task:

```bash
REPO_FIELDBOOK_SKILL_ROOT="<installed-plugin-root>" \
  bash "<installed-plugin-root>/.src/scripts/run-upgrade.sh" \
  --client codex --source-root "$HOME/plugins/repo-fieldbook"
codex plugin add repo-fieldbook@personal
```

## Architecture

Skill descriptions route requests. The loaded Skill selects one relevant workflow. Recall opens project notes and primary evidence on demand. Maintenance opens the matching contract, with category specifications used only when needed. Runtime scripts handle deterministic lifecycle behavior such as migration, atomic writes, locks, and integration updates.

```text
RepoFieldbook/
├── .codex-plugin/plugin.json       # Codex native manifest
├── hooks/hooks.json                # Codex default-discovered lifecycle hooks
├── skills/
│   ├── repo-fieldbook/             # Thin seven-tool Codex router
│   └── repo-fieldbook-recall/      # Thin Codex recall skill
├── SKILL.md                        # Claude/general Skill entry
├── .src/                           # One shared implementation and specification source
└── .codex/skills/repo-fieldbook-sync-to-main/
                                     # Repository-maintenance skill; not a user runtime entry

<project>/.repo-fieldbook/
├── maxims/
├── decisions/
├── knowledge/
├── pipelines/
├── short-term/{maxims,decisions,knowledge,pipelines}/
├── state.md                        # Atomically updated only when content changes
└── .state/                         # Reports, marker, lock, and generated graph (gitignored)
```

Concurrent Hook updates serialize through a project lock. `state.md`, marker JSON, reports, and the knowledge graph use temporary-file replacement so interrupted or overlapping Hook processes cannot leave partial content.

## Capture and synchronization boundaries

Automatic implementation closeout is opt-in per maintained project. It adds only new draft facts under `short-term/knowledge/`, with evidence, applicability, and invalidation conditions. Existing notes, long-term rules, decisions, and Git state are unchanged. Read-only tasks never run memory maintenance, even when a Hook reports stale state. Explicit maintenance follows the requested scope; seven-day reminders never delete or promote entries.

Routine mechanical edits with no new project fact skip capture instructions and memory scans. Automatic capture and recognized memory-edit Hooks use `maintain-project-state.sh --project-only`, which checks existing project roots and derived output paths before writing, ignores other-project Hook environment overrides, and leaves Claude routing indexes unchanged. Explicit lifecycle maintenance without this flag retains its client-index updates. A rejected or failed automatic refresh reports once without starting Doctor or repair.

Instruction synchronization writes only conditional links to existing supported pipelines. It updates the RepoFieldbook managed block in place and validates every target before writing. Managed-region replacement preserves surrounding bytes, LF/CRLF, EOF newline style, ordinary permissions, and resolvable symlinks. Write-phase errors report partial progress.

The plugin manifest and shared runtime use the same base version. Local Codex builds may append one `+codex.<token>` to the plugin version. Verify an installed build in a fresh task using its discovered Skills and Hook definitions.

## Verification

Run the same repository checks used by CI:

```bash
bash .src/scripts/check-repository.sh
```

The script checks every Shell script, compiles Python into a temporary directory, runs the standard-library tests, validates the JSON manifests and schema, and checks the diff. Set `PYTHON_BIN` to an existing interpreter when testing another supported version. A live Claude Code binary is not required for contract tests.

See [Maintaining this repository](docs/maintaining.md) for the test layout, Skill validation, local build refresh, and release checks. See [CHANGELOG.md](CHANGELOG.md) for current changes and archived upstream history.

## License

RepoFieldbook is independently maintained and builds on [Pensieve by kingkongshot](https://github.com/kingkongshot/Pensieve) and the earlier [Pensieve-Codex integration](https://github.com/FengYing1314/Pensieve-Codex). It uses the [MIT license](LICENSE), including the original copyright and permission notice.
