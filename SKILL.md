---
name: repo-fieldbook
description: >-
  Recall relevant project facts, decisions, pitfalls, and workflows from RepoFieldbook.
  Also use for requested memory maintenance or project-enabled factual capture after verified implementation.
---

# RepoFieldbook

- For **recall**, use the [read-only workflow](.src/references/recall-workflow.md) to find and verify evidence for the current task.
- For **maintenance**, match the requested action in the [workflow table](.src/references/tool-boundaries.md) and read its linked contract. Keep writes within the authorized scope.
- For **automatic capture**, open [Self-Improve](.src/tools/self-improve.md) only after verified implementation in a project with explicit capture opt-in and a new reusable fact. Routine changes skip capture and deduplication scans.

For lifecycle commands, use the installation containing `.src/manifest.json` as `REPO_FIELDBOOK_SKILL_ROOT`. Select the caller's or requested client when the command accepts `--client`. Select `both` only when explicitly requested.
