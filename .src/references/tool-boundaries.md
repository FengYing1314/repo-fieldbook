# Tool Boundaries

| Tool | When to use it | Write scope |
|---|---|---|
| [`init`](../tools/init.md) | Set up a project's data directory | Missing defaults and initial derived state |
| [`doctor`](../tools/doctor.md) | Check project data and Codex instruction routes | Derived reports and state for the selected project |
| [`self-improve`](../tools/self-improve.md) | Capture verified facts under an enabled policy or handle requested memory edits | New drafts for automatic capture, requested scope for manual edits |
| [`refine`](../tools/refine.md) | Triage, merge, promote, or remove memory on request | Requested scope, with new entries from consolidation placed in short-term |
| [`sync-instructions`](../tools/sync-instructions.md) | Link project pipelines from Codex instructions | Managed block in the active root `AGENTS.md` or `AGENTS.override.md` |

## Common redirects

| User request | Correct tool |
|---|---|
| "How do I install or update RepoFieldbook?" | Use the [Codex installation instructions](../../README.md#install-in-codex) |
| "Inspect this project's memory without changes" | Examine existing files and report observed issues. Doctor writes derived reports and state |
| "Show the knowledge graph" | Read `.state/repo-fieldbook-user-data-graph.md` in the verified project data directory when it exists |
