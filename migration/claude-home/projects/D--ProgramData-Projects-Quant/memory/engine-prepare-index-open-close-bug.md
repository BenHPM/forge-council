---
name: engine-prepare-index-open-close-bug
description: B2手工金标准抓到的引擎语义bug--_prepare_index按列序取open而非close，净值/止损/跟踪止损全用开盘价
metadata: 
  node_type: memory
  type: project
  originSessionId: eac0e114-9be0-430f-a3af-2722aa86b483
  modified: 2026-08-07T11:27:37.342Z
---

2026-08-07 B2 手工金标准（test_regression_engine_manual_golden.py）抓到的引擎核心语义 bug。

**根因**：`etf_quant/backtest/engine.py` `_prepare_index` 原代码 `d, c = tup[0], tup[1]  # date, close`，但 `df.itertuples()` 按列序返回，DataFrame 列序为 `date, open, high, low, close, volume`，故 `tup[1]` 实为 **open** 而非注释声称的 close。

**影响范围**：`price_index` 被 5 处消费--portfolio_value/price_map（净值+止损止盈+跟踪止损判定）、`_calc_holdings_value`（净值记录）、`calc_vol_factor_from_index`（vol_adjust 波动率）、`_sync_peaks`（跟踪止损 peak）。全部用 open 而非 close，偏离"净值=现金+Σ持仓×当日close"文档语义。

**为何潜伏**：
1. flat OHLC 测试夹具（o==h==l==c）让 open==close，`is_tradable` 还把 flat OHLC 判为停牌，B4 快照用非 flat OHLC 但 open≈close 偏差小，肉眼难察；
2. ledger（[[d3-engine-correctness-review]] B1）和引擎**共用同一个 price_index**，自洽 -> reconcile 零违规，抓不到；
3. B4 快照（engine_golden_trades.json）本身是 bug 行为的快照，"漂移检测"把 bug 当基准 -> 抓不到；
4. 只有**独立于引擎实现**的手工推导（B2 用纯财务公式算 equity=close 语义）才能暴露。

**发现信号**：S1 场景 equity 差恰好 62 元 = 6200 股 × 0.01（_flat_close 的 spread），反推引擎用 open=3.99 而非 close=4.00。

**修复**：`d, c = tup.date, tup.close`（列名定位，不依赖列序，杜绝同类错位）。B4 快照重新生成为 close 语义（S1 止盈 D5->D4、S2 DD_REDUCE 10900->10000，旧快照备份 bak-open-semantics.json）。

**V1 影响**：~71%/5.28/5.37% -> **~74.2%/5.79/4.31%**（close 触发风控更精准，回撤反降）。

**方法论教训**（核心价值）：快照金标准（B4）抓"重构漂移"，独立推导金标准（B2）抓"语义偏离"--两者互补不可替代。B2 是合并计划缺口"6-8 合成场景金标准夹具（手工计算 equity 哈希）"的落地，计划警告"绝不能从当前引擎抽取期望值（会固化 bug）"本 bug 即印证：B4 快照正是"从当前（有 bug）引擎抽取"的期望，固化了 open 语义。同类列索引 bug 见 [[kline-amount-bug-20260802]]（save_kline 列序错位致 amount 误存为代码）。当前基准数字见 [[best-config]]。
