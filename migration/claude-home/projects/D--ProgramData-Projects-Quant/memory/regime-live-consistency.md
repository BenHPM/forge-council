---
name: regime-live-consistency
description: 实盘detect()与回测detect_at_date_batch不一致bug（3参classify缺维度），已修复，一致率68.9%→80.5%
metadata: 
  node_type: memory
  type: project
  modified: 2026-08-02T13:58:16.976Z
  originSessionId: f5b80f41-c3a6-4e7c-b34d-260f5a99b259
---

# regime 实盘一致性 bug（2026-08-02 发现并修复）

## 问题
回测用 `detect_at_date_batch`（5参 _classify + commodity/dispersion/gv 仓位调整）。
实盘 `paper_trade.py:654` / `orchestrator.py:533` / `portfolio/dynamic.py:114` 用
`MarketRegimeDetector().detect()` 的 **TDX 实盘分支**：3参 _classify + 缺这些调整。

3参 _classify 传 dispersion=0,gv=0 → bull 分支 `dispersion<5 and |gv|<5` 恒真 → **bull 永远判 weak_bull**；
bear 分支 `dispersion>5` 恒假 → **structural_bear 永不出现**。P1/P4 细分 regime 加入后实盘分支未同步。

## 量化（843 交易日，experiments/results/regime_live_consistency.json）
- 状态一致率仅 **68.92%**；单日仓位差>1% 占 38.67%
- 回测 bull 91 天 → 实盘 90 判 weak_bull（**牛市仓位 0.9→0.6，低估 1/3**）
- 回测 bear 78 天 → 实盘 23 判 sideways（0.4→0.7，反而更激进）
- 仓位均值 0.62 vs 0.605（方向性偏差相互抵消，掩盖单日差异）

## 修复（etf_quant/regime.py detect() 实盘分支，已提交）
对齐 detect_at_date：补算 dispersion/positive_ratio/growth_vs_value/style_bias/suggested_top_n/market_type，
5参 _classify，position_pct 加回 commodity/dispersion/gv 调整。向后兼容（只加字段）。

## 修复后验证
- detect()（TDX）vs detect_at_date（DB）今日状态一致（volatile_panic/0.30/top_n=2）
- 抽样169天 batch vs detect_at_date：一致率 **80.5%**（残余来自数据窗口：
  batch 全量2018-2026算 vol 百分位 vs detect_at_date 400天窗口，方法论选择非逻辑bug）

## Why: 实盘与回测判定不一致会使模拟盘验证无效（此前牛市按0.6操作 vs 回测0.9假设）
## How to apply: 改动 detect()/detect_at_date(_batch) 任何维度时，检查三个分支（TDX实盘/DB点/批量内存）
是否同步；判断实盘一致性用 experiments/regime_live_consistency.py + 修复后 postfix json。
相关：[[best-config]]、[[conditional-sharpe-postfix]]、[[regime-vol-warning-falsified]]
