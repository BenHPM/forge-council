---
name: index-data-governance-20260813
description: 指数数据治理（2026-08-13）：东财push2his修复 + 245行业指数新鲜度补拉 + 20脏指数量级污染清理
metadata:
  node_type: memory
  type: project
  originSessionId: 61896d1e-1c88-4fbb-b7e3-b356f08de4ab
  modified: 2026-08-13T02:50:48.208Z
---

# 指数数据治理（2026-08-13）

承接 [[backfill-index-history-20260812]] 的遗留异常，用户关闭 VPN 后要求：修复东财 push2his、补全行业指数历史、清脏数据。

## ① 东财 push2his 修复（已落地 `etf_quant/data/index_kline.py`）
- **根因**：不是 VPN。push2his 域名 CNAME=push2hisipv6（IPv6 导向），本机无 IPv6（ping 100% 丢包），IPv4 节点（120.79.x）间歇重置（RemoteDisconnected）。补 Referer + 重试 4 次（1/2/4s 退避）后可靠工作。
- `_fetch_eastmoney_index` 改为 `http_get_json(full_url, headers=Referer, retries=4)`。
- **东财真实覆盖**：宽基（000300/399006/000688/399998）✅ + **部分**中证行业（931087 中证酒✅），但 **931xxx 大部分无**（931993芯片/930009机器人/950080科创半导体/931050半导体 全 null）→ 东财不能替代 CSIndex 做行业指数主源，只是补充。

## ② 新鲜度补拉（`tools/catch_up_index_freshness.py`）
- **根因**：fetch_data Step7 用 CSIndex 拉 245 个中证行业指数，CSIndex 限流严（~10-15 次/短窗口即 200 但空 data），每日跑不完 → 大片停在 07-29/08-10（931xxx 最严重）。
- 工具做**增量补拉**（last_date+1 → today）+ 限流冷却（批 10 休息 60s）+ drop amount + fill OHLC。结果 **238 个更新到 08-12**，7 个无源。
- ⚠️ 工具 print 用了 `df['date'].iloc[0][:10]`（Timestamp 不可下标）→ 日志误报"写库失败"但数据已正确保存（save_kline 在 print 前成功）。已修（`str(...)[:10]`）。

## ③ 脏数据清理（`tools/clean_dirty_index.py`）
- **20 个指数量级污染**：CSIndex 历史某时期返回错误量级 close（~0.3-2.0 归一化值，而非真实点位 100-5000）。例：931664中证医疗 2019-2022 存 0.3-0.5、2023 起才 3617+；931050半导体 2023-07~2026-06 存 0.49-2.38。
- **根因**：旧 fetch 时 CSIndex 返回错误量级（限流 partial 或旧 bug），现 CSIndex 已返回正确全量 → 全量重拉覆盖即修复（实测 931050/931664 首根即正确点位）。
- 修复：DELETE + 全量重拉（19 中证走 CSIndex，980027 国证新能源车电池走东财 0.980027）。清理后全库量级突变从 21 → 1（只剩 931021 真实换基）。
- **CSIndex 全量重拉返回孤立基点**：首根 1990-01-01 close=round(1000/100/3000)（指数基期记录，非真实交易日），真实连续段 2002-2015 才起。需删连续段（gap>30d 断裂）前的孤立点（backfill 工具的 cont_start_date 逻辑）。

## ④ 剩余无法修（无免费源，均非结构性牛核心）
- **7 个无源指数**：930731中华港股通精选100/930801中证智能消费/933015中证软件/990011 CES半导体（06-18）、H11186中证海外中国互联网50/HSHCI50恒生沪深港创新药（06-26）、970070创业板人工智能（07-22）。CSIndex 无更新、东财无。
- **931021 中证家电龙头**：1577→13035（2019-12-12）是 CSIndex 稳定返回的**真实换基**，非污染，不动。
- **海外指数 19 个**（DJI/NDX100/DAX/CAC40/NI225/NQQQ/KSMSCI/SPGLOIL/SPSIOP/SSEAST/HSHCI50/INDRL/AU9999/BTK/CL/FTSE Saudi/M/NBI/TA）停 06-26：不在 fetch_data Step7 每日范围（只拉 INDEX_TO_ETF 6位数字指数），源不明（可能一次性 bulk 导入），海外/商品类非当前结构性牛核心。
- **sz.990001/sz.970070 重复槽**：sz 前缀孤儿副本，代码契约小瑕疵。

## 结论
行业指数数据治理基本完成：东财修复 + 238 新鲜度补齐 + 20 脏指数清理。剩余 7 无源 + 19 海外 + 1 真实换基，均为低优先/非核心。踩坑要点：CSIndex 重拉必 drop amount（A1 拒行）+ 必删孤立基点（cont_start）。
