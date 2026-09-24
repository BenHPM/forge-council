---
name: raps-review-20260802
description: RAPS(网格+轮动融合)多专家评审结论 - 当前实现有硬伤不建议原样合并，DataAnalyst待定
metadata: 
  node_type: memory
  type: project
  originSessionId: 942a1bf1-ddae-4088-a00b-deab14767574
  modified: 2026-08-02T05:02:19.963Z
---

# RAPS 方案多专家评审（2026-08-02）

## 背景
用户问"不同行情采用不同策略"是否值得做。RAPS（Regime-Adaptive Position Shield）构想：把网格仓位逻辑融合进 ETF 轮动信号，绕过 regime 识别滞后。**实现已在工作区**（run_backtest.py:164-179参数 + 796-828缓存 + 1096-1142权重计算，~70行，未提交）。

## 四方评审（DataAnalyst 待定）

### 共识（3/3一致）
1. 当前 RAPS 实现有硬伤，不该原样合并
2. 数据基础已变：amount bug 修复后 ETF 池 18->217只，历史3.23%回撤不可复现
3. "网格"名不副实：只在15天调仓日跑（非逐日），只作用于新买入、不调持仓

### 分歧
| 议题 | TheOpponent | SystemArchitect | SoftwareDeveloper |
|------|-------------|-----------------|-------------------|
| 是否做 | 不做（止损）| 方向对，重做 | 能做，修2缺陷 |
| 路径 | - | (b)独立PositionSizer | (a)保留当前位置 |
| 网格vs ts5% | 直接矛盾 | MA20漂移致深套 | 数据边界干净 |

### 各家最致命一击
- **TheOpponent**：conditional_sharpe.json 时间戳2026-07-16是bug前数据（full_period max_drawdown=-6.49%），bear仅16天/volatile_panic仅2天，"熊市sharpe11.85"是偶然非规律
- **SystemArchitect**：RAPS嵌在15天调仓循环里，"实时响应绕过regime滞后"在代码层面不成立；MA20基准随趋势漂移致深套
- **SoftwareDeveloper**：实盘etf_quant/signals/structured.py:246未同步，回测有效≠实盘有效；max_single_pct满仓再分配会抹平RAPS高侧非对称性

### 交叉验证发现
conditional_sharpe.json 的 full_period.max_drawdown=-6.49%，但 memory best-config 记-8.76%。两数对不上，说明**memory数据本身可能不可靠**，不止"不可复现"。待DataAnalyst核实。

## RAPS 已有代码处置
工作区有~70行未提交。等DataAnalyst回来后定：回退/重构/保留。

## 待DataAnalyst回答的关键问题
1. conditional_sharpe"回撤来自regime转换期"结论是否可靠（样本量：843天，volatile仅21天bear仅18天）
2. 18只->217只后，哪些历史结论（因子有效性、风控组合）需要重新验证
3. 是否应先在新数据重建基线，再谈策略融合

## Why
记录评审过程，避免重复讨论。RAPS 是"不同行情不同策略"的首次尝试，评审暴露的问题有普遍参考价值。
## How to apply
后续讨论策略融合时先读此文件。DataAnalyst结论回来后更新此文件。
