# AGENTS.md -- forge-council

> 纯 Markdown 多智能体编排方案，支持 Claude Code、Codex、Gemini CLI 和 OpenCode。包含专业智能体定义、委员会编排技能、结构化 3 轮辩论。无需编译代码——仅包含 Markdown 智能体定义、YAML 配置和委员会编排技能。

## 构建 / 安装 / 验证

无需编译器或打包工具。`forge` CLI 将源码内容组装到 `build/` 中，然后部署到各个供应商目录（`.claude/`、`.codex/`、`.gemini/`、`.opencode/`）。

```sh
make install         # forge install -- 为每个供应商组装并部署
make validate        # bash .githooks/pre-commit -- prek -> forge validate -> validate.sh 回退
make clean           # rm -rf build/
```

在用户级别（而非工作区）安装：

```sh
forge install --target ~
```

单供应商安装：

```sh
forge install --provider claude
```

## 项目结构

```
agents/              专业智能体 Markdown 文件
skills/              6 个委员会编排技能
rules/               ​始终加载的行为规则 (AgentTeams, LearningCapture)
defaults.yaml        标准成员名单 + 工具/模型分配（已提交）
config.yaml          用户覆盖配置（gitignore，结构与 defaults 相同）
module.yaml          模块元数据
.claude-plugin/      Claude Code 插件发现的 plugin.json
.githooks/           pre-commit 钩子
.pre-commit-config.yaml
.gitleaks.toml
.gitattributes
.github/workflows/   quality.yaml (prek-action CI)
```

## 技能单一来源（Claude Code 架构为主）

`skills/*/SKILL.md` 是所有委员会技能的**唯一维护源**，其他平台不维护副本：

- Codex / Gemini CLI / OpenCode：由 `forge install` 部署到 `.codex/`、`.gemini/`、
  `.opencode/`（均 gitignore，视为构建产物，不手改）。
- 不要把技能复制进 `.agents/` 等第三方发现目录——副本会漂移。需要时让工具
  直接读 `skills/`，或在工具侧建立指向 `skills/` 的链接/重定向。

## 智能体 Markdown 文件 (`agents/*.md`)

### 前置元数据

必需字段：`name`（PascalCase，与文件名匹配）、`description`、`version`。

部署配置（模型、工具）位于 `defaults.yaml` 中，而非智能体前置元数据里。

```yaml
---
name: SoftwareDeveloper
description: "Senior developer specialist -- implementation quality, patterns, correctness. USE WHEN code review, implementation quality, design patterns, refactoring assessment."
version: 0.3.0
---
```

### 工具和模型分配（来自 `defaults.yaml`）

| Tools | Agents |
|-------|--------|
| `Read, Grep, Glob` | SystemArchitect, UxDesigner, DocumentationWriter, HiringManager, ExecutiveAdvisor |
| `Read, Grep, Glob, WebSearch` | TheOpponent, CzechLawAdvisor |
| `Read, Grep, Glob, Bash` | DatabaseEngineer, DevOpsEngineer |
| `Read, Grep, Glob, Bash, WebSearch` | SecurityArchitect, ForensicAgent |
| `Read, Grep, Glob, Bash, Write, Edit, WebSearch` | SoftwareDeveloper, QaTester |
| `Read, Grep, Glob, WebSearch, WebFetch` | WebResearcher, ProductManager, DataAnalyst, TalentAcquisition, CompensationAnalyst, IndustryExpert |

模型层级（`haiku` / `fable` / `sonnet` / `opus`）位于 `defaults.yaml` 中。可在 `config.yaml` 中按智能体覆盖。

### 正文结构

1. 引用块摘要（一句话，以 "Shipped with forge-council." 结尾）。
2. `## Role`、`## Expertise`、可选的 `## Personality`（TheOpponent、WebResearcher、SecurityArchitect）。
3. `## Instructions` -- 带 `###` 子章节的详细步骤。
4. `## Output Format` -- 围栏代码块中的 Markdown 模板。
5. `## Constraints` -- 项目符号列表。必须包含诚信条款（"If X is solid, say so -- don't manufacture issues"）和团队通信条款（"communicate findings to the team lead via SendMessage when done"）。每条批评意见必须包含具体建议。

## 技能文件 (`skills/*/SKILL.md`)

委员会技能（DebateCouncil、DeveloperCouncil、ProductCouncil、KnowledgeCouncil、HiringCouncil）遵循相同的编号流程：

| Step | Purpose |
|------|---------|
| Step 0 | 门控检查 -- 检查 `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS` |
| Step 1 | 解析输入（话题、可选附加参数、辩论模式） |
| Step 2 | 选择成员名单（最多 7 名） |
| Step 3 | `TeamCreate` + 为每个专家并行 `Task` |
| Step 4 | 第 1 轮：初步立场 |
| Step 5 | 第 2 和第 3 轮：质疑与收敛 |
| Step 6 | 综合裁决，`shutdown_request`，`TeamDelete` |
| Step 7 | 团队不可用时的顺序回退 |

根据用户关键词检测辩论模式：

| Keyword | Mode | Behaviour |
|---------|------|-----------|
| _(none)_ | checkpoint | 第 1 轮后暂停 |
| "autonomous", "fast" | autonomous | 不间断运行全部 3 轮 |
| "interactive", "step by step" | interactive | 每轮后暂停 |
| "quick", "quick check" | quick | 仅第 1 轮加综合 |

主会话即主持人——绝不要生成 `council-moderator` 智能体。最大成员数为 7。

## 规则 (`rules/*.md`)

始终加载的行为指令，部署到 `~/.claude/rules/`（或等效工作区位置）：

- `AgentTeams.md`：门控协议、强制拆除序列（`shutdown_request` -> 验证退出 -> `TeamDelete`）、`TeamCreate` / `TeamDelete` 的已知上游缺陷（#49671、#53160、#55824、#59717）。
- `LearningCapture.md`：拆解后生成 `general-purpose` Task 以将裁决提炼为可复用规则。

## 命名约定

| Context | Convention | Examples |
|---------|-----------|----------|
| Agent filenames | PascalCase.md | `SoftwareDeveloper.md`, `SecurityArchitect.md` |
| Skill directories | PascalCase | `DebateCouncil/`, `DeveloperCouncil/` |
| Skill files | `SKILL.md` | `skills/DebateCouncil/SKILL.md` |
| Rule filenames | PascalCase.md | `AgentTeams.md`, `LearningCapture.md` |
| YAML keys | lowercase | `agents:`, `providers:` |
| Team names (runtime) | lowercase-kebab | `council`, `dev-council` |

## YAML 配置

- `defaults.yaml` -- 标准成员名单、每个智能体的工具/模型分配、供应商模型层级。添加或删除智能体时编辑此文件。
- `config.yaml` -- 用户覆盖配置（gitignore）。结构相同，仅包含你修改的字段。
- `module.yaml` -- 模块元数据。发布时更新 `version`。

## Markdown 风格

- 破折号（`--`）用于正文和描述中。
- `description` 模式：`"角色摘要 -- 能力。USE WHEN 触发条件。"`。
- 引用块用于单行摘要；围栏代码块用于输出模板。
- 无尾部空格；文件以换行符结尾。

## 修改工作流

**添加新智能体**：使用前置元数据和结构化正文创建 `agents/YourAgent.md`。向 `defaults.yaml` 添加 `agents.YourAgent` 条目。运行 `forge assemble` 预览，然后 `make install`。提交信息：`feat: add YourAgent for [领域]`。

**修改技能**：编辑 `skills/SkillName/SKILL.md`。保持编号步骤结构不变。成员名单位于每个技能内部——`defaults.yaml` 中不存在中央成员名单章节。通过委员会调用进行测试。

**更新模型或工具**：编辑 `defaults.yaml` 中的 `agents:`（或使用 `config.yaml` 进行本地覆盖）。运行 `make install` 并重启会话。

## Git 约定

Conventional Commits：`type: description`。小写、无尾部句号、无作用域。类型：`feat`、`fix`、`docs`、`chore`、`refactor`、`test`。

```
feat: add ForensicAgent for PII and secret detection
fix: correct model IDs in defaults.yaml providers
docs: tighten README to match forge-core style
```
