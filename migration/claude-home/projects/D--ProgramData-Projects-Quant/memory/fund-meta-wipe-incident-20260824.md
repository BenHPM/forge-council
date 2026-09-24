---
name: fund-meta-wipe-incident-20260824
description: 2026-08-24 save_fund_meta INSERT OR REPLACE 整行覆盖抹掉全表 short_name + 盘中快照污染日K表 — 双数据事故与修复
metadata: 
  node_type: memory
  type: project
  originSessionId: 5acf9352-a120-4229-a22e-698fe77fdb22
  modified: 2026-08-24T08:49:00.470Z
---

# 2026-08-24 双数据事故：fund_meta 富集字段被抹 + 盘中K线污染

## 事故1：short_name 全表被抹空（chanlun signal 崩溃暴露）

**根因链**：fetch_data meta 步骤 → `ETFSkill.fetch_metadata()`（东财抓取）只返回规模/费率等基础字段，不含 `short_name`/`fund_subtype` → `save_fund_meta()` 用 `INSERT OR REPLACE` 整行覆盖 → 全表 1285 条富集字段变 NULL → `chanlun._name()` 无兜底返回 None → f-string 格式化崩溃（`{px:.4f}` 前是 `{r['name']:<12}` 拿到 None）。structural_bull.py 有 `or r['code']` 兜底所以没崩——同类读取点防护不一致。

**修复三层**：
1. `etf_quant/db/metadata.py save_fund_meta` 改 UPSERT：`ON CONFLICT(code) DO UPDATE SET x = COALESCE(excluded.x, x)` —— 新值 NULL 不覆盖已有值（已加单测验证语义）
2. `chanlun._name()` 降级链：short_name → index_master.index_name → name 全称截断 → code
3. 数据恢复：`tools/restore_short_names.py`（幂等，从全称去发行商前缀+基金类型后缀重生成，1284 条）；删 159598 占位脏行（name='---'、无K线、无引用）；手修 518880='黄金ETF'、159985='豆粕ETF'。恢复后 short_name 100% 覆盖。

## 事故2：盘中快照写成日K（141 只 ETF）

今晨 10:17-10:18 fetch_data 在**开盘时段**拉 ETF K线，腾讯接口返回当日实时快照被当日K入库：08-24 共 141 行（55 只 OHLC 四价全等如 518880@9.488）。危害：① 缠论状态机吃到假K线且 asof 被推到未收盘日；② 增量更新「从最新日期下一天」逻辑会跳过该日，收盘后不再补全量。已全删，次日 08:00 fetch 自动补回完整日K。个股/指数K线未波及（stock_kline 步骤增量只到 08-21）。

## 教训

- **UPSERT 纪律**：多写入方共表时禁止 INSERT OR REPLACE 整行覆盖——上游字段不全时必须 COALESCE 保已有值。离线富集字段（short_name/fund_subtype/index_code）由一次性工具维护，在线抓取流程天然不带它们。
- **盘中拉取会写脏日K**：fetch_data 08:00 定时跑在开盘前没问题，但任何手动/延迟触发的盘中运行都会产生四价快照行。quality_check 当天报了 281 个警告但没人看——告警闭环缺失。
- **名称兜底要统一**：所有读 etf_fund_meta.short_name 的地方都应有 None 兜底（structural_bull 有、chanlun 没有）。
