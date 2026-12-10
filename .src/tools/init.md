---
description: Initialize the current project's .repo-fieldbook/ data directory and provision missing seed files.
---

# Init Tool

> Tool boundaries: see `.src/references/tool-boundaries.md` | Shared rules: see `.src/references/shared-rules.md`

## Use when

- First time integrating RepoFieldbook into a project
- User needs post-install initialization or post-reinstall default structure provisioning
- Missing base directories in the active data directory (`maxims`, `decisions`, `knowledge`, or `pipelines`)
- Missing default pipeline or taste-review knowledge

For installation questions, use the [Codex setup in the README](../../README.md#install-in-codex). Execute Init when project initialization or provisioning was requested.

Default pipeline seeds come from `.src/templates/pipelines/run-when-*.md`.

## Failure fallback

- `.src/scripts/init-project-data.sh` missing: stop and report skill installation is incomplete
- Init script fails: output the failure reason, stop subsequent actions

## Standard execution

Run from the intended project. Set `REPO_FIELDBOOK_SKILL_ROOT` to the verified checkout or installed plugin root.

```bash
bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/init-project-data.sh"
```

After initialization, report the created structure. Do not start a repository review, inspect commit history, or capture business conclusions unless that work was requested. State that Doctor writes derived state; run it only within the authorized setup/maintenance scope. Initialization alone does not enable automatic factual capture for future tasks.
