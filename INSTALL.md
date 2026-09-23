# forge-council

> 由各类专家代理组成的委员会 — 涵盖开发、辩论、产品、知识、招聘等领域。进行 3 轮辩论，并在每轮结束后向用户汇报。

*本文件遵循 [install.md](https://github.com/mintlify/install.md) 标准 — 为 AI 代理提供结构化安装指令。人类读者请参阅 [README.md](README.md) 获取常规文档。*

我希望你为我安装 forge-council。请自主执行以下所有步骤。

## 目标

通过 Makefile 将 forge-council 代理、委员会技能和规则部署到所有 AI 提供商。

## 完成标准

- `make validate` 通过
- `ls ~/.claude/agents/SoftwareDeveloper.md` 确认代理已部署
- `ls ~/.claude/skills/DebateCouncil/SKILL.md` 确认技能已部署
- `ls ~/.claude/rules/AgentTeams.md` 确认规则已部署
- `git config core.hooksPath` 返回 `.githooks`

## 前置条件

- 受支持的 AI 提供商 CLI：Claude Code、Codex、Gemini CLI 或 OpenCode
- forge-cli（从源代码 `cargo install`，参见下面的步骤）
- 可选：`CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` 写入 `~/.claude/settings.json` 以启用并行委员会执行

## 待办事项

- [ ] 安装 forge-cli
- [ ] 克隆仓库
- [ ] 运行 `make install` 进行部署
- [ ] 验证代理、技能和规则的部署情况
- [ ] 验证 git hooks 是否已激活

## 步骤

### 克隆仓库

```sh
git clone https://github.com/BenHPM/forge-council.git
cd forge-council
```

如果已经克隆过，请拉取最新代码：

```sh
git pull
```

### 检查前置条件

```sh
make validate
```

如果 `forge` 显示 MISSING，说明需要 forge-cli（上游 [N4M3Z/forge-cli](https://github.com/N4M3Z/forge-cli)，Rust）。
**它没有发布到 crates.io**，所以 `cargo install --locked forge-cli` 不成立；从
[releases](https://github.com/N4M3Z/forge-cli/releases) 下载预编译包（`forge-cli-windows-x86_64.zip`
等）或从源码 `cargo build --release`。

**本机没有安装它，也不需要**：技能与智能体靠 Windows 目录 Junction 挂载，
见 [docs/deployment.md](docs/deployment.md) 第 4.1 节。只有要部署到
Codex/Gemini/OpenCode 时才需要 forge CLI。

```sh
# 下载 release 后把 forge(.exe) 放进 PATH：
#   https://github.com/N4M3Z/forge-cli/releases
# 或从源码构建：
# git clone https://github.com/N4M3Z/forge-cli.git
# cd forge-cli && cargo build --release
```

### 安装

```sh
make install
```

### 验证部署

```sh
ls ~/.claude/agents/SoftwareDeveloper.md
ls ~/.claude/skills/DebateCouncil/SKILL.md
ls ~/.claude/rules/AgentTeams.md
```

### 验证 git hooks

```sh
git config core.hooksPath
```

应返回 `.githooks`。

立即执行：完成上述待办事项清单。
