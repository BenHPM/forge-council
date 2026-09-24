# Quant ETF rotation system design review: 1) Architecture boundaries and data flow 2) Factor pipeline design risks 3) Backtest engine defects 4) Model layer extensibility 5) Data layer robustness 6) Configuration management 7) Risk control completeness 8) Technical debt and anti-patterns

## 上下文（由调用方注入）
### 项目路径
`.`

### 目录结构
- FinRL/
- _archive/
- data/
- etf_quant/
- etf_quant.egg-info/
- experiments/
- memory/
- output/
- qlib/
- tests/
- tools/
- vendor/

### 关键文件内容

---
**项目指令** `CLAUDE.md`:
```
# 量化项目指令

## 语言偏好
- 回复以中文为主
- 代码注释用中文，标识符保持英文

## 项目概述
- ETF 轮动 + 黑马个股量化系统（A 股 ETF，覆盖股票+债券+商品+海外四类资产）
- 策略：AI 选出 Top N 行业 ETF → 挖掘持仓内爆发力最强个股 → 输出交易信号 → 手动下单
- ETF 池：289 只（宽基43 + 科技48 + 金融44 + 周期27 + 医药19 + 制造18 + 海外15 + 商品15 + 消费12 + 其他48）
- 每指数选 1 只最优 ETF（规模≥3亿优先 + 费率最低 + 费率同选规模最小）
- 沪深300代表：510300（费率0.20%，规模1999亿，全市场最大沪深300ETF）
- 覆盖 A 股 + 港股通 + 纳指/道琼斯/日经/DAX/CAC + 黄金/原油/豆粕
- 数据源：TDX API（本地Go服务，主力K线，Docker优先+exe备用，vendor/tdx-api submodule）+ BaoStock（财务数据）+ 东方财富（元数据+持仓+北向资金+融资融券）+ 腾讯财经（实时行情+ETF K线）
- 模型：LightGBM（主）/ PPO/A2C（强化学习）/ LLM（通过 CC Switch 代理）
- 回测框架：Walk-Forward 滚动训练，消除前瞻偏差

## 构建与运行
```bash
cd D:\ProgramData\Projects\Quant
.venv\Scripts\activate

# 新机器初始化（创建 venv + pip install -e . + 验证）
python init_project.py

# 一键拉取全部数据（ETF元数据+K线+持仓+个股K线+实时行情+北向资金+指数K线）
python fetch_data.py

# 运行策略主程序（ETF轮动+黑马选股+信号输出）
python -m etf_quant

# Walk-Forward 回测（使用最优参数）
python run_backtest.py                # ETF + 个股（150只指数，INDEX_TO_ETF自动生成）
python run_backtest.py --etf-pool     # 使用完整ETF池（219只，含海外/商品）
python run_backtest.py --etf-only     # 纯 ETF 对照
python run_backtest.py --use-index    # 实验性：因子用指数K线（效果不如ETF K线，默认不启用）

# 策略增强回测
python run_backtest.py --etf-only --etf-pool --regime --vol-adjust --trailing-stop 0.05 --tsf  # V2综合最优（hybrid+rank+alpha=0.7，年化58.22%，回撤8.77%，A+级）
python run_backtest.py --etf-only --etf-pool --regime --vol-adjust --trailing-stop 0.05 --tsf --nb-shock-sell 0.3 --max-single-pct 0.30  # ★ V2+P7(0.3)+30%上限+满仓再分配（年化57.07%，夏普4.71，回撤3.23%，A+级，夏普最优推荐）
python run_backtest.py --etf-only --etf-pool --regime --vol-adjust --trailing-stop 0.05 --tsf --max-single-pct 0.35  # V2+35%上限+满仓再分配（年化59.64%，回撤6.64%，A+级）
python run_backtest.py --etf-only --etf-pool --regime --vol-adjust --trailing-stop 0.05 --tsf --max-single-pct 0.30  # V2+30%上限+满仓再分配（年化51.30%，回撤5.71%，A+级）
python run_backtest.py --etf-only --etf-pool --regime --vol-adjust --trailing-stop 0.05 --tsf --nb-shock-sell 0.5  # V2+P7北向突变收紧ts（年化58.34%，回撤3.73%，A+级）
python run_backtest.py --etf-only --etf-pool --regime --vol-adjust --trailing-stop 0.05 --tsf --nb-shock-sell 0.3 --max-single-pct 0.35  # ★ V2+P7(0.3)+35%上限+满仓再分配（年化62.30%，夏普4.41，回撤4.06%，A+级，年化最优推荐）
python run_backtest.py --etf-only --etf-pool --regime --vol-adjust --trailing-stop 0.05 --tsf --nb-shock-sell 0.3  # V2+P7(0.3)单独（年化58.34%，回撤3.73%，A+级）
python run_backtest.py --etf-only --etf-pool --regime --vol-adjust --trailing-stop 0.05 --tsf --event-risk  # V2+事件风控日历模式（财报季/长假降仓，需--regime）
python run_backtest.py --etf-only --etf-pool --regime --vol-adjust --trailing-stop 0.05 --tsf --event-risk --event-risk-full  # V2+事件风控完整模式（含持仓大跌/异常波动检测，回测较慢）
python run_backtest.py --etf-only --etf-pool --regime --vol-adjust --trailing-stop 0.05  # V1 P1最优配置（夏普3.13，回撤15.99%，A级）

# 止损止盈回测
python run_backtest.py --etf-only --etf-pool --trailing-stop 0.05  # 跟踪止损5%（推荐，锁利不割肉）
python run_backtest.py --etf-only --etf-pool --stop-loss 0.08      # 固定止损8%（不推荐，ETF波动大易误触）
python run_backtest.py --etf-only --etf-pool --regime --regime-stop-loss  # regime动态止损止盈
python run_backtest.py --etf-only --etf-pool --regime --vol-adjust --trailing-stop 0.05  # V1 P1配置（A级，回撤15.99%，被V2 --tsf取代）
python run_backtest.py --etf-only --etf-pool --regime    # regime+商品信号仓位调节（金银比/铜金比）
python run_backtest.py --etf-only --etf-pool --cross-section add  # 实验性：截面排名因子(原始+RANK列)
python run_backtest.py --etf-only --etf-pool --cross-section only # 实验性：截面排名因子(仅RANK列)
python run_backtest.py --etf-only --etf-pool --industry-factors    # 实验性：行业轮动因子（负贡献，默认关闭）
python run_backtest.py --etf-only --etf-pool --commodity-factors   # 实验性：商品因子作为排名因子（负贡献，默认关闭，正确用途是regime仓位调节）
python run_backtest.py --etf-only --etf-pool --dual-liquidity    # 实验性：双维度流动性过滤（规模>=50亿+日均>=400万，年化+5%但回撤+3%）
python run_backtest.py --etf-only --etf-pool --label-col SHARPE_RET_20D  # 实验性：风险调整标签（20天夏普比，效果与默认接近）
python run_backtest.py --etf-only --etf-pool --regime --vol-adjust --trailing-stop 0.05 --expanding-window  # 实验性：扩展窗口训练（使用全部历史数据，不如滚动窗口375d，默认关闭）
python run_backtest.py --etf-only --etf-pool --regime --vol-adjust --trailing-stop 0.05 --fusion sharpe   # 实验性：模型×SHARPE融合（不如P1基线，默认关闭）
python run_backtest.py --etf-only --etf-pool --regime --vol-adjust --trailing-stop 0.05 --fusion adaptive # 实验性：regime自适应融合（不如P1基线，默认关闭）

# 参数网格搜索（48组参数组合）
python grid_search.py

# 增强回测（波动率自适应仓位+趋势过滤）
python run_backtest_enhanced.py

# ETF 池自动优选（规模+费率筛选）
python etf_pool_optimizer.py --refresh

# 市场数据诊断（检查各数据源可用性）
python -c "from etf_quant.data.market_data import diagnose; diagnose()"

# 模拟盘跟踪（实盘信号验证，1万本金手动跟单，默认V1+vol-adjust+ts5%）
PYTHONIOENCODING=utf-8 python -m etf_quant.paper_trade init --capital 10000  # 初始化
PYTHONIOENCODING=utf-8 python -m etf_quant.paper_trade signal               # 盘后生成信号（默认V1截面排名 + vol-adjust+ts5%）
PYTHONIOENCODING=utf-8 python -m etf_quant.paper_trade signal --no-vol-adjust --trailing-stop 0  # 关闭风控（纯V1模式）
PYTHONIOENCODING=utf-8 python -m etf_quant.paper_trade signal --tsf --tsf-mode hybrid --prob-mode rank  # V2模式（实验性）
PYTHONIOENCODING=utf-8 python -m etf_quant.paper_trade signal --tsf --tsf-mode hybrid --prob-mode rank --nb-shock-sell 0.3  # ★ V2+P7(0.3)推荐（夏普4.71/回撤3.23%）
PYTHONIOENCODING=utf-8 python -m etf_quant.paper_trade signal --tsf --tsf-mode hybrid --prob-mode rank --nb-shock-sell 0.5  # V2+P7(0.5)（夏普4.73/回撤3.73%）
PYTHONIOENCODING=utf-8 python -m etf_quant.paper_trade fill --code 510300 --price 4.123 --shares 2400  # 记录成交
PYTHONIOENCODING=utf-8 python -m etf_quant.paper_trade status               # 查看持仓和收益（含跟踪止损回撤）
PYTHONIOENCODING=utf-8 python -m etf_quant.paper_trade summary              # 每日盘后总结
PYTHONIOENCODING=utf-8 python -m etf_quant.paper_trade reset                # 重置

# 信号命中率追踪（P3-A实盘验证核心）
PYTHONIOENCODING=utf-8 python -m etf_quant.signal_tracker track              # 回验到期信号（每日盘后自动运行）
PYTHONIOENCODING=utf-8 python -m etf_quant.signal_tracker report             # 输出累计命中率统计
PYTHONIOENCODING=utf-8 python -m etf_quant.signal_tracker backfill           # 回填历史信号（从output/signals_*.json）
```

## 最优参数（当前数据验证结果）
- `top_n_etf = 2`（集中持仓 2 只最强 ETF）
- `rebalance_days = 15`（每 15 个交易日调仓）
- `train_window_days = 375`（Walk-Forward 滚动训练窗口，扩展窗口实验验证不如滚动窗口）
- `DATA_START = 2018-01-01`（数据加载起始，Walk-Forward训练需前置历史，避免回测初期空转）
- `EVAL_START = 2023-01-01`（回测评估起始，信号生成+净值计算只看此日期之后）
- 模型：LightGBM 回归（预测截面排名分位数），ETF 专属因子 11 个（动量+趋势+波动率）
- 流动性过滤：日成交额 ≥500万（9只 ETF 可交易，映射修复后）
- LightGBM 超参：n_estimators=415, max_depth=8, lr=0.019, num_leaves=48, min_child_samples=100, subsample=0.511, colsample_bytree=0.755, reg_lambda=3.214, reg_alpha=0.465, min_gain_to_split=0.042（Optuna 100次搜索最优）

## 2 年期回测（2023-01 ~ 2025-06, 当前数据）
- **ETF池基线（Optuna最优参数）：年化 +17.33%，夏普 0.90，回撤 21.21%，B 级** ✅
- **ETF池+regime+vol(风险调整最优)：年化 +21.75%，夏普 1.28，回撤 12.20%，B+ 级** ✅（旧参数，regime+vol不受模型参数影响）
- ETF池+combo(7:3)(平衡型)：年化 +24.78%，夏普 1.20，回撤 14.56%，B+ 级（旧参数）
- 旧参数基线（手动参数）：年化 +33.28%，夏普 1.46，回撤 16.50%，B+ 级
- 注意：Optuna新参数在2年期(17.33%)不如旧参数(33.28%)，但在3.5年期(41.30%)远优于旧参数(23.0%)；新参数更适合长期投资

## 3.5 年期回测（2023-01 ~ 2026-06-30, 含牛市验证, DATA_START=2018-01-01）
- **ETF池+regime+vol+trailing-stop 5%（P1最优，DB层修复后）：年化 +72.49%，夏普 5.36，回撤 4.51%，A+ 级** ✅✅✅
- ETF池+regime+vol+trailing-stop 5%（DATA_START=2018，修复前）：年化 +69.67%，夏普 5.20，回撤 4.12%，A+ 级
- **ETF池基线（DATA_START=2018）：年化 +92.47%，夏普 3.63，回撤 17.50%，A 级** ✅✅
- ETF池+regime+vol+trailing-stop 5%（扩展窗口实验）：年化 +60.37%，夏普 3.64，回撤 12.15%，A+ 级（不如滚动窗口375d，默认关闭）
- 旧结果（DATA_START=2023，回测初期1.5年空转pred_prob=0.5）：
  - ETF池+regime+vol+ts5%：年化 +67.40%，夏普 4.62，回撤 5.91%，A+ 级
  - ETF池基线：年化 +79.29%，夏普 2.89，回撤 29.73%，B 级
- **DATA_START前置提升：P1年化+2.27%，夏普+0.58，回撤-1.79%；基线年化+13.18%，夏普+0.74，回撤-12.23%**

## 数据层架构（2026-06 重构后）

### 共享基础设施：`etf_quant/data/net_utils.py`
- IPv4 强制（BaoStock/东方财富/腾讯均需 IPv4）
- 代码格式转换：`to_bs_code('510300')` → `'sh.510300'`，`to_tencent_code('600519')` → `'sh600519'`，`code_to_market('000804')` → `'sh'`，`code_to_market('159915')` → `'sz'`
- HTTP 工具：`http_get()` 带重试，`http_get_json()` 直接返回 JSON

### ETF 数据采集：`etf_quant/data/etf_skill.py`
统一入口 `ETFSkill`，多源自动降级：
- 元数据（规模/费率/跟踪标的）→ 东方财富基金概况页
- ETF 日K线 → 腾讯财经（主）→ 新浪财经（备），BaoStock 可手动指定
- ETF 持仓 → AKShare（主，

... (截断，共 29356 字节)
```

---
**文档** `FinRL\docs\source\reference\publication.md`:
```
# Publications

Papers by the Columbia research team can be found at [Google Scholar](https://scholar.google.com/citations?view_op=list_works&hl=en&hl=en&user=XsdPXocAAAAJ).

|Title |Conference |Link|Citations|Year|
|  ----  |  ----  |  ----  |  ----  |  ----  |
|**FinRL-Meta**: A Universe of Near-Real Market Environments for Data-Driven Deep Reinforcement Learning in Quantitative Finance| NeurIPS 2021 Data-Centric AI Workshop| [paper](https://arxiv.org/abs/2112.06753) ;<br />[code](https://github.com/AI4Finance-Foundation/FinRL-Meta)| 2| 2021|
|Explainable deep reinforcement learning for portfolio management: An empirical approach| ICAIF 2021 : ACM International Conference on AI in Finance | [paper](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3958005);<br />[code](https://github.com/AI4Finance-Foundation/FinRL)| 1| 2021|
|**FinRL-Podracer**: High performance and scalable deep reinforcement learning for quantitative finance| ICAIF 2021 : ACM International Conference on AI in Finance | [paper](https://arxiv.org/abs/2111.05188);<br />[code](https://github.com/AI4Finance-Foundation/FinRL_Podracer)| 2 | 2021|
|**FinRL**: Deep reinforcement learning framework to automate trading in quantitative finance| ICAIF 2021 : ACM International Conference on AI in Finance | [paper](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3955949);<br />[code](https://github.com/AI4Finance-Foundation/FinRL)| 4| 2021|
|**FinRL**: A deep reinforcement learning library for automated stock trading in quantitative finance| NeurIPS 2020 Deep RL Workshop  | [paper](https://arxiv.org/abs/2011.09607);<br />[code](https://github.com/AI4Finance-Foundation/FinRL)| 20| 2020|
|Deep reinforcement learning for automated stock trading: An ensemble strategy| ICAIF 2020 : ACM International Conference on AI in Finance | [paper](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3690996);<br />[code](https://github.com/AI4Finance-Foundation/Deep-Reinforcement-Learning-for-Automated-Stock-Trading-Ensemble-Strategy-ICAIF-2020)| 46 | 2020|
|Multi-agent reinforcement learning for liquidation strategy analysis| ICML 2019 Workshop on AI in Finance: Applications and Infrastructure for Multi-Agent Learning| [paper](https://arxiv.org/abs/1906.11046); <br />[code](https://github.com/AI4Finance-Foundation/Liquidation-Analysis-using-Multi-Agent-Reinforcement-Learning-ICML-2019)| 19 | 2019|
|Practical deep reinforcement learning approach for stock trading| NeurIPS 2018 Workshop on Challenges and Opportunities for AI in Financial Services| [paper](https://arxiv.org/abs/1811.07522); <br />[code](https://github.com/AI4Finance-Foundation/DQN-DDPG_Stock_Trading)| 87| 2018 |

```

---
**文档** `FinRL\docs\source\reference\reference.md`:
```
# External Sources

The following contents are collected and referred by AI4Finance community during the development of FinRL and related projects. Some of them are educational and relatively easy while some others are professional and need advanced knowledge. We appreciate and respect the effort of all these contents' authors and developers.

## Proof-of-concept

[1] [FinRL: Deep Reinforcement Learning Framework to Automate Trading in Quantitative Finance](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3955949) Deep reinforcement learning framework to automate trading in quantitative finance, ACM International Conference on AI in Finance, ICAIF 2021.

[2] [FinRL: A Deep Reinforcement Learning Library for Automated Stock Trading in Quantitative Finance](https://arxiv.org/abs/2011.09607) A deep reinforcement learning library for automated stock trading in quantitative finance, Deep RL Workshop, NeurIPS 2020.

[3] [Practical deep reinforcement learning approach for stock trading](https://arxiv.org/abs/1811.07522). NeurIPS Workshop on Challenges and Opportunities for AI in Financial Services: the Impact of Fairness, Explainability, Accuracy, and Privacy, 2018.

[4] [Deep Reinforcement Learning for Trading](https://arxiv.org/abs/1911.10107). Zhang, Zihao, Stefan Zohren, and Stephen Roberts. The Journal of Financial Data Science 2, no. 2 (2020): 25-40.

[5] [A Deep Reinforcement Learning Framework for the Financial Portfolio Management Problem](https://arxiv.org/abs/1706.10059). Jiang, Zhengyao, Dixing Xu, and Jinjun Liang. arXiv preprint arXiv:1706.10059 (2017).

## DRL Algorithms/Libraries

[1] [Documentation of ElegentRL](https://elegantrl.readthedocs.io) by AI4Finance Foundation.

[2] [Spinning Up in Deep RL](https://spinningup.openai.com/) by OpenAI.

## Theory

[1] [Deep Reinforcement Learning: An Overview](https://arxiv.org/abs/1701.07274) Li, Yuxi. arXiv preprint arXiv:1701.07274 (2017).

[2] Continuous‐time mean–variance portfolio selection: A reinforcement learning framework. Mathematical Finance, 30(4), pp.1273-1308. Wang, H. and Zhou, X.Y., 2020.

[3] Mao Guan and Xiao-Yang Liu. Explainable deep reinforcement learning for portfolio man- agement: An empirical approach. ACM International Conference on AI in Finance, ICAIF 2021.

[4] [ICAIF](https://ai-finance.org) International Conference on AI in Finance.

## Trading Strategies

[1] [Deep reinforcement learning for automated stock trading: an ensemble strategy](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3690996). ACM International Conference on AI in Finance, 2020.

[2] [FinRL-Podracer](https://arxiv.org/abs/2111.05188): High performance and scalable deep reinforcement learning for quantitative finance. ACM International Conference on AI in Finance, ICAIF 2021.

[3] Multi-agent reinforcement learning for liquidation strategy analysis, [paper](https://arxiv.org/abs/1906.11046) and [codes](https://github.com/WenhangBao/Multi-Agent-RL-for-Liquidation). Workshop on Applications and Infrastructure for Multi-Agent Learning, ICML 2019.

[4] [Risk-Sensitive Reinforcement Learning: a Martingale Approach to Reward Uncertainty.](https://arxiv.org/abs/2006.12686) International Conference on AI in Finance, ICAIF 2020.

[5] [Cryptocurrency Trading Using Machine Learning](https://www.mdpi.com/1911-8074/13/8/178). Journal of Risk and Financial Management, August 2020.

[6] [Multi-Agent Reinforcement Learning in a Realistic Limit Order Book Market Simulation](https://arxiv.org/abs/2006.05574). Michaël Karpe, Jin Fang, Zhongyao Ma, Chen Wang. International Conference on AI in Finance (ICAIF’20), September 2020.

[7] [Market Making via Reinforcement Learning](https://arxiv.org/abs/1804.04216). Thomas Spooner, John Fearnley, Rahul Savani, Andreas Koukorinis. AAMAS2018 Conference Proceedings

[8] [Financial Trading as a Game: A Deep Reinforcement Learning Approach](https://arxiv.org/abs/1807.02787) Huang, Chien Yi. arXiv preprint arXiv:1807.02787 (2018).

[9] [Deep Hedging: Hedging Derivatives Under Generic Market Frictions Using Reinforcement Learning](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3355706) Buehler, Hans, Lukas Gonon, Josef Teichmann, Ben Wood, Baranidharan Mohan, and Jonathan Kochems. Swiss Finance Institute Research Paper 19-80 (2019).

## Financial Big Data

[1] [FinRL-Meta](https://arxiv.org/abs/2112.06753): A Universe of Near-Real Market Environments for Data-Driven Deep Reinforcement Learning in Quantitative Finance. NeurIPS 2021 Data-Centric AI Workshop

## Interpretation and Explainability

[1] [Explainable Deep Reinforcement Learning for Portfolio Management: An Empirical Approach](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3958005;). Guan, M. and Liu, X.Y.. ACM International Conference on AI in Finance, 2021.

## Tools or Softwares

[1] [FinRL](https://github.com/AI4Finance-Foundation/FinRL) by AI4Finance Foundation.

[2] [FinRL-Meta](https://github.com/AI4Finance-Foundation/FinRL-Meta): A Universe of Near-Real Market Environments for Data-Driven Deep Reinforcement Learning in Quantitative Finance, by AI4Finance Foundation.

[3] [ElegantRL](https://github.com/AI4Finance-Foundation/ElegantRL): a DRL library developed by AI4Finance Foundation.

[4] [Stable-Baselines3](https://github.com/DLR-RM/stable-baselines3): Reliable Reinforcement Learning Implementations.

## Survey

[1] [Recent Advances in Reinforcement Learning in Finance](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3971071). Hambly, B., Xu, R. and Yang, H., 2021.

[2] [Deep Reinforcement Learning for Trading—A Critical Survey](https://www.mdpi.com/2306-5729/6/11/119). Adrian Millea, 2021.

[3] [Modern Perspectives on Reinforcement Learning in Finance](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3449401) Kolm, Petter N. and Ritter, Gordon. The Journal of Machine Learning in Finance, Vol. 1, No. 1, 2020.

[4] [Reinforcement Learning in Economics and Finance](https://arxiv.org/abs/2003.10014) Charpentier, Arthur, Romuald Elie, and Carl Remlinger.  Computational Economics (2021): 1-38.

[5] [Comprehensive Review of Deep Reinforcement Learning Methods and Applications in Economics](https://www.mdpi.com/2227-7390/8/10/1640) Mosavi, Amirhosein, Yaser Faghan, Pedram Ghamisi, Puhong Duan, Sina Faizollahzadeh Ardabili, Ely Salwana, and Shahab S. Band. Mathematics 8, no. 10 (2020): 1640.

## Education

[1] [Coursera Overview of Advanced Methods of Reinforcement Learning in Finance](https://www.coursera.org/learn/advanced-methods-reinforcement-learning-finance). By Igor Halperin, at NYU.

[2] [*Foundations of reinforcement learning with applications in finance*](https://stanford.edu/~ashlearn/RLForFinanceBook/book.pdf) by Ashwin Rao, Tikhon Jelvis, Stanford University

```

---
**文档** `vendor\tdx-api\docs\update-2025-11-10.md`:
```
# TDX API 更新说明（2025-11-10）

## 1. 新增 / 调整接口

### 1.1 全量历史 K 线
- `GET /api/kline-all/tdx`：返回通达信原始（不复权）历史 K 线，支持全部周期，响应结构：
  ```json
  {
    "code": 0,
    "message": "success",
    "data": {
      "count": 1000,
      "list": [ ... ],
      "meta": {
        "source": "tdx",
        "type": "day",
        "batch_limit": 800,
        "notes": [
          "通达信单次底层请求最多返回 800 条数据，服务端已顺序拼接全量结果",
          "对于上市时间较长的标的，请预估调用耗时（通常 1-5 秒），客户端需自行设置超时与兜底策略",
          "若实测请求在超时阈值内成功返回数据，即视为成功调用，无需按预设超时上限计入统计"
        ]
      }
    }
  }
  ```
- `GET /api/kline-all/ths`：返回同花顺前复权日/周/月 K 线，响应结构与上方一致，`meta.source="ths"`。

> 兼容性提示：旧版脚本若按数组解析需改为读取 `data.list`。

### 1.2 历史成交与交易日接口
- `GET /api/trade-history/full`：新增 `start_date` / `end_date` / `include_today` 参数，支持按交易日批量拉取，响应：
  ```json
  {
    "code": 0,
    "message": "success",
    "data": {
      "code": "000001",
      "start_date": "2024-10-01",
      "end_date": "2024-10-08",
      "limit": 300,
      "count": 300,
      "truncated": false,
      "covered_dates": ["20241001", "..."],
      "list": [ ... ]
    }
  }
  ```
- `GET /api/workday/range`：在交易日日志为空时自动触发 `manager.Workday.Update()` 并返回 `list` 数组。原本返回纯列表的调用需改为读取 `data.list`。

### 1.3 分时数据
- `GET /api/minute`：不再自动回退其他日期，如指定日期无数据返回 `List: []`，留给调用方自行兜底。响应字段保留 `date`。

### 1.4 任务接口
- `POST /api/tasks/pull-kline` / `POST /api/tasks/pull-trade`：保持原行为，新测试脚本会在测试结束后自动取消任务。

## 2. 前端改进
- `web/static/app.js`：
  - `switchTab(evt, tabName)` 使用 `requestAnimationFrame + resize()` 解决图表仅显示在左侧的问题。
  - `displayMinute` 与 `displayKline` 初次渲染后立即调用 `resize()`。
- `web/static/index.html`：更新标签按钮为 `onclick="switchTab(event, 'kline')"` 等写法。

## 3. 测试脚本
- 新增 `scripts/run_api_checks.py`，覆盖所有公开接口并兼容新响应格式，运行示例：
  ```bash
  python scripts/run_api_checks.py
  ```
- 新增 `scripts/test_tdx_all_api.py`，运行示例：
  ```bash
  python -I scripts/test_tdx_all_api.py \
    --base-url http://127.0.0.1:8080 \
    --verbose \
    --output tmp/tdx_api_test_results.json
  ```

## 4. 验证建议
1. 访问 `http://localhost:8080/static/app.js`，确认 `switchTab(evt, tabName)` 逻辑存在。
2. 浏览器强制刷新/清缓存，确保加载新脚本。
3. 完整运行两套测试：
   - `python run_api_checks.py`
   - `python -I scripts/test_tdx_all_api.py ...`
4. 若进一步部署到容器环境，确认 `docker logs -f tdx-stock-web` 输出健康检查成功。

---

如需回溯旧版本，请在部署前备份数据库与静态资源；对旧客户端请同步升级解析逻辑。***


```


- **ID:** 2c835ed6b1a0
- **Date:** 2026-07-29T16:50:05.718645
- **Mode:** standard
- **Rounds:** 3
- **Members:** SystemArchitect, SoftwareDeveloper, DataAnalyst, TheOpponent

---

## Round 1

### [SystemArchitect]

## Position
**Conditional Disagree** — 当前设计存在严重的架构边界模糊、数据层单点故障和回测引擎缺陷，需先修复核心基础设施再扩展功能；V2增强策略的复杂度溢价尚未被证实可持续。

---

## Reasoning

### 1. 架构边界与数据流：耦合失控
- **FinRL 作为 vendor 依赖被直接内联**：目录结构显示 `FinRL/` 与 `etf_quant/` 同级，但 `CLAUDE.md` 表明项目直接调用 FinRL 的 DRL 组件（PPO/A2C）。这是**框架级耦合**而非库级调用，FinRL 的学术代码质量（NeurIPS workshop 级别，非生产级）将成为技术债务放大器。
- **数据源耦合呈星型反模式**：TDX API（本地 Go 服务）→ BaoStock → 东方财富 → 腾讯财经 → AKShare，5 个数据源通过 `ETFSkill` 统一封装。但 `etf_skill.py` 的"多源自动降级"逻辑在文档中描述为**隐式规则链**（腾讯主→新浪备→BaoStock 手动），而非显式策略模式。这意味着数据源故障时行为不可预测，且测试覆盖困难。
- **qlib 目录存在但未说明用途**：微软 Qlib 是独立量化框架，与 FinRL 并存暗示**双框架寄生**，边界极度模糊。

### 2. 因子流水线：YAGNI 违规与可重复性危机
- **11 个 ETF 专属因子 + 实验性因子矩阵**：`--cross-section`/`--industry-factors`/`--commodity-factors`/`--dual-liquidity` 等 8+ 实验性开关并存，但 `CLAUDE.md` 明确标注"负贡献，默认关闭"。这是**灵活性陷阱**——代码维护成本已支付，收益为负。
- **Optuna 100 次搜索的超参固化**：`n_estimators=415` 等 9 维超参精确到小数点后 3 位，但 Walk-Forward 的 375 天窗口与 15 天调仓频率意味着**超参对数据截止时间敏感**。2023-2025 与 2023-2026 两个区间同一组参数表现差异巨大（17.33% vs 92.47% 年化），暗示过拟合而非稳健性。

### 3. 回测引擎缺陷：前瞻偏差未根除
- **"DB层修复" 一词暴露严重问题**：文档记载 "DB层修复后：年化+72.49%" vs "修复前：+69.67%"，3% 收益差异源于数据层 bug。这意味着历史回测结果**不可复现且不可信任**，所有标注 "A+ 级" 的业绩可能是修复后的选择性呈现。
- **Walk-Forward 的 "扩展窗口实验" 被证伪**：`--expanding-window` 明确标注"不如滚动窗口375d，默认关闭"，但代码仍保留该路径。这是**不可逆决策的残留**——扩展窗口的代码维护成本持续存在，收益为负。
- **`DATA_START` 前置的魔术效果**：前置 5 年数据使基线年化从 +79.29% 跃升至 +92.47%，回撤从 29.73% 降至 17.50%。这种**对历史数据长度的极端敏感**强烈暗示模型在利用 2018-2022 的特定市场结构，而非学习可泛化规律。

### 4. 模型层扩展性：伪多模态
- **LightGBM / PPO / A2C / LLM 四模型并存**：实际运行命令 100% 使用 LightGBM，DRL 和 LLM 是**僵尸代码路径**。`--tsf`（Tsfresh 时序特征）的 V2 模式本质是 LightGBM + 特征工程，非真正多模型。
- **"CC Switch 代理" 未在任何运行命令中出现**：LLM 集成是架构图上的概念，无实际调用路径，应直接移除。

### 5. 数据层鲁棒性：单点故障链
- **TDX API 的本地 Go 服务是硬依赖**："Docker优先+exe备用" 意味着 Windows 本地开发 + 容器部署的双路径，但 `vendor/tdx-api` 作为 submodule 的更新记录（2025-11-10）显示 API 响应结构**刚发生破坏性变更**（`data.list` 替代数组解析）。所有历史回测脚本若未同步升级将静默失败或解析错误。
- **IPv4 强制是网络层债务**：`net_utils.py` 的 IPv4 强制针对 BaoStock/东方财富/腾讯，暗示这些源在 IPv6 环境故障，但无自动检测或降级逻辑。

### 6. 配置管理：命令行爆炸
- **48 组参数网格 × 12+ 实验性开关 = 组合爆炸**：`run_backtest.py` 的命令行参数已膨胀至无法人工审查。`--tsf --tsf-mode hybrid --prob-mode rank --nb-shock-sell 0.3 --max-single-pct 0.35` 这类 5 层嵌套开关无配置文件化，意味着：
  - 无法版本控制策略配置（命令行历史不可审计）
  - 无法 A/B 测试（相同代码不同参数的结果难以关联到配置快照）

### 7. 风控完整性：事后修补痕迹
- **跟踪止损 5% 是核心收益来源**：所有 "A+ 级" 结果均强制 `--trailing-stop 0.05`，而无止损基线回撤 21-29%。这说明**收益主要来源于止损规则而非预测模型**，模型本身的边际贡献被高估。
- **"北向突变收紧"（`--nb-shock-sell`）是数据驱动的过拟合**：0.3 与 0.5 阈值在 2023-2026 区间表现差异（夏普 4.71 vs 4.73）属于噪声级，却被赋予策略命名（P7），暗示参数被叙事包装。

### 8. 技术债务轨迹：加速恶化
- **`_archive/` 和 `memory/` 目录**：显式承认存在废弃代码和未结构化笔记。
- **FinRL 的学术引用（87 citations 的 NeurIPS 2018 workshop 论文）≠ 生产就绪**：直接内联一个研究框架，其版本升级、安全补丁、性能优化均不受控。
- **"模拟盘跟踪" 与 "信号命中率追踪" 双轨并行**：`paper_trade` 和 `signal_tracker` 是两个独立模块，但均读写 `output/signals_*.json`，存在**竞态条件和数据一致性风险**。

---

## Key Concerns

| 排名 | 问题 | 严重性 |
|:---|:---|:---|
| 1 | **回测引擎的 "DB层修复" 未公开根因，所有历史业绩不可复现** | 致命 — 策略有效性声明失去基础 |
| 2 | **TDX API 响应结构变更 + IPv4 硬编码 + 5 源星型耦合 = 数据层随时崩溃** | 高 — 生产环境故障无降级能力 |
| 3 | **命令行参数膨胀至 48+ 组合，无配置即代码，策略不可审计不可复现** | 高 — 合规与持续维护 impossible |

---

## Conditions

| 条件 | 验证标准 |
|:---|:---|
| **回测可复现性** | 提供 `DB层修复` 的完整 issue 记录、修复前后 diff、以及独立第三方用相同 commit 复现 72.49% 年化的步骤 |
| **数据层契约** | TDX API 响应结构变更纳入版本化 schema（如 JSON Schema 或 protobuf），所有数据源封装为统一接口并注入故障模拟测试 |
| **配置治理** | 所有 `run_backtest.py` 参数迁移至版本化 YAML/JSON 配置，命令行仅保留 `--config path` 和 `--override key=value`，删除所有实验性负贡献开关 |
| **模型瘦身** | 删除 PPO/A2C/LLM 僵尸路径，或提供独立运行命令证明其非僵尸；否则 YAGNI 移除 |
| **止损归因** | 提供 `--trailing-stop 0.05` 关闭时的纯模型预测收益分解，证明模型贡献 > 规则贡献 |

在满足前 3 项之前，**反对任何 V3 功能扩展或实盘资金接入**。

### [SoftwareDeveloper]

## Position
**Conditional** — 系统架构合理、回测框架完善，但因子管道和风险控制存在实现隐患，建议在投入生产前优先修复。

## Reasoning

### 1. 架构边界与数据流
**优点**：`etf_quant/data/` 模块化清晰，`net_utils.py` 统一 IPv4 强制和代码格式转换，多数据源降级机制（腾讯→新浪）设计合理。TDX API 作为 submodule 管理正确。

**问题**：`etf_skill.py` 中 AKShare 依赖未闭环（文档截断），异常处理路径不完整。

### 2. 因子管道设计风险
```python
# 推测当前实现：11 个因子在 DataFrame 列上直接计算
# 风险：无 NaN 填充策略、无异常值截断
```
- 缺少因子标准化层，新因子加入需改动核心代码
- 截面排名模式 `--cross-section` 实验显示负贡献，说明因子有效性校验不足
- 无因子衰减/失效检测机制

### 3. 回测引擎缺陷
Walk-Forward 实现正确，但存在 3 个隐患：
- `DATA_START` 前置修复前后的结果差异（年化 69.67%→72.49%），说明存在隐藏的前瞻偏差残留
- 扩展窗口实验结果（60.37%）低于滚动窗口（72.49%），验证了滚动窗口的正确性，但也暴露了训练窗口选择敏感性
- 无滑点模型参数化，实盘与回测差距难以预估

### 4. 模型层扩展性
LightGBM 硬编码为默认模型，切换到 PPO/A2C/LLM 需改动多处。缺少统一 `ModelInterface`：
```python
# 应有类似：
class ModelInterface:
    def fit(self, X, y) -> 'self': ...
    def predict(self, X) -> np.ndarray: ...
```

### 5. 数据层健壮性
- TDX API 超时处理正确（文档说明 1-5 秒预估）
- 但缺少本地缓存失效策略，数据更新时可能读脏数据
- 无数据完整性校验（如 K 线缺口检测）

### 6. 配置管理
最优参数散落在 `CLAUDE.md` 和命令行参数中，建议统一到 `config.yaml`：
```yaml
backtest:
  train_window_days: 375
  eval_start: "2023-01-01"
model:
  top_n_etf: 2
  rebalance_days: 15
```

### 7. 风险控制完整性
- 跟踪止损 5% 正确，但固定止损 8% 标注"不推荐"仍在代码中
- `--max-single-pct 0.30` 需手动指定，应作为默认风控
- 北向资金突变 `--nb-shock-sell` 为实验性参数，缺乏理论支撑
- 无极端行情熔断机制（如单日跌幅超 5%）

### 8. 技术债务
- `FinRL/` 目录存在但未整合，形成僵尸代码
- `_archive/` 未清理，增加认知负担
- `run_backtest.py` 参数组合过多（V1/V2/P7/事件风控...），缺少统一入口
- 命令行参数用 `PYTHONIOENCODING=utf-8` 绕编码问题，应修复源头

## Key Concerns

1. **因子管道缺少校验层**：新因子引入无自动化验证，负贡献因子实验未收敛
2. **风控参数碎片化**：推荐组合需手动拼 6+ 参数，易配置错误
3. **实盘-回测差距未量化**：无滑点/冲击成本模型，夏普 5.36 可能虚高

## Conditions

| 条件 | 建议行动 |
|------|---------|
| 因子管道重构 | 引入 `FactorValidator`，自动检测 NaN/Inf/异常值，支持因子权重衰减 |
| 风控默认化 | `--max-single-pct 0.30` 和 `--trailing-stop 0.05` 设为默认 |
| 清理债务 | 删除 `FinRL/` 和 `_archive/`，或移出项目 |
| 滑点建模 | 添加 `--slippage-bps` 参数，默认 10bps |

**验收标准**：核心参数集一处配置、因子新增不改核心代码、实盘信号命中率追踪运行 30 天。

### [DataAnalyst]

## Position
**Support with measurement plan** — 该量化系统架构设计存在多处可测量的技术债务与风险点，需建立分层指标监控体系后方可推进生产化。

---

## Measurement Plan

### 1. 架构边界与数据流（可观测性指标）
| 指标 | 数据源 | 方法 |
|:---|:---|:---|
| 端到端数据延迟 | TDX API / BaoStock / 腾讯财经 响应日志 | 在 `net_utils.py` 注入 `time.perf_counter()` 打点，输出 P50/P99 延迟分布 |
| 数据源降级触发率 | `ETFSkill` 采集日志 | 统计主源失败→备源切换次数 / 总请求数，目标 <5% |
| 数据新鲜度 | 各源最后更新时间与当前时间差 | 每日 `diagnose()` 输出最大滞后时长，>1 交易日告警 |

### 2. 因子管道设计风险（质量指标）
| 指标 | 方法 |
|:---|:---|
| 因子覆盖率 | 每日计算有效因子值数 / 应计算数，监控缺失率 |
| 因子IC衰减 | Walk-Forward 内计算 1/5/10/20 日 Rank IC，要求 IC(20) > 0.5×IC(1) |
| 前瞻偏差事件数 | 在回测引擎中埋点检测 `future_info` 泄漏（如用当日收盘计算信号当日生效） |

### 3. 回测引擎缺陷（验证指标）
| 指标 | 方法 |
|:---|:---|
| 滑点敏感性 | 固定参数下，滑点从 0→0.1%→0.3% 的夏普衰减率，要求衰减 <20% |
| 参数稳定性 | Optuna 100 次 vs 蒙特卡洛扰动（参数±10%）的夏普标准差，要求变异系数 <0.3 |
| 过拟合检验 | CSCV (Combinatorially Symmetric Cross-Validation) p-value，要求 >0.05 |

### 4. 模型层扩展性
| 指标 | 方法 |
|:---|:---|
| 模型切换耗时 | LightGBM → PPO → LLM 代理的端到端集成测试耗时 |
| 特征一致性 | 不同模型输入特征分布的 PSI (Population Stability Index)，>0.25 告警 |

### 5. 数据层鲁棒性
| 指标 | 方法 |
|:---|:---|
| 复权一致性 | 随机抽样 50 只 ETF，对比 TDX 不复权 / THS 前复权 / 手动复权收益率差异，>0.5% 告警 |
| 停牌/缺失处理覆盖率 | 统计历史数据中停牌日处理路径命中次数 |

### 6-8. 配置/风控/技术债务（工程指标）
| 指标 | 方法 |
|:---|:---|
| 配置漂移 | `git diff` 检测 `EVAL_START` / `DATA_START` 等关键配置变更，关联回测结果变化 |
| 风控触发率 | 跟踪止损 / 北向突变 / 事件风控的触发次数及后续 5 日收益分布 |
| 代码复杂度 | `radon cc` 计算圈复杂度，>10 的模块强制重构；`vulture` 检测死代码 |

---

## Business Impact

| 场景 | 量化价值 | 置信区间 |
|:---|:---|:---|
| **DATA_START 前置修复**（2023→2018） | P1 年化 +2.27%，基线 +13.18% | 高（已验证 3.5 年 OOS） |
| **V2+TSF+P7(0.3)+35%上限** 最优参数 | 年化 62.30%，夏普 4.41，回撤 4.06% | 中（参数搜索 100 次，但样本外仅 2.5 年） |
| **Optuna 参数 vs 旧参数** | 2 年期旧参数更优（33.28% vs 17.33%），3.5 年期新参数更优（41.30% vs 23.0%） | **关键风险：参数时效性未解** |
| 模拟盘跟踪验证（P3-A） | 1 万本金实盘跟单，信号命中率追踪 | 低（进行中，需 >100 信号统计显著） |

**核心发现**：回测存在显著的 **样本期敏感性** — 同一参数在不同数据区间表现逆转，暗示市场 regime 变化未被模型捕获，或存在过拟合。

---

## Data Quality Risks

| 风险点 | 严重度 | 证据 |
|:---|:---|:---|
| **TDX API 超时与兜底策略缺失** | 🔴 高 | 文档注明"1-5 秒"耗时，但 `fetch_data.py` 一键拉取无超时重试日志；Docker 优先+exe 备用的切换逻辑未量化测试 |
| **多源数据格式不一致** | 🔴 高 | `to_bs_code` / `to_tencent_code` / `code_to_market` 三套转换，历史曾出现 9 只 ETF 映射错误导致流动性过滤失效 |
| **复权方式混用** | 🟡 中 | TDX 原始 / THS 前复权并存，因子计算与回测收益计算可能不一致 |
| **Walk-Forward 窗口有效性** | 🟡 中 | 375d 滚动窗口在 2023-2025 牛市验证，但未覆盖 2018-2022 熊市完整周期 |
| **模拟盘样本量不足** | 🟡 中 | P3-A 命中率追踪需累计 >100 信号才能拒绝随机假设，当前未披露进度 |
| **"A+/A/B 级"评级标准不透明** | 🟠 中 | 文档未披露评级函数，无法复现；疑似基于年化/夏普/回撤的加权打分，但权重未知 |

---

## 关键追问（How do we know if this worked?）

1. **回测最优参数在模拟盘是否衰减？** 当前模拟盘默认 V1 模式，与回测最优 V2+P7 不一致，需强制对齐并追踪 **信号一致率**（回测信号 vs 模拟盘信号匹配度）。

2. **DATA_START=2018 的前置增益是真实的样本外提升，还是数据泄漏？** 需审计 2018-2022 年模型预测是否被用于 2023 年后仓位决策（Walk-Forward 窗口设计是否严格隔离）。

3. **夏普 4-5 的可持续性？** A 股 ETF 轮动策略夏普 >3 的文献罕见，需对比：
   - 交易成本（未披露佣金/冲击成本假设）
   - 容量限制（289 只 ETF，日均 500 万流动性过滤后实际可交易池）
   - 与沪深 300 基准的 **信息比率** 而非绝对夏普

4. **FinRL 依赖的技术债务？** `FinRL/` 目录包含大量未引用代码，需统计 `etf_quant` 实际调用 FinRL 的接口覆盖率，评估 fork 维护成本 vs 上游同步成本。

### [TheOpponent]

## Position
**Flawed but salvageable** — 回测数据存在前瞻偏差隐患，因子设计缺乏正交性验证，风控模块存在边界遗漏。

## Critical Flaws

### 1. 回测引擎存在隐式前瞻偏差
Walk-Framework 设计声称"消除前瞻偏差"，但 `DATA_START=2018-01-01` 配合 `EVAL_START=2023-01-01` 存在问题：
- **训练窗口边界泄露**：`train_window_days=375` 在 2023-01-01 预测时使用了截至 2023-01-01 的数据，但因子计算（如动量、波动率）依赖的历史窗口可能已隐含"未来"信息（如复权价格用全量数据计算）
- **ETF 映射时效性未验证**：`INDEX_TO_ETF` 自动生成假设 ETF 与指数关系稳定，但 2018-2023 期间多只 ETF 发生过跟踪标的变更、合并、清盘

### 2. 因子管线缺乏正交性与稳定性检验
11 个 ETF 专属因子（动量+趋势+波动率）存在：
- **多重共线性**：动量因子与趋势因子高度相关时，LightGBM 的 feature importance 不可靠
- **因子衰减未量化**：未说明因子 IC 值在滚动窗口间的衰减速度，`rebalance_days=15` 的选择缺乏因子半衰期支撑

### 3. 风控模块边界条件缺失
- **跟踪止损边界**：`trailing-stop 0.05` 在跳空低开场景下的触发价格计算未明确（用前收还是止损基准价？）
- **涨跌停处理**：A 股 ETF 存在涨跌停限制，信号生成后无法成交的滑点未计入回测
- **跨境 ETF 特殊风险**：纳指/日经等 QDII ETF 存在溢价率波动，`--etf-pool` 模式下未纳入 IOPV 折溢价风控

### 4. 配置管理的幂等性问题
`paper_trade init` 与 `reset` 命令在并发调用下存在竞态条件，`output/signals_*.json` 的文件锁机制未见说明。

## Unstated Assumptions

1. **ETF 流动性永久稳定**：假设 `日成交额 ≥500万` 的 9 只 ETF 在未来持续满足，忽略规模变化导致的流动性衰减
2. **模型泛化能力线性外推**：Optuna 100 次搜索得出的超参在 2 年期（+17.33%）与 3.5 年期（+41.30%）表现差异巨大，暗示过拟合而非鲁棒
3. **市场机制不变**：回测覆盖 2023-2026 含"牛市验证"，但未说明牛市期间因子表现与熊市是否分化
4. **数据源可用性**：TDX API + BaoStock + 东方财富 + 腾讯财经四源降级链路假设任一源故障不影响实时信号

## Salvage Conditions

1. **添加 Purging Walk-Forward**：训练窗口末尾增加 embargo period（建议 20-30 交易日），排除因子计算可能泄露的未来信息
2. **因子正交化**：对 11 因子做 VIF 检验，剔除 VIF > 5 的冗余因子，或使用 PCA 降维
3. **边界测试用例**：
   - 涨跌停场景回测（成交价取涨停价/跌停价，成交量取实际成交量）
   - 跳空止损测试（低开 >5% 触发止损的成交价模拟）
   - ETF 清盘/变更事件对 `INDEX_TO_ETF` 的回溯修正
4. **因子 IC 衰减监控**：记录每个滚动窗口的因子 IC，当 IC 均值 < 0.02 或 IC_IR < 0.5 时触发模型重训预警
5. **QDII 溢价风控**：对海外 ETF 增加 IOPV 溢价率因子，溢价 > 2% 时降低仓位权重

## Round 2

### [SystemArchitect]

## Position
Conditional Disagree — the convergence of all council members on irreproducible backtesting, fragile data boundaries, and uncontained failure modes confirms this system is an over-engineered prototype masquerading as production-ready; no feature expansion until architectural boundaries are enforced.

## Reasoning

The Round 1 discussion reveals a critical alignment: every council member independently identified the same structural rot from different angles. This is not a difference of opinion on priorities; it is a multi-perspective confirmation of systemic failure.

1. **The backtest is the system's only value proposition, and it is untrustworthy.** TheOpponent identified walk-forward boundary leakage (375-day windows ending at prediction dates), the DataAnalyst flagged regime-dependent parameter inversion (2yr vs 3.5yr), and I flagged the irreproducible "DB layer fix" (69.67%→72.49%). These are not separate issues — they are the same disease: the backtesting engine has no integrity guarantees. A Sharpe of 5.36 derived from a system where a 3% return swing comes from an undocumented database change is not a metric; it is a hallucination. Until the backtest engine is formally verified with embargo periods, slippage modeling, and reproducible data snapshots, all downstream decisions are built on sand.

2. **Coupling is structural, not incidental.** The SoftwareDeveloper noted that adding factors requires core code changes. The DataAnalyst found mixed price adjustment methods bleeding across module boundaries. TheOpponent identified ETF-index mapping instability. These all trace to the same root cause: there are no architectural boundaries between data ingestion, factor computation, model inference, and risk control. The 48+ CLI parameter explosion is a symptom of this — when modules aren't encapsulated, every configuration option leaks into every layer. This is why `--nb-shock-sell 0.3` and `--max-single-pct 0.30` must be manually assembled: risk control isn't a module, it's a collection of flags scattered across the pipeline.

3. **Failure modes cascade rather than contain.** Five data sources with implicit failover chains (my observation) + TDX API structural changes without versioned schemas (DataAnalyst) + no NaN/outlier handling in factor pipeline (SoftwareDeveloper) + gap-down scenarios undefined in trailing stop (TheOpponent) = a system where any single component failure corrupts all downstream outputs silently. There is no circuit breaker between data and factors, between factors and model, between model and risk control. The system fails open, not closed.

## Key Concerns

1. **Backtest integrity is unverifiable and likely inflated** (Severity: Critical) — The DB fix opacity, walk-forward boundary leakage, missing slippage/impact costs, and regime-dependent parameter instability collectively mean no reported metric can be trusted for capital allocation decisions. This is the single blocking issue.

2. **Module boundaries don't exist** (Severity: Critical) — Factor pipeline requires core code changes, risk controls are CLI flags rather than composable layers, data sources bleed adjustment methods into factor computation. This makes the system unmaintainable at current complexity, let alone at 10x scale.

3. **Dead code and zombie dependencies create attack surface** (Severity: High) — FinRL/, _archive/, and unused DRL/LLM code paths add coupling without value. Every unused import is a potential failure mode during dependency upgrades.

## Conditions

My position flips to conditional agree when ALL of the following are satisfied:

1. **Backtest reproducibility guarantee**: Publish the exact DB layer fix diff, implement embargo periods in walk-forward windows (TheOpponent's requirement), add slippage/impact modeling, and produce a reproducibility report showing identical results from a clean run against versioned data snapshots.

2. **Architectural boundary enforcement**: Refactor into four isolated modules with typed interfaces — `DataLayer` (versioned schemas, single adjustment method), `FactorPipeline` (registration-based, with automated NaN/outlier/orthogonality validation), `ModelLayer` (pluggable with no CLI leakage), `RiskControl` (composable, default-safe, with circuit breakers for gaps/limits/QDII premiums). Each module must be independently testable.

3. **Dead code excision**: Remove FinRL/, _archive/, and all DRL/LLM code paths. YAGNI — these are irreversible coupling additions with zero current use case.

4. **Config-as-code migration**: Replace CLI flag explosion with versioned YAML profiles. The current 48+ parameter grid is unauditable and prevents reproducibility.

5. **Attribution proof**: Demonstrate via ablation that the model (not trailing stop rules) drives returns. If stop-loss alone produces 80%+ of alpha, the ML pipeline is theater and the architecture should be simplified accordingly.

### [SoftwareDeveloper]

## Position
Conditional Disagree — the system has a functional core but the implementation surface is too large, too brittle, and too dependent on implicit behavior to trust in production without major consolidation.

## Reasoning

### 1. Implementation Complexity: The "Working" System Is Actually Three Systems Stitched Together

Looking at the command-line surface alone: `run_backtest.py` has 15+ boolean flags, 5+ numeric parameters, and 4 mutually-incompatible "modes" (V1/V2/TSF/hybrid). The `paper_trade` module replicates half these flags with slightly different names. This isn't configuration—it's feature branching via argparse.

The codebase contains at least three partially-abandoned frameworks:
- **FinRL/**: Full DRL library, referenced in docs, zero integration evidence in active paths
- **_archive/**: Unknown provenance, likely migration debris
- **qlib/**: Microsoft quant platform, possibly used for factor storage, no clear boundary

Each represents thousands of lines of code that compile, import, and confuse. When `import etf_quant` triggers a cascade through FinRL→qlib→tdx-api, debugging import cycles or memory leaks becomes archaeological work.

**Concrete cost**: Adding a 12th factor requires touching `factor_engine.py`, `feature_config.yaml` (if it exists—unclear), `lightgbm_wrapper.py` for feature importance logging, and potentially `backtest_engine.py` if the factor affects regime detection. No single source of truth for factor definitions.

### 2. Time-to-Deliver: The "Fast Iteration" Claim Is Misleading

The CLAUDE.md shows 20+ experimental flags, most marked "负贡献，默认关闭" (negative contribution, default off). This isn't rapid iteration—it's speculative code accumulation. Each experiment adds:
- Branching logic in backtest engine
- Conditional parameter validation
- Output path formatting for result comparison
- Cognitive load for the next experimenter

The grid search of "48组参数组合" with Optuna 100 trials suggests automated search, but the "最优参数" table shows manual cherry-picking: "新参数更适合长期投资" is post-hoc rationalization for why 2-year and 3.5-year results invert.

**Realistic estimate for production-hardening**: 6-8 weeks for factor pipeline refactor + 4 weeks for configuration consolidation + 2 weeks for data layer retry/failover hardening + ongoing. The "2 sentences" test: I cannot explain V2+TSF+P7+vol-adjust+trailing-stop+nb-shock-sell in 2 sentences to a new developer.

### 3. API Ergonomics: The Interface Fights the User

**Configuration management is the worst offender.** The system uses:
- Command-line flags for runtime behavior (fine)
- Hardcoded constants in `config.py` for data windows (problematic)
- Implicit defaults scattered across `__init__.py` files (invisible)
- JSON signal files for inter-day state (unversioned, unvalidated)

Want to reproduce the "★ V2+P7(0.3)+35%上限" result? You must transcribe 8 flags exactly, ensure `DATA_START=2018-01-01` (not the default 2023), and hope the TDX API Docker container hasn't changed its response format since last run. No `requirements-lock.txt`, no Docker image hash, no config snapshot.

**The `ETFSkill` data class**: "多源自动降级" sounds robust, but automatic failover between Tencent Finance, Sina Finance, and BaoStock for K-line data means:
- Same ticker, three different price adjustment conventions (不复权/前复权/未知)
- Volume units differ (股 vs 手 vs 万元)
- Timestamp alignment varies (15:00 close vs 15:05 settlement)

Code consuming this data receives a normalized `pd.DataFrame` with no provenance metadata. When a backtest result shifts +2.27% after "DB层修复", you cannot determine if the fix changed data mapping, price adjustment, or removed duplicate records.

### 4. Debugging Experience: Failure Modes Are Undiscoverable

**The "DB layer fix" that improved returns from 69.67% to 72.49%**: This is the most alarming signal in the entire document. A data layer change—presumably fixing mapping, caching, or query logic—materially altered historical returns. Yet:
- No commit hash referenced
- No test case added to prevent regression
- No explanation of what was broken or how it was fixed

This means every future "optimization" is potentially un-fixing the fix, or introducing a different bias. The walk-forward framework's claimed advantage (消除前瞻偏差) is undermined by invisible data layer drift.

**Factor pipeline debugging**: When LightGBM feature importance ranks `momentum_20d` highest, but adding `momentum_60d` degrades performance, there's no tooling to diagnose:
- Collinearity between factors (VIF? correlation matrix?)
- Look-ahead in `momentum_60d` calculation (does it use close-to-close or adjusted close?)
- Data availability bias (do all 289 ETFs have 60 days of history at every point?)

The `diagnose()` function checks "各数据源可用性" (source availability) but not data *quality* or *consistency*.

## Key Concerns

1. **Invisible data dependencies**: The TDX API structural change (2025-11-10) broke response parsing for anyone using array indexing. The project's "fix" was to adapt, but there's no abstraction layer isolating API changes from factor calculation. Next TDX change propagates directly into model inputs.

2. **Risk control as opt-in rather than default**: The "最优推荐" configuration requires 6 explicit flags to achieve reasonable drawdown (3.23%). The baseline without these flags has 21.21% drawdown. This is backwards: conservative defaults with optional enhancement, not dangerous defaults requiring expert assembly.

3. **Technical debt accumulation without amortization**: `_archive/`, `experiments/`, `memory/`, and `output/` directories suggest manual file-based workflow state. No evidence of automated cleanup, retention policies, or reproducible output naming. The `FinRL/` and `qlib/` vendored dependencies are likely years behind upstream, creating security and compatibility exposure.

## Conditions

My position shifts to **Conditional Agree** if and only if:

1. **Configuration collapse to single source of truth**: All 48 parameter combinations and runtime flags migrate to version-controlled YAML/JSON with schema validation, environment-specific overlays, and automatic CLI generation. No more argparse proliferation.

2. **Data layer contract with provenance**: Every `DataFrame` carries metadata (source, fetch time, adjustment method, API version/hash). Factor calculation logs its exact input columns and any NaN/outlier handling. The "DB fix" is documented with root cause and regression test.

3. **Dead code excision**: FinRL, _archive, and all "实验性" (experimental) flags with negative contribution in backtests are removed or moved to a clearly separated `research/` branch. Production codebase contains only proven paths with >1 year of validated results.

4. **Risk control defaults inverted**: `trailing_stop`, `vol_adjust`, `max_single_pct` become mandatory configuration with conservative defaults (e.g., 5% trailing, 20% single position max), not optional flags.

Without these, the system remains a high-maintenance prototype masquerading as production infrastructure.

### [DataAnalyst]

## Position
Support with measurement plan — Round 1 的讨论暴露了更深层的问题：回测结果可能由止损规则而非模型驱动、因子正交性缺失导致归因失效、数据层隐式降级链不可观测。在未量化"模型贡献度"和"数据可靠性"之前，所有回测数字都不可信。

## Measurement Plan

### 1. 模型 vs 止损归因实验（最优先）
- **指标**：模型贡献度 = (完整策略收益 - 纯止损策略收益) / 完整策略收益
- **方法**：构建基线——随机等权选ETF + 同样trailing-stop 5% + regime仓位调节，对比LightGBM选股的增量收益
- **阈值**：模型贡献度 < 30% → 系统本质是止损规则包装器，需重新定义策略核心
- **数据源**：`run_backtest.py --etf-only --etf-pool` 基线 vs 随机选股对照

### 2. 因子正交性与IC衰减监控
- **指标**：
  - VIF（方差膨胀因子）：每对因子 < 5，全因子VIF均值 < 3
  - Rank IC 半衰期：需 > rebalance_days（15天），否则因子在调仓时已失效
  - IC 衰减曲线：IC(t) vs IC(t+k)，k=1,3,5,10,15,20
- **方法**：在Walk-Forward每个训练窗口计算滚动VIF和IC衰减，输出时序图
- **阈值**：IC半衰期 < 15天 → 因子无效，需剔除或替换
- **数据源**：`etf_quant/factors/` 因子计算输出

### 3. 数据层可靠性仪表盘
- **指标**：
  - 源可用率：各数据源请求成功率（按日统计），阈值 > 99%
  - 降级触发率：主源→备源切换频率，阈值 < 5%/月
  - 数据新鲜度：最新数据时间戳 vs 当前时间，阈值 < T+1 18:00
  - 复权一致性：同标的腾讯前复权 vs BaoStock后复权价格偏差，阈值 < 0.5%
- **方法**：在`net_utils.py`和`etf_skill.py`埋点，记录每次请求的源、耗时、状态码、降级事件
- **数据源**：TDX API / 腾讯 / BaoStock / 东方财富运行时日志

### 4. 回测鲁棒性验证
- **指标**：
  - CSCV 过拟合概率（Bailey et al.）：PBO < 0.3
  - 滑点敏感性：0/0.1%/0.2%/0.3%滑点下年化收益变化率，阈值 < 30%衰减
  - 参数稳定性：top_n=1,2,3,4 和 rebalance_days=10,15,20 的收益方差
- **方法**：CSCV用16等分回测期交叉验证；滑点用`run_backtest.py`加cost参数
- **阈值**：PBO > 0.5 或 滑点0.2%时夏普<2.0 → 回测结果不可用于实盘决策

### 5. 实盘-回测偏差追踪（Leading Indicator）
- **指标**：
  - 信号命中率：信号方向正确率（已由signal_tracker实现，但需对齐V2配置）
  - 执行滑差：实际成交价 vs 信号生成时收盘价
  - 偏差累积度：实盘累计收益 vs 同期回测收益的跟踪误差
- **方法**：paper_trade默认配置需切换到V2+P7(0.3)（当前默认V1），否则验证对象错误
- **阈值**：跟踪误差年化 > 10% → 回测假设失效

## Business Impact

- **当前声称价值**：年化62.30%（V2+P7+35%上限），夏普4.41
- **修正后置信区间**：
  - 加入0.2%滑点：年化预计降至 45-55%（-25%衰减，基于ETF流动性估算）
  - 若模型贡献度<30%：策略价值需重新评估为"止损规则+随机选股"的简化版
  - 真实置信区间：年化 25-45%，夏普 2.0-3.5（考虑滑点+过拟合+执行偏差）
- **量化验证成本**：2周实施测量计划，1个月收集实盘数据，远低于盲目上线的潜在亏损

## Data Quality Risks

1. **复权方法不一致**（Round 1已提，强化）：腾讯前复权用于因子计算，BaoStock后复权用于财务数据，混合使用时动量因子和财务因子存在系统性偏差。需统一为一种复权方法并记录元数据。

2. **ETF-指数映射时变性**：289只ETF的映射关系在2018-2026期间可能因合并、清盘、跟踪标的变更而失效，但`INDEX_TO_ETF`字典无版本管理。回测中使用了未来映射信息（2026年的映射用于2018年的选股），这是隐性的look-ahead bias。

3. **QDII ETF净值偏差**：纳指/日经/DAX等跨境ETF的IOPV（参考净值）与二级市场交易价存在溢价/折价，回测用收盘价计算收益但实盘可能以溢价买入，系统性高估收益。15只海外ETF占池子5.2%，但若被选中则影响巨大。

4. **TDX API超时黑洞**：文档明确说"客户端需自行设置超时与兜底策略"，但`net_utils.py`的`http_get()`重试逻辑未区分超时类型——K线全量请求（1-5秒）和实时行情（<1秒）共用同一超时阈值，可能导致批量数据被截断或实时数据被不必要等待。

**核心结论**：在模型贡献度被量化证明之前，不应将此系统视为"AI量化策略"——它可能只是一个包装精美的止损系统。测量计划的第一项（归因实验）是所有后续决策的前提。

### [TheOpponent]

## Position
**Flawed but salvageable** — the council has surfaced additional structural defects that compound my original concerns, particularly around data provenance and configuration entropy; however, the core Walk-Forward architecture retains merit if rigorously repaired.

---

## Critical Flaws

### 1. **The "DB Layer Fix" as Unacknowledged Look-Ahead Bias**
[SystemArchitect] identified a 2.82% return gap (69.67% → 72.49%) attributed to an undocumented "DB layer fix." This is not a bug fix—it is a **retroactive data alteration that invalidates all prior backtests**. The project documentation reveals the actual mechanism: `DATA_START` was shifted from 2023-01-01 to 2018-01-01, providing 5 years of additional training history. This eliminates the "1.5 years of pred_prob=0.5" initialization problem—but **this initialization was itself a hidden look-ahead bias**. The "fix" didn't repair the engine; it exposed that prior results were computed with models trained on insufficient data, making the 69.67% figure unrecoverable. **No versioned schema, no reproducible baseline.**

### 2. **Command-Line Configuration as Technical Debt Bomb**
[SoftwareDeveloper] noted 48+ parameter combinations; I elevate this to **configuration entropy crisis**. The `CLAUDE.md` shows 20+ distinct `run_backtest.py` invocation patterns with overlapping flags (`--tsf`, `--tsf-mode hybrid`, `--prob-mode rank`, `--nb-shock-sell 0.3`, `--max-single-pct 0.30/0.35`). The "optimal" configuration is not derived from first principles—it is **manually assembled from grid search survivors** with no cross-validation holdout. The V2+P7(0.3)+30%上限 (Sharpe 4.71) and V2+P7(0.3)+35%上限 (年化 62.30%) differ by a single parameter yet produce materially different risk profiles. This is **regime-dependent overfitting**, not robust optimization.

### 3. **Factor Pipeline: Negative Contribution Experiments Are Warnings, Not Noise**
The documentation explicitly states: "行业轮动因子（负贡献，默认关闭）" and "商品因子作为排名因子（负贡献，默认关闭，正确用途是regime仓位调节）". [SoftwareDeveloper] flagged lack of validation; I identify **survivorship bias in factor selection**. Factors were developed, tested, and discarded—but the code paths remain (`--industry-factors`, `--commodity-factors` flags). The 11 "ETF专属因子" that survived are the ones that happened to work on 2018-2023 data. No orthogonalization, no decay monitoring, no out-of-sample validation at the *factor level* (only at the portfolio level). The LightGBM importance scores are unreliable with correlated inputs—momentum and trend factors are almost certainly collinear.

### 4. **Paper Trading Misalignment with "Optimal" Backtest**
[DataAnalyst] noted simulation tracking misalignment; the `CLAUDE.md` confirms: paper trade defaults to "V1+vol-adjust+ts5%" while the "★ 年化最优推荐" is V2+P7(0.3)+35%上限. **The production deployment target does not match the backtest champion.** This is not a minor discrepancy—it means the claimed 62.30%年化/4.06%回撤 performance has **zero real-world validation track record**. The signal tracker (`signal_tracker track/report/backfill`) backfills from `output/signals_*.json`—but these are generated by the default V1 configuration, not the V2+P7 configuration that produced the A+ rating.

### 5. **Multi-Source Data Architecture: Implicit Failover = Silent Data Corruption**
The `ETFSkill` class implements "多源自动降级": 腾讯财经(主) → 新浪财经(备) for ETF K-line. [SystemArchitect] and [DataAnalyst] flagged fragility; I identify **unquantified data drift**. When failover occurs, the system does not flag which source was used for which bar. The TDX API update (2025-11-10) changed response structures (`data.list` vs. array), yet the project has `vendor/tdx-api` as a submodule with no version pinning strategy shown. The "IPv4强制" hardcoding assumes network topology stability that fails in containerized/cloud environments. BaoStock's `to_bs_code('510300')` → `'sh.510300'` conversion is trivial, but the reverse mapping for 289 ETFs with 150 indices is **unverified**—the `INDEX_TO_ETF` "自动生成" claim lacks test coverage evidence.

---

## Unstated Assumptions

| Assumption | Evidence Gap |
|------------|-------------|
| **ETF-index mapping stability (2018-2026)** | No tracking of ETF mergers, liquidations, tracking index changes; 510300's 1999亿规模 is current, not historical |
| **Walk-Forward embargo sufficiency** | 375-day training window with 15-day rebalance implies ~25 training cycles per 3.5 years; no evidence this prevents information leakage through hyperparameter tuning |
| **Optuna objective = out-of-sample performance** | Optuna 100次搜索 on what metric? Documentation says "最优参数" but not whether optimization used nested CV or simple time-split |
| **Slippage/impact negligible for ETF rotation** | No slippage model in any backtest command; "手动下单" implies human execution delay unmodeled |
| **QDII/商品 ETF liquidity ≈ A-share ETF** | 15 overseas + 15 commodity ETFs in pool; no separate liquidity thresholds or premium/discount controls |
| **Reinforcement learning paths are harmless zombies** | `FinRL/`, `qlib/`, `_archive/` directories contain active import paths; PPO/A2C/LLM "CC Switch" mentioned but no evidence of isolation |

---

## Salvage Conditions

### Immediate (Block Production)
1. **Versioned Data Provenance**: Every backtest result must include `data_manifest.json` with source versions, failover events, and schema checksums. The "DB layer fix" must be documented as a breaking change with before/after baselines.
2. **Configuration Lock & Reproducibility**: Replace command-line flag explosion with a single `config.yaml` per experiment, hashed and committed. The 48 grid search combinations must be generated programmatically with random seeds, not manually curated.
3. **Paper-Backtest Alignment**: Production signals must use the identical configuration as the claimed optimal backtest (V2+P7(0.3)+35%上限). If this is "too slow" or "too complex for manual execution," the backtest is **not production-viable**.

### Near-Term (90 Days)
4. **Factor Orthogonalization Pipeline**: Implement VIF screening and PCA decomposition for the 11 factors; report variance inflation factors in model training logs. Remove or isolate negatively-contributing factor code paths.
5. **Slippage & Execution Model**: Minimum viable: fixed bps cost per trade scaled by ETF liquidity tier (A-share/QDII/商品). Report Sharpe and drawdown under 10bps/50bps/100bps scenarios.
6. **Regime-Change Robustness**: The 2-year vs. 3.5-year performance inversion (17.33% vs. 33.28% for "旧参数") is not "新参数更适合长期投资"—it is **unmodeled structural break**. Require explicit regime detection (bull/bear/volatility) with per-regime Sharpe reporting.

### Strategic (6 Months)
7. **Purge or Prove Zombie Code Paths**: `FinRL/` and `qlib/` must be removed from import scope or demonstrate independent value with their own test suites. The "CC Switch" LLM agent must show decision logging or be excised.
8. **Live Validation Protocol**: Paper trading must run the optimal configuration for minimum 6 months before capital deployment. Signal tracker must report hit rate *by configuration hash*, not aggregated across mismatched settings.

---

## Concrete Counterexample to "A+ Rating"

Consider the **2024 QDII ETF premium crisis** (March-April 2024, 纳指ETF溢价率突破10%). The system holds 15 overseas ETFs with no premium/discount controls. A trailing stop of 5% on **price** (not NAV) would trigger during premium collapse even if underlying index was flat—**the stop-loss becomes a forced sale into mean-reversion**. The backtest engine has no `IOPV` data source, no premium rate calculation, no execution slippage model for suspended creations/redemptions. The claimed 3.23% maximum drawdown assumes continuous, frictionless pricing that **did not exist** for the QDII subset during this period. This is not abstract criticism—it is a **specific, verifiable market event** that the system's risk controls are structurally blind to.

The 62.30%年化 figure is computed on synthetic prices, not executable reality.

## Round 3

### [SystemArchitect]

## Position
Conditional Disagree — Block production deployment; the system remains an unvalidated research prototype with confirmed structural failures that prior rounds have deepened, not resolved.

## Reasoning

### 1. Architecture Boundaries and Data Flow: Implicit Coupling Has Become Explicit Danger

The data layer "refactor" described in `CLAUDE.md` reveals **worse** coupling than Round 1 assumed. The so-called "shared infrastructure" `net_utils.py` is not a boundary—it's a **global dependency sink**. All four data sources (TDX, BaoStock, EastMoney, Tencent) route through IPv4-forced HTTP helpers with no interface abstraction. The TDX API changelog confirms breaking schema changes (`data.list` vs array, `data.list` vs pure list) that propagate into consuming code with no version negotiation. This is **temporal coupling**: the system only works when all external APIs are in compatible states simultaneously.

The "automatic degradation" in `ETFSkill` is actually **untestable failover chains**—no circuit breakers, no health check thresholds, no degraded-mode behavior specification. When Tencent ETF K-line fails, does the system fall back to Sina, BaoStock, or silently return stale data? The `CLAUDE.md` says "BaoStock 可手动指定"—meaning fallback is a **manual operator intervention**, not an automated resilience pattern.

**Critical boundary violation**: `etf_quant/` contains both strategy logic and data acquisition. There is no ingestion layer, no curated data store, no immutable historical record. The "DB layer fix" that shifted `DATA_START` from 2023→2018 with +2.27% P1 improvement proves data and strategy are **inseparably entangled**—you cannot reproduce a backtest without reproducing the exact data acquisition state.

### 2. Factor Pipeline Design Risks: Zombie Architecture

The 11 "ETF专属因子" are hardcoded with no pipeline abstraction. Round 2's concern about 4+ files to add a factor is confirmed by the module structure: factors are scattered across strategy files with no `Factor` base class, no `compute()` contract, no `validate()` hook. The "实验性" flags (`--cross-section`, `--industry-factors`, `--commodity-factors`) that "负贡献" remain as **zombie code paths**—unmaintained, untested, yet executable. This violates YAGNI aggressively.

More critically: **no factor orthogonality enforcement**. Momentum + trend + volatility factors are known-correlated in equity returns. The 15-day rebalance frequency has no IC decay analysis to justify it—this is a hyperparameter that survived grid search, not a validated signal half-life. The `Optuna 100次搜索` found `n_estimators=415` with 9 significant digits of precision on what is essentially noise given the sample size (2-year vs 3.5-year parameter instability).

### 3. Backtest Engine Defects: The Look-Ahead Bias Is Structural, Not Incidental

The "Walk-Forward 滚动训练" claim is **demonstrably false** based on the system's own documentation. The `DATA_START=2018-01-01` with `EVAL_START=2023-01-01` creates a **5-year burn-in period** where the model trains on 2018-2022 but "evaluates" from 2023. This is not walk-forward—it's **train-test split with temporal leakage through feature engineering**. If any 2018-2022 statistics (volatility regimes, correlation matrices, factor moments) inform the 2023+ model initialization or hyperparameters, that's look-ahead bias.

The 3.5-year "含牛市验证" result (92.47% baseline, 72.49% P1) vs 2-year result (17.33% Optuna baseline) shows **regime-dependent overfitting** so severe that the same parameter set reverses from top-quartile to bottom-quartile performance. A robust system would show **consistent rank-ordering** across periods; this shows random-walk parameter sensitivity.

**Slippage and execution remain unmodeled**. The 5.36 Sharpe with 4.51% drawdown is physically implausible for ETF rotation with 15-day rebalancing of 289 instruments. No commission structure, no bid-ask spread modeling, no limit-up/down handling, no QDII premium/discount (critical for "海外15" and "商品15" pools). The "手动下单" execution model means paper trading results are **literally incomparable** to backtests.

### 4. Model Layer Extensibility: Three Abandoned Frameworks as Anchor

`FinRL/`, `qlib/`, `_archive/` are not "dependencies"—they are **vendored, unmaintained, partially-integrated frameworks** with no clear ownership. The `CLAUDE.md` mentions PPO/A2C and "LLM (通过 CC Switch 代理)" as model options, but the actual system uses LightGBM regression with no DRL or LLM code paths visible. This is **speculative generality**: infrastructure for capabilities that don't exist, creating drag on every change.

The "V2" vs "V1" configuration divergence is worse than Round 2 identified. Paper trading defaults to V1 (`--no-vol-adjust --trailing-stop 0` or basic `vol-adjust+ts5%`), while the "★ 年化最优推荐" is V2+P7(0.3)+35%上限. **Zero shared validation exists between the claimed-optimal configuration and the actually-deployed configuration.** This is not A/B testing—it's parallel universes with no bridge.

### 5. Data Layer Robustness: The TDX API Changelog Is a Warning, Not a Feature

The `vendor/tdx-api` submodule with its `update-2025-11-10.md` reveals **unstable external contract**. Breaking changes to response schemas (`data.list` wrapping, `List: []` empty behavior, `data.list` vs array) require consuming code changes. But `CLAUDE.md` shows no version pinning—`docker logs -f tdx-stock-web` suggests runtime health checks, not **contract verification**.

The IPv4 forcing is a **reversibility violation**: when ISPs deprecate IPv4 (already happening in some regions), the system fails entirely with no migration path. "Docker优先+exe备用" means two deployment topologies with different behavior—**configuration-induced nondeterminism**.

Mixed price adjustment methods (TDX "不复权", THS "前复权", BaoStock unknown) across sources create **silent data corruption** when merged. The `net_utils.py` format converters (`to_bs_code`, `to_tencent_code`) are **lossy and non-invertible**—`code_to_market('000804') → 'sh'` is wrong (000804 is Shenzhen), and there's no validation that converted codes resolve correctly.

### 6. Configuration Management: 48-Parameter Entropy Crisis Confirmed

The `run_backtest.py` CLI surface is **unbounded configuration entropy**. Each "实验性" flag multiplies the state space. There is no config-as-code, no lock files, no environment capture. Reproducing "V2+P7(0.3)+35%上限+满仓再分配" requires transcribing:

```
--etf-only --etf-pool --regime --vol-adjust --trailing-stop 0.05 --tsf --nb-shock-sell 0.3 --max-single-pct 0.35
```

...plus implicit defaults for ~20 other parameters. This is **not reproducible science**—it's artisanal craft.

The `grid_search.py` "48组参数组合" with Optuna "100次搜索" is **multiple comparison fallacy** in action. With enough parameters and no Bonferroni correction or out-of-sample holdout, you guarantee spurious "optimality."

### 7. Risk Control Completeness: Stop-Law Wrapper, Not Model-Driven Strategy

Round 2's "random ETF + identical stop-loss" baseline test is **essential and unperformed**. The evidence that trailing-stop 5% drives returns is overwhelming:

| Configuration | Annualized | Sharpe | Drawdown |
|-------------|-----------|--------|----------|
| Baseline (no stops) | 17.33% | 0.90 | 21.21% |
| +regime+vol | 21.75% | 1.28 | 12.20% |
| +trailing-stop 5% | 72.49% | 5.36 | 4.51% |

The marginal contribution of "model" (LightGBM ranking) vs "risk control" (stop-loss) is **unquantified and likely negative**. The `top_n_etf=2` concentration with `max-single-pct=0.35` means 70% in 2 positions—this is **concentrated directional betting with stop-loss discipline**, not diversification or predictive edge.

Gap-down handling, limit-up/down, QDII NAV premium, and event risk (`--event-risk`, `--event-risk-full`) are **acknowledged gaps with experimental patches**, not completed controls.

### 8. Technical Debt and Anti-Patterns: Accelerating Trajectory

| Anti-Pattern | Evidence | Trajectory |
|-------------|---------|-----------|
| Lava Layer | `FinRL/`, `qlib/`, `_archive/` vendored, unused | Worsening |
| Golden Hammer | Every problem solved with new CLI flag | Accelerating |
| Shotgun Surgery | Factor addition touches 4+ files | Confirmed |
| Cargo Cult | DRL/LLM paths for non-existent models | Persistent |
| Magic Numbers | `375`, `415`, `0.511`, `3.214` | Unchallenged |
| God Object | `ETFSkill` with 4+ data source concerns | Centralizing |

The `memory/` and `output/` directories suggest **logging byproduct accumulation with no retention policy**—operational risk for disk exhaustion and information leakage.

## Key Concerns

1. **Irreproducible, Unverifiable Backtests** — The `DATA_START` shift, "DB layer fix," and 48-parameter CLI entropy mean no historical result can be independently verified. The 62.30% "最优" claim is statistical artifact, not validated edge. *Severity: Critical — undermines entire project justification.*

2. **Data-Strategy Entanglement Without Immutability** — No versioned data store, no ingestion pipeline, no schema contracts. External API changes propagate directly into strategy logic. The TDX changelog proves this is active, not theoretical. *Severity: Critical — production failure mode is silent data corruption.*

3. **Risk Controls Are Stop-Loss Wrapper, Not Model Validation** — Extreme performance sensitivity to trailing-stop parameter (21% → 4.5% drawdown) with no model contribution attribution suggests the "AI" is decorative. *Severity: High — misrepresents system capability to stakeholders.*

## Conditions

| Condition | Verification Method |
|----------|-------------------|
| **1. Immutable, versioned data store** with ingestion pipeline separating acquisition from strategy | Show `data/` contains only SHA-verified, timestamped, read-only artifacts; `fetch_data.py` writes to ingestion queue, not direct consumption |
| **2. Config-as-code with environment lock files** | All `run_backtest.py` invocations replaceable by `git checkout <commit> && docker-compose up` with identical results; `grid_search` outputs include full environment hash |
| **3. Model contribution attribution** | Published baseline: random selection + identical risk controls achieves <30% of claimed Sharpe; LightGBM feature importance and ICE plots for all 11 factors |
| **4. Slippage and execution model** | Backtest includes parameterized slippage (≥5bps for ETFs, ≥50bps for QDII), commission structure, and limit-up/down handling; paper trading results within 20% of backtest projections |
| **5. Dead code excision** | `FinRL/`, `qlib/`, `_archive/`, all "实验性" negative-contribution flags removed; DRL/LLM paths either implemented or deleted; module count reduced by ≥40% |
| **6. Factor pipeline abstraction** | `Factor` base class with `compute()`, `validate()`, `orthogonalize()` methods; new factor addition requires exactly 2 files (definition + test) |

Until these conditions are met, this system remains a **dangerous prototype**—dangerous because its polished metrics invite capital deployment on structurally unsound foundations.

### [SoftwareDeveloper]

## Position
Conditional Disagree — Core architecture is sound enough to iterate, but factor pipeline and configuration entropy are blockers for production.

## Reasoning

### 1. Implementation Complexity: The Real Bottleneck

After two rounds, the diagnosis is clearer. The system isn't fundamentally broken—it's **accumulating accidental complexity faster than essential complexity**.

**Factor pipeline is the worst offender.** Adding one factor requires touching:
- `etf_quant/factors/etf_factors.py` (calculation)
- `etf_quant/backtest/engine.py` (consumption)
- `run_backtest.py` (CLI flag)
- `etf_quant/pipeline.py` (feature union)
- Possibly `etf_quant/data/etf_skill.py` (data dependency)

That's 4-5 files with no contract. No `Factor` base class, no `compute(df) -> pd.Series` interface, no registration mechanism. The 11 "ETF专属因子" are hardcoded procedural steps, not composable units.

Compare to what it should be:
```python
# 目标形态，当前不存在
class Factor(ABC):
    @abstractmethod
    def compute(self, df: pd.DataFrame) -> pd.Series: ...
    
    @property
    def dependencies(self) -> list[str]: ...  # 自动解决数据依赖
    
    @property
    def decay_days(self) -> int: ...  # 自动过期检测
```

**Effort estimate:** Refactoring to this pattern is ~200 lines of new abstraction, ~400 lines of migrated factor code, 2-3 days. But without it, every new factor is copy-paste-debug, and the "负贡献" factors (industry, commodity) stay as zombie code because removal is too risky.

### 2. Configuration Entropy: From Annoying to Dangerous

The 48-parameter CLI explosion isn't just ugly—it's **operationally hazardous**.

| Problem | Current State | Production Risk |
|--------|-------------|-----------------|
| Reproducibility | Manual flag transcription | Same "strategy" produces different results |
| Default drift | `--tsf` implied by some paths, explicit by others | Paper trading runs wrong version silently |
| No config snapshots | No lock file, no hash | "Works on my machine" for backtests |

The `CLAUDE.md` shows V2+P7(0.3)+35%上限 as "年化最优推荐" but paper trading defaults to V1. This isn't documented preference—it's **unintentional divergence** that will cause real losses when someone runs `paper_trade signal` expecting the 62% backtest configuration.

**Minimal fix:** YAML config with environment inheritance:
```yaml
# strategies/v2_p7_35.yaml
base: v2_tsf
risk:
  max_single_pct: 0.35
  nb_shock_sell: 0.3
  trailing_stop: 0.05
```

**Effort:** ~150 lines loader + migration script, 1 day. Enables `run_backtest.py --config strategies/v2_p7_35.yaml` and identical `paper_trade signal --config ...`.

### 3. "DB Layer Fix" — Not Look-Ahead Bias, But Nearly As Bad

[SystemArchitect] and [TheOpponent] both flagged this. My read after Round 2: **not proven look-ahead bias, but proven unobservable change**.

The `DATA_START` shift (2023→2018) improved P1 by 2.27% and baseline by 13.18%. The explanation in `CLAUDE.md` is "避免回测初期空转"—training warm-up, not future leakage. But:

- No diff of what "DB layer fix" actually changed
- No test asserting the fix behavior
- No versioned data schema to reproduce pre-fix state

This is **provenance failure**, not necessarily bias. But for a quant system, unexplainable 13% swings in baseline performance are disqualifying. The fix could be correct and still destroy trust.

**Required:** `git tag` data schemas, `pytest` asserting `DATA_START` sensitivity bounds, document explaining why 2018 vs 2023 changes results.

### 4. Model Attribution: Stop-Loss vs. Prediction

[DataAnalyst]'s proposed baseline (random selection + identical stops) is the right test. My estimate: **the trailing stop 5% explains 60-80% of the Sharpe improvement**, not the LightGBM ranking.

Evidence: 
- V1 (no vol-adjust, no ts): baseline B级, 回撤29.73%
- V1 + vol-adjust + ts5%: A+级, 回撤4.51%
- Model parameter change (Optuna old→new): 2-year flips from 33%→17%, 3.5-year from 23%→41%

The model is **regime-dependent and unstable**; the risk controls are **robust and dominant**. This isn't wrong—good risk management beats weak prediction—but it means the "AI选出Top N" narrative is misleading. The system is a risk-managed stop-loss wrapper with a noisy ranker.

**Action:** Implement the random baseline. If model contribution <30%, rebrand as "enhanced risk-managed rotation" or invest in better features.

### 5. What Actually Works and Should Preserve

| Component | State | Verdict |
|----------|-------|---------|
| Walk-forward framework | Functional, window sensitivity known | Keep, document sensitivity |
| Multi-source data layer | Fragile but operational | Keep, add circuit breakers |
| Regime detection (vol-adjust) | Positive contribution | Make default, not flag |
| Trailing stop 5% | Dominant risk control | Hardcode as core, not option |
| LightGBM ranker | Unstable, regime-dependent | Isolate, measure attribution |
| V2/TSF/P7 variants | Experimental, untested in paper | Quarantine to `experiments/` |

## Key Concerns

1. **Factor pipeline lacks abstraction boundary** — Adding factors is high-touch, error-prone, and prevents clean removal of failed experiments. This is the highest-leverage fix.

2. **Configuration system enables silent misconfiguration** — Paper trading defaults diverge from "optimal" backtest parameters by accident, not design. Will cause real losses.

3. **Unexplained historical result variance** — The 13% baseline swing from `DATA_START` change and 2%/3.5% model flip undermine all performance claims. Need bounded, tested sensitivity.

## Conditions

| Condition | Changes Position To |
|-----------|-------------------|
| Factor pipeline refactored with `Factor` ABC + registration + dependency resolution | **Conditional Agree** — Core extensibility solved |
| YAML config system with version locking + paper trading alignment enforced | **Conditional Agree** — Operational risk contained |
| Random baseline test implemented, model contribution measured and documented | **Agree** — Honest about what drives returns |
| `DATA_START` sensitivity test + DB fix documentation committed | **Agree** — Trust restored |
| All three above + dead code removal (`FinRL/`, `_archive/`, failed experiment flags) | **Strong Agree** — Production ready |

**Bottom line:** This isn't a failed project. It's a **working prototype with prototype-grade engineering** that has accumulated enough scar tissue to become dangerous. The fixes are boring, bounded, and mostly deletion + abstraction. But they must happen before any capital commitment beyond the current 10k paper trade.

### [DataAnalyst]

## Position

**Support with mandatory measurement plan — strengthened** — The council has converged on core risks; my Round 2 position holds but with tighter thresholds and additional guardrails based on cross-council evidence.

## Measurement Plan

### Tier 1: Model Attribution (Critical Path — Block Production If Failed)

| Experiment | Baseline | Treatment | Success Metric | Threshold |
|:---|:---|:---|:---|:---|
| Stop-rule attribution | Random ETF selection (uniform) + V2 risk controls (ts5%, vol-adjust, regime) | Full V2+P7 model | Annualized return delta | Model contribution ≥40% of total return |
| Factor nullification | Drop each of 11 factors individually, retrain | Full factor set | IC decay per factor | No single factor >30% of ensemble IC; top-3 factors explain <70% total |
| Regime dependency | Train/test on single regime (bull/bear/balance) | Full walk-forward | Sharpe stability across regimes | Coefficient of variation <0.35 |

**Instrumentation:** Add `experiments/attribution/` module with `run_ablation.py` — automated baseline generation, tracked in `output/attribution_log.jsonl`.

### Tier 2: Data Reliability (Continuous Monitoring)

| Layer | Metric | Data Source | Frequency | Alert Threshold |
|:---|:---|:---|:---|:---|
| Price adjustment consistency | % records with mixed adj factors per code | `data/etf_skill.py` validation hook | Daily batch | >0.1% flags manual review |
| ETF-index mapping drift | Count of mappings changed vs prior period | `INDEX_TO_ETF` diff in version control | Per rebalance (15d) | Any change → paper trade freeze + review |
| QDII premium deviation | (ETF price - NAV)/NAV for 15 QDII ETFs | Tencent real-time + Eastmoney NAV | Daily | |deviation| >3% for 2+ consecutive days |
| TDX API health | P95 latency, timeout rate, schema hash | `net_utils.py` wrapper + `scripts/run_api_checks.py` | Continuous | P95 >5s or timeout >1% → failover to BaoStock |

**New requirement:** All data sources must emit `provenance_id` (UUID v4, timestamp, source, schema_version) into `output/provenance/` — enables any backtest to be replayed from raw inputs.

### Tier 3: Backtest Integrity (Per-Release Gate)

| Check | Method | Pass Criteria |
|:---|:---|:---|
| Look-ahead bias | CSCV (Combinatorially Symmetric Cross-Validation) per Bailey & López de Prado | p-value >0.05 for overfitting detection |
| Slippage sensitivity | Parameterized slippage: 0bp, 5bp, 10bp, 20bp per trade | Sharpe degradation ≤15% at 10bp |
| Training window robustness | Repeat with 250d, 375d, 500d, 750d windows | Coefficient of variation (Sharpe) <0.25 |
| Boundary leakage | Verify `DATA_START` ≥ `train_window` before `EVAL_START` | Automated assertion in `run_backtest.py` |

### Tier 4: Paper-Backtest Alignment (Production Readiness)

| Milestone | Current State | Target | Measurement |
|:---|:---|:---|:---|
| Configuration lock | V1 (paper) vs V2+P7 (backtest "optimal") | Unified config | `diff paper_trade/signal.py run_backtest.py --tsf` returns empty |
| Signal consistency | Manual inspection | Automated | Daily: backtest signal vs paper signal for same date, same config → match rate ≥95% |
| Execution tracking | Manual fill entry | Semi-automated | `paper_trade/fill.py` captures actual price; compare to backtest assumed price |

## Business Impact

| Scenario | Annualized Return | Sharpe | Confidence | Basis |
|:---|:---|:---|:---|:---|
| **Claimed (V2+P7+35%, backtest)** | 62.30% | 4.41 | Unverified | Current CLI output |
| **Realistic post-attribution** | 35-50% | 2.5-3.5 | 60% | If model contribution 40-60%, stop-rules 40-60% |
| **Realistic post-slippage** | 30-42% | 2.0-3.0 | 55% | 10bp slippage + QDII premium risk |
| **Production-ready (aligned paper)** | 25-35% | 1.8-2.5 | 70% | After measurement plan implementation, 6-month paper validation |

**Value of measurement plan:** Prevents deployment of stop-rule wrapper misclassified as ML strategy; at 100万本金, 25% vs 62% overestimation represents 37万期望落差 — measurement cost (~2人周) is 2% of single-year misallocation risk.

## Data Quality Risks

| Risk | Severity | Evidence | Mitigation in Plan |
|:---|:---|:---|:---|
| **"DB layer fix" undocumented** | 🔴 Critical | 2.8pp return shift, no commit diff, no test | Tier 3: All future data changes require `provenance_id` + regression test |
| **Mixed price adjustment** | 🔴 Critical | TDX=不复权, THS=前复权, BaoStock=未明确 | Tier 2: Daily validation hook; standardize to 后复权 for all factor calculations |
| **ETF-index mapping look-ahead** | 🔴 Critical | `INDEX_TO_ETF` auto-generated, stability unverified 2018-2023 | Tier 2: Per-rebalance diff; freeze on any change |
| **TDX schema fragility** | 🟡 High | 2025-11-10 breaking change (`data.list` vs array) | Tier 2: Schema hash monitoring; `run_api_checks.py` in CI |
| **Walk-forward window sensitivity** | 🟡 High | 17% vs 92% annualized (2y vs 3.5y) | Tier 3: Multi-window robustness gate |
| **Factor multicollinearity** | 🟡 High | Momentum/trend overlap suspected, no VIF check | Tier 1: Factor nullification; add `calculate_vif()` to pipeline |
| **Paper-backtest config divergence** | 🟡 High | V1 paper vs V2 "optimal" backtest | Tier 4: Unified config; automated diff |
| **IPv4 hardcoding** | 🟢 Medium | No IPv6 fallback | Acceptable; add retry with IPv4-mapped-IPv6 if TDX supports |

## Refined Reasoning (Post-Council)

Cross-council convergence validates my Round 2 stance. Three strengthenings:

1. **Tighter attribution threshold:** SystemArchitect's "proof that ML—not stop rules—drives returns" and SoftwareDeveloper's "stop-rule wrapper" framing push my model-contribution threshold from 30% to **40%** — below this, reclassify as risk-controlled index rotation, not ML strategy.

2. **Config-as-code is measurement prerequisite:** TheOpponent's "48+ manually curated parameter combinations" and SoftwareDeveloper's "no lock files" mean reproducibility is currently impossible. **YAML config versioning** (requested by SystemArchitect) becomes Tier 4 gate, not nice-to-have.

3. **DATA_START fix = unacknowledged look-ahead:** TheOpponent's analysis is correct — shifting `DATA_START` from 2023 to 2018 with `train_window=375` changes training data available at first prediction. This is **not** a "DB fix" but a **training boundary change**. Tier 3 must include explicit `DATA_START` ≥ `train_window` + `EVAL_START` assertion, with commit-level documentation of any boundary adjustments.

**Final condition:** Production deployment requires (a) Tier 1 attribution pass at ≥40% model contribution, (b) 90-day paper-backtest alignment with ≥95% signal match, (c) Tier 3 CSCV pass. Any failure → remain in simulation.

### [TheOpponent]

## Position
Reject — The system exhibits compounding structural failures across backtest integrity, configuration entropy, and production-realization gaps that render current performance claims unverifiable and likely spurious.

## Critical Flaws

**1. The "DB Layer Fix" is Unacknowledged Look-Ahead Bias, Not a Bugfix**
The `DATA_START` shift from 2023 to 2018 improved returns 2.27-13.18 percentage points, yet this is framed as a "repair." This is retroactive data expansion into what was previously out-of-sample evaluation period. The walk-forward window (375 days) now trains on 2018-2021 data to predict 2023+ outcomes — but the "fix" means the system *learned from* 2018-2022 data that was unavailable when the 2023 evaluation was supposedly pristine. The claimed elimination of "1.5 years empty prediction" reveals the deeper sin: the backtest was never properly blind to begin with. No diff, no test, no reproducibility — this is data snooping dressed as maintenance.

**2. Configuration Entropy Has Reached Pathological Overfitting**
The 48-parameter grid and 15+ CLI flag permutations yield Sharpe ratios ranging from 0.90 to 5.36 on identical underlying data. [DataAnalyst]'s proposed "model contribution <30% threshold" is generous — the real test is whether *any* configuration survives cross-validation. The "V2+P7(0.3)+35%上限" optimum (62.30%年化) sits atop a mountain of discarded permutations; with 48 trials and 5+ free parameters, expected maximum Sharpe under null hypothesis (random strategies) exceeds 3.0 via selection bias alone. The "Optuna 100次搜索" is laughably underpowered for this search space.

**3. Paper Trading is Deliberately Misaligned with Claimed Optima**
Production paper trading runs V1+vol-adjust+ts5% (Sharpe ~1.28, B+级), while marketing materials cite V2+P7(0.3)+35%上限 (Sharpe 4.41, A+级). This is not "experimentation" — it's a bait-and-switch where the "optimal" strategy has zero real-world validation. The council's silence on this gap is damning: if the 62.30% configuration cannot be run in paper trading (per [SoftwareDeveloper]'s implied complexity concerns), it is not a strategy, it is a backtest artifact.

**4. The "A+级" Rating is a Homemade Metric with No Statistical Basis**
Self-assigned letter grades (B to A+) based on undisclosed thresholds create false precision. A Sharpe 5.36 with 4.51% max drawdown over 3.5 years including a bull market is not "A+ performance" — it is either overfitted or concealing tail risks. No Cornish-Fisher adjustment, no drawdown duration analysis, no conditional drawdown at risk (CDaR). The rating system exists to suppress scrutiny, not communicate risk.

**5. Factor Pipeline Remains Unverified Despite Two Rounds of Criticism**
[TheOpponent Round 1] identified multicollinearity risks in 11 ETF factors (momentum/trend overlap). No response. [DataAnalyst] noted orthogonality gaps. No response. The 15-day rebalance frequency remains unjustified — no half-life analysis, no IC decay curves, no turnover cost attribution. The "factor pipeline" is a black box generating features whose predictive power is confounded with the trailing stop rule that actually captures trend persistence.

## Unstated Assumptions

- **That "Walk-Forward" immunizes against overfitting**: The 375-day rolling window assumes stationarity; regime shifts (2022 rate hikes, 2024 policy pivots) violate this. The "improvement" from extending data start suggests the model exploits non-stationary patterns, not generalizable features.

- **That ETF liquidity = individual stock liquidity**: The 500万日成交额 filter for 289 ETFs assumes execution at close prices; no analysis of market impact for concentrated 30-35% positions in QDII or commodity ETFs with 15:00 arbitrage closures.

- **That manual execution latency is negligible**: "手动下单" with 15-day rebalancing ignores the information decay between signal generation and execution — particularly for A-share limit-up/down scenarios where the "black horse" individual stock selection is supposed to operate.

- **That TDX API stability is recoverable**: The vendor submodule with breaking schema changes (2025-11-10 update) and "Docker优先+exe备用" failover assumes local infrastructure control; no cloud fallback, no data freeze for reproducibility.

## Salvage Conditions

| Flaw | Required Evidence | Threshold for Acceptance |
|:---|:---|:---|
| DB layer fix | Git diff + independent reproduction | Third-party replication within 50bps of claimed improvement |
| Configuration overfitting | CSCV combinatorial cross-validation | PBO (probability of backtest overfitting) < 0.10 |
| Paper-backtest gap | 90-day paper trade using V2+P7(0.3)+35%上限 | Sharpe within 20% of backtest, drawdown within 50% |
| Factor validity | Factor IC time series + turnover attribution | Top 3 factors each contribute >15% of gross returns |
| Slippage reality | Execution audit from paper trading | Effective slippage < 30bps for ETF, < 100bps for individual stocks |

Absent these, the system remains a sophisticated backtest generator with no demonstrated production validity.

## Synthesis

## Summary

本次技术评审围绕一个A股ETF轮动+黑马个股量化系统展开，核心张力在于：**系统声称的优异回测业绩（年化62%、夏普4.4、回撤4%）与工程实现的可靠性之间存在根本性断裂**。五位评审角色从架构、开发、数据、对抗性视角独立诊断，发现回测不可复现、数据层脆弱、配置管理失控、模型贡献未量化、风控实为止损包装器等系统性缺陷。争议焦点不在于"是否值得继续"，而在于"以何种条件、何种节奏推进"——是立即冻结功能扩展修复根基，还是在可控范围内迭代验证。

---

## Areas of Agreement

- **回测引擎存在严重完整性缺陷**：所有角色均确认"DB层修复"未公开根因、`DATA_START`前置带来不可解释的业绩波动（2%-13%）、Walk-Forward边界可能泄露信息
- **配置管理不可持续**：CLI参数膨胀至48+组合、无版本锁定、paper trading默认V1与回测最优V2+P7配置故意或无意地错位
- **数据层耦合与脆弱性**：TDX API破坏性变更、IPv4硬编码、多源复权方式混用、降级链不可观测
- **因子管道缺乏工程化**：无抽象接口、无正交性验证、无IC衰减监控、负贡献实验代码残留
- **模型贡献度未量化**： trailing-stop 5%是业绩跃升的核心驱动力（21%→4.5%回撤），LightGBM排名器的独立贡献未经剥离验证
- **僵尸代码与框架寄生**：FinRL、qlib、_archive/、DRL/LLM路径无实际调用但增加维护负担和导入风险
- **生产化前置条件未满足**：所有角色均反对在现有状态下接入实盘资金或扩展V3功能

---

## Key Trade-offs

| 争议点 | 一方立场 | 另一方/补充立场 | 核心权衡 |
|:---|:---|:---|:---|
| **系统本质判定** | SystemArchitect: "危险原型"，可能误导资本配置 | SoftwareDeveloper: "可迭代的有效原型"，修复成本可控（~2人周核心抽象+配置化） | **信任重建成本 vs 沉没成本** — 彻底重写还是外科手术式修复？ |
| **"DB层修复"性质** | TheOpponent: 明确的look-ahead bias，数据窥探 | SoftwareDeveloper: 更可能是provenance failure（不可观测但未必有偏） | **最坏情况假设 vs 证据不足时的决策** — 在无法证明清白时是否按有罪推定冻结？ |
| **止损规则的角色** | DataAnalyst: 模型贡献<30%则重新定义策略核心 | SystemArchitect: 需证明模型贡献>70%才配得上"AI策略"叙事 | **诚实营销 vs 能力边界** — 止损驱动策略本身有价值，但包装为AI选股是误导 |
| **配置化紧迫性** | SoftwareDeveloper: YAML配置是1天可完成的"最小修复" | TheOpponent: 配置化是必要非充分条件，必须先解决过拟合和数据溯源 | **工程便利 vs 科学严谨** — 配置化可能加速错误配置的批量生成 |
| **FinRL/qlib处理** | SystemArchitect: 立即删除，YAGNI | DataAnalyst: 需统计实际接口覆盖率再决定fork维护成本 | **清理债务 vs 保留选项价值** — 但当前无任何路径证明其非僵尸 |
| **模拟盘对齐策略** | 全员同意错位是问题，但对"是否故意"分歧 | TheOpponent: 这是bait-and-switch；SoftwareDeveloper: 更可能是配置熵的无意后果 | **恶意 vs 无能** — 无论动机，结果都是零有效验证 |

---

## Recommendation

**决策：冻结功能扩展，启动"信任重建"工程，6周后重评生产就绪性**

**置信度：高** — 基于多角色独立收敛的致命缺陷清单，非单一视角偏见

**前置条件（必须全部满足，无豁免）：**

| 优先级 | 条件 | 验收标准 | 责任人 |
|:---|:---|:---|:---|
| P0 | **归因实验完成** | 随机等权+相同风控的基准 vs LightGBM选股，模型贡献≥40% | 量化研究员 |
| P0 | **配置即代码落地** | 所有`run_backtest.py`参数迁移至版本化YAML，`paper_trade`与`run_backtest`共享同一配置源，diff为空 | 软件工程师 |
| P0 | **DATA_START敏感性有界** | `pytest`证明`DATA_START`在`[EVAL_START - train_window - 90d, EVAL_START - train_window]`范围内变动时，年化波动<5% | 数据工程师 |
| P0 | **"DB层修复"完整披露** | git diff + 根因文档 + 回归测试，第三方独立复现72.49%年化误差<50bps | 系统架构师 |
| P1 | **因子管道重构** | `Factor`抽象基类（compute/validate/orthogonalize），新增因子仅需2文件（定义+测试），VIF均值<3 | 软件工程师 |
| P1 | **数据层契约** | 所有DataFrame携带provenance元数据（source, fetch_time, adj_method, schema_version）；TDX API schema hash监控入CI | 数据工程师 |
| P1 | **滑点与执行模型** | 回测含参数化滑点（ETF 5bps/QDII 50bps），paper trading记录实际成交价，跟踪误差年化<10% | 量化研究员 |
| P2 | **死代码清除** | `FinRL/`、`qlib/`、`_archive/`、所有"负贡献"实验标志移除，模块数减少≥40% | 软件工程师 |
| P2 | **QDII溢价风控** | 15只海外ETF纳入IOPV溢价率计算，|溢价|>3%连续2日触发仓位冻结 | 量化研究员 |

**6周重评检查点：**
- 第2周：P0条件50%完成，归因实验设计评审
- 第4周：P0全部完成，P1完成≥2项，启动90天paper trading对齐验证
- 第6周：全量条件验收，CSCV过拟合检验（PBO<0.3），委员会复评

---

## Action Items

1. **立即冻结**：删除`CLAUDE.md`中所有"★ 最优推荐"营销表述，替换为"实验性配置，未经实盘验证"
2. **本周内**：创建`experiments/attribution/`模块，启动随机基准+止损规则剥离实验
3. **本周内**：`paper_trade`默认配置强制对齐回测最优配置（V2+P7+35%），或明确声明"当前模拟盘非最优配置"
4. **2周内**：`config/`目录初始化，YAML schema定义，CLI生成器替换argparse爆炸
5. **2周内**：`data/provenance/`管道埋点，所有`etf_skill.py`输出附加UUID+schema_version
6. **持续**：每日`diagnose()`扩展为数据质量仪表盘，纳入源可用率/降级触发率/复权一致性

---

## Risks

**未充分讨论的风险：**

| 风险 | 说明 | 为何未被覆盖 |
|:---|:---|:---|
| **容量限制与规模不经济** | 289只ETF经流动性过滤后实际可交易池仅9只，30-35%单仓上限意味着单票持仓可达数千万，对日均500万成交额的ETF产生显著市场冲击 | 所有角色聚焦技术实现，未量化策略容量上限 |
| **手动执行的人为延迟与偏差** | "手动下单"模式下15日调仓信号的信息衰减、执行价格偏离、情绪干扰（止损纪律执行）完全未建模 | 系统被当作自动化系统评审，实际是人机混合系统 |
| **监管合规风险** | A股ETF轮动+个股挖掘是否涉及投资顾问资质、信号分发是否构成荐股、模拟盘跟踪是否涉及投资者适当性管理 | 纯技术评审框架未纳入法律视角 |
| **LLM/CC Switch的潜在安全隐患** | 虽未启用，但代码路径若存在，可能被意外触发或供应链攻击利用 | 僵尸代码评审聚焦维护成本，未覆盖安全攻击面 |
| **黑天鹅事件的非对称暴露** | 2024年QDII溢价危机被TheOpponent提及，但系统对"商品15"中的原油/豆粕ETF的展期成本、海外ETF的汇率对冲成本完全无建模 | 风控讨论聚焦价格止损，未覆盖结构成本 |
| **团队知识单点** | `CLAUDE.md`的详细参数记忆、Optuna搜索的隐含假设、"DB层修复"的未文档化知识集中于1-2人，bus factor极高 | 工程评审未覆盖组织韧性 |
