<div align="center">

# RepoFieldbook

**Give the next Codex session your project’s decisions, debugging notes and tests.**

[![Codex Plugin](https://img.shields.io/badge/Codex-Plugin-117b72?style=flat-square)](.codex-plugin/plugin.json) [![Tests](https://img.shields.io/github/actions/workflow/status/FengYing1314/repo-fieldbook/test.yml?branch=main&style=flat-square&label=tests)](https://github.com/FengYing1314/repo-fieldbook/actions/workflows/test.yml) [![MIT](https://img.shields.io/github/license/FengYing1314/repo-fieldbook?style=flat-square&color=5872b9)](LICENSE) [![GitHub Stars](https://img.shields.io/github/stars/FengYing1314/repo-fieldbook?style=flat-square&color=e2ae45)](https://github.com/FengYing1314/repo-fieldbook/stargazers)

<a href="https://count.getloli.com/"><img src="https://count.getloli.com/@fengying1314-repo-fieldbook?theme=capoo-2&amp;padding=6" width="136" alt="Third-party view counter shared by both READMEs"></a>

[简体中文](README.md) · [Install](#install-in-codex) · [Usage](#usage) · [Guide](docs/maintaining.md) · [Changelog](CHANGELOG.md)

</div>

<a href="docs/retry-map-en.png">
  <picture>
    <source media="(max-width: 600px)" srcset="docs/retry-map-en-mobile.png">
    <img src="docs/retry-map-en.png" width="100%" alt="Example note map. A retry workflow links to the request ID decision, which cites a lost response and the one-write constraint.">
  </picture>
</a>

In this [example](.src/references/knowledge.md), an import succeeded but the reply never arrived. Codex can follow the retry workflow to the original decision, then check whether retries reuse the same request ID and leave exactly one row in the database.

<details>
<summary>See the links in the notes and the generated graph</summary>

The decision in `decisions/request-id.md` links to the failure report and the constraint.

```markdown
- based-on [[/knowledge/worker-retry-duplicate/content]]
- based-on [[/maxims/one-write]]
```

The workflow in `pipelines/run-when-testing-retries.md` points to the decision with `related [[/decisions/request-id]]`.

The illustration uses short titles for readability. The plugin builds a Mermaid graph from explicit `[[links]]` and labels each node with its file path. Here is the output for these four example notes.

```mermaid
graph LR
  subgraph "Maxims"
    n1["maxims/one-write.md"]
  end
  subgraph "Decisions"
    n2["decisions/request-id.md"]
  end
  subgraph "Knowledge"
    n3["knowledge/worker-retry-duplicate/content.md"]
  end
  subgraph "Pipelines"
    n4["pipelines/run-when-testing-retries.md"]
  end
  n2 -->|based-on| n3
  n2 -->|based-on| n1
  n4 -->|related| n2
```

The generated graph lives at `.repo-fieldbook/.state/repo-fieldbook-user-data-graph.md`. For a larger example from another project, see Pensieve’s [original overview](docs/graph-overview.png) and [close-up](docs/graph-detail.png).

</details>

## What problems does it solve?

Project memory lives in Markdown files under `.repo-fieldbook/`. The plugin doesn’t automatically import past conversations.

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

<details>
<summary>When does Codex consult project history?</summary>

```mermaid
flowchart LR
  q[Investigate] -->|Current behavior| code[Read source]
  q -->|History matters| notes[Find notes and drafts]
  code -->|Contradiction| notes
  code -->|Enough evidence| answer[Answer]
  notes --> verify[Check code and tests]
  verify --> answer
```

When no relevant notes turn up, Codex can continue with the source and identify missing historical evidence. Recall creates no notes.

</details>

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
