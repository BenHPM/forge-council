---
name: data-source-wiring-20260818
description: 2026-08-18 数据源接线轮：TURN_*/PREMIUM_* 因子从死代码变真实 + paper_trade 信号执行细化（executed 标记 + --side）
metadata:
  node_type: memory
  type: project
  originSessionId: daa6bf06-7f72-482a-8a6b-9e06e87f9e82
  modified: 2026-08-18T00:00:00.000Z
---

# 数据源接线轮（2026-08-18）

> 承接 [[tech-debt-round-20260817]] 遗留 1/2。遗留 2 排查后发现**不是"忘了接线"而是上游无数据**，逐一修根因。全量 222 passed。

## 遗留 2：TURN_*/PREMIUM_* 数据源接线（因子从死代码变真实）

**根因排查**（三个独立数据源问题）：
1. **ETF/指数 turn 全 NULL**（765 万行中 ETF 类 0 行有值）——上游无字段：BaoStock 官方 turn 仅近 150 天（2026-01 起）、东财 push2his ETF 段当前网络被断、腾讯 K 线无 turn。
2. **快照 iopv 全 0**（9.8 万行）——paper_trade 盘后误用 `fetch_stock_realtime`（个股字段无 iopv）而非 `fetch_realtime`（ETF 字段含 iopv）。
3. **premium_pct 字段索引错位**——腾讯 v= 接口 parts[79] 是成交量/总股本类（13.x），parts[77] 才是溢价率%((现价-IOPV)/IOPV)。原 79 索引导致快照 premium_pct 恒异常大值。

**接线方案**：
- **turn = 成交额/规模近似**（`_attach_turn_from_scale`，loader 返回前统一补列）：全历史可用、零新依赖。规模取 etf_fund_meta 最新值（时点近似）——**TURN_RATIO/TURN_MOM 分子分母含同一规模 → 常数抵消，规模时点误差不影响**；TURN_MA5 为「当前规模口径成交活跃度」截面可比。实测 220 只全带列，159915=7.7%（活跃合理）。
- **iopv = 快照积累 + 管线参数**：修 paper_trade 快照源（fetch_realtime）→ 真实 IOPV 开始入库（365 天保留）；新增 `flow.load_historical_iopv`（过滤 iopv<=0、窗口<20 天丢弃、同日去重）；`compute_etf_rotation_factors` 加 `iopv_df` 参数（index=date 的 Series dict），**指纹纳入 iopv 内容+截止日**（规范 8 同类，缓存不串用）。
- **premium_discount 需要 close**：combined 无 close 列 → per-ETF 阶段把 close 带进 factors，etf_specific 算完**删中间列**（close/turn/iopv 不进特征集）。
- **实盘接线**：paper_trade cmd_signal 通过 `_load_paper_iopv` 读快照历史传参，PREMIUM_* 实盘生效。回测早期无 iopv 历史（数据窗限制），TURN_* 全历史生效。

**影响**：loader 返回的 etf_data 现在带 turn 列 → 回测特征集新增 TURN_*（IC 过滤评估，无 alpha 自动滤除）。回测数字可能微变（结构性牛策略不依赖因子，无碍）。

## 遗留 1：paper_trade 信号执行细化

- **根因**：`cmd_fill` 按 (code, date) 裸匹配信号不看已执行 → 同 code 同天加仓 BUY 后，残留 BUY 信号劫持后续 SELL（300→450）。
- **修复**：`_find_matchable_signal` 统一跳过 `executed=True` 信号（当天+跨天双分支）；fill 落盘时消费信号（标记 executed 持久化）；新增 `--side BUY|SELL` 显式参数（连续手动操作时绕过信号方向匹配，仅当方向与信号一致才消费信号）。
- **测试**：`test_signal_consumed_and_explicit_side`（4 场景）+ 原 workaround「卖前清 signals」删除，直接验证修复。

## 相关

- [[tech-debt-round-20260817]]（本轮来源，遗留 3 项处理掉 2 项）
- 剩余遗留：daily_report 漏跑检测无假日历（待决策）
