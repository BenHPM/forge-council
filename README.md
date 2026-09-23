# forge-council

单个 AI 代理只有一个视角。它只会给你一种观点——它自己的——而会遗漏其框架之外的一切。forge-council 提供从独立视角工作的专家代理：架构、设计、实现、测试、安全、产品、研究、招聘。将它们组成委员会进行多轮辩论，或者单独调用任何专家。

## 快速开始

```bash
git clone https://github.com/BenHPM/forge-council.git
cd forge-council
make install     # forge install — 部署代理、技能、规则到所有提供者
```

然后在你的会话中：

```text
/DebateCouncil [话题]
/DeveloperCouncil [任务]
/ProductCouncil [需求]
/KnowledgeCouncil [知识管理主题]
/HiringCouncil [职位描述或角色设计]
```

或者单独调用任何专家代理——不需要委员会：

```text
Task: TheOpponent — "我们应该用 Rust 重写后端"
Task: WebResearcher — "分布式系统中限流的最佳实践"
Task: SecurityArchitect — "对我们的认证系统进行威胁建模"
```

> **注意**：`make install` 会部署到本地工作区（`./.claude`、`./.gemini`、`./.codex`、`./.opencode`）。要在用户范围安装，请运行 `forge install --target ~`。

## Makefile 命令

```bash
make install     # forge install — 为每个提供者组装 + 部署
make validate    # pre-commit 级联（prek → forge validate → validate.sh 回退）
make clean       # 移除 build/ 产物
```

## 功能说明

**3 轮辩论** — 所有委员会使用结构化辩论，专家们跨三轮回应彼此的观点：初始立场、质疑、收敛。主持人对共识领域、剩余分歧和建议行动进行综合。

**委员会技能** — `/DeveloperCouncil` 用于代码审查、架构和调试。`/DebateCouncil` 用于跨领域战略和设计辩论。`/ProductCouncil` 用于需求、功能和走/停决策。`/KnowledgeCouncil` 用于知识架构和记忆生命周期决策。每个技能为任务选择最合适的专家。

**用户检查点** — 第 1 轮结束后，主持人向你展示初始立场，并在辩论开始前征求你的意见。添加上下文、重新调整重点，或直接跳到综合。可通过 `autonomous`（不停顿）、`interactive`（每轮停顿）或 `quick`（仅一轮）进行覆盖。

**独立专家代理** — 每个代理都可通过 Task 工具独立工作。TheOpponent 对你的提案进行压力测试。WebResearcher 通过 Web 调查主题。无需编排。

## 效果演示

你有一个产品想法。在写一行代码之前，你把它提交给委员会：

```
/DebateCouncil 我们正在构建一个面向企业的人工智能代码审查工具——$50/每个席位，
面向 50 人以上的工程团队。我们应该全力投入吗？

第 1 轮 — 初始立场：
  SystemArchitect: 难点不在于 AI——而在于集成层。
              你需要接入 GitHub、GitLab、Bitbucket 和本地部署。
              在发布一次审查之前，你有四个集成契约要完成。
  UxDesigner: 企业买家在没有 SSO 的情况下甚至不会演示。你的登录
              页面需要一个"预约演示"按钮，而不是"注册"按钮。
              第一个用户不是开发者——而是采购团队。
  SoftwareDeveloper: $50/每个席位是一场向下竞争——GitHub Copilot 只需 $19。
              出售节省的工程时间，而不是席位。"这个工具在上个冲刺中
              发现了 42 个 bug"胜过一个按席位计费的发票。
  WebResearcher: 2025 年，三家竞争对手从按席位转向基于使用量的定价
              。CodeRabbit、Sourcery 和 Codium 都转向了
              按 PR 或按代码库计费，因为在企业对于审查代码而非编写代码的
              工具对席位计费方式提出异议后。

[检查点：在辩论开始前需要补充什么背景吗？]

第 2 轮 — 质疑：
  SystemArchitect: "WebResearcher 关于定价转向的数据改变了局面。
              如果我们转向基于使用量，计量基础设施将成为第一天
              架构，而非锦上添花。"
  UxDesigner: "SoftwareDeveloper 对价值主张的看法是对的，但采购
              仍然需要一个数字。基于使用量的定价并设置月度上限可兼顾
              两者——可预测的预算，诚实的定价。"
  SoftwareDeveloper: "SystemArchitect 对集成的担忧是真正的障碍。
              先从 GitHub 开始。做好一个集成胜过
              做四个做得差的。在 10 个团队验证后再碰 GitLab。"
  WebResearcher: "SoftwareDeveloper 的'GitHub 优先'与数据一致——73%
              的企业团队使用 GitHub。但 SystemArchitect 应该提醒：GitHub
              API 速率限制（每小时 5000 次）将成为超过
              200 名开发者的团队的瓶颈。"

第 3 轮 — 收敛：
  共识：从 GitHub 单一集成开始。基于使用量的定价（按 PR，月度上限）。
              发布前实现 SSO。出售成果，而不是席位。
  分歧：SystemArchitect 希望现在就建立集成抽象层
              （10 天）。SoftwareDeveloper 说 YAGNI——当 GitLab 是真实需求时再构建。
  建议：发布具有基于使用量定价和 SSO 的 GitHub 单一 MVP。
              当第二个集成有签署的 LOI 时再构建抽象层，
              而不是在此之前。定价模式比
              代码更重要——先验证它。
```

一个提示，四种视角。WebResearcher 用市场数据否定了定价模式。UxDesigner 发现了一个没人想到的采购障碍。SoftwareDeveloper 和 SystemArchitect 在抽象化时机上意见不合——而委员会用一个具体的决策规则解决了它。

---

产品委员会对需求和战略做同样的事情：

```
/ProductCouncil 我们正在推出一项支付 API——我们应该如何定价？

第 1 轮 — 初始评估：
  ProductManager: 按交易计费（0.5% + $0.10）将成本与价值对齐。
                  开发者只在赚钱时才付费。
  UxDesigner:     开发者讨厌意外账单。第一天就发布一个定价计算器。
                  在他们创建账户之前就显示"你每月 1 万笔交易 = $60"。
  SoftwareDeveloper: 实时用量跟踪的计量基础设施需要
                  三个月的工作。我们还没有。扁平分级
                  两周内就可以上线。
  DataAnalyst:    在 0.5% 费率下，超过 $200 的交易我们缺乏竞争力——
                  Stripe 是 2.9% 但包含支付通道。我们只是
                  API 层。应该便宜 10 倍或简单 10 倍。

第 2 轮 — 质疑：
  ProductManager: "DataAnalyst 的定价数据是一记警钟。我们不是在
                  与 Stripe 竞争——我们是在与'自己构建'竞争。
                  按照内部工程成本定价，而不是 Stripe。"
  DataAnalyst:    "SoftwareDeveloper 说得对，计量很昂贵。但扁平分级
                  在每月 5 万笔交易以上会让我们损失收入。
                  这正是为产品付费的细分市场。"
  SoftwareDeveloper: 现在发布扁平分级，当有付费客户资助时再增加计量。
                  过早计量毁了 Segment 的第一年——他们把跑道花在了计费上，
                  而不是产品上。
  UxDesigner:     "PM 的'按照内部成本定价'重新定义了一切。
                  落地页应该显示：'3 名工程师 x 2 个月 = 9 万美元。
                  或 $199/月。'这才是真正的对比。"

第 3 轮 — 收敛：
  建议：三个扁平分级（$0/99/499）启动。当流量证明计量投资合理时，
                  在 $499 以上增加基于使用量定价。
                  以自建 vs. 购买定位，而不是 Stripe。
```

## 试试看

用你自己的问题加入一个委员会：

```
/DebateCouncil [任何值得辩论的问题]
/DeveloperCouncil [要审查的代码、要评估的架构]
/ProductCouncil [要验证的需求、要规划的功能]
```

或者单独调用任何专家代理——不需要委员会：

```
Task: TheOpponent — "我们应该用 Rust 重写后端"
Task: WebResearcher — "分布式系统中限流的最佳实践"
Task: SecurityArchitect — "对我们的认证系统进行威胁建模"
```

## Codex 子代理

在 Codex 中，专家通过**显式子代理调用**使用。它们不会仅因为已安装就被自动选择。

- 使用直接调用风格：`Task: SoftwareDeveloper — [请求]`
- 当需要多代理辩论时使用委员会技能：`/DebateCouncil`、`/DeveloperCouncil`、`/ProductCouncil`、`/KnowledgeCouncil`
- 如果你没有要求专家/子代理，主会话会独立处理请求

## 辩论流程

```
/DebateCouncil [话题]  或  /DeveloperCouncil [任务]  或  /ProductCouncil [规格]
    │
    ▼
┌─────────────────────────────────────────┐
│  主持人: 解析任务，选择专家，           │
│  检测模式（检查点/自动/快速）          │
└─────────────────────────────────────────┘
    │
    ▼  第 1 轮：初始立场
┌──────────┬──────────┬──────────┬──────────┐
│ Agent A  │ Agent B  │ Agent C  │ Agent D  │  ← 并行
└────┬─────┴────┬─────┴────┬─────┴────┬────┘
     └──────────┴──────────┴──────────┘
                    │
    ▼  [检查点：用户输入]
                    │
    ▼  第 2 轮：质疑（携带第 1 轮记录）
┌──────────┬──────────┬──────────┬──────────┐
│ Agent A  │ Agent B  │ Agent C  │ Agent D  │  ← 并行
└────┬─────┴────┬─────┴────┬─────┴────┬────┘
     └──────────┴──────────┴──────────┘
                    │
    ▼  第 3 轮：收敛（携带完整记录）
┌──────────┬──────────┬──────────┬──────────┐
│ Agent A  │ Agent B  │ Agent C  │ Agent D  │  ← 并行
└────┬─────┴────┬─────┴────┬─────┴────┬────┘
     └──────────┴──────────┴──────────┘
                    │
                    ▼
         ┌─────────────────────┐
         │  主持人: 综合       │
         │  裁决 + 行动建议    │
         └─────────────────────┘
```

## 代理

| Agent | Model | Councils | Use for |
|-------|-------|----------|---------|
| **SoftwareDeveloper** | fast | dev, debate | 实现质量、代码模式、正确性 |
| **DatabaseEngineer** | fast | dev | 架构设计、查询性能、迁移 |
| **DevOpsEngineer** | fast | dev | CI/CD、部署、监控、可靠性 |
| **DocumentationWriter** | fast | dev, knowledge | README 质量、API 文档、开发者体验 |
| **QaTester** | fast | dev | 测试策略、覆盖率、边缘情况、回归 |
| **SecurityArchitect** | strong | dev | 威胁建模、安全策略、架构风险 |
| **SystemArchitect** | fast | debate, knowledge | 系统设计、边界、可扩展性、权衡 |
| **UxDesigner** | fast | debate, product | UX、用户需求、可访问性、交互设计 |
| **ProductManager** | fast | product | 需求清晰度、路线图对齐、市场契合 |
| **DataAnalyst** | fast | product | 成功指标、KPI、度量、业务影响 |
| **TheOpponent** | strong | standalone | 魔鬼代言人、对想法和决策进行压力测试 |
| **WebResearcher** | fast | debate, knowledge | 深度 Web 研究、多查询综合、引用 |
| **ForensicAgent** | strong | standalone | PII 和秘密检测取证专家 |
| **TalentAcquisition** | fast | hiring | 招聘策略、JD 设计、候选人漏斗 |
| **HiringManager** | fast | hiring | 角色定义、面试评分标准、招聘决策 |
| **CompensationAnalyst** | fast | hiring | 薪酬基准、股权范围 |
| **ExecutiveAdvisor** | strong | hiring | 战略招聘、领导角色 |
| **CzechLawAdvisor** | strong | hiring | 捷克劳动法和雇佣合规 |
| **IndustryExpert** | fast | hiring | 行业特定的招聘规范 |

每个代理也可通过 Task 工具独立工作。TheOpponent 和 WebResearcher 可作为可选附加项加入任何委员会。

## 安装

forge-council 以 Claude Code 插件和 forge-cli 模块的形式发布。没有编译代码——只有 Markdown。

```bash
git clone https://github.com/BenHPM/forge-council.git
cd forge-council
make install            # forge install — 工作区部署
forge install --target ~ # 用户范围部署（替代方案）
```

委员会并行模式需要在 `~/.claude/settings.json` 中设置 `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1`：

```json
{
    "env": {
        "CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS": "1"
    }
}
```

如果没有设置该标志，委员会将退回到顺序子代理调用——相同的专家，相同的辩论，只是更慢。独立代理无需任何标志即可工作。

## 技能

| 技能 | 用途 |
|-------|---------|
| `/DebateCouncil` | 跨领域 3 轮辩论，参与者：SystemArchitect、UxDesigner、SoftwareDeveloper、WebResearcher |
| `/DeveloperCouncil` | 代码审查、架构、调试，最多 6 名开发专家 |
| `/ProductCouncil` | 需求审查、功能规划、战略，参与者：PM、UxDesigner、SoftwareDeveloper、DataAnalyst |
| `/KnowledgeCouncil` | 知识架构和记忆生命周期决策，参与者：DocumentationWriter、SystemArchitect、WebResearcher |
| `/HiringCouncil` | 职位描述、角色设计、薪酬、招聘策略 |

### 辩论模式

| 模式 | 触发方式 | 行为 |
|------|----------|------|
| checkpoint | _(默认)_ | 第 1 轮后暂停以获取用户输入 |
| autonomous | "fast"、"autonomous" | 全部 3 轮无中断 |
| interactive | "step by step" | 每轮后暂停 |
| quick | "quick check" | 仅第 1 轮 + 主持人综合 |

## 配置

零配置。`defaults.yaml` 定义了代理名册和每个代理的工具/模型分配。可在 `config.yaml` 中覆盖（已加入 gitignore）：

| 配置项 | 控制内容 |
|---------|----------|
| `agents.<Name>.model` | 命名代理的模型层（`haiku`、`fable`、`sonnet` 或 `opus`） |
| `agents.<Name>.tools` | 命名代理的工具允许列表 |
| `agents.<Name>.skills` | 命名代理可用的技能 |
| `providers.<provider>.models.{haiku,fable,sonnet,opus}` | 提供者特定的模型层映射 |

### 提供者特定模型

`defaults.yaml` 在 `providers.<provider>.models.{haiku,fable,sonnet,opus}` 下列出每个提供者的模型层：

```yaml
providers:
    claude:
        models:
            haiku: [claude-haiku-4-5]
            fable: [claude-fable-5]
            sonnet: [claude-sonnet-4-6]
            opus: [claude-opus-4-8]
    gemini:
        models:
            haiku: [gemini-2.0-flash]
            sonnet: [gemini-2.5-pro]
```

`forge install` 根据代理的 `model:` 字段为每个提供者选择正确的层。

### 专家代理覆盖

使用 `config.yaml` 在不编辑代理 Markdown 的情况下覆盖每个代理的设置：

```yaml
agents:
    SoftwareDeveloper:
        model: strong
        tools: Read, Grep, Glob, Bash, Write, Edit
```

更改覆盖后，运行 `make install` 并重启你的会话。

## 架构

专家代理、委员会技能和始终加载的规则。部署由外部 `forge` CLI 处理。

```
agents/
  SoftwareDeveloper.md         # 实现质量、代码模式
  SystemArchitect.md           # 系统设计、边界、可扩展性
  DataAnalyst.md               # 指标、KPI、业务影响
  DatabaseEngineer.md          # 架构设计、查询性能
  UxDesigner.md                # UX、用户需求、可访问性
  DevOpsEngineer.md            # CI/CD、部署、监控
  DocumentationWriter.md       # README 质量、API 文档、开发者体验
  TheOpponent.md               # 魔鬼代言人、批判性分析
  ProductManager.md            # 需求、路线图、市场契合
  WebResearcher.md             # Web 研究、多查询综合
  ForensicAgent.md             # PII 和秘密检测取证专家
  SecurityArchitect.md         # 威胁建模、安全策略
  QaTester.md                  # 测试策略、覆盖率、边缘情况
  TalentAcquisition.md         # 招聘策略、JD 设计、候选人漏斗
  HiringManager.md             # 角色定义、面试评分标准
  CompensationAnalyst.md       # 薪酬基准、股权范围
  ExecutiveAdvisor.md          # 战略招聘、领导角色
  CzechLawAdvisor.md           # 捷克劳动法和雇佣合规
  IndustryExpert.md            # 行业特定的招聘规范
skills/
  DebateCouncil/               # 通用 3 轮辩论
  DeveloperCouncil/            # 开发者委员会编排
  KnowledgeCouncil/            # 知识架构和记忆生命周期
  ProductCouncil/              # 产品委员会编排
  HiringCouncil/               # 招聘委员会编排
rules/
  AgentTeams.md                # TeamCreate / TeamDelete 网关 + 拆除协议
  LearningCapture.md           # 拆除后学习提取
defaults.yaml                  # 代理名册、工具分配、提供者模型层
module.yaml                    # 模块元数据
```

每个代理文件在 frontmatter 中包含 `name`、`description`、`version`，以及结构化的正文：Role、Expertise、Instructions、Output Format、Constraints。部署配置（模型、工具）位于 `defaults.yaml` 中。`forge` CLI 将三个工件目录组装到 `build/` 中，并将其部署到提供者目录。
