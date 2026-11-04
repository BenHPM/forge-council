# ForgeCouncil — 架构治理中心

## 定位

ForgeCouncil 是一个多模型技术决策讨论平台。通过 4 个不同的 Claude 模型并行讨论，综合出技术决策建议。

**统一入口**：所有项目通过 `/council` skill 或 `forge-council discuss` 触发讨论。
数据自动按项目隔离存储在 `~/.forge-council/projects/<项目名>/` 目录，无需手动配置。

> **本仓库有两层**，改任何东西前先分清你在改哪层：
> - **运行时引擎** —— `forge_council/`（Python 包），提供 `forge-council` CLI，真正跑讨论。
> - **Markdown 编排资产** —— `agents/` / `skills/` / `rules/` / `defaults.yaml`，由**外部** `forge` CLI
>   组装部署；Claude Code、Codex、Gemini CLI、OpenCode 共用同一份源。

## 核心命令

```bash
forge-council discuss "话题" [-r 角色1,角色2,...] [-n 轮数] [-t haiku|fable|sonnet|opus]
forge-council discuss "话题" --project . -r auto                     # 自动读取项目代码
forge-council discuss "话题" -r auto                                  # 手动注入上下文
forge-council discuss "话题" --no-meta-review                         # 跳过元评审自检
forge-council config
forge-council config --model haiku=claude-haiku-4-5                    # 覆盖某 tier 的模型 ID
forge-council config --alias-mode tier                                  # tier=发裸名让cc-switch映射, full_id=发完整Claude ID
forge-council calibrate --session-id <id>                             # L2: 校准专家判断
forge-council calibrate --all                                         # L2: 批量校准跨项目未校准经验（含可进化角色提示）
forge-council outcome --session-id <id> --result "上线后实际发生了什么"  # 回填真实结果（L2 的 ground truth；缺省则只能对综合意见校准）
forge-council evolve --role <name>                                    # L3: 进化专家角色
forge-council history                                                 # 查看讨论历史
forge-council dimensions                                             # 列出已知评审维度
forge-council dimensions --history                                   # 维度覆盖历史
forge-council dimensions --signals                                   # 盲区信号历史
forge-council dimensions --signals --all-projects                    # 跨项目盲区信号聚合（L2/L3 共享，信号也应跨项目）
forge-council dimensions --activity --all-projects                   # 跨项目维度命中率
forge-council dimension-add <name> --display-name "名称" --description "描述"  # 添加自定义维度
forge-council growth-status                                           # 成长基线：本地 vs 仓库（pull/push 各会带进什么）
forge-council growth-export                                           # 发布本机成长到 growth/（然后 git add growth && git commit）
forge-council growth-import                                           # 吸收仓库成长基线（新机器 / git pull 之后）
forge-council audit [--repair]                                        # 数据质量审计：L1 计划前言/标题立场/思考泄漏/截断/未校准积压/空元评审/测试话题/校准无区分度；--repair 重建文本并重置受影响的 L2
```

## 可用角色

SystemArchitect, SoftwareDeveloper, SecurityArchitect, TheOpponent, DevOpsEngineer, ProductManager, WebResearcher, QaTester, UxDesigner, DatabaseEngineer, DataAnalyst

## 构建 / 安装 / 验证

无需编译。`forge` CLI（**外部工具，不在本仓库**）把源码内容组装到 `build/`，
再部署到各供应商目录（`.claude/`、`.codex/`、`.gemini/`、`.opencode/`，均 gitignore，视为构建产物，不手改）。

```sh
make install     # 需要外部 forge CLI；部署到 ~ 并安装 git hooks
make link        # 把 agents + council skills 软链进 ~/.claude（不需要 forge CLI）
make validate    # bash .githooks/pre-commit 与 pre-push（prek -> forge validate -> validate.sh 回退）
make release     # 打发布 tarball
make clean       # rm -rf build/
```

在用户级别（而非工作区）安装：`forge install --target ~`
单供应商安装：`forge install --provider claude`

## 项目结构

```
forge_council/      运行时引擎（Python 包，提供 forge-council CLI）
  engine.py         多模型并行讨论 + 3轮收敛 + 综合裁决 + 元评审自检
  models.py         数据模型（含 MetaReview, DimensionCoverage, BlindSpotSignal）
  cli.py            CLI 入口（含 dimensions/dimension-add 命令）
  store.py          持久化层（SQLite + Markdown，含 meta_reviews 表）
  config.py         配置加载
  data_dir.py       集中式数据目录解析（按项目自动隔离）
  memory.py         角色经验存储（L1）
  data_quality.py   L1 文本质量检测与旧数据修复（计划前言/模板行识别）
  evolution.py      L3 角色进化（只追加：视角加句、提示框架插在 {perspective} 前）
  growth_sync.py    成长基线同步（growth/ 的并集导出与吸收）
  calibration.py    L2 校准
  scanner.py        项目代码扫描（--project . -r auto）
  members.py        成员名单解析
  roles.py          角色定义 + 维度注册表（从 roles_data.yaml 加载）
  roles_data.yaml   角色数据规范源 + REVIEW_DIMENSIONS 维度注册表
agents/             19 个专家角色 Markdown 定义（PascalCase.md）
skills/             委员会技能：6 个 DomainCouncil（Debate/Developer/Product/Hiring/
                    Knowledge/Research）+ council（/council 命令）+ _shared
rules/              始终加载的行为规则：AgentTeams.md、LearningCapture.md
growth/             成长基线（随产品发布的 L1+L3 文本，见 docs/growth-baseline.md）
scripts/            迁移与部署脚本（link-skills.ps1 / backup-data.ps1，见 docs/deployment.md）
tests/              pytest 套件（testpaths 只含 tests/，勿扩到 migration/）
defaults.yaml       标准成员名单 + 工具/模型分配（已提交）
config.yaml         用户覆盖配置（gitignore，结构与 defaults 相同）
module.yaml         模块元数据（发布时更新 version）
.claude-plugin/     Claude Code 插件发现的 plugin.json
.githooks/          pre-commit / pre-push 钩子
Makefile            构建入口（FORGE ?= forge）
pyproject.toml      包元数据 + `forge-council` 入口点
INSTALL.md          AI 执行手册（新机部署）
```

## 技术栈

Python 3.10+, Anthropic SDK (async), Pydantic v2, Click, Rich, SQLite, PyYAML

## API 代理

通过 cc-switch 本地代理 http://127.0.0.1:15721 调用 Claude 模型。

**模型映射**：通过 cc-switch 时，ForgeCouncil 自动发送裸 tier 名（`haiku`/`fable`/`sonnet`/`opus`），由 cc-switch 按用户订阅的 `ANTHROPIC_DEFAULT_*_MODEL` 映射到实际模型。不硬编码 Claude 版本 ID（`claude-fable-5` 不是真实模型名，cc-switch 不认识它属于 fable tier，会直接透传给 provider 导致 404）。用 `forge-council config --alias-mode full_id` 可切回完整 ID 模式。约定见 `docs/model-call-conventions.md`。

## 跨项目集成

本项目旗下的 skill 被以下项目集成：

| 项目 | 集成方式 | 数据目录 |
|------|---------|---------|
| ForgeCouncil | 内置 | `~/.forge-council/projects/forge-council/` |
| Idiom | /council skill | `~/.forge-council/projects/idiom/` |
| Idiom-App | /council skill | `~/.forge-council/projects/idiom-app/` |
| Idiom-V3/V4/V5 | /council skill | `~/.forge-council/projects/idiom-v3/` 等 |
| Quant | /council skill | `~/.forge-council/projects/quant/` |
| HOS-Ralph | /council skill | `~/.forge-council/projects/hos-ralph/` |
| BalloonStamp | workflow | `~/.forge-council/projects/balloonstamp/` |

## Skill 触发机制

ForgeCouncil 提供 7 个 skill，均通过 `USE WHEN` 描述中的关键词触发。
已包含中英文双语触发词，支持自然语言意图匹配。

### 触发词范围

**通用 trigger（council skill）**：
- 英文：discuss, debate, council, panel, experts, multiple perspectives, review, evaluate, different angles, cross-expert, comprehensive, cron, idempotent, silent failure
- 中文：多专家, 多人评审, 交叉评审, 不同角度, 综合评估, 评审一下, 让大家看看, 帮我看看, 讨论一下, 帮我评审, 幂等, 补跑, 漏跑, 挂了怎么办, 静默失败

**Domain-specific triggers**：

| Skill | 触发领域 |
|-------|---------|
| DebateCouncil | 架构辩论、策略决策、交叉分析 |
| DeveloperCouncil | 代码评审、架构决策、调试 |
| ProductCouncil | 需求评审、功能规划、产品决策 |
| HiringCouncil | 招聘评审、职位设计、薪酬评估 |
| KnowledgeCouncil | 知识管理、笔记整理、记忆生命周期 |
| ResearchCouncil | 深度调研、证据质量评估、多方验证 |

## 技能单一来源（重要）

`skills/*/SKILL.md` 是所有委员会技能的**唯一维护源**，其他平台不维护副本：

- Codex / Gemini CLI / OpenCode：由 `forge install` 部署到 `.codex/`、`.gemini/`、`.opencode/`（均 gitignore，视为构建产物，不手改）。
- **不要把技能复制进 `.agents/` 等第三方发现目录——副本会漂移。** 需要时让工具直接读 `skills/`，或在工具侧建立指向 `skills/` 的链接/重定向。

同一条原则适用于本仓库的指令文件：`CLAUDE.md` 是唯一维护源，`AGENTS.md` 只是指针。

## 智能体 Markdown 文件（`agents/*.md`）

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
3. `## Instructions` —— 带 `###` 子章节的详细步骤。
4. `## Output Format` —— 围栏代码块中的 Markdown 模板。
5. `## Constraints` —— 项目符号列表。必须包含诚信条款（"If X is solid, say so -- don't manufacture issues"）和团队通信条款（"communicate findings to the team lead via SendMessage when done"）。每条批评意见必须包含具体建议。

## 技能文件（`skills/*/SKILL.md`）

委员会技能（DebateCouncil、DeveloperCouncil、ProductCouncil、KnowledgeCouncil、HiringCouncil）遵循相同的编号流程：

| Step | Purpose |
|------|---------|
| Step 0 | 门控检查 —— 检查 `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS` |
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

## 规则（`rules/*.md`）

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

- `defaults.yaml` —— 标准成员名单、每个智能体的工具/模型分配、供应商模型层级。添加或删除智能体时编辑此文件。
- `config.yaml` —— 用户覆盖配置（gitignore）。结构相同，仅包含你修改的字段。
- `module.yaml` —— 模块元数据。发布时更新 `version`。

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

## 数据隔离

ForgeCouncil 自动按项目隔离数据，存储在 `~/.forge-council/projects/<项目名>/`：

```
~/.forge-council/
├── projects/
│   ├── forge-council/forge_council.db    # ForgeCouncil 项目自身
│   ├── quant/forge_council.db            # Quant 项目
│   ├── idiom/forge_council.db            # Idiom 项目
│   └── ...
├── growth/                               # 成长层：experiences.db (L1) + role_overrides.yaml (L3)
└── config.yaml                           # 可选全局配置
```

项目名自动检测：`FORGE_COUNCIL_PROJECT` 环境变量 > git remote origin > CWD 目录名。

显式指定（向后兼容）：
```bash
forge-council discuss "话题" --data-dir /path/to/custom/dir
```

会话层与成长层（`~/.forge-council/growth/experiences.db`）的审计、去重、清理守则见 `docs/data-hygiene.md`。

成长层如何随产品升级（仓库 `growth/` 文本基线、并集合并规则、export/import 时机）见 `docs/growth-baseline.md`——
`git pull` 因此是**升级**而不是恢复出厂视角。

新机器部署、环境依赖（Python/cc-switch/Claude Code 侧）与数据迁移清单见 `docs/deployment.md`——
仓库私有，该文档不脱敏，记录的是本机真实路径与 provider 映射。AI 执行手册是 `INSTALL.md`。
