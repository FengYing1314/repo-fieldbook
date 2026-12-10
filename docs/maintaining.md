# Maintaining this repository

Use this guide for changes to the RepoFieldbook source checkout. The seven user-facing tool contracts are in [`.src/tools/`](../.src/tools/). Projects own their own knowledge data.

## Repository map

| Area | Responsibility |
|---|---|
| `.codex-plugin/`, `hooks/`, `skills/` | Codex packaging, lifecycle registration, and two thin entrypoints |
| `SKILL.md`, `agents/` | Compatible Claude/general entrypoint and its UI metadata |
| `.src/core/`, `.src/scripts/` | Shared runtime and existing command launchers |
| `.src/tools/`, `.src/references/` | User workflow contracts and supporting specifications |
| `.src/templates/` | Defaults copied only when project data is missing |
| `.src/tests/support.py`, `.src/tests/fixtures/` | Shared isolated test support and paired client payloads |
| `.src/tests/test_*.py` | Contract, migration, upgrade, synchronization, and automatic-refresh tests |
| `.codex/skills/repo-fieldbook-sync-to-main/` | Explicit repository language-branch synchronization only |
| `docs/`, `CHANGELOG.md` | Repository maintenance, examples, current changes, and archived upstream history |

Keep existing public script paths and client adapters unless an explicit migration requires a change. RepoFieldbook's `run-hook.sh`, `explore-prehook.sh`, and `sync-project-skill-graph.sh` launchers support existing Claude event envelopes. Root and Codex Skill metadata serve separate client entrypoints.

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

Run fresh Agent tasks against frozen notes and source. Record which original notes and current source support the answer before running the tasks. Include a near match with no relevant note, an aged draft missing from the graph, and a nested project with its own scope. Keep private cases and results local.

Compare the changed Skill with the baseline using the same model, project snapshot, task wording, and tool access. Check which Skill and references actually loaded, which evidence was opened and cited, whether the Agent correctly fell back to source, and whether project and memory snapshots stayed unchanged. Measure elapsed time and tool calls to verified evidence. Use separate runs for explicit invocation, automatic selection, and Hook delivery when making claims about each.

## Skill validation

When the Codex `skill-creator` skill is available, run its `scripts/quick_validate.py` against the root Skill, `skills/repo-fieldbook`, `skills/repo-fieldbook-recall`, and any repository-maintenance Skill being changed.

The repository check validates the plugin JSON. After installing a build, verify that Codex discovers both Skills and the three bundled Hook definitions.

## Updating an existing Claude Code recall agent

Initialization leaves existing `.claude/agents/repo-fieldbook-recall.md` files in place. The updated Skill uses the host's file tools for recall. Existing agents from the previous template can use their direct-search fallback. To update a customized agent, merge the [current template's recall guidance](../.src/templates/agents/repo-fieldbook-recall.md) while preserving its existing settings and project-specific instructions.

## Updating a local Codex installation

Codex loads a marketplace-managed snapshot. To refresh it while preserving project data, use the marketplace and plugin manager.

1. Verify that the configured local marketplace resolves `repo-fieldbook` to this checkout.
2. Finish the source change and relevant verification.
3. Run `codex plugin add repo-fieldbook@<verified-marketplace>` and compare installed files with the final source. If Codex reused a snapshot with the same version, give the plugin manifest a fresh `+codex.<token>` suffix and reinstall. Keep the shared `.src/manifest.json` version at the base version and use only one suffix.
4. Start a new task to verify discovered Skill paths and version. Review changed Hook definitions through the client.

For a clean source checkout updated from its tracking branch, the `upgrade` command uses `git pull --ff-only`. See the [lifecycle guide](../.src/references/skill-lifecycle.md). To test local source edits in Codex, reinstall from the marketplace.

## Commit and push

The maintained repository is [FengYing1314/repo-fieldbook](https://github.com/FengYing1314/repo-fieldbook), with `main` as its default branch. Verify the actual remote URL and tracking branch before publication.

When the user requests publication, inspect status and the staged diff, include only the authorized change, run outstanding relevant checks, then commit and push to the verified destination. Existing authorization remains valid for that scope. Do not choose all staged files, force-push, change remotes, merge unrelated branches, or open an upstream PR merely because a maintenance workflow mentions those actions.

Use a lowercase Conventional Commit type and an accurate summary. Record user-visible changes in `CHANGELOG.md` under `Unreleased`. After pushing, verify the remote commit and the CI result for that commit.
