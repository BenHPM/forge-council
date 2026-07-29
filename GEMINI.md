# GEMINI.md - forge-council 上下文

本目录包含 **forge-council**，一个面向 Claude Code、Codex、Gemini CLI 和 OpenCode 的多智能体编排框架。它能够在专业智能体之间进行结构化多视角辩论，以提供高质量的技术评审、架构决策和策略建议。

## 项目概述

- **目标：** 提供由 AI 智能体组成的"委员会"，围绕话题进行三轮辩论：初始立场、质疑与反驳、收敛综合。
- **架构：**
    - **智能体（`agents/`）：** 涵盖实现、架构、安全、研究、产品等多个领域的专家（SoftwareDeveloper、SecurityArchitect、SystemArchitect、WebResearcher、TheOpponent，以及招聘团队中的其他角色等）。
    - **技能（`skills/`）：** 引导主导智能体完成辩论的委员会编排提示词。每种委员会类型对应一个技能。
    - **规则（`rules/`）：** 始终加载的行为指令，涵盖智能体团队门禁检查和委员会后学习总结。
    - **配置（`defaults.yaml`）：** 标准角色名册、每智能体工具分配、各提供商模型层级。
    - **部署：** 完全由外部 `forge` CLI 处理。本仓库内无构建系统。

## 主要委员会与技能

- `/DebateCouncil`：跨领域辩论（SystemArchitect、UxDesigner、SoftwareDeveloper、WebResearcher）。
- `/DeveloperCouncil`：代码评审、架构分析、调试，由一组聚焦的开发专家完成。
- `/ProductCouncil`：需求分析、策略制定、业务影响评估（ProductManager、UxDesigner、SoftwareDeveloper、DataAnalyst）。
- `/KnowledgeCouncil`：知识架构和记忆生命周期管理（DocumentationWriter、SystemArchitect、WebResearcher）。
- `/HiringCouncil`：职位发布、角色设计、薪酬方案、招聘策略。

## 快速上手与命令

### 安装

将智能体、技能和规则安装到本地项目工作区：

```sh
make install
```

要以用户级范围安装，使其在所有项目中可用：

```sh
forge install --target ~
```

这将部署到 `.claude/`、`.codex/`、`.gemini/` 和 `.opencode/`（工作空间）或 `~/` 下的用户级等效目录。

### Gemini CLI 配置

需要在 `~/.gemini/settings.json`（或项目级配置 `.gemini/settings.json`）中显式启用子智能体：

```json
{
    "experimental": { "enableAgents": true }
}
```

### 发现与验证

- **Claude Code：** 在 `make install` 后重启会话。
- **Gemini CLI：** 运行 `/agents refresh`（或 `/skills reload`），然后运行 `/agents list`（或 `/skills list`）。

通过斜杠命令调用委员会（`/DebateCouncil [topic]`），或直接调用专家智能体（`@SoftwareDeveloper review this PR`）。

## 开发约定

- **智能体定义：** `agents/*.md` 中的每个智能体都有 YAML 前置元数据，用于身份标识（`name`、`description`、`version`）和行为指令的 Markdown 正文（Role、Expertise、Instructions、Output Format、Constraints）。部署配置（模型、工具）位于 `defaults.yaml` 中。
- **技能定义：** `skills/*/SKILL.md` 中的每个技能遵循相同的编号流程：Step 0 门禁检查、解析输入、选择角色名册、生成团队、3 轮辩论、综合裁决、顺序回退。
- **规则：** `rules/*.md` 文件部署到提供商规则目录并始终加载。涵盖智能体团队门禁、强制拆解和委员会后学习总结。
- **智能体团队：** 委员会优先通过 `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` 进行并行执行（仅限 Claude Code）。不使用该标志时，它们通过直接 `Task` 调用顺序执行。

## 模型解析

`defaults.yaml` 在 `providers.<provider>.models.{haiku,fable,sonnet,opus}` 下列出了每个提供商的模型层级。`forge install` 根据 `defaults.yaml` 中的 `model:` 字段为每个智能体选择正确的层级。`config.yaml` 中的智能体特定覆盖项优先。
