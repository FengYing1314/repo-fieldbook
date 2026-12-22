# Changelog

## Unreleased

## v3.2.0 — Native Antigravity and DeepSeek Harness support

### Added

- Add a native DeepSeek Harness bundle for `dsh-base` profiles. It registers the shared Skill and handles local session, subagent and note-edit events under the host sandbox policy. Use `--dsh` for Doctor and instruction sync.
- Add a native Antigravity plugin with the same Skill and Markdown notes as Codex. SessionStart handles context for the current conversation and identifiable subagents. PostToolUse refreshes state after supported note edits.
- Add `--antigravity` and `--dsh` to instruction sync, structure scans and Doctor. Both use the shared root `AGENTS.md`. Codex continues to prefer `AGENTS.override.md`.

### Fixed

- Keep health reports separate for each client. Serialize concurrent checks in the same state directory and use the current run's graph even when a Hook refreshes the shared copy.
- Mark caught scan and graph generation errors as incomplete. Preserve non-ASCII links in the graph output used by Doctor.
- Recognize equivalent spellings of the default data directory so a successful Doctor check clears the startup reminder.

## v3.1.0 — Project memory for Codex

### Changed

- Add a Chinese [README](README.md), an [English guide](README_EN.md) and a [personal marketplace example](docs/marketplace.example.json).
- Route recall, capture and requested maintenance through a shorter Skill. Check prior experience when symptoms recur or evidence overturns an assumption. Search ignored drafts directly and qualify outdated findings.
- Start new projects empty. Keep existing notes and Git rules. Stop grading optional examples as required project policies.
- Treat seven days as a review reminder. Keep exact paths and links to older drafts visible. Report ambiguous references instead of guessing their target.
- Scan the same originals for metadata, graph and reminders. Generate the graph once per Doctor check. Keep local paths out of generated project summaries and project-controlled version strings out of Hook context.

### Codex integration introduced in 3.0.0

- Package a single Codex Skill for read-only recall, requested maintenance, and opt-in factual capture. Recall answers cite original project notes and current evidence.
- Keep the existing `.repo-fieldbook/` data layout, managed `AGENTS.md` block, and three native Codex Hooks. Retire the other client adapters and the separate recall Skill.
- Use Codex's plugin manager for installation and updates. Remove the migration command, custom upgrade command, and legacy client selectors.

### Recall

- Use the agent's file tools for read-only recall. Keep retrieval separate from maintenance and opt-in capture.
- Shorten Hook guidance and replace the experimental recall ranker and evaluator with checks against original notes and current project evidence.

## v2.0.0 — Canonical RepoFieldbook layout

### Changed

- Continue development in the independent `FengYing1314/repo-fieldbook` repository under the RepoFieldbook name. The Codex plugin and main Skill use `repo-fieldbook`, and the recall Skill uses `repo-fieldbook-recall`.
- Resolve default project data and automatic refreshes through `.repo-fieldbook/`. Use RepoFieldbook managed markers in instruction files and Claude memory.
- Preserve unrelated Claude Hook handlers during updates to the RepoFieldbook installation.
- Require explicit project opt-in for automatic factual capture; preserve existing short-term and long-term memory and skip routine edits with no new facts.
- Keep review, planning, recall, and commit-message requests read-only; remove fixed history scans and overbroad workflow rules.
- Use project-only refresh for automatic capture and memory-edit Hooks, preserving explicit Claude lifecycle integration.
- Separate repository maintenance guidance from runtime tool specifications.
- Centralize test support and use one repository check command in local instructions and CI.

### Fixed

- Preserve symlink targets when cleaning migrated runtime state and use the same copy plan for preview and execution.
- Bind initialization and Hooks to the nearest Git worktree. Keep migration and Doctor outputs under the explicitly selected data and state directories.
- Apply the same short-term expiration rules to Hooks, state, graph, and Doctor. Resolve links to existing drafts even when the graph omits them.
- Release maintenance locks when a refresh is terminated, including on hosts without `flock`.
- Reject redirected output paths, destructive hard-link writes, and missing graph generators before automatic state writes.
- Terminate maintenance process groups on timeout instead of allowing late child-process writes.
- Preflight all instruction targets, reject conflicting target paths, and preserve unchanged files without requiring write permission.
- Preserve managed-block boundaries, LF/CRLF and EOF style, permissions, and client isolation; report write-phase partial progress.
- Validate a stable shared version with one optional Codex build suffix and check each Shell script individually.
- Link conflict candidates to the actual original knowledge files, including aged short-term sources omitted from the graph.

### Maintenance

- Remove unused seed-content comparison code, empty internal loop templates, and an unreferenced QR image; preserve supported compatibility launchers.
- Keep upstream language synchronization opt-in and bound to the requested repository, branches, and files.

## v1.4.0 — Pensieve-Codex native plugin and cross-client parity

### Added

- Native Codex plugin manifest at `.codex-plugin/plugin.json`
- Default-discovered Codex lifecycle hooks for `SessionStart`, `SubagentStart`, and `PostToolUse Edit|Write`
- Thin Codex skills `pensieve` and `pensieve-wand`, both backed by the root `.src` implementation
- Shared Hook semantic engine and paired Claude/Codex contract fixtures
- `PENSIEVE_CLIENT=auto|codex|claude|both|generic` with `agent` / `agents` Codex aliases
- `doctor --require-integration`, `migrate --cleanup-legacy`, and `sync-instructions --target codex`
- Standard-library tests and a Python 3.8/3.12 GitHub Actions matrix

### Changed

- Healthy sessions with no due short-term entries inject no context; all Hook guidance remains below 500 tokens
- Codex updates only Codex integration state and never creates Claude `MEMORY.md`
- Doctor grades selected-client integration as `SHOULD_FIX` unless explicitly required
- Bundled seeds become project-owned after creation; customization is not treated as corruption
- State, marker, reports, and graph outputs use atomic replacement; Hook-driven state maintenance is serialized
- Project detection prefers the nearest `.pensieve/` and supports non-Git projects and Unicode paths
- Claude recall uses native `SubagentStart`; the legacy `PreToolUse Agent` envelope remains a no-permission compatibility path
- Instruction sync defaults to the active client, preserves existing file permissions, and skips unchanged writes
- Claude's optional wand agent treats `.pensieve/` as the sole knowledge authority instead of creating a second agent-memory store

### Safety

- Migration copies and reports by default; legacy deletion requires `--cleanup-legacy` and a fully verified backup
- Migration dry-run performs zero writes
- Upgrade refuses dirty/non-Git checkouts and only uses `git pull --ff-only`; hard-reset fallback was removed
- Installed Codex snapshots direct upgrades to a clean source checkout followed by marketplace reinstallation
- Upgrade validates the exact Pensieve checkout root; migration conflict copies use collision-safe names

## Upstream history

[Archived upstream v2 migration notes](docs/history/upstream-v2.md) use a separate version history. They are retained as historical documentation, not current installation or migration instructions.
