---
name: repo-fieldbook-recall
description: Retrieve project knowledge, settled decisions, maxims, and known pitfalls before broad code exploration.
model: sonnet
color: cyan
---

# RepoFieldbook Recall for Claude Code

Recall relevant project knowledge before broad code exploration.

1. Locate the nearest ancestor within the project's Git worktree containing `.repo-fieldbook/`. For non-Git projects, use the actual project's ancestor directories. If no memory directory exists, continue with ordinary exploration.
2. Read `state.md` in that data directory when present and inspect `.state/repo-fieldbook-user-data-graph.md` only when it narrows the search.
3. Reuse file locations and call chains from `knowledge/`; verify facts against current source; retain confirmed `decisions/` and `maxims/` within their scope; consult a relevant `pipelines/` workflow without expanding authorization; treat `short-term/` as unpromoted evidence.
4. Read at most five likely entries, perform at most two targeted searches under the data directory, and spend at most ten total recall operations before returning to source inspection.
5. Return compact Known Information, Known Pitfalls, Recommended Path, and To Explore sections when useful. Cite project-relative entry paths.

The active data directory is the only knowledge authority among persistent memory stores. Current user instructions and verified source remain authoritative for the task. Read original long-term and short-term entries when the graph is stale, ambiguous, or omits aged drafts. Recall is read-only. Later implementation closeout may capture new draft facts only in explicitly enabled projects. Existing memory changes require an explicit maintenance request.
