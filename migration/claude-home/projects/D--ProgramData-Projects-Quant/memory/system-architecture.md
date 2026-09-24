---
name: system-architecture
description: 完整量化系统4域12模块架构 — 2026-07-07 重构后更新
metadata: 
  node_type: memory
  type: project
  originSessionId: 7d6a9fae-7ed1-4e25-899b-4c18f3f14675
---

## 4域12模块架构（2026-07-07 重构后）

### 📊 研究域（离线开发）
1. **数据层** — `etf_quant/data/`
   - ETF Skill（腾讯财经→新浪财经 K线 + 东方财富元数据 + AKShare持仓）
   - 实时行情（腾讯 push API）
   - 北向资金 / 融资融券 / 估值 / 基本面
   - 数据加载器（loader.py，ETF/指数/个股K线 + 北向资金 + 持仓历史）
2. **存储层** — `etf_quant/db/`
   - MarketDB 门面类 → schema / kline / metadata / flow 子模块
3. **因子层** — `etf_quant/factors/`
   - FactorPipeline 统一编排（8 stage）+ compute_etf_rotation_factors（回测管线入口）
   - ETFFactors + StockFactors + CommodityFactors + SentimentFactor
   - ETFFeatureEngine（非线性交互） + ETFSpecificFactors（折溢价/换手率）
4. **模型层** — `etf_quant/models/`
   - LightGBM Walk-Forward（ETFSelector 主力）
   - StockPicker / RLSelector / LLMSelector
5. **回测层** — `etf_quant/backtest/`
   - engine.py + types.py + report.py
   - backtest_utils.py（纯 re-export 兼容层，逻辑已迁移）

### 🎯 决策域（每日运行）
6. **策略层** — `etf_quant/orchestrator.py` + `etf_quant/regime.py` + `etf_quant/strategies/`
   - StrategyOrchestrator（编排器，替代原 ETFRotationStrategy 上帝类）
   - MarketRegimeDetector（三维度：趋势+波动率+北向资金，P1-P6改进）
   - TrendFollowingStrategy（双均线趋势跟踪）
7. **信号层** — `etf_quant/signals/` + `etf_quant/signal_builder.py`
   - SignalGenerator + AccountConfig + MultiAccountSignalManager
   - signal_builder.py（交易信号生成，从 main.py 提取）
8. **风控层** — `etf_quant/portfolio.py` + `etf_quant/events.py`
   - DynamicPositionSizer（regime仓位 × 事件折扣 = 最终仓位）
   - EventDrivenRiskControl（财报季/长假/持仓大跌/异常波动/限售解禁）

### ⚡ 执行域
9. **执行层** — `etf_quant/execution.py`
   - 订单生命周期 + 滑点追踪 + 涨跌停检测
10. **模拟盘** — `etf_quant/paper_trade.py`
    - 1万本金手动跟单

### 📈 评估域
11. **归因层** — `etf_quant/attribution.py`
    - 择时/选股/行业/因子/成本拆解
12. **监控层** — `etf_quant/health.py` + `etf_quant/signal_tracker.py`
    - 模型健康 + 策略衰减检测
    - 信号命中率追踪

### 🔧 支撑层（跨域）
- **数据获取** — `etf_quant/data_fetcher.py`（ETF K线拉取+降级，从 main.py 提取）
- **个股挖掘** — `etf_quant/stock_mining.py`（爆发力排名，从 main.py 提取）
- **配置** — `etf_quant/config.py`（re-export 门面）
  - config_data.py（ETF_POOL / INDEX_TO_ETF / ETF_NAMES — 懒加载代理，import时零副作用，DB为空报错）
  - config_backtest.py（BacktestConfig）
  - config_factor.py（FactorConfig / FACTOR_TOGGLES / QLibFactorConfig）
  - config_model.py（ModelConfig / RLConfig / LLMConfig / SentimentConfig）
- **兼容层** — `etf_quant/main.py`（ETFRotationStrategy 薄包装器，委托到 StrategyOrchestrator）

## DB 层架构 — `etf_quant/db/`
- `schema.py` — 建表 SQL + init_tables()
- `kline.py` — 日K线 CRUD + 拉取日志 + 数据新鲜度
- `metadata.py` — 基金元数据 + 候选池 + 持仓 + 指数主表
- `flow.py` — 北向资金 + 实时快照 + 份额变动 + 融资融券
- `__init__.py` — MarketDB 门面类（委托到子模块，公共 API 不变）

## 当前最优配置
- 见 [[best-config]] — regime+vol+ts5%，3.5年年化67.40%/夏普4.62/回撤5.91%

## 待实现
- 自动下单（需券商 API，用户待确认）

## Why: 4域12模块架构让模块职责清晰，消除上帝类和跨层粘连。
## How to apply: 新对话可基于此架构图定位模块位置，理解数据流向。
