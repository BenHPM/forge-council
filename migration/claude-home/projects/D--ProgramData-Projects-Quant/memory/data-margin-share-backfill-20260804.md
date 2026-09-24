---
name: data-margin-share-backfill-20260804
description: margin_market 与 etf_share_change 两个数据缺口补齐——金十CDN全历史融资融券 + 沪深交易所官方ETF份额回填
metadata: 
  node_type: memory
  type: project
  modified: 2026-08-04T23:26:47.858Z
  originSessionId: 6f214d17-1750-447d-aec5-dc1c21e7cbad
---

# margin_market 融资融券 + etf_share_change 份额 数据缺口补齐（2026-08-04）

> [[data-amount-gap-exploration]] 全维度盘点中两个缺口（margin 仅17行、份额仅1个月）已彻底解决。
> 两个因子（margin/share）均**未接线**到因子管线（`factors/market_factors.py` 只有 docstring 示例），
> 数据补齐是数据层完整性，不回测基线。

## margin_market（融资融券市场汇总）

- **源**：金十数据 CDN（`cdn.jin10.com/data_center/reports/fs_1.json`=沪, `fs_2.json`=深），
  2010-03 至今全历史一次性返回，与 AKShare `macro_china_market_margin_sh/sz` 同源。
  东财 `RPTA_WEB_RZRQ_LSHJ`（市场汇总）与 `RPTA_WEB_RZRQ_GGMX`（个股明细）2026-08 已下线
  （"报表配置不存在"）；深交所官网本机不可达（curl HTTP 000）。
- **重建**：tools/backfill_margin_market.py，SH 主表 + SZ 按日对齐 ffill →
  `rzye_total=(sh+sz)/1e8`（元→亿）、`rzjme_total=rzye_total.diff()`（融资余额日差近似净买入）。
- **结果**：3965 行（2010-03 至今）。**存量 17 行 rzye_total 与真实值差 9~11 倍（字段/单位 bug）已纠正**。
- **fetch 源修复**：`etf_quant/data/margin.py` `fetch_margin_market()` 从 LSHJ 改为金十 CDN，
  新增 `_fetch_margin_market_jin10()`；`_fetch_margin_market_from_detail` 保留为降级（不再调用）。

## etf_share_change（ETF 份额变动）

- **源**：上交所 `fund_etf_scale_sse(date)`（沪市按日，2016 起，~0.5s/次）+ 深交所
  `fund_scale_daily_szse(start,end)`（深市日期范围，2018 起，单次上限 ~65535 行 → 按季度段）。
  **两接口返回官方权威份额**（口径已用 2018 真实值验证：510300 2018=49.5亿份/2019=94.6亿/2021=113.4亿 全部吻合）。
- **东财 push2 f62**（原 fetch_etf_share_change 用）是实时预估，与官方口径有 1-2 天时差
  （实测 7-31 官方-1710万份 vs push2+3.26亿份方向相反）→ 回填统一为官方口径。
- **回填**：tools/backfill_share_change_sse.py，沪市逐日拉（2082 次，断点续传 JSON 缓存）+ 深市按季度。
  相邻交易日份额差 = share_change（份→万份）。已有 push2 行 UPDATE 保留 price/change_pct，新行 INSERT。
- **结果**：**717,806 行（2018-01-03 ~ 2026-08-03），1708 只 ETF，2082 交易日**。
  510300 累计 +224亿份 vs 实际规模 49.5→270.6亿（+221亿）吻合。`|变动|>50亿份` 37 条为真实机构大额申赎。

## 工程经验

- **上交所/深交所官方份额接口是免费全历史份额唯一可靠源**；东财 push2 只有当日实时，无历史。
- 深市 `fund_scale_daily_szse` 单次返回上限 65535 行（1 年范围返回 0 行、6 月 65.5k 行）→ 按季度段拉最稳。
- 份额相邻日差计算需要**前一交易日基准**（2018-01-01 的变动要 2017-12-29 份额）→ 交易日序列须含 start 前一日。
- 深市季度段 `end` 用 `0930/0630`（6/9 月只有 30 天），用 31 会 ValueError。
- 断点续传缓存：**失败（None）不得标记完成**，否则失败段被永久跳过。

## 因子接线验证（2026-08-05，双证伪）

> 数据补齐后接线两个因子到统一因子管线 `compute_etf_rotation_factors`（受 FACTOR_TOGGLES 控制），
> 回测对比 V1 基线，**两个方向均证伪**：

1. **margin 排名因子证伪（不接线）**：市场级因子同天所有 ETF 同值，截面 IC=+0.0000，
   被 `_filter_by_cross_sectional_ic`（阈值 0.01）直接砍掉 + 违反工程规范 5。
   config_factor 的 "margin_factors 消融+0.67夏普" 是**旧 FactorPipeline 时代旧数据结论**（旧管线无 IC 过滤），
   统一管线后从未真正接线。正确方向是 regime 仓位调节（与北向维度重叠，暂不推进）。
2. **share 排名因子接线后回测负贡献**：V1 基线 75.75%/5.62/5.37% vs V1+share 61.23%/4.61/5.68%
   = **年化 -14.5%、夏普 -1.01、回撤 +0.31%**。share 因子通过 IC 检验（有截面区分力）但拖累模型，
   符合工程规范 6 历史规律（30因子<11因子）。接线代码保留（`--share-factors` 开关，默认 False）供未来参考。
3. **共性结论**：资金面因子（份额变动/融资融券）做 ETF 排名因子均不可行；
   份额变动作为 ETF 级因子的正确用途若是仓位调节器需另行设计（当前不推进）。

## 关联
- [[data-amount-gap-exploration]]（缺口的来源盘点）
- [[best-config]]（V1 基线，share 因子验证后确认不开）
- [[factor-model-ceiling]]（"新增维度需先证伪"的规律）
