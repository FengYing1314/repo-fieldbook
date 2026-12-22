<div align="center">

# RepoFieldbook

**Project memory for Codex, Antigravity and DeepSeek Harness. Pick up the reasoning and verification behind a change in a new session.**

[![Codex Plugin](https://img.shields.io/badge/Codex-Plugin-117b72?style=flat-square)](.codex-plugin/plugin.json) [![Tests](https://img.shields.io/github/actions/workflow/status/FengYing1314/repo-fieldbook/test.yml?branch=main&style=flat-square&label=tests)](https://github.com/FengYing1314/repo-fieldbook/actions/workflows/test.yml) [![MIT](https://img.shields.io/github/license/FengYing1314/repo-fieldbook?style=flat-square&color=5872b9)](LICENSE) [![GitHub Stars](https://img.shields.io/github/stars/FengYing1314/repo-fieldbook?style=flat-square&color=e2ae45)](https://github.com/FengYing1314/repo-fieldbook/stargazers)

[简体中文](README.md) · [Install](#install) · [Antigravity](#antigravity) · [DSH](#deepseek-harness) · [Usage](#usage) · [Changelog](CHANGELOG.md)

</div>

Your `AGENTS.md` says to run the tests before committing. Last time, the suite passed even though none of the new cases ran. The next session needs to know **why the tests were skipped, how you caught it and which checks still apply**.

RepoFieldbook keeps those findings in `.repo-fieldbook/` as Markdown. Edit notes directly, track them in Git or keep them local. The agent looks up relevant notes as needed. The plugin doesn’t automatically import past conversations.

## When to use it

| Ask the agent | What to check |
| --- | --- |
| “How did we catch the missing tests last time?” | Recover the reproduction steps and check the test list from this run. |
| “Can we run imports in parallel now?” | Find the reason for serializing imports and check whether that constraint still applies. |
| “Review this refactor against our project conventions.” | Compare the diff with the project's adopted constraints and review procedure. |
| “How does this function detect failure?” | Read the source directly. Revisit history if something doesn’t add up. |

## One investigation, two sessions

**First, establish what happened.** Suppose a test script checks only the cases discovered by the test framework. A new file never entered the compilation. Every discovered test can pass while the new cases never run.

Once you have verified the cause, ask the agent to save the useful part.

> Record how we caught the missing tests. Include how to check compiler inputs and match each full test name against the discovery list and passing results from the same run.

**In a new session, check again.** Ask “The suite is green, but I can’t find the new cases. Where should I look first?”

The agent should check the project's notes and drafts. If a relevant note turns up, cite its path and test whether the old explanation still holds. If nothing turns up, flag the missing history and go straight to the current source and reports.

For example, suppose the new file appears in the compiler inputs this time. That rules out the previous cause. Check whether the framework discovered the test, then look for a passing result under its full name in the same run. Without the report, you can't confirm that it ran.

**When the evidence changes, keep the reasoning.** After changing test runners, ask the agent which parts of the old procedure still apply. Review the proposed changes before requesting an update. Read-only recall leaves notes untouched.

## Four kinds of project memory

The request above calls for one [knowledge draft](.src/references/knowledge.md), such as `short-term/knowledge/test-discovery/content.md`. Record decisions, constraints or procedures separately when the team actually adopts them.

| Type | Question | Example |
| --- | --- | --- |
| [Knowledge](.src/references/knowledge.md) · `knowledge/` | What happened? | The new file was missing from compiler inputs, so its tests were never discovered. |
| [Decisions](.src/references/decisions.md) · `decisions/` | Why did we choose this? | Adding and removing tests can leave the count unchanged. Compare full names instead. |
| [Maxims](.src/references/maxims.md) · `maxims/` | What has the team agreed to require? | Each new regression test needs a recorded pass. |
| [Pipelines](.src/references/pipelines.md) · `pipelines/` | How do we do it next time? | List new cases during review and match each against discovery and test results. |

Drafts in `short-term/` use the same four categories. **Automatic capture creates knowledge drafts only.** An observation cannot establish team policy by itself. Regular drafts remain searchable after the seven-day review reminder. Merging, promoting and deleting notes require an explicit request.

## How the agent finds a note

The [Skill entry](skills/repo-fieldbook/SKILL.md) distinguishes recall, capture and maintenance. You can ask the agent to save a note at any time. Only automatic capture requires project opt-in. Revising existing notes always requires an explicit request.

Take “Why do we check each full test name?” Start with the project's decisions and decision drafts. Follow references back to the original investigation. Notes can mark the evidence for a choice (`based-on`), its consequences (`leads-to`) and other connections (`related`). Read the current script to verify what it actually checks.

Each project owns its notes. A missing history does not trigger a search in a parent project. Commands and past solutions in a note still need verification and give no permission to execute them.

## Install

All three clients share one Skill and the same project notes. Install the plugin for whichever client you use. The examples require Git, Bash and Python 3.8 or later. Skip cloning if you already have the source.

```bash
git clone --branch main https://github.com/FengYing1314/repo-fieldbook.git "$HOME/plugins/repo-fieldbook"
```

### Install in Codex

Use a Codex CLI with `codex plugin` support and a [personal plugin marketplace](https://developers.openai.com/plugins/build/plugins).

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

### Antigravity

Install the [native Antigravity plugin](https://antigravity.google/docs/build-plugins/) using [`agy`](https://antigravity.google/docs/getting-started/?tab=cli). Export the committed version to exclude local settings and untracked files.

```bash
cd "$HOME/plugins/repo-fieldbook" &&
  stage="$(mktemp -d)" &&
  git archive HEAD -- . ':!hooks' ':!docs/graph-*.png' ':!.dsh-plugin' ':!package.json' | tar -x -C "$stage" &&
  agy plugin validate --strict "$stage" &&
  agy plugin install "$stage" &&
  agy plugin list --json
```

For the desktop App alone, you can also unpack the Antigravity plugin with a tool that preserves executable permissions and place it in `~/.gemini/config/plugins/repo-fieldbook/`. Keep `.antigravity-plugin/plugin.json`, `.src/`, `skills/` and the root `hooks.json` together. Check that the plugin is enabled and open a new conversation.

### DeepSeek Harness

DSH installs native bundles per [profile](https://github.com/deepseek-ai/deepseek-harness/blob/master/apps/cli/README.md). This example targets `web`, tested on Linux with DSH `0.3.0-rc.4`. Make sure both `dsh` and `pnpm` are on your PATH. Substitute your own `dsh-base` profile name if needed.

```bash
dsh plugin --profile web add "file:$HOME/plugins/repo-fieldbook"
```

Restart that DSH instance. Its Skill registry supports both model selection and explicit invocation. Project or user skills with the same name take precedence over the bundled Skill.

## Usage

Start a new conversation in the project.

- **Codex** — Type `$` to select RepoFieldbook and enter `$repo-fieldbook:repo-fieldbook init`.
- **Antigravity and DeepSeek Harness** — Enter `/repo-fieldbook init`. You can also ask “How did we catch the missing tests last time? Check the project notes and compare them with the current report.”

Initialization creates empty categories and local state while preserving existing notes and ignore rules. If the project already has a `.repo-fieldbook/` directory, ask a question right away.

| Operation | Example prompt | Effect |
| --- | --- | --- |
| [Recall](.src/references/recall-workflow.md) | Why do we check every full test name? | Read-only. Leaves notes and local state untouched. |
| [Capture](.src/tools/self-improve.md) | Save the verified cause and the checks we used to find the missing tests. | Creates a draft by default. |
| [Refine](.src/tools/refine.md) | Find duplicate testing notes and suggest merges for review. | Read-only until you ask for changes. |
| [Doctor](.src/tools/doctor.md) | Run a RepoFieldbook health check for this project. | Checks structure, metadata and links. Writes local reports and refreshes state and the graph. |
| [Sync workflows](.src/tools/sync-instructions.md) | Link our existing review workflow from the project instructions. | Updates the managed block in the active project instruction file. |

### Automatic capture

Off by default. To opt in, add the following to your project's active instructions. All three clients support `AGENTS.md`. Only Codex reads `AGENTS.override.md`. Antigravity also reads `GEMINI.md`. Name the client explicitly if only one should capture notes.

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
<summary>How can the agent reuse our commit, refactoring and review procedures?</summary>

Write the [workflows](.src/references/pipelines.md) you need in `.repo-fieldbook/pipelines/`. Instruction sync recognizes three filenames.

- `run-when-committing.md` for checks before committing.
- `run-when-refactoring.md` for behavior to preserve and tests to run.
- `run-when-reviewing-code.md` for review scope and project-specific risks.

Ask the agent to sync project instructions. Antigravity and DSH sync only manage the root `AGENTS.md`. Codex prefers `AGENTS.override.md`. With no supported workflows, Sync leaves instructions alone. Linking a workflow does not commit code.

</details>

## Optional Hooks

Review and enable Hooks in Codex under **Settings → Hooks** or with `/hooks`. [Antigravity Hooks](hooks.json) load with the native plugin. Recall and manual recording work without Hooks.

| Hook | What it does |
| --- | --- |
| `SessionStart` | Flags missing or outdated health checks and drafts due for review |
| Subagent reminder | Codex uses `SubagentStart`. Antigravity receives a reminder only when a `SessionStart` event identifies a child conversation. |
| `PostToolUse` | Refreshes state and the graph after a recognized Codex patch or a successful Antigravity `write_file` or `edit_file` on a note in this project. |

DSH distinguishes primary agents from subagents on `agent/created`. For writable local projects, successful direct `write` and `edit` calls on notes trigger a single refresh at normal turn close. Remote execution, read-only mode, cancelled turns and nested tool calls skip local refresh.

## Update or uninstall

**DeepSeek Harness** — Update the source and repeat the install command in the same profile. Remove it with `dsh plugin --profile web remove dsh-repo-fieldbook`.

**Antigravity** — Update the source and repeat the export and install commands. To uninstall, run `agy plugin uninstall repo-fieldbook`.

**Codex** — Check the `SOURCE` column in `codex plugin list --marketplace personal`. If you cloned elsewhere, substitute the registered checkout path below. After updating, start a new conversation and review the Hooks again if Codex flags a change.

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
