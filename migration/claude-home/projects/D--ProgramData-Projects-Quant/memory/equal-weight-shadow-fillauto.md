---
name: equal-weight-shadow-fillauto
description: 等权池影子账户 fill-auto（2026-08-25）— 结构性牛模拟盘零人工自动成交，与方案A同口径可比
metadata: 
  node_type: memory
  type: project
  originSessionId: 124a5764-bd5d-44f2-8312-ca6ed330b2d3
  modified: 2026-08-25T07:04:21.219Z
---

# 等权池影子账户 fill-auto（2026-08-25 落地）

结构性牛等权池模拟盘（`data/structural_bull_paper.json`）获得方案A同口径的自动成交记录能力，零人工数据积累。机制文档：`docs/equal-weight-shadow-fill-auto.md`。

**Why:** 用户要求等权池与方案A从 2026-08-17 同一起点积累可比数据——两轨执行口径统一后，ref_return/exec_return 可直接横向对比，未来按方案A预注册阈值（20条到期信号）做切换决策时有干净证据。

**How to apply:**
- 命令：`python -m etf_quant.strategies.structural_bull fill-auto`（幂等；回填加 `--force-date YYYY-MM-DD`，同时锁定执行日与成交日期）
- 口径：未执行信号 → 执行日=信号日后最近交易日 → 11:30 上午收盘价（复用 `chanlun._next_trading_date/_morning_close`，经模块级薄包装懒导入规避循环依赖）
- 与方案A差异：两段处理（SELL 全部先行腾资金 → BUY 共用卖出后现金快照），方案A是单段共用处理前现金
- 支撑改动：`paper_trade.cmd_fill(fill_date=...)` 回填日期参数
- 自动化：15:30 cron 任务 20fe4a1d 第 6 步
- 回填事实：2026-08-17 信号（8只等权 w=0.125，signal_price=08-17收盘价）→ 08-18 11:30 成交 8 笔，隔夜漂移平均 -1.06%，现金余 373.54 元；旧状态备份在 `data/structural_bull_paper.backup-20260825.json`
- 干净重建含义：旧文件的 159928/516650 残留信号不进入影子账户历史

关联：[[chanlun-paper-tracker]] [[structural-bull-research]]
