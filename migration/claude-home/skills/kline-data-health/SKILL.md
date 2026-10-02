# kline-data-health K线数据健康与事故处置

> 何时召唤：日报/巡检告警、nav-check exit 1、发现物理不可能收益（单日 >±11%）、
> 回测数字突变、fetch 大面积失败、或任何"数据看起来不对"的时刻。
> 本 skill 是四次真实事故（2026-08-02 amount bug / 09-08 qfq 污染 / 09-08 回写事故 /
> 09-10 amount 清零）的处置链蒸馏。**第一原则：先定位损伤时间窗和列范围，再动手修。**

---

## 1. 症状 → 诊断树

```
数据可疑
├── 收益率不一致 / 除权日失真（qfq 污染指纹：db_ret≈N×raw_ret、负收益超跌停板）
│   → ①experiments/audit_pool_divcodes.py（8池，0分，本地+新浪raw）
│     ②全池扩审 experiments/audit_adjust_scale.py（237只，~1分/只）
│   → ③experiments/repair_qfq_pollution.py --only <code> 看 plan（零写库）
│   → ④gate ✅ 才加 --run（自动备份+写库+注册表登记+回读校验）
│   → ⑤复跑 audit_pool_divcodes.py 确认转 CLEAN
├── amount 缺失/清零（流动性过滤/VOL_RATIO 因子坏）
│   → ①扫描缺口：SELECT code,COUNT(*),MIN(date),MAX(date) WHERE amount<=0/NULL
│   → ②定位损伤窗：与最近 market.db.bak_* 同 SQL 两跑对比（损伤时间点+列范围）
│   → ③修复优先级：备份批量恢复（ATTACH+UPDATE 仅 amount 列，最快最准）
│     → tools/backfill_amount_tencent.py --apply --all-meta（newfqkline 3年窗，42s/416只）
│     → tools/backfill_amount_tdx.py --apply（TDX 全史权威值，需容器健康）
├── 新鲜度（K线停在旧日期）
│   → tools/data_health.py（统一看门人）+ data/fetch_data_log.json 查漏跑
├── 源间漂移（单位变更/口径漂移）
│   → tools/cross_source_reconcile.py --sources tdx,tencent,baostock（exit 0/1/2）
└── 单日收益物理不可能 / 缓存命中旧数据
    → 先查是污染还是引擎 bug：fetch_log schema_fingerprint + 备份 diff
```

## 2. 事故定位第一手段：备份 diff

`etf_quant/db/market.db.bak_*` 系列是每次 repair 的自动备份（~1.3GB）。
**保留策略（2026-09-11 清理后）**：只保留最新一份（当前 `bak_qfq_repair_20260911`），
更早的修复完成后即删（使命已尽，当前库审计 CLEAN 即权威状态）。

```python
# 同一条 SQL 对备份与当前库各跑一遍 → 损伤窗口与影响面直接显形
ATTACH 'market.db.bak_qfq_repair_20260911' AS bak;
-- 例：09-10 amount 清零事故 14只→292只 5158行→179151行 一眼定位
SELECT COUNT(DISTINCT code), COUNT(*) FROM kline_daily
WHERE (amount IS NULL OR amount<=0) AND date>='2023-05-25';
```

- 备份里也有损伤 → 损伤更早，继续往前找备份
- OHLC diff 抽查（容差 0.05%）区分「仅 amount 受伤」vs「OHLC 也被改」——前者只补列，后者走 qfq 修复链

## 3. 写入路径六道闸（都在 etf_quant/db/kline.py save_kline）

| 闸 | 防什么 | 关键行为 |
|----|--------|---------|
| A1 值级校验 | OHLC 倒挂/价格缺失/异常值 | 坏行拒绝；全坏 fail-closed 整次拒写 |
| A5 撞码 | 个股数据污染 000 指数槽 | 写入前身份解析 |
| 盘中护栏 15:05 | 盘中 partial bar 写成日K | 15:05 前剔当日 bar |
| qfq 注册表 | 全量重拉打回污染值 | `data/qfq_repaired_codes.json` 内代码只追加新日期，历史覆盖需 `allow_history_overwrite=True` |
| **amount 护栏（09-11）** | 降级源无 amount 覆盖真实成交额 | incoming amount NaN/None/≤0 且库内同日期>0 → 保留库内值；TDX/BaoStock 真实源>0 不触发。NaN 判定用 `x != x`（NaN≤0 为 False 会漏过） |
| repair 回读校验 | 修复写库半途失败 | 写后逐行 DB vs rb 不符即 raise |

**改 save_kline 任何逻辑必须跑** `tests/regressions/test_regression_qfq_repair_guard.py`
`test_regression_kline_amount_guard.py` + 全量 pytest（271 passed 基线）。

## 4. 数据源辨析（易混淆点）

- **腾讯 fqkline**（web.ifzq.gtimg.cn，`_fetch_kline_tencent` 主降级源）：qfqday **6 字段无 amount**，解析产出 **NaN（源无此列）→ 落库 NULL**（09-11 起；曾写 0.0 致全量覆盖清零），**800 行上限=恰好最近 800 个交易日**——「缺当日→全量重拉」走它必丢近 3 年 amount（09-10 事故根因）
- **腾讯 newfqkline**（proxy.finance.qq.com，仅回填工具用）：9 字段 amount 在 `[8]` 单位**万元**×10000
- **TDX**（`tools/ensure_tdx.py` 按需拉起，Docker :8088）：amount 真实（厘→元÷1000）；健康金丝雀必须用 **510300 沪市**（被拦时只有命中容器缓存的代码假阳性）；THS 上游临时限流时容器仍 healthy 但取数报 HTML 解析错
- **新浪 raw**：审计基准价（干净市场价）；**BaoStock**：amount 真实、ETF 支持，新日期补缺口最快

## 5. 处置纪律（事故现场快照）

1. **先诊断后动手**：--plan/--dry-run/--check-only 先行；gate 不过不写库不重试
2. **不要盲目重拉腾讯 qfq**——qfq 污染的修复=新浪 raw × 财汇除权事件因子，整段重拉拉回来的还是坏的（黄金仲裁结论）
3. 修复新事件：`finchina_sediment.py --events-weekly` 发现 → **等用户确认**才 `--adopt` → repair --plan 重锚
4. repair --run 自动：备份（bak_qfq_repair_<date>）+ 写库 + 注册表登记 + 回读校验；注册表误删可重跑恢复
5. 修复完成必复扫审计确认转 CLEAN，简报列：行数/残日（除权日合法缺口≠问题）/审计结果
6. 财汇积分纪律见 [caihui-mcp skill]；大范围修复前先看当日预算

## 6. 工具速查

| 工具 | 用途 | 退出码 |
|------|------|--------|
| `tools/data_health.py` | 统一体检门禁（--json 供 cron） | 0/1 |
| `experiments/audit_pool_divcodes.py` | 8池除权审计（0分） | 0/1 |
| `experiments/repair_qfq_pollution.py` | qfq 修复（--plan 零写库 / --run 备份+写库） | 0/1 |
| `tools/backfill_amount_tencent.py` | newfqkline 补 amount（--dry-run 默认/--apply） | 0/1 |
| `tools/backfill_amount_tdx.py` | TDX 全史 amount 权威回填（全量替换列） | 0/1 |
| `tools/cross_source_reconcile.py` | 跨源抽样对账 | 0/1/2 |
| `tools/ensure_tdx.py` | TDX 按需拉起（cron 前置） | 0/1 |
| `experiments/_pull_nav_history.py` | 财汇 nav 全史（3年分段，repair 黄金 gate 依赖） | 0/1 |
