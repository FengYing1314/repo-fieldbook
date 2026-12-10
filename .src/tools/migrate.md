---
description: Provision missing project data and import runtime files from the project-root .state/ directory. Cleanup requires an explicit request and a verified backup.
---

# Migrate Tool

> Tool boundaries: see `.src/references/tool-boundaries.md` | Shared rules: see `.src/references/shared-rules.md`

## Use when

- Doctor reports a missing default seed
- Need to fill in directory structure without replacing customized files
- Need to consolidate runtime files from a project-root `.state/`

The default data destination is `.repo-fieldbook/` in the intended project. Migration copies default seeds only when missing and preserves customized files. Runtime import reads the project-root `.state/` and copies files absent from the selected runtime state directory.

## Standard execution

Set `REPO_FIELDBOOK_SKILL_ROOT` to the checkout or plugin root.

```bash
bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/run-migrate.sh"
```

Use `--root` to select a different destination. Runtime outputs go to `.state/` under that directory unless `--state-dir` or `REPO_FIELDBOOK_STATE_ROOT` names a different runtime state directory. Pass the same paths when running Doctor afterward.

Preview planned changes with:

```bash
bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/run-migrate.sh" --dry-run
```

Dry-run performs zero writes. Normal migration retains the source `.state/`. After migration, `sync-instructions` can update existing managed routes for the selected client.

To remove the imported project-root `.state/`, review the plan before requesting cleanup:

```bash
bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/run-migrate.sh" --cleanup-legacy
```

Cleanup begins after a complete backup of the source verifies. Use `--backup-dir` to select the backup destination. A backup failure stops deletion.
