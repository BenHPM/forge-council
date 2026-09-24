---
name: daily-fetch-noise-cleanup-20260826
description: 每日拉取噪声清理 — CSIndex OHLC-null 真bug + 无源指数名单 + 持仓非股票基金过滤 + 停更ETF残留过滤（08-26 两轮 + 08-27 一轮）
metadata: 
  node_type: memory
  type: project
  originSessionId: 124a5764-bd5d-44f2-8312-ca6ed330b2d3
  modified: 2026-08-27T00:39:50.269Z
---

# 每日拉取噪声清理（2026-08-26 ~ 08-27）

fetch_data 每日误报问题的根因诊断与修复（08-26 commit f46e14b 重放验证 fail 9→0、holdings fail 11→0；08-27 commit ae8646b 增停更过滤）。

**Why:** 用户要求"有资源和时间就把小问题处理掉"。逐类诊断后发现一个真 bug + 三类分类问题，全部可修。

**How to apply:**
1. **CSIndex OHLC null 兜底（真bug）**：930698/930722/930880/930979 等 CSIndex 只回 close，open/high/low 字段为 null——`rec.get('open', close)` 对"键在值 None"不生效 → 整行被 A1 拒绝全量拒写、K线卡死。修复在 `index_kline._fetch_csindex`：`or close` 兜底 + high/low 与 close 取极值防倒挂。教训：dict.get 的 default 只在键缺失时生效。
2. **无源指数名单 `_NO_SOURCE_INDICES`**（index_kline.py batch 函数内）：000946/399981/930009/931105/H30163/H30189 全源确认无数据（has_kline=0），对应 ETF 有加载层兜底（load_index_kline 自动降级 ETF K线）。新增无源指数在此登记，勿每日白试。
3. **持仓过滤（fetch_data Step2）**：商品/QDII商品/固收按 fund_type 关键字排除 + '指数型-其他' 整类排除 + 跨境ETF显式名单 {159866,164824,513730,520830}。⚠️ '海外股票'QDII（513050等）有真实持仓披露不能拦（实测返回20行）。
4. **停更ETF残留过滤（2026-08-27 ae8646b）**：159987/159990/517960 等不在活跃池、K线不在维护范围的存量 ETF，持仓行残留在 etf_holdings（07-24 遗留批次），每天被 get_stale_holdings 拉出重试——3 只东财无 2025/26 披露（arryear 止于 2024）→ 每日 fail 噪声，其余 18 只白拉纯浪费。修复：`_collect_holdings_candidates` 三层过滤（无披露类别 / 停更过滤：池外且K线>90天未更新 / 活跃池成员保底），`_INACTIVE_KLINE_DAYS=90`，`_load_last_kline_dates` 批量查。⚠️ 判断"停更"须查 kline_daily（159987 等 K线停更 2024 但腾讯实时行情仍活着，非退市），且与结构性牛/缠论核心池零交集才安全。
5. **no_data 24 只是已知历史存量**（[[index-data-governance-20260813]] 登记的 7 无源 + 19 海外停 06-26），其中 18/23 对应 ETF 兜底可用；AU9999/CL/M/TA 等期货现货价是一次性 bulk 导入后源不明，属结构性牛核心池之外，不值得新建数据源。

关联：[[index-data-governance-20260813]] [[data-source-wiring-20260818]]
