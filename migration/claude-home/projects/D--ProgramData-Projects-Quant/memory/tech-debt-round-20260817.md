---
name: tech-debt-round-20260817
description: P1/P2 技术债收敛轮（2026-08-17）：补 6 模块测试 + 快照保留策略 + 依赖版本治理 + 废弃/休眠表标注 + factor 两处修复
metadata: 
  node_type: memory
  type: project
  originSessionId: daa6bf06-7f72-482a-8a6b-9e06e87f9e82
  modified: 2026-08-17T13:16:12.338Z
---

# P1/P2 技术债收敛轮（2026-08-17）

> 背景：结构审查 + 深层技术债审查暴露的问题按优先级处理（P1=测试覆盖缺口，P2=快照/依赖/废弃表）。已全部完成并提交（d2fe63a + 5a3fef0），全量 218 passed。

## 已完成

1. **测试覆盖补齐（6 个此前 0 测试的模块）**：`tests/test_chanlun.py`（17）/`test_regime.py`(5)/`test_paper_trade.py`(5)/`test_daily_report.py`(5)/`test_factor_pipeline.py`(8)/`test_db_flow.py`(4)。风格对齐 tests/test_core.py（中文注释 + 纯函数断言 + 直跑 `__main__` + pytest 双 runner）。
   - **缠论测试方法论沉淀**：合成 pivot 插值（`_piv_kline` "H"/"L" 转折点）比直线段/三角波可靠（直线段每区≤3 分形/2 笔不足）；B3/S1 直接构造 bis 喂 `find_buy_points`/`find_sell_points` 更可控；状态机 mock `chanlun.run_chanlun` 测分支。

2. **快照保留策略（realtime_snapshot）**：`etf_quant/db/flow.py` 写入即裁剪——每 code 每交易只留最新一条（`GROUP BY code, date(snapshot_at)` 留 MAX rowid）+ 超 `SNAPSHOT_RETENTION_DAYS=365` 天删除。存量 16.1 万行→9.5 万行收敛。**理由：快照无盘中消费方（唯一读者 data_health C6 只 COUNT），日级 IOPV/溢价率即够**。gold_fund_london/dxy_snap 已限流 1 次/天（`_snapshot` 当天有则跳过），无需改。

3. **依赖版本治理**：数据源依赖锁到已验证版本——`akshare==1.18.64`（关键接口 8/8 实测齐全：index_stock_cons_weight_csindex / stock_zh_index_daily / bond_zh_us_rate / macro_usa_cpi_yoy / macro_china_foreign_exchange_gold / spot_golden_benchmark_sge / macro_cons_gold / forex_hist_em）、`baostock==0.9.2`。pyproject.toml + requirements.txt 双处同步 + 策略注释。科学计算库保留弹性区间。akshare 自身传递依赖有 alpaca-trade-api↔websockets<11 冲突（预存无害）。

4. **废弃/休眠表标注**：
   - `northbound_holdings`（0 行）— C2 已废弃（[[nb-holdings-deprecated]] 延续），表结构保留供南向 004/005 复用，schema.py DDL 已加标注。
   - `valuation_cache`（0 行）— **休眠表而非死表**：`fetch_valuation`/`fetch_valuation_batch` 在管线中**零调用方**（`FACTOR_TOGGLES['valuation_snapshot']` 亦无引用），写入从未触发。东财 datacenter/push2 接口本身可用（600519 实测 PE_TTM≈19.85）。工具函数保留可按需调用，勿误删。
   - `instrument_quarantine`（0 行）— 隔离区健康空（A4 契约），非异常。

5. **factor 两处修复（agent 报告后）**：① `compute_etf_rotation_factors({})` 空 dict 崩溃（`pd.concat([])`）→ 入口守卫恒返回空，且放缓存读取之前（fail-closed 不命中陈缓存）；② `_compute_factor_fingerprint` 纳入 nb_flow 内容哈希+截止日（同 etf_data 不同北向数据曾命中同一缓存键，NB_CROSS_* 可能被陈旧缓存串用——规范 8 同类）。

## 遗留（需要人工决策，未代改）

- **paper_trade `cmd_fill` 信号残留劫持**：按 `(code, today)` 匹配 signals（不看已执行），加仓 BUY 信号残留会使后续 SELL 填充被当成 BUY（300→450）。测试已改为卖前清 signals。这是生产行为，非测试问题——若实盘连续手动操作同 code 需留意。
- **turn/iopv 未传入 combined**：`ETFSpecificFactors.calc_all` 在拼合后找不到 `turn`/`iopv` → TURN_MA5/TURN_RATIO/TURN_MOM/PREMIUM_* 在该管线路径是死代码（数据依赖未接线）。
- **daily_report cron 漏跑检测无假日历**：长假会误报（告警疲劳）。
- 相关：[[gold-fundamentals-module]]、[[chanlun-signal-research]]、[[nb-holdings-deprecated]]