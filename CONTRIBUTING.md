# 贡献指南

## 快速开始

```sh
git clone https://github.com/BenHPM/forge-council.git
cd forge-council
make install
```

前置条件：

- `forge` CLI 已加入 PATH（上游 [N4M3Z/forge-cli](https://github.com/N4M3Z/forge-cli)，Rust；
  本机未安装，技能改由 `scripts/link-skills.ps1` 挂载，见 [docs/deployment.md](docs/deployment.md)）
- `shellcheck` 用于 shell 代码检查
- 至少一个 AI 提供商的 CLI（Claude Code、Gemini CLI、Codex 或 OpenCode）

## 修改工作流程

### 添加新代理

1. 创建 `agents/YourAgent.md`，包含 frontmatter（name、description、version）和结构化正文（Role、Expertise、Instructions、Output Format、Constraints）。
2. 在 `defaults.yaml` 的 `agents:` 下添加部署配置（模型层级、工具）。
3. 如果参与 council，在对应的 `skills/*/SKILL.md` 名单中列出该代理。
4. 预览：`forge assemble`（写入 `build/`，不进行部署）。
5. 提交：`feat: add YourAgent for [domain]`。

### 修改技能

1. 编辑 `skills/SkillName/SKILL.md`。
2. 保留编号步骤结构 —— 主持人会严格按照步骤执行。
3. 在真实会话中通过 council 调用进行测试。
4. 提交：`feat: improve [skill] debate flow`。

### 更新模型或工具

1. 编辑 `defaults.yaml` 中的 `agents:` 部分（或 `config.yaml` 进行本地覆盖）。
2. 重新运行 `make install`。
3. 重启会话以加载更改。

## 约定规范

完整的项目约定请参阅 [CLAUDE.md](CLAUDE.md) 和 [AGENTS.md](AGENTS.md)。

## Git

约定式提交：`type: description`。小写，末尾不加句号，不加 scope。

类型：`feat`、`fix`、`docs`、`chore`、`refactor`、`test`。

## 拉取请求

1. Fork 并创建分支。
2. 按照上述约定进行更改。
3. 运行 `make validate` 并确认通过。
4. 向 `main` 分支发起 PR。

CI 会在每次 PR 时运行验证。`main` 分支在合并前必须通过 CI。
