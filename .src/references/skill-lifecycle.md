---
id: skill-lifecycle
type: knowledge
title: RepoFieldbook Installation and Updates
status: active
created: 2026-03-06
updated: 2026-09-08
tags: [repo-fieldbook, install, update, operations, codex, claude]
---

# RepoFieldbook Installation and Updates

Use this reference for RepoFieldbook installation and lifecycle work. Explanations, recommendations, and reviews stay read-only; the commands below run only within the requested maintenance scope. Existing authorization remains valid for the same target and action.

The maintained repository is [FengYing1314/repo-fieldbook](https://github.com/FengYing1314/repo-fieldbook), branch `main`. For repository development, validation, and local Codex rebuilds, use the [maintainer guide](../../docs/maintaining.md).

## Client layouts

- Codex source checkout: a clean Git clone, commonly `$HOME/plugins/repo-fieldbook`
- Codex installed runtime: a marketplace-managed snapshot containing `.codex-plugin/`, `hooks/`, `skills/`, and `.src/`
- Claude Code skill: a clean Git clone, commonly `$HOME/.claude/skills/repo-fieldbook`
- Default project data for every client: `<project>/.repo-fieldbook/`

Preserve project-owned data when replacing the source checkout or installed runtime.

## Codex installation

1. Clone `main` from the maintained repository into the intended source directory, commonly `$HOME/plugins/repo-fieldbook`.
2. Register its local path in a personal marketplace entry.
3. Run `codex plugin add repo-fieldbook@<marketplace>`.
4. Start a new task and review `/hooks`. Trust only the expected `SessionStart`, `SubagentStart`, and `PostToolUse Edit|Write` commands.
5. Change into the target project's directory, then invoke `$repo-fieldbook init` or run `bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/init-project-data.sh" --client codex`, with `REPO_FIELDBOOK_SKILL_ROOT` set to the selected source checkout or installed plugin root.

Codex discovers the plugin's `hooks/hooks.json` by default. Hooks are optional: all seven tools remain available through `skills/repo-fieldbook` without Hook execution.

## Claude Code installation

```bash
git clone -b main https://github.com/FengYing1314/repo-fieldbook.git "$HOME/.claude/skills/repo-fieldbook"
bash "$HOME/.claude/skills/repo-fieldbook/.src/scripts/install-hooks.sh"

cd <your-project>
bash "$HOME/.claude/skills/repo-fieldbook/.src/scripts/init-project-data.sh" --client claude
```

`install-hooks.sh` updates RepoFieldbook handlers in the Claude user settings while preserving unrelated handlers. Hooks skip projects without a `.repo-fieldbook/` directory.

## Post-initialization verification

```bash
bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/run-doctor.sh" --client <client> --strict
```

Doctor writes reports and derived project state, so run it only as part of authorized verification or maintenance. Core PASS conditions include valid structure, frontmatter, state, and graph data. Missing selected-client instruction integration is advisory by default. Add `--require-integration` only when installation policy requires that integration to be present.

## Updates

An upgrade request permits the selected source update and its agreed project maintenance; a question about upgrading does not execute either. Verify the source checkout's configured upstream and the project receiving reports before running the command. Upgrade accepts only a clean Git worktree and fast-forward history:

```bash
bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/run-upgrade.sh" --client <client>
```

It never runs a hard reset. `--dry-run` validates the target and shows the planned pull without fetching or writing reports/state. `--skip-version-check` skips the pull but still writes reports/state; it is not a read-only check. If `git pull --ff-only` fails, inspect the branch state and resolve it within the user's authorization before retrying.

An installed Codex snapshot is not a source checkout. Point the installed tool at the clean clone, then reinstall the plugin:

```bash
bash "<installed-plugin-root>/.src/scripts/run-upgrade.sh" \
  --client codex --source-root "$HOME/plugins/repo-fieldbook"
codex plugin add repo-fieldbook@<marketplace>
```

Start a new task after reinstalling so Codex reloads Skills and Hook definitions. For local source edits, use the [maintainer guide](../../docs/maintaining.md).

## Migration

```bash
# Zero-write preview
bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/run-migrate.sh" --client <client> --dry-run

# Provision missing project data and import project-root runtime state
bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/run-migrate.sh" --client <client>

# Optional cleanup of imported state after verified backup
bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/run-migrate.sh" --client <client> --cleanup-legacy
```

Migration preserves existing project content. Runtime files from a project-root `.state/` go to the selected state directory, and the source remains in place by default. See the [migration contract](../tools/migrate.md).

## Reinstallation and removal

Before changing an installation:

1. Confirm the exact source or installed snapshot path.
2. Preserve project data in `.repo-fieldbook/`.
3. Preserve source-checkout changes before replacing a clone. Manage Codex snapshots through the plugin manager; do not edit, move, or remove cache directories by hand.
4. Install the replacement through the selected client's workflow and verify Skill discovery.
5. When project verification is included in the maintenance request, run Doctor for that project or an agreed temporary fixture.
6. For Codex, start a new task and review changed Hook hashes again.

## Hook capability mapping

| Purpose | Claude Code | Codex |
|---|---|---|
| Session health and due reminder | `SessionStart` | `SessionStart` |
| Subagent recall | `SubagentStart` | `SubagentStart` |
| Knowledge-state refresh | `PostToolUse Write/Edit/MultiEdit` | `PostToolUse Edit|Write` |

Both adapters call `.src/core/hook_runtime.py`; provider envelopes differ, semantic outcomes do not.

The Claude adapter accepts the historical `PreToolUse Agent` envelope for recall. The installer registers native `SubagentStart` for recall without granting tool permissions.
