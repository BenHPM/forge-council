# sim-trading-orchestrator

模拟盘生命周期编排器。封装三策略模拟盘的完整操作知识：
状态文件映射、命令模板、信号语义差异、fill 变体、定时安排。

**省 token 原理**：三策略的 init/signal/fill/status/summary 命令碎片散落在
`CLAUDE.md` 指令块 + 代码注释 + memory 中，每次 session 进入模拟盘任务都需
重新拼凑。Skill 将其编码为策略决策树 + 命令模板，召唤时一次性灌入。

---

## 1. 策略决策树

| 策略 | 状态文件 | signal 命令 | 信号语义 | fill 方式 |
|------|---------|------------|---------|----------|
| **V1** (ETF 轮动) | `data/paper_trade.json` | `paper_trade signal` [--tsf] [--no-vol-adjust] | 截面排名 → Top N BUY，其余 SELL | 手动 fill 或信号内自动成交 |
| **结构性牛** (A 轨) | `data/structural_bull_paper.json` | `structural_bull signal` [--dry-run] | 等权再平衡，不择时，sell_hint 执行建议 | `fill-auto`(影子账户自动，2026-08-25起) 或手动 fill + `--d-track` |
| **缠论方案 A** (B 轨) | `data/structural_bull_chanlun_paper.json` | `chanlun signal --file <path>` [--dry-run] | 目标持仓 vs 实际持仓差异 → B1/B2 买 / S1 卖 / 空仓吃现金 | `fill-auto`(自动) 或手动 fill |

### 选择策略

```
问：当前要操作哪个策略？
├── V1（ETF 轮动）→ 状态文件 data/paper_trade.json
│   └── 信号命令：paper_trade signal [--tsf] [--no-vol-adjust] [--trailing-stop N]
├── 结构性牛（等权行业暴露）→ 状态文件 data/structural_bull_paper.json
│   └── 信号命令：structural_bull signal [--dry-run]
└── 缠论方案 A（8 池 + 缠论择时）→ 状态文件 data/structural_bull_chanlun_paper.json
    └── 信号命令：chanlun signal --file data/structural_bull_chanlun_paper.json [--dry-run]
```

---

## 2. 生命周期模板

所有策略共享同一生命周期，只是各步骤的实现不同：

```
init → signal → fill → status → summary
```

### 2.1 init（初始化账户）

```bash
# V1
PYTHONIOENCODING=utf-8 python -m etf_quant.paper_trade init --capital 10000

# 结构性牛
PYTHONIOENCODING=utf-8 python -m etf_quant.paper_trade init --file data/structural_bull_paper.json --capital 10000

# 缠论方案 A
PYTHONIOENCODING=utf-8 python -m etf_quant.paper_trade init --file data/structural_bull_chanlun_paper.json --capital 10000
```

> **注意**：V1 和结构性牛/缠论的 init 都是 `paper_trade init`，区别仅在于 `--file` 参数。
> 三策略共享 `paper_trade` 的 init/fill/status/summary 基建，各自只实现 signal。

### 2.2 signal（生成信号）

#### V1 — 截面排名模型

```bash
# 默认模式（V1 截面排名 + vol-adjust + trailing-stop 5%）
PYTHONIOENCODING=utf-8 python -m etf_quant.paper_trade signal

# V2 模式（实验性；仅 standalone 可信，hybrid/filter 含先知泄漏已废弃）
PYTHONIOENCODING=utf-8 python -m etf_quant.paper_trade signal --tsf --tsf-mode standalone

# 关闭风控（纯 V1 基线）
PYTHONIOENCODING=utf-8 python -m etf_quant.paper_trade signal --no-vol-adjust --trailing-stop 0
```

信号内部流程：加载 K 线 → 计算因子 → 训练/预测 → 检测 regime → 计算仓位 → 检查 trailing stop → 生成信号 → 自动模拟成交 → 记录到 tracker → 保存快照。

#### 结构性牛 — 等权再平衡

```bash
# 正常生成信号（检查是否到调仓日）
PYTHONIOENCODING=utf-8 python -m etf_quant.strategies.structural_bull signal

# 预览（不更新调仓状态）
PYTHONIOENCODING=utf-8 python -m etf_quant.strategies.structural_bull signal --dry-run
```

信号逻辑：检查当前日期是否到达调仓日（默认 60 交易日≈季度）→ 是则生成等权再平衡信号（每只 1/6）→ 输出 BUY/SELL/HOLD + sell_hint 执行建议。

> **不择时**：始终满仓，regime 不改变仓位比例。D 轨卖点优化在执行层（fill）。

#### 缠论方案 A — 目标持仓 diff

```bash
# 盘后诊断 + 调仓信号（写入状态文件）
PYTHONIOENCODING=utf-8 python -m etf_quant.strategies.chanlun signal --file data/structural_bull_chanlun_paper.json

# 预览（不写状态）
PYTHONIOENCODING=utf-8 python -m etf_quant.strategies.chanlun signal --file data/structural_bull_chanlun_paper.json --dry-run
```

信号逻辑：
1. 对 8 池每只 ETF 独立运行缠论状态机（B1/B2 买 → hold, S1 卖 → cash, insufficient data → cash）
2. 计算 target_hold set vs actual_hold set
3. to_sell = actual - target, to_buy = target - actual
4. 写入 BUY/SELL 信号到状态文件（含 reference price）
5. 每只固定 1/8 仓位

### 2.3 fill（记录成交）

#### 手动 fill（V1 / 结构性牛 / 缠论通用）

```bash
# 买入（默认 BUY）
PYTHONIOENCODING=utf-8 python -m etf_quant.paper_trade fill \
    --file <state_file> --code <code> --price <price> --shares <shares>

# 卖出（显式方向）
PYTHONIOENCODING=utf-8 python -m etf_quant.paper_trade fill \
    --file <state_file> --code <code> --price <price> --shares <shares> --side SELL

# D 轨卖点优化（结构性牛专用）
# --d-track high：冲高挂单成交（挂限价卖单在冲高≥0.5%，miss 则收盘卖）
# --d-track close：收盘卖（基准对照）
PYTHONIOENCODING=utf-8 python -m etf_quant.paper_trade fill \
    --file data/structural_bull_paper.json --code 512690 --price 8.80 --shares 100 --d-track high
```

> **重要**：结构性牛和缠论的 fill 必须传 `--file` 指向各自的状态文件。V1 的 fill 可以省略 `--file`（默认 data/paper_trade.json）。

#### 自动 fill-auto（缠论方案 A 专用）

```bash
# 自动成交（次日 11:30 收盘价，幂等）
PYTHONIOENCODING=utf-8 python -m etf_quant.strategies.chanlun fill-auto \
    --file data/structural_bull_chanlun_paper.json

# 指定执行日期（覆盖自动计算的下一个交易日）
PYTHONIOENCODING=utf-8 python -m etf_quant.strategies.chanlun fill-auto \
    --file data/structural_bull_chanlun_paper.json --force-date 2026-08-21
```

fill-auto 执行规则：
- **BUY**：`int(cash * weight / price / 100) * 100`（现金 × 1/8 权重，手数取整）
- **SELL**：清空全部持仓，`d_track='close'`
- **幂等**：只处理 `executed` 不为 True 的信号
- **跳过条件**：无下一交易日 / 无 30 分钟 K 线数据 / 现金不足 / SELL 时无持仓
- **价格来源**：次日 11:30 AM 的 30 分钟 K 线收盘价（非当日收盘价，避免前瞻偏差）

> 15:30 cron 任务正是 `chanlun signal` + `fill-auto` 的组合，形成方案 A 的日级闭环。

#### 自动 fill-auto（等权池影子账户，2026-08-25 起）

```bash
# 自动成交（次交易日 11:30 上午收盘价，幂等）
PYTHONIOENCODING=utf-8 python -m etf_quant.strategies.structural_bull fill-auto

# 回填历史批次（force_date 同时锁定执行日与成交日期）
PYTHONIOENCODING=utf-8 python -m etf_quant.strategies.structural_bull fill-auto --force-date 2026-08-18
```

与 chanlun fill-auto 同口径（执行日=信号日后最近交易日、11:30 价、幂等），差异两点：
- **两段处理**：SELL 全部先行腾资金 → BUY 共用卖出后现金快照（季度调仓"卖8买8"不透支；方案A是单段共用处理前现金）
- **触发源**：仅季度再平衡产生信号（无择时）；依赖 `paper_trade.cmd_fill(fill_date=...)` 落带历史日期

详见 `docs/equal-weight-shadow-fill-auto.md`。

### 2.4 status（查看持仓和收益）

```bash
# V1
PYTHONIOENCODING=utf-8 python -m etf_quant.paper_trade status

# 结构性牛
PYTHONIOENCODING=utf-8 python -m etf_quant.paper_trade status --file data/structural_bull_paper.json

# 缠论方案 A
PYTHONIOENCODING=utf-8 python -m etf_quant.paper_trade status --file data/structural_bull_chanlun_paper.json
```

输出：持仓明细（code / name / shares / avg_cost / 现价 / 盈亏）+ 账户总览（现金 / 市值 / 总资产 / 收益率）+ 跟踪止损回撤（如启用）。

### 2.5 summary（每日盘后总结）

```bash
# V1
PYTHONIOENCODING=utf-8 python -m etf_quant.paper_trade summary

# 结构性牛（含 D 轨卖点优化实盘增量统计）
PYTHONIOENCODING=utf-8 python -m etf_quant.paper_trade summary --file data/structural_bull_paper.json

# 缠论方案 A
PYTHONIOENCODING=utf-8 python -m etf_quant.paper_trade summary --file data/structural_bull_chanlun_paper.json
```

输出：当日信号回顾 + 持仓变动 + 收益统计 + 累计指标。结构性牛的 summary 额外输出 D 轨冲高卖出相对收盘卖的实盘增量统计。

---

## 3. 信号语义差异（三策略对比）

这是最容易被混淆的部分，Skill 编码为对照表：

| 维度 | V1 | 结构性牛 | 缠论方案 A |
|------|----|---------|-----------|
| **选股逻辑** | LightGBM 截面排名，Top N | 等权行业暴露，不选股 | 缠论状态机（B1/B2 买 / S1 卖） |
| **仓位规则** | 全仓 Top N（默认 top_n=2） | 等权 1/6（每只） | 固定 1/8（每只） |
| **择时** | regime + vol-adjust + trailing-stop | 无（始终满仓） | 有（S1 卖出后吃现金） |
| **调仓频率** | 15 个交易日 | 60 个交易日（季度） | 信号触发即调 |
| **BUY 含义** | 模型选出排名靠前的 ETF | 新进入等权池的 ETF | 缠论买点（B1/B2）确认 |
| **SELL 含义** | 模型选出排名靠后的 ETF | 退出等权池的 ETF | 缠论卖点（S1 顶背驰）或非买点转现金 |
| **HOLD 含义** | 继续持有（仍在 Top N 内） | 继续持有（仍在池内） | 继续持有（仍在持仓状态） |
| **输出格式** | pred_prob 排序的 BUY/SELL/HOLD 列表 | 再平衡信号（BUY/SELL/HOLD）+ sell_hint | 目标持仓 vs 实际持仓差异 → BUY/SELL |
| **自动执行** | signal 命令内含自动模拟成交 | 无（需手动 fill） | fill-auto（次日 11:30 自动执行） |
| **状态机** | 无（纯模型输出） | 无（纯规则输出） | 每只 ETF 独立状态机 |

---

## 4. 定时安排

| 时间 | 触发 | 执行内容 | 策略 |
|------|------|---------|------|
| 每交易日 08:00 | cron (fa9ac6a3) | `fetch_data.py` 一键数据更新 | 全部策略 |
| 每交易日 15:30 | cron (20fe4a1d) | `chanlun signal` + `fill-auto` + `structural_bull fill-auto` | 缠论方案 A + 等权影子账户 |
| 每周一 18:00 | cron (0472a2b0) | C4 跨源对账 + 结构性牛调仓检查 + 方案 A 信号命中率回验 + 黄金基本面刷新 | 全部策略 |

> **注意**：V1 模拟盘定时任务已于 2026-08-09 停用（signal_tracker 命中率 -1.90% p=0.035 显著为负）。signal_tracker 模块和数据保留，可手动查询。

---

## 5. 跨周期对账（缠论方案 A）

方案 A 有一个**跨周期预注册**机制，用于验证缠论择时信号的有效性：

- 文档：`docs/chanlun-cross-cycle-preregistration.md`
- 核心思想：在信号发出时预注册"如果 X 条件满足则判定为成功"，后续验证
- 预注册内容包括：标的池、验证条件、评估窗口、统计阈值
- 执行方式：`chanlun track` 子命令（两口径回验，ref_return vs exec_return，阈值 20 条到期信号）

---

## 6. 状态文件结构

三策略共享同一 JSON 状态结构（`paper_trade.py` 的 `_PAPER_DEFAULT`）：

```json
{
    "account": {"initial_capital": 10000, "cash": 10000, "created_at": "..."},
    "positions": { "<code>": {"shares": N, "avg_cost": X, "name": "...", "signal_price": X, "d_track": "..." } },
    "signals": [ {"date": "...", "code": "...", "action": "BUY", "signal_price": X, "executed": false, ...} ],
    "fills": [ {"date": "...", "code": "...", "side": "BUY", "price": X, "shares": N, ...} ],
    "daily_snapshots": [ {"date": "...", "total_value": X, "cash": X, ...} ],
    "trades": [ {"date": "...", "code": "...", "action": "BUY", ...} ],
    "meta": {"version": 1, "strategy": "v1", "last_rebalance": "..."}
}
```

三策略的状态文件：
- `data/paper_trade.json` — V1（strategy: "v1"）
- `data/structural_bull_paper.json` — 结构性牛（strategy: "structural_bull"）
- `data/structural_bull_chanlun_paper.json` — 缠论方案 A（strategy: "chanlun_plan_a"）

> **状态文件隔离**：`--file` 参数让三策略各自独立运行，互不干扰。fill/status/summary 命令都支持 `--file`。

---

## 7. 快速参考：常用操作组合

### 新建策略模拟盘

```bash
# 1. 初始化（1万本金）
python -m etf_quant.paper_trade init --file <state_file> --capital 10000

# 2. 生成信号
python -m etf_quant.<strategy_module> signal --file <state_file>

# 3. 根据信号手动下单后记录成交
python -m etf_quant.paper_trade fill --file <state_file> --code <code> --price <price> --shares <shares>

# 4. 查看持仓
python -m etf_quant.paper_trade status --file <state_file>

# 5. 盘后总结
python -m etf_quant.paper_trade summary --file <state_file>
```

### 缠论方案 A 日级闭环（cron 替代）

```bash
# 信号 + 自动成交
python -m etf_quant.strategies.chanlun signal --file data/structural_bull_chanlun_paper.json
python -m etf_quant.strategies.chanlun fill-auto --file data/structural_bull_chanlun_paper.json

# 查看 + 总结
python -m etf_quant.paper_trade status --file data/structural_bull_chanlun_paper.json
python -m etf_quant.paper_trade summary --file data/structural_bull_chanlun_paper.json
```

### 数据一致性诊断

```bash
# 健康检查（DB 门禁 + JSON 一致性 + cron 漏跑检测）
python -m etf_quant.daily_report --health

# 修复 tracker 缺失信号
python -m etf_quant.daily_report --repair-tracker

# 修复 pool_codes 缺失
python -m etf_quant.daily_report --repair-pool

# 查看执行日志
python -m etf_quant.daily_report --log
```

---

## 8. 工程约束

1. **Windows GBK 终端**：所有 CLI 命令前加 `PYTHONIOENCODING=utf-8`，或确保 Python 启动时 `sys.stdout.reconfigure(encoding='utf-8', errors='replace')` 已执行。
2. **fill 手数取整**：A 股 ETF 最小交易单位 100 股，shares 必须是 100 的倍数。
3. **fill-auto 幂等**：重复运行不会重复成交（已执行的信号 `executed=True` 会被跳过）。
4. **状态文件不提交 git**：`data/*.json` 均在 `.gitignore` 中，新机器的状态文件需从备份恢复或手动初始化。
5. **V1 signal 已停用**：2026-08-09 停用定时任务，模块和数据保留可手动运行，但命中率显著为负（10d alpha -1.90% p=0.035）。
