# RepoFieldbook

A project memory plugin for Codex. Keep debugging notes, design decisions and recurring procedures in `.repo-fieldbook/`. In a new conversation, Codex can find the original notes and check them against today's code and tests.

[简体中文](README.md) · [Install](#install-in-codex) · [Changelog](CHANGELOG.md) · [Contributing](docs/maintaining.md) · [MIT license](LICENSE)

## What problems does it solve?

RepoFieldbook reads notes saved in the project. It doesn’t automatically import past conversations.

| When this happens | How RepoFieldbook helps |
| --- | --- |
| Every new session starts with the same explanation of why imports run serially. | Find the original decision and check whether the reason for rejecting parallel imports still holds. |
| The test suite passed, but the new cases never ran. | Recover the previous diagnostic steps and check both the compiler inputs and the list of tests discovered in this run. |
| A note describes behavior that has since changed. | Compare the original claim with the current implementation and flag outdated conclusions or missing evidence. |
| Codex needs a reminder about project-specific checks before every commit. | Write the checks down once and link the project's commit workflow from `AGENTS.md`. |

## Features

- **On-demand recall.** Go straight to source for ordinary code questions. Revisit project history if a finding contradicts the initial explanation.
- **Traceable answers.** Cite the original notes alongside current evidence. Read-only recall leaves notes and indexes untouched.
- **Project-local Markdown.** Edit notes directly, review changes in Git and choose which files to share with the team.
- **Optional capture.** Ask Codex to record a finding, or opt into automatic drafts after a change has been implemented and verified.
- **Maintenance.** Check references between notes, inspect the graph and review drafts. Connect existing commit, refactoring and review [workflows](.src/tools/sync-instructions.md) to project instructions.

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

Start a new Codex conversation in the project where you want to use the notes. If it already has a `.repo-fieldbook/` directory, ask a question right away. For a new project, type `$` in the prompt, choose RepoFieldbook and enter `init`.

```text
$repo-fieldbook:repo-fieldbook init
```

Initialization creates empty categories and local state. It preserves existing notes and ignore rules. For everyday questions, use natural language.

| Task | Example prompt |
| --- | --- |
| Recall a decision | Why did we serialize imports? Does that restriction still apply? |
| Save a finding | Record how a retry after a timeout duplicated an import and which regression test catches it. |
| Check the store | `$repo-fieldbook:repo-fieldbook doctor` to check the layout, metadata and links and write a local report. |
| Review drafts | Which drafts could we merge? Explain why without editing anything. |

**Automatic capture is off by default.** To enable it for one project, add a note like this to the project's active `AGENTS.md` or `AGENTS.override.md`.

```markdown
Enable RepoFieldbook automatic capture for this project. After implementing and verifying
a change, save only reusable new findings in .repo-fieldbook/short-term/knowledge/.
Include evidence, scope and when to recheck the finding. Leave drafts unstaged.
```

## Where notes live

| Project directory | Contents |
| --- | --- |
| `.repo-fieldbook/knowledge/` | Observations, reproduction steps and verification methods |
| `.repo-fieldbook/decisions/` | Decisions, rationale and reasons to reconsider |
| `.repo-fieldbook/maxims/` | Adopted project constraints and their scope |
| `.repo-fieldbook/pipelines/` | Repeatable procedures |
| `.repo-fieldbook/short-term/` | Drafts in the same four categories |

Regular drafts are due for review after seven days and remain searchable. Merging, promoting or deleting them takes an explicit request.

A new store ignores only `state.md` and `.state/` by default. **Notes can appear in `git status`.** Review what you share before committing.

To keep untracked notes local, locate the exclude file with `git rev-parse --git-path info/exclude`. Add one line matching the store’s location relative to the Git worktree root.

- For a project at the repository root, use `/.repo-fieldbook/`.
- For a project under `packages/tool/` in the same repository, use `/packages/tool/.repo-fieldbook/`.

Exclude rules have no effect on files Git already tracks.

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

## Credits

RepoFieldbook is independently maintained. It builds on [kingkongshot/Pensieve](https://github.com/kingkongshot/Pensieve) and [Pensieve-Codex](https://github.com/FengYing1314/Pensieve-Codex) under the [MIT license](LICENSE).
