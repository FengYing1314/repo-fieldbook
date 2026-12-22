# Maintaining RepoFieldbook

For installation and everyday use, see the [中文说明](../README.md) or [English README](../README_EN.md). The plugin supplies the Skill and maintenance tools. Each project owns its notes.

## Project maintenance

Run these commands from the project that owns the notes. Point `REPO_FIELDBOOK_SKILL_ROOT` at your plugin checkout. The commands are independent. Choose the one that matches the requested operation.

```bash
export REPO_FIELDBOOK_SKILL_ROOT="$HOME/plugins/repo-fieldbook"
```

| Operation | Command | What changes |
| --- | --- | --- |
| [Initialize](../.src/tools/init.md) | `bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/init-project-data.sh"` | Creates missing directories and local state. Preserves existing notes and ignore rules. |
| [Check](../.src/tools/doctor.md) | `bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/run-doctor.sh" --strict` | Writes scans, a report, the graph and local state. Exits with code 3 if the report status is FAIL. |
| [Sync workflows](../.src/tools/sync-instructions.md) | `bash "$REPO_FIELDBOOK_SKILL_ROOT/.src/scripts/sync-instructions.sh"` | Updates the managed block in the active root instruction file. |

Append `--antigravity` or `--dsh` to the Doctor and Sync commands for those hosts. For read-only inspection use the [host-specific report](../.src/tools/doctor.md) in `.repo-fieldbook/.state/`. Clients share notes, state and the graph, and record health checks separately. Verify claims against current code and tests.

Sync recognizes `run-when-committing.md`, `run-when-refactoring.md` and `run-when-reviewing-code.md` in `.repo-fieldbook/pipelines/`. A new store has none. With no supported workflow, Sync exits unsuccessfully and leaves instructions alone. Codex prefers a root `AGENTS.override.md`. Antigravity and DSH manage only the shared root `AGENTS.md`.

## Changing the plugin

| Area | Where to start |
| --- | --- |
| Skill selection | [Skill entry](../skills/repo-fieldbook/SKILL.md) |
| Recall, capture and maintenance | [Recall](../.src/references/recall-workflow.md), [capture](../.src/tools/self-improve.md) and [operation guide](../.src/references/tool-boundaries.md) |
| Codex | `.codex-plugin/plugin.json` and `hooks/hooks.json` |
| Antigravity | [Plugin manifest](../.antigravity-plugin/plugin.json) and [Hook definitions](../hooks.json) |
| DeepSeek Harness | [Bundle](../package.json), [profile patch](../.dsh-plugin/cordis.patch.yml) and [Cordis plugin](../.dsh-plugin/index.mjs) |
| Data handling and maintenance | [Python modules](../.src/core/) and [commands](../.src/scripts/) |
| Regression tests | [Tests and fixtures](../.src/tests/) with shared helpers in `support.py` |

Run the same check as [CI](../.github/workflows/test.yml) from the plugin repository.

```bash
bash .src/scripts/check-repository.sh
```

The check validates Shell syntax, compiles Python in a temporary directory, runs the tests, parses the JSON manifests and schema, and checks whitespace. CI covers Python 3.8 and 3.12. To select an installed interpreter, prefix the command with `PYTHON_BIN=python3.12`.

Tests create disposable projects under `$HOME/.cache/repo-fieldbook-tests`. Use `REPO_FIELDBOOK_TEST_TMPDIR` to select another writable parent. Project validation rejects projects under `/tmp`. Keep shared fixtures in `support.py`.

For Skill changes, run the `skill-creator` validation script against each changed Skill when available. Test installed behavior separately. A passing repository check cannot verify which Skill a model will choose or whether the client delivers a Hook.

## Testing recall

1. Freeze the source, notes, prompts and expected evidence. Include a recurring failure, an ordinary task with similar terms, outdated evidence, an aged draft and a nested project. Keep private inputs, logs and results outside Git.
2. Compare no project memory, the previous Skill and the candidate in fresh sessions with the same model, prompts and tool access. Remove explicit routing hints from all copies when testing discovery. For a separate diagnostic run, provide the relevant original directly.
3. Grade the answer against the expected evidence. Record gains, regressions, mistaken reuse, false triggers, citations and file changes. Check the trace for actual Skill and note reads. Track elapsed time, commands and token usage separately. Repeat noisy comparisons before claiming a speedup.
4. Test explicit invocation, implicit selection, native Hook delivery and reuse of a new draft in another session separately. Retain failed attempts alongside reruns.

## Testing an installed build

Codex installs a snapshot. Verify that the configured marketplace points to the checkout you changed, complete the local checks and reinstall using the [installation instructions](../README_EN.md#install-in-codex).

Compare installed files with the intended source. If Codex reused a snapshot of the same version, give `.codex-plugin/plugin.json` a fresh `+codex.<token>` suffix and reinstall. Keep `.src/manifest.json` at the base version and use only one suffix.

Start a fresh conversation. Verify discovery of the Skill and three Hooks, review changed Hooks in the client and test their effects in a disposable project.

For Antigravity, follow the [export and install instructions](../README_EN.md#antigravity). The full checkout also contains Codex's `hooks/hooks.json`, which the [Antigravity validator](https://antigravity.google/docs/build-plugins/) warns it ignores. Validate the exported plugin with `agy plugin validate --strict`. Expect one Skill and one named Hook group with two events. Check the installed scripts' execution permissions, run Init and Doctor in a disposable project and verify the installed Hook commands from the plugin root. Replaying JSON fixtures cannot confirm live event delivery.

Test [DeepSeek Harness](../README_EN.md#deepseek-harness) in an isolated `DSH_HOME`. Install into a base-backed profile and inspect `dsh --profile <name> --dump-config` for one `repo-fieldbook` row. Check model and user invocation in the Skill registry. In a disposable local workspace, verify startup notices, direct file edits and turn-close refresh. Check failed, read-only, nested and remote calls separately. A profile configuration dump alone cannot verify agent events.

## Publishing

Record user-visible changes under `Unreleased` in the [changelog](../CHANGELOG.md). Review the staged diff and use a lowercase Conventional Commit type. Keep unrelated changes out of the commit.

For a requested publication, check the destination and tracking branch. The maintained repository is [FengYing1314/repo-fieldbook](https://github.com/FengYing1314/repo-fieldbook) and its default branch is `main`. Verify the remote commit and its CI results after pushing. Language-branch synchronization has a [separate workflow](../.codex/skills/repo-fieldbook-sync-to-main/SKILL.md).
