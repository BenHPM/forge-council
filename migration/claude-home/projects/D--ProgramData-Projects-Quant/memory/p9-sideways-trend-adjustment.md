---
name: p9-sideways-trend-adjustment
description: P9实验 - sideways状态按trend_score方向调仓位（已评估：恢复条件未触发，保持暂存）
metadata: 
  node_type: memory
  type: project
  originSessionId: 942a1bf1-ddae-4088-a00b-deab14767574
  modified: 2026-08-03T08:11:48.748Z
---

# P9: sideways 趋势方向仓位调节（未验证实验）

## 状态
- 代码写于 2026-08-01 前后会话，**未提交、未回测验证**
- 多专家评审 RAPS 时发现此遗留改动，2026-08-02 随 RAPS 一起从工作区回退
- 代码可通过 git stash 或重写恢复
- **2026-08-03 已评估：恢复条件未触发，保持暂存**（详见"何时考虑恢复"）。代码保全于 commit `314c670`（regime.py +68 行，含 `_sideways_trend_adjustment`）

## 问题背景
2023-08~12 持续下跌期，trend_score=-0.585（明确偏熊），但 regime composite=-0.251
（在 -0.3~0.3 区间内），被判定为 sideways（仓位 0.70）。导致 126 天 -19% 最大回撤，
仓位始终偏高。

## 方案
sideways 状态下，根据 trend_score 细分仓位（非 sideways 状态返回 0）：
- trend > 0.2 -> +0.10（偏牛震荡，加仓）
- trend < -0.5 -> -0.30（强熊震荡，减仓 0.70->0.40）
- trend < -0.3 -> -0.20（偏熊震荡，减仓 0.70->0.50）
- -0.3 <= trend <= 0.2 -> 0.00（中性震荡，保持默认）

阈值常量（MarketRegimeDetector 类属性）：
```
SIDEWAYS_TREND_POS_THRESHOLD = 0.2
SIDEWAYS_TREND_NEG_THRESHOLD = -0.3
SIDEWAYS_TREND_STRONG_NEG = -0.5
SIDEWAYS_TREND_POS_ADJ = 0.10
SIDEWAYS_TREND_NEG_ADJ = -0.10
SIDEWAYS_TREND_STRONG_NEG_ADJ = -0.15
```

方法 `_sideways_trend_adjustment(state, trend_score)` 在 4 处 position_pct 计算中
叠加 sideways_adj（detect / detect_at_date / 实盘 / batch 模式）。

## 为何未验证就回退
1. 多专家评审 [[raps-review-20260802]] 指出数据基础已变（amount bug 修复，ETF 18->217），
   历史回测结论不可复现，需先重建基线
2. P9 改动 regime 仓位计算，若保留会污染基线重建（基线应纯 P8 = commit 06589fc）
3. P9 针对的 -19% 回撤是 bug 前 18 只 ETF 数据，修复后该回撤是否仍存在未知

## 何时考虑恢复
> **2026-08-03 判定：条件未触发，保持暂存，不恢复。**
> 孤儿bug修复后（[[engine-orphan-share-bug]]）V1 基线真实 77.94%/5.49/4.14%，全期真实最大回撤仅 **4.14%**（<10%）。且 [[regime-live-consistency]] 证实真实回撤全部集中在 2026-03~04 震荡段，P9 针对的 2023-08~12 持续下跌期 **-19% 回撤正是孤儿bug幻影的一部分**——修复后该时期不再有显著回撤，P9 的前提（sideways 期仓位过高致深回撤）在真实数据上不成立。

若未来某轮调优后 sideways 期回撤重新 >10%，再按以下流程恢复验证：
1. 从 commit `314c670` 恢复 regime.py 改动（`git show 314c670 -- etf_quant/regime.py`，含 `_sideways_trend_adjustment` 方法与 6 个阈值常量）
2. 在 217 只新数据上重跑，对比 P8 基线的 sideways 期回撤
3. 检查 trend_score 阈值是否需要重新校准（新数据下分布可能不同）
4. 注意 P9 与 RAPS 不同：P9 是 regime 内部细化（不涉及网格/ts 冲突），风险较低

## Why
记录未验证实验，避免代码丢失，同时不污染基线重建。
## How to apply
基线重建期间不启用 P9。阶段1完成后按"何时考虑恢复"判断。
