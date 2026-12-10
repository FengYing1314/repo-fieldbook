---
name: repo-fieldbook
description: >-
  Recall RepoFieldbook project history when asked about a prior decision, past fix, or stored workflow.
  Maintain project memory on request, or record verified facts when the project opts in.
  Use current source directly for ordinary code questions.
---

# RepoFieldbook for Codex

- Use the [read-only recall workflow](../../.src/references/recall-workflow.md) when the task depends on project history. Cite the original note and current evidence when a note informs the answer. Proceed directly to current source for ordinary code questions.
- For a requested **maintenance** action, choose its [workflow](../../.src/references/tool-boundaries.md) and read its one linked contract. Keep writes within the authorized scope.
- For **automatic capture**, open [Self-Improve](../../.src/tools/self-improve.md) only after verified implementation, explicit project opt-in, and a new reusable fact. Routine changes skip capture and deduplication scans.

For lifecycle commands, use the plugin root two directories above this `SKILL.md` as `REPO_FIELDBOOK_SKILL_ROOT`. Bind the owning project before acting. The three Codex Hooks are optional.
