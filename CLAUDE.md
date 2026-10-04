# ForgeCouncil — 架构治理中心

## 定位
ForgeCouncil 是一个多模型技术决策讨论平台。通过 4 个不同的 Claude 模型并行讨论，综合出技术决策建议。

**统一入口**：所有项目通过 `/council` skill 或 `forge-council discuss` 触发讨论。
数据自动按项目隔离存储在 `~/.forge-council/projects/<项目名>/` 目录，无需手动配置。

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
```

## 可用角色
SystemArchitect, SoftwareDeveloper, SecurityArchitect, TheOpponent, DevOpsEngineer, ProductManager, WebResearcher, QaTester, UxDesigner, DatabaseEngineer, DataAnalyst

## 项目结构
```
forge_council/    核心引擎（Python 包）
  engine.py       多模型并行讨论 + 3轮收敛 + 综合裁决 + 元评审自检
  models.py       数据模型（含 MetaReview, DimensionCoverage, BlindSpotSignal）
  cli.py           CLI 入口（含 dimensions/dimension-add 命令）
  store.py        持久化层（SQLite + Markdown，含 meta_reviews 表）
  config.py       配置加载
  data_dir.py     集中式数据目录解析（按项目自动隔离）
  memory.py       角色经验存储（L1）
  evolution.py    L3 角色进化（只追加：视角加句、提示框架插在 {perspective} 前）
  growth_sync.py  成长基线同步（growth/ 的并集导出与吸收）
  roles.py        角色定义 + 维度注册表（从 roles_data.yaml 加载）
  roles_data.yaml 角色数据规范源 + REVIEW_DIMENSIONS 维度注册表
growth/           成长基线（随产品发布的 L1+L3 文本，见 docs/growth-baseline.md）
skills/council/   Claude Code skill（/council 命令）
agents/          专家角色 Markdown 定义
scripts/         迁移与部署脚本（link-skills.ps1 / backup-data.ps1，见 docs/deployment.md）
defaults.yaml    标准成员名单 + 工具/模型分配
```

## 技术栈
Python 3.10+, Anthropic SDK (async), Pydantic v2, Click, Rich, SQLite, PyYAML

## API 代理
通过 cc-switch 本地代理 http://127.0.0.1:15721 调用 Claude 模型。

**模型映射**：通过 cc-switch 时，ForgeCouncil 自动发送裸 tier 名（`haiku`/`fable`/`sonnet`/`opus`），由 cc-switch 按用户订阅的 `ANTHROPIC_DEFAULT_*_MODEL` 映射到实际模型。不硬编码 Claude 版本 ID（`claude-fable-5` 不是真实模型名，cc-switch 不认识它属于 fable tier，会直接透传给 provider 导致 404）。用 `forge-council config --alias-mode full_id` 可切回完整 ID 模式。约定见 `docs/model-call-conventions.md`。

## 跨项目集成

本项目旗下的 7 个 skill 被以下项目集成：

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

### 数据隔离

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
