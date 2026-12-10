# Tool Boundaries

| Tool | Responsible for | Not responsible for |
|---|---|---|
| [`init`](../tools/init.md) | Set up a project's data directory and seed missing defaults | Setup alone grants no capture authorization |
| [`upgrade`](../tools/upgrade.md) | Fast-forward a clean source checkout or identify the reinstall path for a Codex snapshot | The checkout must already be clean, valid, and fast-forwardable |
| [`migrate`](../tools/migrate.md) | Add missing structure and import project-root `.state/` files | Preserves customized seeds and retains source state by default |
| [`doctor`](../tools/doctor.md) | Check project data and the selected client integration | Writes the selected project's derived report and state |
| [`self-improve`](../tools/self-improve.md) | Capture new short-term facts under an enabled policy or handle requested memory edits | An enabled automatic policy only permits new draft knowledge |
| [`refine`](../tools/refine.md) | Triage, merge, promote, or remove memory in the requested scope | New entries produced by compression go through short-term |
| [`sync-instructions`](../tools/sync-instructions.md) | Write conditional links to existing pipelines in `CLAUDE.md` or `AGENTS.md` | Updates managed routes for the selected client |

## Common redirects

| User request | Correct tool |
|---|---|
| "How do I install, reinstall, or update RepoFieldbook?" | Read the [lifecycle guide](skill-lifecycle.md); execute changes only when requested |
| "Remove the imported project-root `.state/`" | `migrate --cleanup-legacy` after dry-run review |
| "Inspect this project's memory without changes" | Examine existing files and report observed issues. Doctor writes derived reports and state |
| "Show the knowledge graph" | Read `.state/repo-fieldbook-user-data-graph.md` in the verified project data directory when it exists |
