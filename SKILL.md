---
name: repo-fieldbook
description: >-
  Retrieve and maintain project-local RepoFieldbook knowledge. Use for relevant project
  memory lookup, explicitly requested maintenance, or enabled factual capture
  after implementation; route the seven existing lifecycle workflows.
---

# RepoFieldbook

Route requests within the current task and existing authorization. Retrieval is read-only. Decide whether the completed implementation established a reusable project fact before loading capture instructions; routine mechanical edits with no new fact skip capture and memory scans. Automatic capture otherwise requires explicit project enablement and follows `.src/tools/self-improve.md`.

Resolve the repository root containing `.src/manifest.json` as `REPO_FIELDBOOK_SKILL_ROOT`. For lifecycle commands that accept `--client`, select the caller or requested integration from `auto|codex|claude|both|generic`. Only an explicit `both` selects both integrations. The recall query is client-neutral. Hooks are optional acceleration and must not be required for any core tool.

## Routing
- For read-only project memory lookup, follow the [shared recall workflow](.src/references/recall-workflow.md).
- Init: Initialize project data when requested; this does not enable automatic capture or start a code review. Tool spec: `.src/tools/init.md`.
- Upgrade: Refresh RepoFieldbook skill source code in the global git clone. Tool spec: `.src/tools/upgrade.md`.
- Migrate: Provision missing project data or import project-root runtime state. Tool spec: `.src/tools/migrate.md`.
- Doctor: Scan project data and only the selected client integration. Tool spec: `.src/tools/doctor.md`.
- Self-Improve: Capture new short-term facts under an enabled policy, or perform explicitly requested memory updates. Tool spec: `.src/tools/self-improve.md`.
- Refine: Refine the knowledge base with triage review and compression. Tool spec: `.src/tools/refine.md`.
- Sync Instructions: Write existing pipeline short routes into the selected `CLAUDE.md` and/or `AGENTS.md`. Tool spec: `.src/tools/sync-instructions.md`.
- Graph View: Read `.state/repo-fieldbook-user-data-graph.md` under the project's active data directory.

## Project Data
Use the project's `.repo-fieldbook/` directory. Read `state.md` there for current lifecycle state. See `.src/references/directory-layout.md` for path details.
