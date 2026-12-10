---
name: repo-fieldbook
description: >-
  Maintain RepoFieldbook project memory on request. Use for initialization, upgrades, migration,
  Doctor checks, refinement, instruction sync, explicit memory edits, or project-enabled factual capture.
---

# RepoFieldbook for Codex

- For **maintenance**, match the requested action in the [workflow table](../../.src/references/tool-boundaries.md) and read its linked contract. Keep writes within the authorized scope.
- For **automatic capture**, open [Self-Improve](../../.src/tools/self-improve.md) only after verified implementation in a project with explicit capture opt-in and a new reusable fact. Routine changes skip capture and deduplication scans.
- For **recall** requested through this entry, use the [read-only workflow](../../.src/references/recall-workflow.md).

For lifecycle commands, use the plugin root two directories above this `SKILL.md` as `REPO_FIELDBOOK_SKILL_ROOT` and set `REPO_FIELDBOOK_CLIENT=codex`. Instruction sync targets Codex by default. Use another client target only when requested.
