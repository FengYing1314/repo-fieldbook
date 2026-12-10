# Doctor

Run for an authorized health check. For read-only inspection, use existing originals and reports without running Doctor.

```bash
bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/run-doctor.sh" --strict
```

From the owning project, point the variable at the plugin root. The default [store](../references/directory-layout.md) is `.repo-fieldbook/`. Use `--root` and `--state-dir` for explicitly selected paths, without parent traversal.

Doctor writes local scans, report, graph and lifecycle state. It checks structure, metadata, links and supported instruction routes. An aged draft is informational. Missing integration is advisory unless `--require-integration` is supplied. A clean report does not establish factual accuracy. Report failures without silently fixing notes or instructions.
