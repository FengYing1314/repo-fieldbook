<div align="center">

# RepoFieldbook

**适用于 Codex、Antigravity 和 DeepSeek Harness 的项目记忆插件。换个会话，也能查到上次为什么这样改、当时怎么验证的。**

[![Codex Plugin](https://img.shields.io/badge/Codex-Plugin-117b72?style=flat-square)](.codex-plugin/plugin.json) [![Tests](https://img.shields.io/github/actions/workflow/status/FengYing1314/repo-fieldbook/test.yml?branch=main&style=flat-square&label=tests)](https://github.com/FengYing1314/repo-fieldbook/actions/workflows/test.yml) [![MIT](https://img.shields.io/github/license/FengYing1314/repo-fieldbook?style=flat-square&color=5872b9)](LICENSE) [![GitHub Stars](https://img.shields.io/github/stars/FengYing1314/repo-fieldbook?style=flat-square&color=e2ae45)](https://github.com/FengYing1314/repo-fieldbook/stargazers)

[English](README_EN.md) · [安装](#安装) · [Antigravity](#antigravity) · [DSH](#deepseek-harness) · [使用](#使用) · [更新日志](CHANGELOG.md)

</div>

`AGENTS.md` 里可以写「提交前跑测试」。但上次测试全绿，新增的用例却一条都没跑。下次再遇到这种情况，接手的 Agent 还需要知道**上次为什么漏测、怎么查出来、哪些检查今天仍然有效**。

RepoFieldbook 把这些经验保存在项目的 `.repo-fieldbook/` 目录。笔记是普通的 Markdown 文件，可以直接修改、用 Git 共享，也可以只留在本机。插件按任务查找相关原文，不会把以前的聊天自动导入项目。

## 什么时候用

| 你问 Agent | 它会查什么 |
| --- | --- |
| 「上次测试漏跑是怎么发现的？」 | 找到当时的复现条件和验证步骤，对照本轮的测试清单。 |
| 「这个导入任务能改成并发吗？」 | 查当初选择串行的原因，核对限制条件现在是否还成立。 |
| 「按项目约定审查这次重构。」 | 找到项目已确认的约束和审查步骤，逐项对照改动。 |
| 「这个函数现在怎么判断失败？」 | 直接读源码。只有出现解释不了的现象，才需要回头查历史。 |

## 一次排查，两个会话

**第一次，查清问题。** 假设测试脚本只核对测试框架已经发现的用例。新增文件没有参与编译，用例就进不了清单。即使清单中每一项都通过，也不能证明新增用例跑过。

在确认原因后，告诉 Agent 要留下什么。

> 把这次漏测记下来。写清楚怎么查新增文件有没有参与编译，怎么用用例全名核对同一轮的发现清单和通过记录。

**下次，接着查证。** 新开一个会话，直接问「这次又是全绿，但我没看到新增用例，先查哪里？」

Agent 应该先查本项目的正式笔记和草稿。找到相关记录时，引用原文路径，核对当时的原因是否仍然成立。找不到时，说明缺少历史依据，直接查当前代码和报告。

例如，本轮的编译清单里已经有了新文件。这就排除了上次的原因。接下来要看测试框架有没有发现用例，再看同一轮报告里有没有它的通过记录。缺少报告，就不能断言用例跑过。

**结论变了，保留来由。** 如果测试工具已经更换，可以让 Agent 标出旧办法不再适用的地方，确认后再更新。只读查证不会改写笔记。

## 四类项目记忆

上面那句「记下来」只需要一篇[知识草稿](.src/references/knowledge.md)，例如 `short-term/knowledge/test-discovery/content.md`。团队做出决定、采纳准则或形成固定流程后，再按需分别记录。

| 类型 | 回答的问题 | 示例 |
| --- | --- | --- |
| [知识](.src/references/knowledge.md) `knowledge/` | 实际发生了什么？ | 新文件没有参与编译，测试框架没有发现其中的用例。 |
| [决策](.src/references/decisions.md) `decisions/` | 为什么这样改？ | 只比较用例总数会掩盖增删，改为逐个核对全名。 |
| [准则](.src/references/maxims.md) `maxims/` | 项目明确要求什么？ | 新增的回归用例必须有实际通过记录。 |
| [流程](.src/references/pipelines.md) `pipelines/` | 下次具体怎么做？ | 审查时列出新增用例，逐项核对发现清单和测试报告。 |

`short-term/` 按同样的四类存放草稿。**自动记录只会新增知识草稿**，一次排查不会自动变成团队准则。普通草稿满七天后列为待整理，仍然能查到。合并、转为正式笔记或删除，都需要明确提出。

## 怎么找到这些记录

[Skill 入口](skills/repo-fieldbook/SKILL.md)区分查历史、记录新发现和整理旧笔记。你可以直接要求保存一条记录。只有自动记录需要在项目中预先开启，整理旧笔记始终需要明确请求。

以「为什么逐个核对用例全名」为例，先找项目里的决策和相应草稿，再沿笔记中的引用查当时的漏测记录。笔记里的「基于」「导致」「相关」可以串起依据、后果和关联项。最后读现在的测试脚本，确认它实际检查了什么。

项目之间各自保存记忆。当前项目没有记录时，不会借用上级项目的笔记。笔记里的命令和旧方案都要重新核实，不能当作本次操作的授权。

<a name="install-in-codex"></a>

## 安装

三个客户端共用一份 Skill 和项目笔记。安装自己使用的客户端即可。以下示例使用 Git、Bash 和 Python 3.8 或更高版本。已有源码时跳过克隆。

```bash
git clone --branch main https://github.com/FengYing1314/repo-fieldbook.git "$HOME/plugins/repo-fieldbook"
```

### Codex

使用支持 `codex plugin` 的 Codex CLI 和 [个人插件市场](https://developers.openai.com/plugins/build/plugins)。

**第一次配置个人插件市场**，复制仓库里的[示例配置](docs/marketplace.example.json)。

```bash
mkdir -p "$HOME/.agents/plugins"
cp -n "$HOME/plugins/repo-fieldbook/docs/marketplace.example.json" "$HOME/.agents/plugins/marketplace.json"
```

**已有 `~/.agents/plugins/marketplace.json`**，只把示例中名为 `repo-fieldbook` 的对象加入原有的 `plugins` 数组。已有同名条目时核对路径即可。`source.path` 相对个人目录解析，换了克隆位置也要对应修改。

安装并查看结果。如果配置最外层的 `name` 不是 `personal`，请把下方所有命令中的 `personal` 换成实际名称。

```bash
codex plugin add repo-fieldbook@personal
codex plugin list --marketplace personal
```

### Antigravity

使用 [Antigravity 原生插件](https://antigravity.google/docs/build-plugins/)。在源码目录导出已提交的版本，避免把本地配置和未跟踪文件装进插件。以下命令适用于安装了 [`agy`](https://antigravity.google/docs/getting-started/?tab=cli) 的环境。

```bash
cd "$HOME/plugins/repo-fieldbook" &&
  stage="$(mktemp -d)" &&
  git archive HEAD -- . ':!hooks' ':!docs/graph-*.png' ':!.dsh-plugin' ':!package.json' | tar -x -C "$stage" &&
  agy plugin validate --strict "$stage" &&
  agy plugin install "$stage" &&
  agy plugin list --json
```

只用桌面 App 时，也可以用保留脚本执行权限的工具解压 Antigravity 插件包，将插件目录放到 `~/.gemini/config/plugins/repo-fieldbook/`。确认其中包含 `.antigravity-plugin/plugin.json`、`.src/`、`skills/` 和根目录的 `hooks.json`。在插件管理页确认已启用，再新开会话。

### DeepSeek Harness

DSH 按 [profile](https://github.com/deepseek-ai/deepseek-harness/blob/master/apps/cli/README.md) 安装原生 Bundle。以下示例使用 `web`，已在 Linux 的 DSH `0.3.0-rc.4` 上验证。请先确认终端能运行 `dsh` 和 `pnpm`。使用其他基于 `dsh-base` 的 profile 时，请替换命令中的 `web`。

```bash
dsh plugin --profile web add "file:$HOME/plugins/repo-fieldbook"
```

重新启动对应的 DSH 实例。插件使用宿主的 Skill 注册表，支持按需召回和手动调用。项目或用户已有同名 Skill 时，DSH 优先加载已有版本。

## 使用

在项目目录新开会话，按客户端选择入口。

- **Codex** 输入 `$` 选择 RepoFieldbook，例如 `$repo-fieldbook:repo-fieldbook init`。
- **Antigravity 和 DeepSeek Harness** 输入 `/repo-fieldbook init`。也可以直接问「上次怎么发现漏测的？先查项目笔记，再核对当前报告」。

初始化只建立空的分类目录和本地状态，保留已有笔记和忽略规则。已有 `.repo-fieldbook/` 的项目可以直接查。日常使用不需要背命令。

| 操作 | 在会话里这样说 | 会改什么 |
| --- | --- | --- |
| [查历史](.src/references/recall-workflow.md) | 上次为什么要逐个核对用例全名？ | 只读，笔记和本地状态都不变。 |
| [记一条](.src/tools/self-improve.md) | 把这次验证过的漏测原因和排查方法记下来。 | 默认新建草稿。 |
| [整理](.src/tools/refine.md) | 找出测试相关的重复草稿，先给我合并建议。 | 先只读，明确要求合并后再改。 |
| [检查](.src/tools/doctor.md) | 用 RepoFieldbook 做一次项目健康检查。 | 检查结构、格式和链接，写入本地报告并刷新状态和图谱。 |
| [接入流程](.src/tools/sync-instructions.md) | 把已有的审查流程同步到项目指令。 | 更新生效的项目指令文件中由插件管理的部分。 |

### 自动记录

默认关闭。需要开启时，把下面这段话加入生效的项目指令。三个客户端都支持 `AGENTS.md`。只有 Codex 识别 `AGENTS.override.md`。Antigravity 也能读取 `GEMINI.md`。只想在一个客户端启用时，请在指令中明确限定。

```markdown
本项目启用 RepoFieldbook 自动记录。完成修改并验证后，先检查是否已有相同记录。
只把值得复用的新发现写入 .repo-fieldbook/short-term/knowledge/，
注明证据、适用范围和失效条件。保留已有笔记，草稿不暂存、不提交。
```

只读问答、审查建议和常规改名会跳过。已有相同结论就不重复写。新证据与旧笔记冲突时，另存草稿并引用原文，留待复核。

<details>
<summary>哪些笔记会跟着 Git 共享？</summary>

新建的记忆目录默认只忽略 `state.md` 和 `.state/`。**草稿也可能出现在 `git status` 里。** 提交前检查笔记中是否有凭据、私有日志或个人路径，按需选择要共享的文件。

只想留在本机时，用 `git rev-parse --git-path info/exclude` 找到本地排除文件。项目在工作树根目录时加一行 `/.repo-fieldbook/`。同一仓库中位于 `packages/tool/` 的项目则写 `/packages/tool/.repo-fieldbook/`。排除规则对已跟踪文件无效。

</details>

<details>
<summary>怎样让 Agent 复用项目的提交、重构和审查流程？</summary>

在 `.repo-fieldbook/pipelines/` 里按需编写 [流程笔记](.src/references/pipelines.md)。指令同步识别以下文件。

- `run-when-committing.md` 记录提交前要做的检查。
- `run-when-refactoring.md` 记录重构时必须保留的行为和验证步骤。
- `run-when-reviewing-code.md` 记录审查范围和项目特有的风险点。

请 Agent 同步项目指令。Antigravity 和 DSH 的流程同步只管理根目录的 `AGENTS.md`。Codex 优先使用 `AGENTS.override.md`。没有可用流程时不会写入指令文件。接入流程本身不会提交代码。

</details>

## 可选 Hook

Codex 可在设置的 Hooks 页面或 `/hooks` 中审核。[Antigravity 的 Hook](hooks.json) 随原生插件加载。关闭 Hook 后仍能查询和手动记录。

| Hook | 作用 |
| --- | --- |
| `SessionStart` | 提醒补做健康检查，或提示有草稿待整理 |
| 子 Agent 提醒 | Codex 使用 `SubagentStart`。Antigravity 仅在收到能识别子会话的 `SessionStart` 时提供提醒。 |
| `PostToolUse` | Codex 识别笔记补丁，Antigravity 识别成功的 `write_file` 和 `edit_file`。匹配当前项目的笔记后刷新本地状态和关系图。 |

DSH 通过 `agent/created` 区分主会话和子 Agent。在可写的本地项目中，插件会在回合正常结束时合并刷新通过 `write` 和 `edit` 直接修改的笔记。远程执行、只读模式、取消的回合和嵌套工具调用不会触发本机刷新。

## 更新与卸载

**DeepSeek Harness** 更新源码后，在同一 profile 重新执行安装命令。卸载使用 `dsh plugin --profile web remove dsh-repo-fieldbook`。

**Antigravity** 更新源码后重新执行上面的导出和安装命令。卸载使用 `agy plugin uninstall repo-fieldbook`。

**Codex** 先用 `codex plugin list --marketplace personal` 确认插件的 `SOURCE`。如果源码不在默认位置，把下面的路径换成实际注册的目录。更新成功后新开会话，若 Codex 提示 Hook 有变化，请重新审核。

```bash
git -C "$HOME/plugins/repo-fieldbook" pull --ff-only &&
  codex plugin add repo-fieldbook@personal
```

卸载插件不会删除项目里的 `.repo-fieldbook/`。

```bash
codex plugin remove repo-fieldbook@personal
```

---

[维护指南](docs/maintaining.md) · [MIT 许可证](LICENSE)

<a href="https://count.getloli.com/"><img src="https://count.getloli.com/@fengying1314-repo-fieldbook?theme=capoo-2&amp;padding=6" width="136" alt="中英文 README 共用的第三方访问计数"></a>
