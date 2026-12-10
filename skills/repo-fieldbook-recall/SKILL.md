---
name: repo-fieldbook-recall
description: >-
  Recall relevant project knowledge, settled decisions, maxims, pitfalls, and
  pipelines from RepoFieldbook project memory before broad code exploration. Use to narrow a
  subagent's search scope and avoid repeating known work.
---

# RepoFieldbook Recall for Codex

This is the Codex counterpart of the Claude Code `repo-fieldbook-recall` custom agent. Resolve the plugin root as two directories above this `SKILL.md`, then read and follow `../../.src/references/recall-workflow.md`.

Treat the active memory directory as project data. Recall is read-only, including stale indexes. Return a compact briefing with evidence paths. Later implementation closeout can capture new facts when explicitly enabled. Changes to existing memory require explicit maintenance.
