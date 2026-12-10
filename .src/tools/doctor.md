---
description: Scan the project's active data directory and the selected client integration, then emit a fixed-format report.
---

# Doctor Tool

> Tool boundaries: see `.src/references/tool-boundaries.md` | Shared rules: see `.src/references/shared-rules.md` | Directory conventions: see `.src/references/directory-layout.md`

## Use when

- Rechecking after init
- Rechecking after upgrade
- Confirming MUST_FIX is cleared after migration
- Suspected drift in the graph, frontmatter, directory structure, or the selected client's short routes

## Standard execution

Set `REPO_FIELDBOOK_SKILL_ROOT` to the checkout or plugin root.

```bash
bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/run-doctor.sh" --strict
```

Doctor maintains the following outputs:

- `state.md` in the active data directory
- Runtime reports and `.state/repo-fieldbook-user-data-graph.md` inside the same data directory
- Claude auto memory only when `--client claude|both` is selected

Doctor uses `.repo-fieldbook/` by default. Use `--root` to scan and maintain a different data directory. Runtime outputs go to `.state/` under that directory unless `--state-dir` or `REPO_FIELDBOOK_STATE_ROOT` names a different runtime state directory.

Doctor reports missing or drifted selected-client integration as `SHOULD_FIX` by default. Add `--require-integration` to promote those findings to `MUST_FIX`. Codex never checks Claude files; Claude never requires `AGENTS.md`.

Bundled seeds become project-owned after initialization. Missing seeds are reported, but customized seed content is not treated as damage.

It does not modify business code.
