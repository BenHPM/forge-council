---
name: best-config
description: 当前最优策略配置，回测验证结果。每次策略调整后更新此文件。
metadata: 
  node_type: memory
  type: reference
  originSessionId: 622a4ab9-8aaa-4a69-9a42-5542d2da4b5b
  modified: 2026-08-08T00:32:34.276Z
---

# 最优策略配置

> ## 🚨🚨 2026-08-08 冻结基准作废（_RANK 未来标签泄漏）——下方所有 74.2%/71%/64% 数字不可信
> 深挖 V1+V2 组合对照时发现双重 bug（详见 [[cross-section-off-truthy-bug]]）：
> ① `--cross-section` 默认值 `'off'` 是字符串，`if cross_section:` truthy 误判 → **文档认为
> "默认关闭"的 14 个 _RANK 截面排名因子一直开着**（冻结 V1 实际 32 特征含 _RANK，非 18 特征纯动量）。
> ② `exclude_from_rank` 漏掉 SHARPE_RET_20D/MOM_PERSIST_20D 两个**未来 20 天收益标签** → 产出
> `SHARPE_RET_20D_RANK`/`MOM_PERSIST_20D_RANK` **先知特征**（用未来收益排名预测未来收益排名）。
> → **74.2%/5.79/4.31% 的"动量 alpha"大部分是泄漏虚假值**。修复后真实 V1（18 特征纯动量）**年化 -2.14%，D 级亏损**。
> 两个 bug 已修（truthy 判断 + 前缀排除未来标签），泄漏缓存已隔离。下方全部历史数字（含
> B2 段的 74.2%、index_kline 段的 71%、D3 段的 64%）均建立在 _RANK 泄漏上，**全部作废**。
> 命令 `run_backtest.py --etf-only --etf-pool --regime --vol-adjust --trailing-stop 0.05` 现在
> 跑出的是干净 18 特征结果（见最下方「2026-08-08 干净基准」段，回测确认中）。

> ## 🔥 2026-08-07 B2 手工金标准修复 _prepare_index open/close 列序错位后复核（历史基线，含 _RANK 泄漏已作废）
> B2 独立推导金标准（test_regression_engine_manual_golden.py，6 场景手工算 equity）
> 抓到 engine.py `_prepare_index` 的 `d, c = tup[0], tup[1]` 按 itertuples 列序取到
> **open 而非 close**（注释写 close，flat OHLC 时 open==close 掩盖 bug），净值市值/
> 止损判定/跟踪止损 peak 全用开盘价偏离"当日 close"文档语义。修复为 `tup.date, tup.close`
> 列名定位后 V1 升至 **~74.2% / ~5.79 / ~4.31% / A+**（两次复现 74.41/5.80/4.31 +
> 73.97/5.78/4.31，±0.22pp 噪声内；close 触发风控更精准，回撤 5.37%->4.31%）。
> B4 快照 engine_golden_trades.json 重新生成为 close 语义，旧 open 快照备份
> bak-open-semantics.json。命令不变：`run_backtest.py --etf-only --etf-pool --regime
> --vol-adjust --trailing-stop 0.05`。
> ⚠️ **回测存在 ±0.5pp 复现噪声**（疑似 LightGBM OpenMP 归约非确定性）——引用基准
> 数字注明范围，勿当精确值。
> 下方 index_kline+ledger 段（~71%）、D3 清理段（~64%）、TDX 回填段均为历史基线
> （均含 open bug，非严格可比）。
> 🚨 **2026-08-08 更正**：本段 74.2% 实测含 _RANK 未来标签泄漏（见顶部作废段），
> close 语义修复本身正确，但数字不可信，仅保留为 open/close bug 修复记录。


> ## 2026-08-07 D3 前瞻因子清理后复核（历史基线）
> 删除 ETF_SCALE_RANK（用当前规模快照做历史回测，前瞻）+ NB_HOLDING_OVERLAP
> （北向持仓维度已废弃为空），重跑 V1 冻结命令（三次复现取中位）：
> **V1 = ~63.9% / ~4.95 / ~5.1% / A+**（复现范围 63.3-64.4%，±0.5pp 噪声）。
> ⚠️ 该数字在 index_kline 修复（59ff28d）之前测得——当时 40 个指数槽被撞码个股
> 污染、持仓成分错位，修复后 V1 升到 ~71%。原 74.04%/5.41/5.28% 含前瞻虚高
> ~10pp 年化（≈1/7 基准）。命令不变。

> ## 2026-08-04 TDX全量回填后复核（历史基线）
> 分两阶段补齐真实成交额：①腾讯 newfqkline（2023-12-11 至今，157,501 行）；
> ②**TDX 全量替换**（2015 至今全部真实成交额，替换 volume*close*100 估算值 +
> 填补 2023-04~12 原"8个月无解缺口"段，211,647 行，commit 6fd0560+2cfbb55）。
> 重跑 V1：**V1 = 74.04% / 5.41 / 5.28% / A+**（腾讯回填后 73.14%，年化 +0.90%）。
> ⚠️ 该数字含 ETF_SCALE_RANK 前瞻，2026-08-07 删因子后已回落至 ~64%。

> ## 2026-08-02 晚：孤儿残股 bug 修复后重调优（历史基线）
> 引擎 bug 修复后（[[engine-orphan-share-bug]]），V1 配置成为最优，此前所有 V2/tsf/P7/cap 调优均基于 buggy 数据。
>
> | 配置 | 年化 | 夏普 | 回撤 | 评级 | 说明 |
> |------|------|------|------|------|------|
> | **V1 base(无tsf): regime+vol+ts5%** | **77.94%** | **5.49** | **4.14%** | A+ | ★当时最优，全面超V2（amount补齐后73.14%/5.41/5.28%） |
> | V2-base(tsf) | 73.62% | 4.87 | 4.58% | A+ | tsf净负贡献(-4.3%年化) |
> | V2+P7(0.3) | 69.56% | 4.83 | 4.13% | A+ | P7净负贡献(-4.0%年化) |
> | V2+P7+35%cap | 71.72% | 4.84 | 4.93% | A+ | max-single-pct净负 |
> | V1+P7(0.3)[no-tsf] | 70.36% | 5.35 | 5.46% | A+ | P7对V1也是负贡献 |
> | V1-random(seed42) | 4.65% | 0.15 | 25.29% | C | 随机基线，证明因子alpha真实 |
> | V2-random(hybrid) | 72.47% | 4.86 | 4.58% | A+ | ⚠️无效：hybrid用pred_prob_raw绕过随机注入 |
>
> **核心结论**：
> 1. **V1(无tsf)是新最优**：77.94%/5.49/4.14%，命令 `run_backtest.py --etf-only --etf-pool --regime --vol-adjust --trailing-stop 0.05`
> 2. **tsf/P7/max-single-pct 全是净负贡献**：此前对抗幻影回撤(-25.9%)而设，真实回撤仅4.14%下无必要且拖累年化
> 3. **因子alpha真实且巨大**：V1-real 77.94% vs V1-random 4.65% = **+73%年化alpha**（推翻baseline-rebuild"因子无alpha"误判）
> 4. **V2-random(hybrid)无效**：选股用 pred_prob_raw（line892，随机注入前副本），random 注入的 pred_prob 未被使用，不能据此判V2无alpha
> 5. **P8(trend-decay)待查**：V1 base已含P8(默认开)，需补P8-off对比
>
> 详见 experiments/results/post_fix_retune.json

### 补充验证（2026-08-02 晚）：P8 保留 + V2-standalone 证伪
- **P8 非伪需求，保留**：V1+P8off 76.12/5.49/5.03 vs V1+P8on 77.94/5.49/4.14 -> P8 轻微正贡献（年化+1.82%，回撤-0.89%）。开关 （仅 _check_trend_decay_batch）
- **V2-standalone 证伪有效**：real 18.06% vs random 7.27% = +11% alpha（真实但远小于 V1 的 +73%）
- **V2 hybrid 收益主要来自 V1 部分**：hybrid(73.62%) >> standalone(18.06%)，0.3×V1_rank 贡献巨大，V2 独立贡献有限 -> V1 base 为何优于所有 V2 变体的根因
- V2-hybrid random 无效（选股用 pred_prob_raw，line 892，绕过随机注入）-> 此前所有 V2-hybrid 随机证伪结论作废。下方历史内容保留作记录，阅读以本段为准。

> ⚠⚠⚠ **数据基础已变（2026-08-02）** ⚠⚠⚠
> 本文档的所有回测数值基于 amount bug 修复前的 18 只高流动性大盘 ETF
> （流动性过滤少乘100，500万门槛实际=5亿真实成交）。
> bug 修复后 ETF 池扩至 217 只，500万门槛跑出年化52.98%/夏普2.58/回撤21.76%，
> 3.23% 回撤已不可复现。**下方所有数值需在新数据上重新验证后才可使用。**
> 详见 [kline-amount-bug-20260802](kline-amount-bug-20260802.md) 和
> [RAPS评审报告](../../d:/ProgramData/Projects/Quant/docs/raps-review-20260802.md)
> 阶段1基线重建完成后更新本文件。

## V2 最优配置（2026-07-18 因子向量化优化后验证）

### 回测参数
- `top_n_etf = 2`（集中持仓2只最强ETF）
- `rebalance_days = 15`（每15个交易日调仓）
- `train_window_days = 375`（Walk-Forward滚动训练窗口）
- `DATA_START = 2018-01-01`（数据加载起始）
- `EVAL_START = 2023-01-01`（回测评估起始）
- 流动性过滤：日成交额 ≥500万
- IC阈值：0.01（从0.02降低，保留41个特征）

### 模型参数（V1继承，Optuna V2搜索验证不如V1继承参数）
- n_estimators=415, max_depth=8, lr=0.019, num_leaves=48
- min_child_samples=30, subsample=0.8, colsample_bytree=0.8
- reg_lambda=1.0, reg_alpha=0.1, min_gain_to_split=0.0
- objective=huber

### V2 特有参数
- 标签：FUTURE_EXCESS_RET_5D（超额收益回归）
- 概率模式：rank（截面排名分位数）
- TSF模式：hybrid（V2×0.7 + V1×0.3）
- 持仓因子：启用（HOLDING_CONCENTRATION/HHI/SECTOR_DIV/MOMENTUM等）

### 风控组合
- **regime** — 三维度市场状态（趋势+波动率+北向资金）
- **vol-adjust** — 波动率自适应仓位（0.7~1.1线性插值）
- **trailing-stop 5%** — 从持仓最高价回撤5%卖出

### 3.5年回测结果（2023-01 ~ 2026-06-30, DATA_START=2018-01-01）
| 配置 | 年化 | 夏普 | 回撤 | 评级 |
|------|------|------|------|------|
| **V2+P7(0.3)+35%上限+满仓再分配：+nb-shock-sell 0.3 --max-single-pct 0.35** | **62.30%** | **4.41** | **4.06%** | **A+** |
| **V2+P7(0.3)+30%上限+满仓再分配：+nb-shock-sell 0.3 --max-single-pct 0.30** | **57.07%** | **4.71** | **3.23%** | **A+** |
| **V2最优：hybrid+rank+regime+vol+ts5%+IC=0.01** | **58.22%** | **4.13** | **8.77%** | **A+** |
| V2+35%上限+满仓再分配：--max-single-pct 0.35 | 59.64% | 3.98 | 6.64% | A+ |
| V2+30%上限+满仓再分配：--max-single-pct 0.30 | 51.30% | 3.87 | 5.71% | A+ |

**年化最优推荐：P7(0.3)+35%上限** — 年化62.30%/回撤4.06%
**夏普最优推荐：P7(0.3)+30%上限** — 夏普4.71/回撤3.23%（回撤极低）
**关键发现：满仓再分配后年化+5~8%，回撤仅+0.2~0.6%**

### 2026-07-18 因子向量化优化
- 持仓动量预缓存+numpy searchsorted：个股K线close/dates只转numpy一次
- merge_asof替代融资融券三重循环
- groupby.rank替代截面标准化for+transform(lambda)
- 去掉set(combined.index)避免MultiIndex set极慢构建
- 回测结果年化从62.41%微升到63.83%（numpy边界处理差异）

### 回撤优化实验结论（2026-07-17/18/19）
- **P7收紧trailing-stop是最有效的回撤优化**：流入突变收紧ts（5%→2.5%），流出突变放宽ts（5%→7.5%），回撤从8.76%→3.73%（-58%），年化降5%
- **满仓再分配方案**（2026-07-19）：预分配+1.5倍放宽解决2只ETF总仓位70%问题
  - 问题：max_single_pct=0.35 + top_n=2 → 每只35% → 总仓位70%，30%现金永远闲置
  - 方案：买入前预计算分配比例，严格执行上限后剩余资金均匀再分配，但单只不超过max_single_pct*1.5
  - 效果：年化+5~8%，回撤仅+0.2~0.6%
- 回撤保护(主动减仓)对单日暴跌无效——检测到时已跌完
- 止损后补仓(refill)效果差——用旧信号补仓可能补错ETF

### 事件驱动风控（2026-07-19集成）
- `--event-risk`日历模式：财报季1/4/8/10月+长假前2-5天降仓
- `--event-risk-full`完整模式：含持仓大跌/异常波动检测
- 事件风控仓位折扣与regime仓位调整协同（相乘）
- regime状态预计算缓存：O(1)查询，消除P7每日调用30%性能开销

### V2 vs V1 对比
- 年化：+2.38%（62.41% vs 60.03%）
- 夏普：+0.08（4.57 vs 4.49）
- 回撤：-3.86%（8.76% vs 4.90%，V2回撤更大）
- 卡玛：-5.14（7.12 vs 12.26）

### V2 关键发现
- IC阈值0.02→0.01是关键优化（41特征 vs 11特征，年化+7%）
- V2和V1的Top2选择有98.2%不同（V2提供独立信号）
- 11个基础因子在V2超额收益标签下Spearman仅0.005（几乎无区分力）
- 持仓因子对V2有显著正贡献（年化42.27%→55.45%）
- rank模式远优于sigmoid模式（62.41% vs 34.58%）
- hybrid alpha=0.7最优（V2权重0.7+V1权重0.3）
- sticky-hold V2下为负贡献（年化49.34%<基线65.15%，回撤仅降1.22%而年化降15.81%）；V2条件调仓已内置持仓粘性语义
- adaptive-rebalance V2下为负贡献（年化21.01%<基线65.15%）；V2条件调仓已替代此功能
- adaptive+sticky叠加V1+V2均验证过度保守（V2年化13.76%/夏普1.08/B+级）

---
## Why: 策略配置频繁迭代，需要一个单一真相源记录当前最优
## How to apply: 新会话讨论策略改进时，先读此文件了解基线；回测出新结果后更新此文件
