---
name: trading-methods-council
description: 交易方式空间勘探 5 路跨模型讨论（2026-08-13）：对照D/两步闸门/2×2份额设计方法论增量 + P0/P1/P2 综合候选清单
metadata: 
  node_type: memory
  type: project
  originSessionId: 72874e3f-a0ef-4b26-b469-63ac8b443a70
  modified: 2026-08-13T14:02:33.092Z
---

# 交易方式空间勘探（2026-08-13 完成，5 路跨模型讨论）

**触发**：用户问"除缠论外还有哪些交易方式对项目有价值"，cc-switch 映射 5 档模型（opus/fable/sonnet/haiku/subagent）。

**运行实况**：forge-council `-t` 参数 bug（全路跑同一批角色默认 tier）已修复（engine.py build_session 尊重 default_tier）。OpenCode Go 上游故障（kimi-k3 超时/grok-4.5 503/gpt-5.6-luna 403），sonnet/haiku/fable 改走火山CodingPlan 直连（FORGE_COUNCIL_PROXY_URL + FORGE_COUNCIL_MODEL_* 覆盖）。**实际 4 个独特模型**：deepseek-v4-flash×2（opus/fable）、kimi-k2.7-code（sonnet）、doubao-seed-2.1-turbo（haiku）、qwen3.8-max（subagent）。报告 `experiments/trading_methods_{opus,fable,sonnet,haiku,subagent,synthesis}.md`。

**核心方法论增量**（本轮真正的资产）：
- **对照D（subagent）**：候选限定"当时无缠论B1/B2/S1信号±3日"子集，与同跌幅随机比 → 直接测与缠论正交的残差 alpha；重叠率>60% 判同源
- **两步闸门（fable）**：① 候选对缠论状态向量回归 R²>0.3 击杀，不进回测 ② 预注册条件回测（现系统残差上 overlay，FDR）
- **2×2 份额事件设计（subagent）**：{跌幅大/小}×{份额 z 极值/非极值}，交互项=份额独立信息，交互≈0 即证伪
- **实现质量 vs 机制类（fable Opp）**：缠论择时有效/轮动巨亏 → 有效的可能不是"反转机制类"而是"状态机纪律+固定仓位+等权底仓"这一实现；勘探前先问"缠论成功中哪些实现质量维度可泛化"

**综合 P0/P1/P2**：
- **P0-0 执行层（零新 alpha，立即做）**：现金 carry（逆回购/货基，+0.4~1.5%/年）+ 买入端 maker（min30 低吸，D 轨对称物）
- **P0-1 基建先行**：缠论信号事件日志 + 正交性筛查器（两步闸门/对照D），opus 估 2~3 人日
- **P0-2 候选**：①份额极端反转（etf_share_change 71.8万行，2×2设计）②量能/换手率极值（amount TDX 真实值2015起）③量价背离（仅当重叠率<50%）
- **P1**：融资余额极值 gate（margin_market 3972行）、IOPV折溢价（需积累≥2年）、春节效应（343指数全池）、相关性崩溃风险信号、周线缠论（n=57原型补对照）
- **P2（预期换皮/需新数据）**：RSI/布林/缺口（诊断性确认缠论换皮）、北向（2024后不可构造）、估值分位（需CSIndex估值源）

**关键约束**：不新增第四层（只作信号源/条件变量）；第一波≤5候选预注册+FDR+决策日志；工程总量约5人日零新增数据源（全在 market.db）。

**Why**: 用户在缠论择时落地后继续勘探交易方式空间，本讨论确立"先建证伪闸门再测候选"的勘探纪律，防止重复数据挖掘。
**How to apply**: 任何新交易方式候选先过正交性筛查（对照D/两步闸门），确认与缠论正交的残差 alpha 后再投入回测；执行/现金层增益不占勘探预算可直接做。关联 [[chanlun-signal-research]] [[experiments-index]] [[ai-industry-council-synthesis]]。
