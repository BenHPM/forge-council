---
name: forgecouncil-execution-reliability-dimension
description: Quant项目反馈：新增执行可靠性评审维度+触发词+盲区检测（已修正泛化问题）
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 8ee59a1e-60f0-4d01-b3f6-7238168cb9e7
  modified: 2026-07-31T12:52:03.111Z
---

Quant 项目多次重构评审发现系统性盲区：策略/因子/回测/风险维度都有覆盖，但"执行/运维可靠性"维度完全缺失。AI驱动的cron任务链（cc-connect → Claude Code → shell → Python）与传统脚本cron有本质区别，需要独立评审视角。

**Why:** 策略评审讨论了一下午因子alpha、回测偏差、模型参数，但没人问"信号生成后谁保证它被执行了"。这是典型的维度盲区——策略正确≠执行正确。

**How to apply:**
1. `roles_data.yaml` 新增 `execution_reliability` 维度（SystemArchitect, SoftwareDeveloper, DevOpsEngineer, TheOpponent）
2. DevOpsEngineer prompt 新增第5项"Execution Reliability"检查（幂等性、可重放、静默级联风险）+ 新增输出段
3. SystemArchitect prompt 新增第6项"Execution Chain Integrity"检查
4. `members.py` auto_select_roster 新增 cron/idempoten/scheduled task 关键词策略（NOT audit/reliability——太宽泛会误触发）
5. `members.py` categorize_topic 新增 reliability 分类（收窄关键词，去掉 trigger/audit/fault/retry）
6. `engine.py` META_REVIEW_PROMPT 新增 execution_gap 信号类型 + 通用维度盲区检查指令（非硬编码特定维度）
7. `engine.py` _detect_signals_intra_session 新增 execution_gap 信号检测（仅对 cron/scheduled task 等精确关键词触发）
8. `models.py` BlindSpotSignal signal_type 新增 execution_gap
9. SKILL.md/CLAUDE.md 触发词增加可靠性导向条目（收窄，去掉 audit/稳定 等宽泛词）

**泛化修正（第二轮审计后）：**
- 去掉 DevOpsEngineer prompt 中 Quant 特定的 "(scheduler → message channel → AI agent → shell → Python)" 架构链示例
- 去掉 "AI-agent vs human-script stability gap"——这是 Quant 特有问题
- 去掉 META_REVIEW_PROMPT 中硬编码的 "Critical: Execution Reliability Blind Spot Check" 无条件检查，改为通用的 "Dimension-Specific Blind Spot Check"
- 去掉 auto_select_roster 中 audit/reliability 策略（"audit log format"/"data reliability" 会误触发）
- 收窄 _detect_signals_intra_session 关键词（"run"/"execute"/"signal"/"agent" 太宽泛，"run the migration" 会误报）
- execution_reliability 维度描述聚焦于真正独特的内容：幂等性、可重放性、静默级联——audit trail/故障传播已被 observability/risk_assessment 覆盖

**ForgeCouncil 内部不需要为此封装 API/CLI**——这是评审维度不是执行任务，现有 CLI（discuss/dimension-add/dimensions --signals）已足够。

[[forge-council-design-review-2026-07]] — 原始设计评审发现维度覆盖不足
[[forge-council-usage-audit-2026-07]] — Quant是唯一有真实使用的项目
