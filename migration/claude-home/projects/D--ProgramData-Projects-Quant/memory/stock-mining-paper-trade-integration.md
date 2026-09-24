---
name: stock-mining-paper-trade-integration
description: 方案2：paper_trade signal 接入 pick_stocks，选定ETF后顺带挖掘持仓内黑马个股
metadata: 
  node_type: memory
  type: project
  originSessionId: 6f214d17-1750-447d-aec5-dc1c21e7cbad
  modified: 2026-08-04T06:17:46.372Z
---

# 黑马个股挖掘接入 paper_trade（方案2，2026-08-04）

## 决策
用户选方案2（而非方案1新增 main.py cron 任务）：在 paper_trade.py cmd_signal 生成 ETF 信号后，直接调 `etf_quant.stock_mining.pick_stocks` 挖掘所选 ETF 持仓内的黑马个股。"选中某ETF后再从其投资个股中挖黑马更好"。

## 实现
- `etf_quant/paper_trade.py` cmd_signal：信号打印后加 pick_stocks 块（`from etf_quant.stock_mining import pick_stocks`），传入 `date=predict_date.strftime('%Y-%m-%d')` + `BacktestConfig()`；无 A 股持仓（商品/海外ETF）打印说明；异常打印提示不中断。
- `etf_quant/db/metadata.py` get_holdings_at_date：目标报告期未公布（如8月初查Q2中报未发）时回退到该ETF最新可得报告期。

## 验证（tools/verify_pick_stocks.py）
- 商品ETF（161129/160723原油）→ 正确返回空
- 宽基ETF（510300）→ 返回3只个股：大全能源(sh.688303) 0.957、昊创瑞通(sz.301668) 0.938、通威股份(sh.600438) 0.930

## 关键坑
- `pick_stocks` 的 date 必须传字符串（'YYYY-MM-DD'），`pd.Timestamp` 会崩（stock_mining.py:106 用 `date[:10]` 切片）；传 date 可跳过单级 index 的 `get_level_values(1)` 崩溃
- 单日 latest_top 必须显式传 date，否则 stock_mining.py:73 对单级 index 调 get_level_values(1) 抛 "Too many levels"

## 状态
cron（fa9ac6a3/20fe4a1d）已切回 V1（`paper_trade signal` 裸命令），黑马个股由 signal 自动输出。

## 关联
- [[paper-trade-system]]
- [[cc-connect-cron-jobs]]
