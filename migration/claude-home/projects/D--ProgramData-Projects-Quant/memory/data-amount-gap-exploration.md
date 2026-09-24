---
name: data-amount-gap-exploration
description: ETF amount 补齐探索结论——腾讯 newfqkline 可补近2.6年成交额，2023-04~12缺口无免费源
metadata: 
  node_type: memory
  type: project
  originSessionId: 6f214d17-1750-447d-aec5-dc1c21e7cbad
  modified: 2026-08-07T07:42:57.332Z
---

# ETF amount 数据缺口补齐探索（2026-08-04）

## 背景
腾讯历史 K 线主源无 amount（`etf_skill._fetch_kline_tencent` 写 0.0），存量回填只到 2023-04-12，**近 3 年 ETF amount 全 0**（池内 177/292 只全 0，115 只仅存 2023-04-12 前值）。

## 免费接口实测矩阵（2026-08-04 实测）

| 源 | 覆盖 | amount | 稳定性 | 结论 |
|----|------|--------|--------|------|
| **腾讯 newfqkline** `proxy.finance.qq.com` | **2023-12-11 至今（640条/约2.6年）** | **[8]字段=成交额(万元)** ✅ | 稳定(主源腾讯) | **✅ 主方案** |
| BaoStock `query_history_k_data_plus` | 仅 2026-01-05 至今（140条/约7个月） | amount(元) ✅ | 稳定 | ⚠️ 只覆盖近期 |
| 存量回填值 | 2018 ~ 2023-04-12 | volume*close*100 ✅精确 | - | ✅ 保留 |
| TDX `/api/kline` | 全历史(3400+) | **Amount=0（Go层缺陷）** | 稳定 | ⚠️ 需修 model_kline.go |
| 东财 push2his | 全历史 | f57=成交额(元) ✅ | **本机IP被风控 0-30%** | ❌ 不可依赖 |
| 腾讯老 fqkline / 新浪 | 640/1023条 | 无 amount 字段 | 稳定 | ❌ |
| 网易 chddata | - | - | 502 | ❌ |

## 关键代码事实
- 腾讯 newfqkline `[8]` 与 BaoStock amount 交叉验证**精确一致**（510300 2026-08-03 = 426,996.40万 = 4,269,964,026元），单位万元
- newfqkline 参数 `n` 传 2000 返回 640 条（接口固定上限），传 5000 反而空；`param=sh510300,day,beg,end,n,qfq`
- volume 单位：腾讯=手，BaoStock=股（补 amount 只能取 amount 字段，勿用 volume*close*100）
- TDX 根因（2026-08-04 已修复）：`web/server.go` 的 getQfqKlineDay 原用 THS HTTP 源（Amount 恒 0）；改用 `extend.GetTHSDayKlineFull`（通达信协议取真实成交额 + THS 复权，commit 6fd0560）后 `/api/kline` 全历史 amount 可用。model_kline.go 解析本身正确（`Amount = getVolume(Uint32)*1000`，厘）
- TDX AddPrefix 基金代码段 bug（2026-08-04 已修复）：protocol/unit.go 沪市白名单漏 561/563/588/501 等段、深市漏 162/163/164 LOF，致这些 ETF 前复权获取报"代码长度错误"；改段匹配（5xx=沪市基金/15x-16x=深市基金，commit 2cfbb55）
- 东财 push2his 需 Chrome UA + `Referer: https://quote.eastmoney.com/`，但本机 IP 间歇性 RemoteDisconnected（3/10~0/10），疑似短时频率风控

## 无解缺口
**2023-04-13 ~ 2023-12-10（约 8 个月）**：腾讯/新浪/BaoStock 均不提供该段 ETF amount，东财被风控。loader.py 的 `volume*close*100` 回退逻辑兜底，回测/实盘可运行，但该段流动性判断用估算值。

> ✅ **2026-08-04 晚：该缺口已彻底解决**（见文末「TDX 全量补齐」）——TDX 通达信协议
> 返回全部 ETF 的 2015 至今真实成交额，本段已 100% 填上真实值，不再是缺口。

## 全维度覆盖盘点（tools/diag_data_coverage.py，2026-08-04）
- ✅ kline_daily 个股 658万行(2000起)、指数 106万行(2017起)——完整
- ✅ northbound_flow 15275行 2014-11-17 至今、2758 交易日——完整
- ✅ etf_holdings 17300行 575只，报告期至 2025Q4（2026中报 8月底出，正常）
- ✅ 元数据 etf_fund_meta 1285 / index_master 255 / etf_active_pool 292
- 🔴 **池内 ETF amount**：177/292 全 0，2023-04-13 后无有效值（最大缺口）→ ✅ 已由 TDX 全量补齐
- 🟡 **margin_market 融资融券**：仅 17 行(2026-07-03~08-03)！因子历史无法回测 → ✅ 已用金十 CDN 重建 3965 行(2010至今)，见 [[data-margin-share-backfill-20260804]]
- 🟡 **etf_share_change 份额**：仅 1394 行(2026-07-08~08-03)——份额因子历史受限 → ✅ 已用沪深交易所官方接口回填 717,806 行(2018至今)，见 [[data-margin-share-backfill-20260804]]
- 🟢 realtime_snapshot 136420行 4624只(2026-07-01起)：实时数据历史价值低，可接受
- ⚠️ 全表"6位纯数字"统计会混入指数(000005/000918等)，判别 ETF 必须用 etf_fund_meta

## 补齐执行结果（2026-08-04 ✅ 已落地）
用 tools/backfill_amount_tencent.py 执行：
- **回测池 active_pool 292 只**：写入 157,501 行（仅 amount=0 行），44.3s → 池内 amount>0 **19.5%→70.2%**，最后有值 2026-08-03
- **全量 etf_fund_meta 411 只**（--all-meta）：非池内 119 只已有真实值（此前拉取写入），仅补 1 行漏网 → 全 ETF amount>0 **36.5%→76.5%**
- 近 90 天（2026-05 起）缺失 0.0%
- **V1 回测复核**：73.14%/5.41/5.28% 仍 A+（补齐前 77.94%/5.49/4.14%），差异因流动性过滤用真实成交额选池微调，[[best-config]] 已更新
- DB 备份：`market.db.bak-amount-backfill`（补齐前），可回滚
- 剩余 amount=0 全部为 2023-04~12 的 8 个月无解缺口（~92,415 行），loader `volume*close*100` 回退兜底
- ~~可选：修 TDX Go 层补齐全历史（model_kline.go 未从通达信取成交额）~~ ✅ 已完成（见下）

## TDX 全量补齐（2026-08-04 晚 ✅ 已落地，缺口彻底解决）

**根因修正**：TDX amount 全 0 不是 model_kline.go 缺陷，而是 `web/server.go` 的 getQfqKlineDay
用同花顺 HTTP 源（`extend.GetTHSDayKline(THS_QFQ)`，Amount 恒 0）。改用 `extend.GetTHSDayKlineFull`
（通达信协议 mAmount 回填 + THS 复权）后验证全历史可用。

**执行**（tools/backfill_amount_tdx.py，--all-meta + --zero-only 两轮）：
- 替换 **211,647 + 116,528 行**（含原 0 值 54,133 + 36,320 行），覆盖 411 只全 ETF
- **2018 至今 100% 真实成交额**（TDX 通达信协议），替换 volume*close*100 估算值 + 填补 8 个月空档
- 最终：393,280 行中 amount=0 仅 **7 行（0.00%）**（517160/517330 零星停牌日），近 90 天缺失 0%
- 过程中修第二个 bug：AddPrefix 基金代码段漏 561/563/588/501（沪）/162-164（深 LOF），
  588000 等 16 只 ETF 前复权获取失败；改段匹配后补齐
- **V1 回测复核**：**74.04%/5.41/5.28% 仍 A+**（腾讯回填后 73.14%，年化 +0.90%，
  早期 2023 段流动性过滤改用真实成交额小幅改善），[[best-config]] 已更新
- DB 备份：`market.db.bak-tdx-backfill`（TDX 回填前）、`market.db.bak-amount-backfill`（腾讯回填前）

**遗留**：仅 517160/517330 各 3-4 个停牌日 amount=0（真实无成交，非缺失）

## 个股 amount TDX 全量回填（2026-08-07 ✅ 已落地）

**背景发现**：个股 kline_daily.amount 列被历史列错位污染（因子值/涨跌幅小数值
误存），60.6% 行不可信：0/NULL 27% + 负值 17% + 小值 16.6%。连带 turn 列同期
被写入代码字符串（'sh.600519'）。当前 BaoStock/TDX 解析路径已修正（列名定位），
污染为历史残留，close/volume 可信。

**执行**（tools/backfill_stock_amount_tdx.py，全量+补漏两轮）：
- TDX /api/kline 全量覆盖个股段（000/001/002/003/300/301/302/600/601/603/605/688/689）
  排除 ETF/指数双写槽（513/518/159/990/970）。amount<阈值（100万/补漏用100）才更新，
  真实大值保留。幂等可断点续跑（--polluted-only 补漏）
- 348 万行更新，真实成交额 39.4% -> **99.2%**；残留 0.8%（停牌日 + TDX 服务端
  对特定深市小盘股如 000857/000939/000627 稳定失败的存量，非我方可控）
- DB 备份 market.db.bak-stock-amount-backfill
- **V1(--etf-only)复核 63.99%/4.94/5.07%/A+ 无影响**（个股 amount 无强消费者，
  VOL_SURGE 用 volume；回填为数据卫生 + 未来流动性过滤）
- commit 28fc9ab

**配套 A1 校验增强**（commit fd7c58c）：_bad_amount 正数小值漏洞修复--
新增 _is_tiny_pollution（0<amount<100 元硬拒绝），防列错位根因复发；
test_regression_kline_ohlc.py +1 用例，回归套件 106 passed。

**✅ fetch_data 个股断更修复（2026-08-07，commit e291724）**：
根因 ① 增量 skip 阈值 days<=3 过松（ETF days<=2 同款）——last_date=3天前仍判
"新鲜"而 skip，个股滞后 4 天 / ETF 滞后 3 天才补增量；改「只有 last_date 是今天
才 skip」（盘后跑 last_date=昨天 -> 触发补今天）。② 增量 `except:pass` +
stock_skip+=1——异常被静默吞并并误计为"跳过"；改异常记 stock_fail+打日志、空 df
（停牌/退市）软 skip、全量空 df 也统一软 skip。提取 `_fetch_one_stock` 决策函数
（从 main 循环提取，可单测），新增回归测试 6 用例
（tests/regressions/test_regression_fetch_stock_incremental.py）。
实测：ETF 292 只全更新（旧会 skip），个股 600519 08-03→08-07，
stock_kline ok=2165/fail=0（旧逻辑异常静默吞掉）；全量测试 112 passed。

## 关联
- [[kline-amount-bug-20260802]]
- [[perf-fix-20260803]]
- [[cc-connect-cron-jobs]]
