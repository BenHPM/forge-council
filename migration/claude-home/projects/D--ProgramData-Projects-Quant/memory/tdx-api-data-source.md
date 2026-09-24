---
name: tdx-api-data-source
description: TDX API（通达信）Docker本地Go服务 :8088，ETF/股票日K线主力源；用户不开机自启→定时任务前置 tools/ensure_tdx.py 按需拉起；THS上游金丝雀510300
metadata: 
  node_type: memory
  type: project
  originSessionId: 98a92949-b580-4c97-8344-7676c473859a
  modified: 2026-09-18T13:21:55.808Z
---

TDX API 是本地 Go 服务（源码内嵌 `vendor/tdx-api/`，Docker 容器 `tdx-stock-web`，端口 **8088**）。

核心优势：
- 本地服务，无限制、无登录、无封禁风险；历史 K 线 3400+ 条（2012 至今）
- **amount 真实成交额**（厘→元 ÷1000）——降级源腾讯 fqkline 无 amount（见 [[kline-amount-wipe-20260910]]）
- 价格单位：厘（1元 = 1000厘），需除以 1000

关键 API：
- /api/kline?code=510300&type=day — 日K线（`_fetch_kline_tdx` 主用）
- /api/quote、/api/batch-quote — 实时/批量行情

降级链（etf_skill fetch_etf_kline auto）：TDX → 腾讯fqkline → BaoStock → 新浪。
**fqkline vs newfqkline**：fqkline（web.ifzq.gtimg.cn）qfqday 6 字段无 amount（解析产 NaN→落库 NULL，09-11 起，可回填定向补齐）；newfqkline（proxy.finance.qq.com）9 字段 amount 在 [8] 万元。

**按需拉起（2026-09-11 落地，用户主动关闭了 Docker Desktop 开机自启省内存）**：
- `tools/ensure_tdx.py` — 探测 510300 金丝雀 → down 时自动拉起 Docker Desktop→容器→复探测；healthy 秒回 / degraded（容器在 THS 上游异常）/ down 拉起失败 exit 1；**拉起后不自动关闭**（用户按实际情况手动关）
- 已前置到两个 cron（fc5970b2 每日12:00 fetch、20fe4a1d 每日21:00 缠论诊断）的 prompt 开头
- 探测金丝雀必须用 510300（沪市）——THS 上游被拦时只有命中容器缓存的代码（如 159915）假阳性成功；容器启动后 API 就绪实测 1-2 分钟（--api-wait 默认 120s）
- TDX 不可用时 fetch 自动降级不阻塞：OHLC 一致（实测 0.0000% 差异）、amount 由 save_kline 护栏保护，真实缺口只剩新日期 bar 的 amount（TDX 恢复或 newfqkline 回填）

**⚠️ TDX 晚间日K同步滞后（2026-09-11 实测）**：21:05 时 TDX 连金丝雀 510300 都只到前一交易日（容器刚拉起也如此）——TDX 上游晚间才更新当日日K；腾讯实时/K线此时已有当日 bar。**auto 链路缺陷**：TDX「返回数据但缺最新日」不算失败不降级腾讯 → 盘后刷新 0 行追加、诊断滞后一天。当晚处置：8 池用 `_fetch_kline_tencent` 补当日 bar（纯追加，qfq 注册表放行）+ `tools/backfill_amount_tencent.fetch_amount_map`（newfqkline，返回已是元、勿再×10000）预合并 amount 一次写对。**✅ 已修（2026-09-18）**：`chanlun._refresh_pool_kline` 刷新后复查库内，仍缺当日的代码走 `_patch_today_bar_tencent` 兜底（腾讯 fqkline 只补当日一行 + newfqkline 预合并 amount 一次写对）；`fetch_amount_map` 上移到 `etf_quant/data/etf_skill.py`（tools 保留同名入口）。回归 `tests/regressions/test_regression_tdx_stale_today_bar.py`（5 断言：只写当日/历史不被 qfq 覆盖/腾讯无当日不写/无成交额落 NULL 非 0/万元→元）。

**补充实测（2026-09-18 21:05，同一问题复现且有新细节）**：TDX 上游**同一标的重试结果不一致**——510300 连发 6 次得 4 次 09-18 / 2 次 09-17；512400 连发 6 次全 09-17（腾讯早已有 09-18）。即 TDX 服务器池各节点盘后更新时间不同步，重试 TDX 不可靠，**唯一可用兜底=显式 source='tencent' 补拉**（fqkline 无 amount → 落 NULL，再 `tools/backfill_amount_tencent.py --code X --apply` 用 newfqkline 定向补，本次 5 只各写 1 行）。当晚已手工走完该流程；**兜底已代码化（2026-09-18，见上条）**。

Why: 机器重启后 Docker Desktop 不自启 → fetch 降级 fqkline 曾致 292 只 ETF amount 清零；护栏止血后，按需拉起让"省内存"与"数据质量"兼得。
How to apply: 定时任务开头跑 ensure_tdx.py；手动诊断 TDX 健康先 curl 510300 看 code=0 还是 HTML 解析错误；拉不起也照常跑任务。
