---
name: design-review-20260729
description: 2026-07-29 多专家设计评审：8项严重问题+14项设计缺陷，全部已修复
metadata: 
  node_type: memory
  type: project
  modified: 2026-07-29T15:06:44.208Z
  originSessionId: ab31d2f8-8a7c-4988-8971-cfd552710352
---

# 2026-07-29 项目整体设计评审结论 — 全部已修复

**评审方法**：ForgeCouncil 4专家 3轮讨论 + 3个代码级子代理 + 2个事实核查

## 第一波修复（commit 6e77d12）— 8项正确性bug + 2项设计改进

1. ✅ TDX空数据缓存bug — 空结果不再永久禁用TDX源
2. ✅ DynamicPositionSizer仓位下限 — max(0.2)防止0%空仓
3. ✅ 春节日期硬编码 — exchange_calendars动态获取法定假日
4. ✅ regime静默失败 — 5处bare except加logger.warning
5. ✅ 因子管线异常处理 — 6处bare except加logger.warning
6. ✅ 持仓因子缓存永不失效 — cache_key变更时清空全部子缓存
7. ✅ regime批量模式逻辑漂移 — 删除无效index_code过滤
8. ✅ ST股票涨跌停检测 — order.name检测ST标记
9. ✅ SQLite WAL模式 — PRAGMA journal_mode=WAL
10. ✅ pred_prob向量化 — .loc逐行改为向量化赋值

## 第二波修复（commit 6942040）— 6项架构改进+债务清理

11. ✅ paper_trade跟踪止损 — status命令也检查+接近预警+保存ts_pct到state
12. ✅ 废弃FactorPipeline清理 — 删除612行死代码(1516→892行)
13. ✅ 数据I/O边界 — pipeline.py原始SQL替换为db.get_holdings_batch()
14. ✅ MarketDB单例 — get_db()工厂函数，进程级缓存
15. ✅ kline_daily_audit激活 — save_kline中添加审计写入
16. ✅ regime.py去SQL — 4处sqlite3.connect替换为MarketDB方法

## 误判纠正

- DB层修复不是look-ahead bias（WF三重防护）
- trailing-stop不是核心驱动力（模型选股驱动96% alpha差异）
- 系统不是止损规则包装器（随机+风控=-3.4% vs 模型+风控=72.49%）

## 新增MarketDB API

- `get_db()` — 单例工厂函数
- `get_holdings_batch(etf_codes, report_dates)` — 批量持仓查询
- `get_active_etf_codes(min_scale_billion)` — 活跃ETF代码列表
- `get_kline_batch(codes, start, end, columns)` — 批量K线查询

**Why:** 设计评审16项全部修复，代码库质量显著提升
**How to apply:** 后续代码统一使用get_db()和新的批量API，不再直接sqlite3.connect
