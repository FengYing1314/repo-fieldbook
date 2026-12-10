# Maintaining this repository

Use this guide for changes to the RepoFieldbook source checkout. The [workflow contracts](../.src/tools/) describe user operations. Projects own their knowledge data.

## Repository map

| Area | Responsibility |
|---|---|
| `.codex-plugin/`, `hooks/`, `skills/` | Native packaging, optional lifecycle handlers, and one Codex Skill |
| `.src/core/`, `.src/scripts/` | Codex runtime and maintenance commands |
| `.src/tools/`, `.src/references/` | User workflow contracts and supporting specifications |
| `.src/tests/support.py`, `.src/tests/fixtures/` | Isolated test support and Codex Hook payloads |
| `.src/tests/test_*.py` | Contract, synchronization, and automatic-refresh tests |
| `.codex/skills/repo-fieldbook-sync-to-main/` | Explicit repository language-branch synchronization only |
| `docs/`, `CHANGELOG.md` | Repository maintenance, examples, current changes, and archived upstream history |

Keep project-owned data outside the plugin. Codex handles plugin installation and updates through the marketplace.

## Local verification

From the repository root, run:

```bash
bash .src/scripts/check-repository.sh
```

The same entrypoint runs in CI on Python 3.8 and 3.12. It checks every Shell script, compiles Python into an automatically cleaned temporary directory, executes all standard-library tests, validates the four JSON manifests/schema files, and checks the diff. It does not install dependencies or run business services.

Choose an already installed interpreter when needed:

```bash
PYTHON_BIN=python3.12 bash .src/scripts/check-repository.sh
```

Test fixtures use disposable projects under `$HOME/.cache/repo-fieldbook-tests` by default. `REPO_FIELDBOOK_TEST_TMPDIR` can select another writable test parent; avoid `/tmp` because production project-root validation intentionally rejects it. Do not weaken that guard for tests. Shared fixtures belong in `support.py`, so tests do not import another test module merely to obtain setup helpers.

A passing repository suite proves its exercised contracts, not every future agent behavior or native desktop Hook delivery. For instruction changes, use isolated, fresh tasks with saved inputs and file snapshots; report actual branches exercised and retain failed attempts separately from successful reruns.

## Recall evaluation

Freeze the code, original notes and expected evidence before running fresh tasks. Keep private inputs, traces and results outside Git. Include implicit regressions, a near match with no useful history, outdated evidence, an aged draft, and a nested project.

Compare no project memory, previous Skill and candidate with identical model settings, wording, snapshot and tool access. Remove automatic routing hints from all copies when measuring discovery. Where an original is relevant, supply it directly in a separate diagnostic run to distinguish retrieval from application. Never use that answer as ground truth without checking current evidence.

Grade task outcomes first. Report both rescued and newly broken tasks, mistaken reuse, ordinary-task false triggers, citations and side effects. Check traces for actual Skill and note reads. Track elapsed time, commands and token usage separately. Distinguish explicit invocation, implicit selection, native Hook delivery and whether a captured note helps a fresh session. Repeat noisy comparisons before claiming speedups.

## Skill validation

When the Codex `skill-creator` skill is available, run its `scripts/quick_validate.py` against `skills/repo-fieldbook` and any repository-maintenance Skill being changed.

The repository check validates the plugin JSON. After installing a build, verify that Codex discovers `repo-fieldbook` and the three bundled Hook definitions.

## Updating a local Codex installation

Codex loads a marketplace-managed snapshot. To refresh it while preserving project data, use the marketplace and plugin manager.

1. Verify that the configured local marketplace resolves `repo-fieldbook` to this checkout.
2. Finish the source change and relevant verification.
3. Run `codex plugin add repo-fieldbook@<verified-marketplace>` and compare installed files with the final source. If Codex reused a snapshot with the same version, give the plugin manifest a fresh `+codex.<token>` suffix and reinstall. Keep the shared `.src/manifest.json` version at the base version and use only one suffix.
4. Start a new task to verify discovered Skill paths and version. Review changed Hook definitions through the client.

To test local source edits in Codex, reinstall from the marketplace. Keep source checkout updates within the requested Git scope.

## Commit and push

The maintained repository is [FengYing1314/repo-fieldbook](https://github.com/FengYing1314/repo-fieldbook), with `main` as its default branch. Verify the actual remote URL and tracking branch before publication.

When the user requests publication, inspect status and the staged diff, include only the authorized change, run outstanding relevant checks, then commit and push to the verified destination. Existing authorization remains valid for that scope. Do not choose all staged files, force-push, change remotes, merge unrelated branches, or open an upstream PR merely because a maintenance workflow mentions those actions.

Use a lowercase Conventional Commit type and an accurate summary. Record user-visible changes in `CHANGELOG.md` under `Unreleased`. After pushing, verify the remote commit and the CI result for that commit.
