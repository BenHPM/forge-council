---
name: data-start-collection-floor
description: DATA_START=2018 三次泄漏成采集地板（指数 2026-08-12 / BTK 2026-09-24 / ETF 2026-09-24 补 11.2 万行）；起点指纹 + 已收敛的共享判据
metadata: 
  node_type: memory
  type: project
  originSessionId: b4e8db72-c0f2-4d6d-a357-f062313d11f7
  modified: 2026-09-24T07:11:56.167Z
---

`BacktestConfig.start_date`（`DATA_START = 2018-01-01`，「Walk-Forward 训练需前置历史」）
是**回测参数**，却三次被当成**采集地板**——即用户在 2026-09-24 追问的
「其实有历史数据，但因为『因子需要多少前置历史』而导致缺失」：

| 轮次 | 面 | 结果 |
|---|---|---|
| 2026-08-12 | 指数 | ≤2013 从 48→133（[[backfill-index-history-20260812]]） |
| 2026-09-24 | BTK 空槽 | 首版 `START_YEAR=2018` 漏 516 行 |
| 2026-09-24 | **ETF（此前从未审计）** | **131 只前端截断 ~12.2 万行**；已补 **123 只 / 111,876 行** |

**Why**：这不是"配置写错一次"，而是**三种同形的「库内地板 ≠ 源的地板」**，且每一层
都有免疫控制组让它隐形。第二机制（77 只池外 ETF 地板 `2023-03-10` + `row_count=800`）
是**单一源单次行数上限**——腾讯 fqkline 只回「请求 end 往前 N 行」（count=2000 反而
只回 640 行）⇒ **改我方代码救不回来，换源才行**。

**How to apply**：
- **起点指纹**是唯一可靠判据：库内地板**恰好**= 某配置日期/该年首个交易日
  （ETF 侧 46 只上市年份横跨 2005~2013 的码全在 `2018-01-02`；指数侧 `2018-01-01`
  是非交易日 = 占位行形状），而源侧地板各不相同。
- **判据落在行数上**：「缺多少行」才是规模；「缺多少日历天」在元旦/长假处塌成个位数
  （510050 缺 13 年 3,130 行，末行 2017-12-29 离 2018-01-02 只 4 天 ⇒ 首版日历判据整个放过）。
- **审计候选面不许来自硬编码清单或户口表**：`index_deepfill_driver` 窗口只有 10 天宽
  ＋「无户口码永不入选」⇒ 扫描范围本身就是漏报上限（与规范 19 同一教训）。
- **`probe_failed` 不是终态**：复探 185 只 → 11 只其实是截断（3 只池内）。
- **3 处活跃采集起点已收敛成一个共享判据（2026-09-24 修完）**：
  `etf_skill.resolve_kline_start(code, has_history, floor)` —— 库内 **0 行**的码首拉走
  `KLINE_DEEP_START=1990-01-01`，`KLINE_INCREMENT_FLOOR=2018-01-01` **降级为「只是增量下限」**；
  调用面 `fetch_data.py` Step 1 / `batch_update(start=None)` / `fetch_etf_kline_batch(existing_codes=)`
  / `data_fetcher.fetch_etf_kline` / `chanlun._refresh_pool_kline`；指数侧同判据 `_INDEX_DEEP_START`
  管 0 行槽（已有历史仍 `last_date+1`，规范 16A）。⚠️ **`existing_codes=None`（不知道历史）
  ≠ 空集合（判定为没有历史）**——`_existing = existing_codes or set()` 曾把两者塌成一个。
  回归 `test_regression_kline_start_floor.py`（11 条）。
- `save_kline` 的 qfq 护栏**已修**（2026-09-24）：`df = df[_d > _last]` 过宽（连"插入更早的新行"也挡）
  → 按**既有日期**过滤 `df[~_d.isin(existing)]`；既有行仍不可覆盖（2026-09-08 事故防线不变）。
- **834 只库内 0 行登记码不批量补**——闸门是「**入池即补全史**」（规范 22②，由上面的共享判据实现）。
- 8 只 qfq 注册码（510180/510210/510230/510300/510880/159905/163208/512400）**拒绝**用 TDX 补
  ——重叠段逐日差 1,152~1,937 天是**系统性复权口径差异**，硬写就是 2026-09-08 事故的形状
  （[[kline-qfq-pollution-20260908]]），要补须复用「新浪 raw × 财汇因子」管线。

审计全文 `docs/etf-history-audit-20260924.md`；规范 22；工具
`experiments/scan_etf_history_truncation.py` + `experiments/migrate_backfill_etf_history.py`
＋ **ETF 侧尾部对应物 `tools/refresh_stale_etfs.py`**（2026-09-24：`--scope all --apply`
124 只陈旧 → 写 7,283 行，qfq 注册码默认跳过并标注；复验仅剩 4 只疑似清盘码）；
回滚记录 `experiments/results/etf_deepfill_rollback_20260924.json`
（`DELETE FROM kline_daily WHERE code=? AND date < floor_before`）。

**同日已清**：指数「非交易日行」**A 类 62 行**（`clean_nontrading_index_rows.py --apply`，
回滚 JSON `nontrading_rows_deleted_20260924_144841.json`，清后 A 类 0 行）；B 类 8,120 行 / 97 码按规范 11 不动。
`probe_failed` 复探 46 只（0 积分）：44 只仍空（TDX 真不服务，多为 563xxx）、**2 只翻成 `db_empty`**
（159968 / 561790）——再次实证「`probe_failed` 不是终态」；证据 `etf_history_truncation_20260924_reprobe2.json`。

**指数侧同判据（库内首行 ∈ {2018-01-01, 01-02, 01-03}）全库仅 4 只**：
**H30318** 已在 2026-09-24 12:41 补完 **1,583 行 / 0 积分**（CSIndex 2011-07-01 起，身份闸门重叠
488 行中位偏差 0.0000%）——**state 无记录 = 非终态 ⇒ driver 自动把候选捡回来**（它自己打印
「出现新的未结案候选，已重置完工标记」），不用人工登记候选；**CAC40·DAX·DJI** 仍缺（付费，⏳ **待用户选起点**：2006 起 ≈ 24 分/码，
1990 起 ≈ 56 分/码，地板 `2018-01-02`，其 `no_data` 终态的可信期 2026-09-21 **早于规范 20 改名修复** ⇒
**改名修好了尾部、历史决策没被重开**）；**BTK** 同属待决策（非 CSIndex 码 ⇒ 只能走财汇付费）；NI225 源侧真无。
