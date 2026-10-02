# caihui-mcp 财汇数据服务使用规程

财汇（企业预警通）MCP 数据服务的操作知识：接入、积分纪律、身份核对闸门、
指数/企业数据补齐工具链、裁决闭环。**积分为最大约束**——每日签到 300 分当日过期，
所有取数前先想清楚这道题值几分。

---

## 1. 接入与工具

- **端点**：`https://mcp.finchina.com/finchina-data-mcp-server/mcp`（Streamable HTTP，`x-api-key` 认证）
- **双通道**：Claude Code MCP 会话直连（`~/.claude.json`）/ Python 客户端 `etf_quant/data/finchina.py`（key 在 `.env`，自包含 load_dotenv）
- **三级架构**：导航工具（`nav_tools('query_xxx')` 轻量 0 分）→ 子工具 inputSchema → `call_subtool(子工具名, cost=..., ...)` 执行取数
- **工具清单**：`list_all_subtools()`（172 个二级工具）；指数行情用 `get_index_historical_prices`

## 2. 积分纪律（2026-09-07 网页明细反推）

| 档 | 消耗 | 典型场景 |
|---|---|---|
| 0 分 | **失败/无匹配不扣**（实测） | 名字写错、指数不存在——大胆试错 |
| 1 分 | 返回 ≤50 行 | limit=1 探测、企业档案、audit 单只 |
| 2 分 | 返回 51~500 行 | 年度行情页（一年 ~250 行，fetch_index_history 每年一页） |
| 3 分 | 返回 >500 行 | 大数据页/多主体批量 |

- **每日预算 300 分**（当日过期）：① 08:00 fetch_data 降级链兜底优先（断流指数自动接力，约 40-80 分）→ ② 剩余用于补齐任务（rebuild 一只 ≈18 分 = 9 年×2 分）→ ③ 台账告警线 250（`data/finchina_usage.json` 按行数分档自动估算）
- **省钱顺序**：别名探测（1 分/名，失败免费）→ 命中后才拉全史 → 自证过才写入
- 真实余额网页核对：qyyjt.cn 用户中心；`set_balance(n)` 只记快照不做跨日扣减

## 3. 身份核对（生死闸门，必须过）

财汇码空间 ≠ 中证/国证/申万，且**同一名称不同时刻可能命中不同条目**（实测「机器人」两次返回 H30590/850781.SW）。所有写入前三关闸门：

1. **三态核对** `verify_identity`：返回名含锚关键词 + 返回码 ∈ {项目码, CODE_MAP_OVERRIDE[项目码]}，否则 CONFLICT 拒写
2. **量级检查**：点位体系 close 中位数 >500（防代理价/错位混入）
3. **数据自证**：项目有存量 → 重叠段 close 比对（容差 0.5%）；有 ETF 跟踪 → ETF 日涨跌一致率 ≥97%（30 日+）

任何一关不过 → 拒写罗列证据 → 人工官网核实 → `--adjudicate` 登记后重跑。

## 4. 概念辨析（实测踩坑沉淀）

| 现象 | 例子 | 处理 |
|---|---|---|
| **双市码**：同一指数沪深两个代码，点位 100% 相同 | 000914↔399914、000998↔399930 | CODE_MAP_OVERRIDE 映射 |
| **姊妹指数**：同成分股不同口径（价格 vs 综合/全收益），日涨跌同步但点位持续岔开 | 000681 价格 vs 000680 综合（6.5% 值一致但涨跌 99.8% 同步） | **不映射不替代** |
| **同名异指**：不同公司发的相近主题指数 | 中证港股通消费(931374) vs 国证港股通消费(987024)；中证vs申万食品饮料 | ETF 自证 61-82% 拒补 |
| **码错位**：项目爬虫记错码（官网查无） | 930009→真码 H30590、933015→真码 H30202 | 数据迁真码 + ETF 归位 + 条目删除 |
| **名称匹配抖动** | 同名不同时刻命中不同条目 | 每次写入都重新核对返回码 |

## 5. 工具命令（experiments/finchina_backfill_index.py）

```bash
python experiments/finchina_backfill_index.py --plan          # 计划+存量体检（0分）
python experiments/finchina_backfill_index.py --check         # 全量核对只出报告不写库
python experiments/finchina_backfill_index.py --run --only X  # 执行补齐（先验后写）
python experiments/finchina_backfill_index.py --verify        # 库内独立校验（0分）
python experiments/finchina_backfill_index.py --adjudicate 'CODE:rename=官网真名'
python experiments/finchina_backfill_index.py --audit all     # 全库↔财汇初筛（1分/只）
python experiments/finchina_backfill_index.py --probe         # 无K线+有ETF：别名探测+ETF自证
```

- BACKFILL_PLAN（脚本内）= 计划表；CODE_MAP_OVERRIDE（finchina.py）= 码映射；裁决日志 `data/finchina_adjudications.json`
- **先验后写**：内存全验过才 DELETE+INSERT 同事务，失败库不动幂等可重跑
- 降级链：BaoStock → AKShare → CSIndex → 东财 → **财汇**（`index_kline.py`）→ ETF 兜底；财汇只在其他源全失败时触达（fail-safe 核对不过返 None）

## 6. 每日常态（300 分预算下的推进节奏）

1. 12:00 fetch_data（幂等自愈任务 fc5970b2 第①步）：降级链自动接力断流指数（消耗取决于断流规模）
2. 12:00 `experiments/finchina_sediment.py --nav-check`（cron fc5970b2 第②步）：15 只修复标的 nav 增量沉淀 + 背离巡检（~15 分；干净静默，背离 exit 1 详细报告）
3. fetch 后跑 `--verify` 或对比停更清单 → 缺口清单
4. 有财汇数据的缺口：按预算每日补 1-2 只（rebuild 18 分/只）；**无数据源的接受现状**（ETF K 线兜底覆盖下游，无实际缺口）
5. 新发现疑似错码 → 别名探测（免费试错）→ 数据自证 → 官网核实 → 裁决闭环

## 7. 数据沉淀节奏（2026-09-09 落地 `experiments/finchina_sediment.py`）

> 策略现实决定价值维度：选股/事件/宏观 alpha 已证伪 → 财汇价值不在"信号"，
> 在**对账锚 + 事件日历 + 结构监控**三类数据运维。子命令：`--import-cache`（首采 0 分）、
> `--nav-check [--check-only]`、`--events-weekly [--adopt]`、`--pool-structure`、`--status`。

| 动作 | 频率/成本 | 内容与去向 |
|------|----------|-----------|
| A. nav 对账锚 | 工作日 12:00 cron，批量 1 次 ≈2 分 | 15 只修复标的复权净值 → DB 表 `finchina_nav_anchor`；**批量 1 次调用**（target_fund 全量 + 17 天窗口 ≈255 行=2 分档，替代原逐只 15 次 15 分）；DB 修复价收益 vs nav 收益全史对比（阈值 max(3%, P99.9) cap 8%，已知事件日跳过，163208 QDII 溢价豁免，只对近 10 交易日告警）→ 背离=未重锚新事件/新污染。批量返回异常自动降级逐只 |
| B. 事件日历 | 每周一例行 step6，~4 分 | 分红+拆分批量各 1 次调用（22 只并集）→ 快照 `data/finchina_events_latest.json` + 与修复基线 diff；修复标的新事件→用户确认后 `--adopt` 并入基线再跑 repair --plan；8 池新事件→仅记录评估 |
| C. 池结构 | 每月第一个周一，~2 分 | 8 池行业配置（get_fund_industry_allocation）→ `data/finchina_pool_structure.json` + ≥10pp 漂移报告 |
| D. 机动 | 按需 | 停更指数 rebuild 18 分/只（现有规程 §6） |

**关键教训（2026-09-09）**：①get_fund_nav_series date 用「YYYY-MM-DD至YYYY-MM-DD」，end 传当天会因 nav T+1+ 发布滞后空手（用 T-1）；②call_subtool 返回 `body["data"]`，行在 `result["records"]["data"]`——按返回行数自估积分 `data.records.summary.return_records`；③极端行情日场内溢价噪声 1.6~2.4pp 属合法背离（阈值下限 3% 对齐 repair 黄金 gate），小额分红（D<3%）由事件日历兜底、nav 巡检只抓大额事件/污染。

**计费模型实测（2026-09-10 重大校准 + 09-11 分档收口）**：`get_fund_nav_series` **计费与数据量相关且大数据集跳档**——全区间 2130 行单次扣 **10 分**（网页核对 30 次无一例外，烧光 300 分额度）；短窗口 ≤50 行 = 1 分（09-09 实测）；**501~1000 行 = 3 分（09-11 实锤**：三年分段 733/729/654 行各计 3 分，台账估算与预期一致——分档模型四档 ≤50/51~500/501~1000/>1000 = 1/2/3/10 分全部坐实）。台账 `_estimate_cost` 第 4 档（>1000 行=10 分）已对齐。**三条铁律**：①该工具**翻页参数无效**，全区间一次拉只返回前 1000 行且每次重复计费（30 次烧 300 分事故）——**长区间必须分段拉**（`_pull_nav_history.py` 按 3 年分段 ~730 行/段=3 分/段，全史 9 分封顶）；②**批量 target_fund 是省分核心手段**（15 只 17 天窗口批量 1 次 ≈255 行=2 分 vs 逐只 15 分，事件/池结构工具同理）；③行内 `fund_code` 字段（'515450.SH' 剥后缀）是批量返回的归属键。
