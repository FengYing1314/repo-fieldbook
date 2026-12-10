# RepoFieldbook

给 Codex 用的项目记忆插件。把排查过的问题、当时的取舍和项目里的操作步骤记在 `.repo-fieldbook/` 下。换个会话，Codex 也能找到原来的记录，再对照现在的代码和测试。

[English](README_EN.md) · [安装](#安装) · [更新日志](CHANGELOG.md) · [维护指南（英文）](docs/maintaining.md) · [MIT 许可证](LICENSE)

## 解决什么问题

RepoFieldbook 读取项目里已经保存的笔记，不会自动导入以前的聊天记录。

| 开发时遇到的问题 | RepoFieldbook 怎么帮忙 |
| --- | --- |
| 换个会话，又要解释一遍为什么导入任务只能串行执行 | 找到当时的设计决定、放弃并发的原因，再核对现在的限制是否还在。 |
| 测试全绿，后来才发现新增用例根本没跑 | 找回上次排查漏测的方法，核对新增脚本是否参与编译、用例是否出现在本轮测试清单里。 |
| 文档写着旧的处理方式，代码已经改了 | 把历史记录和当前实现放在一起核对，指出哪些结论已经不适用，哪些还缺证据。 |
| 每次提交前都要提醒 Codex 跑项目特有的检查 | 把检查步骤写成项目流程，按需接入 `AGENTS.md`，下次提交时按同一份流程核对。 |

## 插件特性

- **按需查找**，普通代码问题直接读源码。排查中发现现象和预期不符，也可以再回头查项目记录。
- **保留依据**，用到历史经验时引用笔记原文和当前证据。只读查询不会改动笔记或索引。
- **按项目存放**，直接用 Markdown 编辑，用 Git 查看改动。可以只在本机保留，也可以把选中的笔记提交给团队。
- **按需记录**，随时可以让 Codex 记一条。项目开启自动记录后，完成修改并验证通过，才会考虑写入新草稿。
- **整理与检查**，支持检查笔记间的失效引用、查看笔记关系图和整理草稿。提交、重构和代码审查可以各自使用项目已有的[工作流程](.src/tools/sync-instructions.md)。

<a name="install-in-codex"></a>

## 安装

需要支持 `codex plugin` 的 Codex CLI、Git、Bash 和 Python 3.8 或更高版本。下面使用 [Codex 个人插件市场](https://developers.openai.com/plugins/build/plugins)。

```bash
git clone --branch main https://github.com/FengYing1314/repo-fieldbook.git "$HOME/plugins/repo-fieldbook"
```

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

## 使用

在要使用记忆的项目里新开一个 Codex 会话。已有 `.repo-fieldbook/` 可以直接查询。新项目在对话框里输入 `$` 选择 RepoFieldbook，再输入 `init`。

```text
$repo-fieldbook:repo-fieldbook init
```

初始化会建立空的分类目录和本地状态，保留已有笔记和忽略规则。日常查询可以直接用自然语言。

| 想做什么 | 可以这样问 |
| --- | --- |
| 查历史 | 当时为什么把导入改成串行？现在还有这个限制吗？ |
| 记录经验 | 把这次超时重试导致重复导入的复现条件和回归测试记下来。 |
| 检查记忆 | `$repo-fieldbook:repo-fieldbook doctor`，检查目录、笔记格式和链接，生成本地报告。 |
| 整理草稿 | 看看哪些草稿可以合并，先列出理由，不要改文件。 |

**自动记录默认关闭。** 如果希望在某个项目里开启，可以在该项目生效的 `AGENTS.md` 或 `AGENTS.override.md` 中加入下面这段话。

```markdown
本项目启用 RepoFieldbook 自动记录。完成修改并验证后，只把有复用价值的新发现写入
.repo-fieldbook/short-term/knowledge/，注明证据、适用范围和失效条件。草稿不暂存、不提交。
```

## 记忆放在哪里

| 项目内的目录 | 内容 |
| --- | --- |
| `.repo-fieldbook/knowledge/` | 排查记录、复现条件和验证方法 |
| `.repo-fieldbook/decisions/` | 做过的选择、原因和重新考虑的条件 |
| `.repo-fieldbook/maxims/` | 项目明确采用的约束和适用范围 |
| `.repo-fieldbook/pipelines/` | 可以重复使用的操作步骤 |
| `.repo-fieldbook/short-term/` | 按以上四类存放的草稿 |

普通草稿创建满七天后列为待整理，仍然可以查到。合并、转为长期记录或删除都需要明确提出。

新建的记忆目录默认只忽略 `state.md` 和 `.state/`。**笔记可能出现在 `git status` 里。** 团队共享前先检查内容，按需提交。

只想在本机保留未跟踪的笔记，可以用 `git rev-parse --git-path info/exclude` 找到本地排除文件，按记忆目录相对 Git 工作树根目录的位置添加一行。

- 项目在仓库根目录，写 `/.repo-fieldbook/`。
- 项目在同一仓库的 `packages/tool/` 下，写 `/packages/tool/.repo-fieldbook/`。

排除规则对 Git 已经跟踪的文件无效。

## 可选 Hook

在 Codex 设置的 Hooks 页面或 `/hooks` 中查看并启用。不启用也能查询和手动记录。

| Hook | 作用 |
| --- | --- |
| `SessionStart` | 提醒补做健康检查，或提示有草稿待整理 |
| `SubagentStart` | 提醒子 Agent 在需要时核对项目记录 |
| `PostToolUse` | 识别到 Codex 对笔记的补丁后，刷新本地状态和关系图 |

## 更新与卸载

先用 `codex plugin list --marketplace personal` 确认插件的 `SOURCE`。如果源码不在默认位置，把下面的路径换成实际注册的目录。更新成功后新开会话，若 Codex 提示 Hook 有变化，请重新审核。

```bash
git -C "$HOME/plugins/repo-fieldbook" pull --ff-only &&
  codex plugin add repo-fieldbook@personal
```

卸载插件不会删除项目里的 `.repo-fieldbook/`。

```bash
codex plugin remove repo-fieldbook@personal
```

## 致谢

RepoFieldbook 在 [kingkongshot/Pensieve](https://github.com/kingkongshot/Pensieve) 和 [Pensieve-Codex](https://github.com/FengYing1314/Pensieve-Codex) 的基础上独立维护，遵循 [MIT 许可证](LICENSE)。
