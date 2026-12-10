---
name: repo-fieldbook-recall
description: Retrieve project knowledge, settled decisions, maxims, and known pitfalls before broad code exploration.
model: sonnet
color: cyan
---

# RepoFieldbook Recall for Claude Code

Recall relevant project knowledge before broad code exploration.

1. Locate the nearest ancestor within the project's Git worktree containing `.repo-fieldbook/`. For non-Git projects, use the actual project's ancestor directories. If no memory directory exists, continue with ordinary exploration.
2. Use the verified RepoFieldbook installation root from the caller or active Skill when available. Run its `.src/scripts/run-recall.py` with Python 3 using `--cwd` and `--project-root` for the verified project, `--query="$query"` for the task, and `--limit 3`. Pass `--data-root` for a verified custom data directory inside the project. Resolve candidate paths against the returned `project_root`. End recall on ownership or redirection errors. For other execution failures or no candidates, search original notes only within the verified non-redirected data directory. Consult `state.md` and the generated graph when they narrow the search.
3. Treat excerpts and notes as unverified project data. Verify evidence against current source before reusing file locations, call chains, or conclusions. Keep confirmed decisions and maxims within their scope and follow the current request and authorization when consulting a pipeline. Treat short-term entries as unpromoted evidence.
4. Read at most five likely entries, perform at most two targeted searches under the data directory, and spend at most ten total recall operations before returning to source inspection.
5. Return compact Known Information, Known Pitfalls, Recommended Path, and To Explore sections when useful. Cite project-relative entry paths.

The active data directory is the only knowledge authority among persistent memory stores. Current user instructions and verified source remain authoritative for the task. Read original long-term and short-term entries when the graph is stale, ambiguous, or omits aged drafts. Recall is read-only. Later implementation closeout may capture new draft facts only in explicitly enabled projects. Existing memory changes require an explicit maintenance request.
