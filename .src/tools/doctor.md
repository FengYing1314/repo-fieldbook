---
description: Scan RepoFieldbook data and its managed AGENTS.md routes, then write the project report and state.
---

# Doctor Tool

> Tool boundaries: see `.src/references/tool-boundaries.md` | Shared rules: see `.src/references/shared-rules.md` | Directory conventions: see `.src/references/directory-layout.md`

## Use when

- Rechecking after init
- Confirming that a requested fix cleared `MUST_FIX`
- Suspected drift in the graph, frontmatter, directory structure, or active Codex instruction routes

## Standard execution

Set `REPO_FIELDBOOK_SKILL_ROOT` to the checkout or plugin root.

```bash
bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/run-doctor.sh" --strict
```

Doctor maintains the following outputs:

- `state.md` in the active data directory
- Runtime reports and `.state/repo-fieldbook-user-data-graph.md` inside the same data directory

Doctor uses `.repo-fieldbook/` by default. Use `--root` to scan and maintain a different data directory. Report, scan, and graph names are fixed within the state directory. Select that directory with `--state-dir` or `REPO_FIELDBOOK_STATE_ROOT` when needed. Specify these directories directly with absolute paths or paths relative to their base directory, without `..` segments.

Doctor reports missing or drifted Codex instruction routes as `SHOULD_FIX` by default. Add `--require-integration` to make those findings `MUST_FIX`. It checks the same root instruction file that Sync selects.

Bundled seeds become project-owned after initialization. Missing seeds are reported, but customized seed content is not treated as damage.

It does not modify business code.
