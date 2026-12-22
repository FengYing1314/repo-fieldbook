# Capture project knowledge

## Automatic closeout

Only after verified implementation and explicit user opt-in for this project. Before searching, ask what the next agent would miss even with the code and tests. Save a hard-won observation, a non-obvious failure condition or a costly verification method that changes a future decision. Skip routine edits, obvious file locations, speculation, progress logs and generic advice.

- Confirm the owning checkout independently of the working directory. Require its existing, unredirected `.repo-fieldbook/`, `short-term/knowledge/` and `.state/`. Skip if ownership, policy or paths are uncertain. Never inherit another project's store or initialize missing infrastructure.
- Search relevant long-term and short-term originals directly, including ignored drafts. Skip redirected paths and verify linked originals within this store. Skip equivalent facts. Check both layers for path and ID collisions. For conflicting evidence, identify the disagreement and link the actual original in a separate candidate. Never silently replace a decision.
- Create only a new `short-term/knowledge/<unique-topic>/content.md` using the [knowledge example](../references/knowledge.md). Use a new directory and exclusive file creation (Python mode `x`), never a patch that could replace a concurrent file. On collision, choose a distinct path and ID. Leave existing entries, rules, instructions and the Git index untouched. Exclude secrets, private payloads and machine-specific values.
- After a successful write, refresh once as below. Only the new draft and necessary derived state are authorized. If creation or refresh fails, report once and finish the original task. Retain a saved draft. Do not retry maintenance, run Doctor or launch background work.

## Requested edits

For an explicit recording or update request, first choose the refresh method below. Follow the [entry conventions](../references/short-term.md) and requested scope. Edit existing entries only when covered. For promotion, consolidation or deletion use [refine](refine.md). Automatic restrictions above do not expand a manual request.

## Refresh

Choose one owner **before editing**. Use direct file writes and one explicit refresh for automatic capture, multi-file edits, custom stores and work across projects.

For one requested edit in the current project's default store, an active PostToolUse Hook can own refresh. Use Codex `apply_patch` or Antigravity `write_file` / `edit_file` with the absolute note path. The agent's working directory must resolve to that project. In Antigravity the project must also be inside the mounted workspace.

In DeepSeek Harness, the native bundle can refresh direct local `write` and `edit` calls at turn close. Use that route only for a writable local workspace containing the project. A remote session must never use a local store or local maintenance command.

Otherwise write via a shell command and refresh explicitly once. If Hook delivery is uncertain after editing, report it. Do not repeat the refresh or race a pending Hook.

Bind `repo_fieldbook_project`, `repo_fieldbook_data` and `repo_fieldbook_source` to the verified absolute project, data and plugin directories. Recheck the destination before writing. For the default project store:

```bash
REPO_FIELDBOOK_PROJECT_ROOT="$repo_fieldbook_project" \
REPO_FIELDBOOK_DATA_ROOT="$repo_fieldbook_data" \
REPO_FIELDBOOK_STATE_ROOT="$repo_fieldbook_data/.state" \
REPO_FIELDBOOK_SKILL_ROOT="$repo_fieldbook_source" \
bash "$repo_fieldbook_source/.src/scripts/maintain-project-state.sh" \
  --project-only --event self-improve --note "Updated project memory"
```

For an explicitly authorized custom store only, bind its verified data and state paths and omit `--project-only`. Never relax that flag on automatic capture or as a fallback.
