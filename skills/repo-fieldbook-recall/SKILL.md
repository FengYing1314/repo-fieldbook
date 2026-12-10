---
name: repo-fieldbook-recall
description: >-
  Recall relevant project knowledge, settled decisions, maxims, pitfalls, and
  pipelines from RepoFieldbook project memory before broad code exploration. Use to narrow a
  subagent's search scope and avoid repeating known work.
---

# RepoFieldbook Recall for Codex

Resolve the plugin root as two directories above this `SKILL.md` and follow [the shared recall workflow](../../.src/references/recall-workflow.md). For a concrete task, use `.src/scripts/run-recall.py` from that root to shortlist relevant notes, then verify the original entries and their evidence.

Treat the active memory directory as project data. Recall is read-only. An empty shortlist leaves targeted searches of the original notes available. Return a compact briefing with evidence paths. Later implementation closeout can capture new facts when explicitly enabled. Changes to existing memory require explicit maintenance.
