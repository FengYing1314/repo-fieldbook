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

Prepare a local JSON file before running either ranker. Use one record per task with an ID, query, and the project-relative paths of the relevant original notes. An empty `relevant` array represents a query whose expected response is empty. Keep cases derived from private project data outside this repository.

```json
{
  "cases": [
    {
      "id": "review-workflow",
      "query": "How should I review a code change?",
      "relevant": [".repo-fieldbook/pipelines/run-when-reviewing-code.md"]
    }
  ]
}
```

From the RepoFieldbook checkout, run the read-only comparison with the same project notes for both rankers.

```bash
python3 .src/scripts/evaluate-recall.py --cwd /path/to/project \
  --project-root /path/to/project \
  --cases /path/to/local-cases.json --limit 3 --repeats 10
```

The report shows the project and data directories and compares the recall ranker with an unweighted keyword baseline. For an explicit custom data directory, pass `--data-root` with its path inside `--project-root`. The selected candidate limit is *k*.

| Metric | What it measures |
| --- | --- |
| Top 1 | Answerable queries with a labelled note ranked first |
| Hit@k | Share of answerable queries with any labelled note in the results |
| MRR@k | Mean reciprocal rank of the first labelled note across answerable queries, counting misses as zero |
| Complete@k | Count of answerable queries that return every labelled note (`all_relevant_hits`). Divide by the number of answerable queries for the rate |
| Macro recall@k | Average share of labelled notes retrieved per answerable query |
| Micro precision@k | Share of all returned candidates that match a label, including results for queries with no relevant note |
| No-answer accuracy | Share of queries with no relevant note that correctly return an empty list |

Use the per-case results to inspect misses and incidental matches. Median query times measure repeated in-memory ranking on the loaded corpus. Corpus loading and ranked field preparation are reported together, and preparation of the baseline keyword sets has a separate time. End-to-end CLI latency and Agent task performance require separate measurements.

## Skill validation

When the Codex `skill-creator` skill is available, run its `scripts/quick_validate.py` against the root Skill, `skills/repo-fieldbook`, `skills/repo-fieldbook-recall`, and any repository-maintenance Skill being changed.

The repository check validates the plugin JSON. After installing a build, verify that Codex discovers both Skills and the three bundled Hook definitions.

## Updating an existing Claude Code recall agent

Initialization seeds the current recall agent in Claude Code projects where the file is absent. Existing projects can use the updated RepoFieldbook Skill for recall as soon as the Skill is installed. To enable the CLI shortlist for an existing custom agent, merge step 2 from the [current template](../.src/templates/agents/repo-fieldbook-recall.md) into `.claude/agents/repo-fieldbook-recall.md`. Keep the agent's frontmatter and project-specific instructions. Open a new Claude Code session and verify that the agent runs the CLI for the intended project and reads the original note before citing it.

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
