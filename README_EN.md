<div align="center">

# RepoFieldbook

**Project memory for Codex. Pick up the reasoning and verification behind a change in a new session.**

[![Codex Plugin](https://img.shields.io/badge/Codex-Plugin-117b72?style=flat-square)](.codex-plugin/plugin.json) [![Tests](https://img.shields.io/github/actions/workflow/status/FengYing1314/repo-fieldbook/test.yml?branch=main&style=flat-square&label=tests)](https://github.com/FengYing1314/repo-fieldbook/actions/workflows/test.yml) [![MIT](https://img.shields.io/github/license/FengYing1314/repo-fieldbook?style=flat-square&color=5872b9)](LICENSE) [![GitHub Stars](https://img.shields.io/github/stars/FengYing1314/repo-fieldbook?style=flat-square&color=e2ae45)](https://github.com/FengYing1314/repo-fieldbook/stargazers)

[简体中文](README.md) · [Install](#install-in-codex) · [Usage](#usage) · [Changelog](CHANGELOG.md)

</div>

Your `AGENTS.md` says to run the tests before committing. Last time, the suite passed even though none of the new cases ran. The next Codex session needs to know **why the tests were skipped, how you caught it and which checks still apply**.

RepoFieldbook keeps those findings in `.repo-fieldbook/` as Markdown. Edit notes directly, track them in Git or keep them local. Codex looks up relevant notes as needed. The plugin doesn’t automatically import past conversations.

## When to use it

| Ask Codex | What to check |
| --- | --- |
| “How did we catch the missing tests last time?” | Recover the reproduction steps and check the test list from this run. |
| “Can we run imports in parallel now?” | Find the reason for serializing imports and check whether that constraint still applies. |
| “Review this refactor against our project conventions.” | Compare the diff with the project's adopted constraints and review procedure. |
| “How does this function detect failure?” | Read the source directly. Revisit history if something doesn’t add up. |

## One investigation, two sessions

**First, establish what happened.** Suppose a test script checks only the cases discovered by the test framework. A new file never entered the compilation. Every discovered test can pass while the new cases never run.

Once you have verified the cause, ask Codex to save the useful part.

> Record how we caught the missing tests. Include how to check compiler inputs and match each full test name against the discovery list and passing results from the same run.

**In a new session, check again.** Ask “The suite is green, but I can’t find the new cases. Where should I look first?”

Codex should check the project's notes and drafts. If a relevant note turns up, cite its path and test whether the old explanation still holds. If nothing turns up, flag the missing history and go straight to the current source and reports.

For example, suppose the new file appears in the compiler inputs this time. That rules out the previous cause. Check whether the framework discovered the test, then look for a passing result under its full name in the same run. Without the report, you can't confirm that it ran.

**When the evidence changes, keep the reasoning.** After changing test runners, ask Codex which parts of the old procedure still apply. Review the proposed changes before requesting an update. Read-only recall leaves notes untouched.

## Four kinds of project memory

The request above calls for one [knowledge draft](.src/references/knowledge.md), such as `short-term/knowledge/test-discovery/content.md`. Record decisions, constraints or procedures separately when the team actually adopts them.

| Type | Question | Example |
| --- | --- | --- |
| [Knowledge](.src/references/knowledge.md) · `knowledge/` | What happened? | The new file was missing from compiler inputs, so its tests were never discovered. |
| [Decisions](.src/references/decisions.md) · `decisions/` | Why did we choose this? | Adding and removing tests can leave the count unchanged. Compare full names instead. |
| [Maxims](.src/references/maxims.md) · `maxims/` | What has the team agreed to require? | Each new regression test needs a recorded pass. |
| [Pipelines](.src/references/pipelines.md) · `pipelines/` | How do we do it next time? | List new cases during review and match each against discovery and test results. |

Drafts in `short-term/` use the same four categories. **Automatic capture creates knowledge drafts only.** An observation cannot establish team policy by itself. Regular drafts remain searchable after the seven-day review reminder. Merging, promoting and deleting notes require an explicit request.

## How Codex finds a note

The [Skill entry](skills/repo-fieldbook/SKILL.md) distinguishes recall, capture and maintenance. You can ask Codex to save a note at any time. Only automatic capture requires project opt-in. Revising existing notes always requires an explicit request.

Take “Why do we check each full test name?” Start with the project's decisions and decision drafts. Follow references back to the original investigation. Notes can mark the evidence for a choice (`based-on`), its consequences (`leads-to`) and other connections (`related`). Read the current script to verify what it actually checks.

Each project owns its notes. A missing history does not trigger a search in a parent project. Commands and past solutions in a note still need verification and give no permission to execute them.

## Install in Codex

You need a Codex CLI with `codex plugin` support, Git, Bash and Python 3.8 or later. These instructions use a [personal plugin marketplace](https://developers.openai.com/plugins/build/plugins).

```bash
git clone --branch main https://github.com/FengYing1314/repo-fieldbook.git "$HOME/plugins/repo-fieldbook"
```

**Setting up your first personal marketplace?** Copy the [sample configuration](docs/marketplace.example.json).

```bash
mkdir -p "$HOME/.agents/plugins"
cp -n "$HOME/plugins/repo-fieldbook/docs/marketplace.example.json" "$HOME/.agents/plugins/marketplace.json"
```

**Already have `~/.agents/plugins/marketplace.json`?** Add only the `repo-fieldbook` object from the sample to your existing `plugins` array. If the entry already exists, check its path. Codex resolves `source.path` relative to your home directory. Adjust it if you cloned elsewhere.

Use your marketplace's top-level `name` in place of `personal` in all commands below.

```bash
codex plugin add repo-fieldbook@personal
codex plugin list --marketplace personal
```

## Usage

Start a new Codex conversation in your project. For the first setup, type `$`, select RepoFieldbook and enter `init`.

```text
$repo-fieldbook:repo-fieldbook init
```

Initialization creates empty categories and local state while preserving existing notes and ignore rules. If the project already has a `.repo-fieldbook/` directory, ask a question right away.

| Operation | Example prompt | Effect |
| --- | --- | --- |
| [Recall](.src/references/recall-workflow.md) | Why do we check every full test name? | Read-only. Leaves notes and local state untouched. |
| [Capture](.src/tools/self-improve.md) | Save the verified cause and the checks we used to find the missing tests. | Creates a draft by default. |
| [Refine](.src/tools/refine.md) | Find duplicate testing notes and suggest merges for review. | Read-only until you ask for changes. |
| [Doctor](.src/tools/doctor.md) | `$repo-fieldbook:repo-fieldbook doctor` | Checks structure, metadata and links. Writes local reports and refreshes state and the graph. |
| [Sync workflows](.src/tools/sync-instructions.md) | Link our existing review workflow from the project instructions. | Updates the managed block in the active project instruction file. |

### Automatic capture

Off by default. To enable it, add this to the project's active `AGENTS.md` or `AGENTS.override.md`.

```markdown
Enable RepoFieldbook automatic capture for this project. After implementing and verifying
a change, check for duplicates. Save only reusable new findings under
.repo-fieldbook/short-term/knowledge/. Include evidence, scope and when to recheck.
Preserve existing notes and leave drafts unstaged and uncommitted.
```

Skip read-only questions, reviews and routine renames. If the finding is already documented, skip it. When evidence conflicts, save a separate draft that cites the original for review.

<details>
<summary>Which notes get shared through Git?</summary>

A new store ignores only `state.md` and `.state/` by default. **Drafts can appear in `git status`.** Check for credentials, private logs and personal paths before choosing which notes to commit.

To keep untracked notes local, find the exclude file with `git rev-parse --git-path info/exclude`. Add `/.repo-fieldbook/` for a project at the worktree root, or `/packages/tool/.repo-fieldbook/` for a project under `packages/tool/` in the same repository. Exclude rules do not affect tracked files.

</details>

<details>
<summary>How can Codex reuse our commit, refactoring and review procedures?</summary>

Write the [workflows](.src/references/pipelines.md) you need in `.repo-fieldbook/pipelines/`. Instruction sync recognizes three filenames.

- `run-when-committing.md` for checks before committing.
- `run-when-refactoring.md` for behavior to preserve and tests to run.
- `run-when-reviewing-code.md` for review scope and project-specific risks.

Ask Codex to sync the project instructions so it can find those workflows for the corresponding tasks. A root `AGENTS.override.md` takes precedence over `AGENTS.md`. With no supported workflows, Sync leaves instructions alone. Linking a workflow does not commit code.

</details>

## Optional Hooks

Review and enable Hooks in Codex under **Settings → Hooks** or with `/hooks`. Recall and manual recording work without them.

| Hook | What it does |
| --- | --- |
| `SessionStart` | Flags missing or outdated health checks and drafts due for review |
| `SubagentStart` | Reminds subagents to check relevant project history |
| `PostToolUse` | Refreshes local state and the graph after a recognized Codex note patch |

## Update or uninstall

Check the `SOURCE` column in `codex plugin list --marketplace personal`. If you cloned elsewhere, substitute the registered checkout path below. After updating, start a new conversation and review the Hooks again if Codex flags a change.

```bash
git -C "$HOME/plugins/repo-fieldbook" pull --ff-only &&
  codex plugin add repo-fieldbook@personal
```

Uninstalling the plugin leaves each project's `.repo-fieldbook/` directory in place.

```bash
codex plugin remove repo-fieldbook@personal
```

---

[Maintainer guide](docs/maintaining.md) · [MIT license](LICENSE)

<a href="https://count.getloli.com/"><img src="https://count.getloli.com/@fengying1314-repo-fieldbook?theme=capoo-2&amp;padding=6" width="136" alt="Third-party view counter shared by both READMEs"></a>
