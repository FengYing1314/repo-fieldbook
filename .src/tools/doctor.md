# Doctor

For read-only inspection, use existing originals and reports without running Doctor. Check the client named in the report before relying on its integration findings.

For an authorized check, run only the command for the requested host.

| Host | Command |
| --- | --- |
| Antigravity | `bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/run-doctor.sh" --strict --antigravity` |
| DeepSeek Harness | `bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/run-doctor.sh" --strict --dsh` |
| Codex | `bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/run-doctor.sh" --strict` |

From the owning project, point the variable at the plugin root. The default [store](../references/directory-layout.md) is `.repo-fieldbook/`. Use `--root` and `--state-dir` for explicitly selected paths, without parent traversal. Reports under `.state/` are named `repo-fieldbook-dsh-doctor-report.md`, `repo-fieldbook-antigravity-doctor-report.md` or `repo-fieldbook-doctor-report.md` (Codex).

Doctor writes local scans, report, graph and lifecycle state. It checks structure, metadata, links and supported instruction routes. An aged draft is informational. Missing integration is advisory unless `--require-integration` is supplied. A clean report does not establish factual accuracy. Report failures without silently fixing notes or instructions.
