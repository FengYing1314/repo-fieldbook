---
description: Synchronize conditional links to existing RepoFieldbook pipelines into the project's AGENTS.md.
---

# Sync Instructions

Use when the user requests project instruction integration or its update. Missing integration reported by Doctor is a suggestion, not permission to write during an unrelated task. Follow [shared rules](../references/shared-rules.md).

Set `REPO_FIELDBOOK_SKILL_ROOT` to the actual source or installed plugin root and run from the intended project.

```bash
bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/sync-instructions.sh"
```

By default, synchronize the project's active root instructions. An existing `AGENTS.override.md` takes precedence over `AGENTS.md`, including when the override is empty. Use `--file` for an explicitly selected `AGENTS.md` or `AGENTS.override.md` within the same project.

## Managed content

The managed block contains a heading and conditional paths to supported pipelines that exist in the active data directory. A project using `.repo-fieldbook/` has routes like these:

```markdown
<!-- repo-fieldbook:instructions:start -->
## How To Use RepoFieldbook

- When the user requests executing a Git commit: use `.repo-fieldbook/pipelines/run-when-committing.md`.
- When the user requests implementing a refactor: use `.repo-fieldbook/pipelines/run-when-refactoring.md`.
- When the user requests a code review within the supplied scope: use `.repo-fieldbook/pipelines/run-when-reviewing-code.md`.
<!-- repo-fieldbook:instructions:end -->
```

Doctor checks the same expected RepoFieldbook routes. When no supported pipeline exists, synchronization leaves instruction files untouched.

## File safety

All targets are preflighted before any instruction write. Existing files may have no RepoFieldbook markers or one ordered pair of standalone RepoFieldbook markers. Duplicate, nested, isolated, reversed, or inline markers fail with the affected path.

Resolve and deduplicate target paths before checking their relationships. A target cannot also serve as another target's parent directory. Check directory write access only for targets whose candidate content differs; already synchronized files can remain in read-only directories.

Only the managed byte region is replaced. Preserve surrounding bytes, LF/CRLF convention, EOF newline state, ordinary permissions, and existing resolvable symlinks. Empty/new files use UTF-8/LF. Dangling links and non-regular targets are rejected. Repeated synchronization preserves unchanged content and its timestamp.

Before each atomic replacement, verify the target still matches its preflight snapshot. Preflight errors leave every target unchanged. A write-phase I/O failure can occur after earlier targets were written; report written and unwritten paths, never claim transaction-wide rollback or premature success. Recover only task-owned outputs from recorded originals, without overwriting later user changes.

Synchronization writes the managed instruction blocks only. Init and Doctor own their respective lifecycle records.
