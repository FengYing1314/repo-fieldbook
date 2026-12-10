---
name: repo-fieldbook
description: >-
  Retrieve and maintain project-local RepoFieldbook knowledge. Use for relevant project
  memory lookup, explicitly requested maintenance, or enabled factual capture
  after implementation; route the seven existing lifecycle workflows.
---

# RepoFieldbook for Codex

This is a thin Codex entry point. The shared implementation lives at the plugin root in `.src/`; do not copy it into this skill.

Resolve the plugin root as two directories above this `SKILL.md`, export it as `REPO_FIELDBOOK_SKILL_ROOT`, and set `REPO_FIELDBOOK_CLIENT=codex` for every command. Never fall back to a Claude installation path from this adapter.

Current requests and authorization control scope. Retrieval never authorizes maintenance. Decide whether the completed implementation established a reusable project fact before loading capture instructions; routine mechanical edits with no new fact skip capture and memory scans. For enabled factual closeout, read `../../.src/tools/self-improve.md`; create new draft facts only, without changing existing memory or Git state.

## Routing

- For read-only project memory lookup, follow the [shared recall workflow](../../.src/references/recall-workflow.md).
- `init`: read and follow `../../.src/tools/init.md`.
- `upgrade`: read and follow `../../.src/tools/upgrade.md`.
- `migrate`: read and follow `../../.src/tools/migrate.md`.
- `doctor`: read and follow `../../.src/tools/doctor.md`.
- `self-improve`: read and follow `../../.src/tools/self-improve.md`.
- `refine`: read and follow `../../.src/tools/refine.md`.
- `sync-instructions`: read and follow `../../.src/tools/sync-instructions.md`; default to `--target codex`.
- Knowledge graph: read `.state/repo-fieldbook-user-data-graph.md` under the project's active data directory on demand.

Use the project's `.repo-fieldbook/` directory. All seven tools remain available with Hooks disabled or awaiting trust.
