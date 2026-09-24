---
name: d3-engine-correctness-review
description: D3 回测引擎正确性 多专家评审结论（2026-08-06）——交易账本+守恒不变量+独立金标准夹具+结果manifest，测试全绿前不收敛卖出路径
metadata: 
  node_type: memory
  type: project
  originSessionId: eac0e114-9be0-430f-a3af-2722aa86b483
  modified: 2026-08-06T12:34:50.051Z
---

# D3 回测引擎正确性评审（2026-08-06，ForgeCouncil 4专家×3轮）

完整报告：`output/discussions/d3-engine-correctness.md`

## 落地状态（B1+B2 已实施，2026-08-06）
- ✅ **B1 交易账本**：`backtest/ledger.py` TransactionLedger（独立可测）——现金持仓从账本推导、sell≤held 结构性抛错、validate_state(cash≥0/shares≥0)、reconcile(账本vs引擎视图)孤儿对账
- ✅ **B2 变异测试**：test_regression_engine_orphan.py 4 用例（2024-04-24止损残股 / 2024-12-05信号SELL幻影 → reconcile 必须抓到）
- ⚠️ 引擎热路径接线 + 6-8 合成场景金标准夹具（手工 equity 哈希）留待 **B4 收敛卖出路径**时落地——不擅动当前正常工作的 capital+holdings 隐式状态
- 测试顺带抓出 ledger.sell 忘更新 cash 的 bug（守恒校验器自身的价值验证）

## 根因（四专家一致）
孤儿残股 bug 暴露的不是普通 bug，而是**记账模型缺陷**：引擎只有 `capital + holdings` 隐式状态，没有交易账本、没有守恒校验、没有金标准回归、没有结果版本追溯。一次静默错误污染整个决策链（2026-08-02 推翻全部历史优化，>30人天）。

## 已批准的修复顺序（顺序不可颠倒，置信度 高方向/中实现细节）
1. **先建交易账本 + 守恒校验器**：TransactionLedger 记录每笔 code/price/shares/fee/cash_delta/reason，holdings 从账本推导；每次交易后 validate_state()：cash≥0、shares≥0、sell≤held、整手、portfolio_value=capital+Σmarket_value、单笔交易前后 equity 连续（只允许费用/滑点差）
2. **独立金标准夹具**：6-8 个合成场景（部分卖出残股/止损残股/同日多次卖出/现金不足回退/T+1/流动性/停牌强平），期望值**手工/独立账本计算，绝不从当前引擎输出抽取**（否则固化 bug）；固定 JSON golden + equity 哈希
3. **变异测试校验器**：注入 2024-04-24/2024-12-05 两类历史 bug，校验器必须抓到；抓不到先完善校验器
4. **接入本地硬门禁**：tests/backtest/ + run_backtest.py 启动前自检 + pre-commit；无 CI 不是不测试的借口
5. **结果版本化**：回测输出 manifest run_id=hash(engine_version, data_version, config_hash, signals_file)；旧结论自动过期需重跑才能引用
6. **测试全绿后才收敛 4 条卖出路径**为 _apply_sell()（止损/信号SELL/回撤减仓/补仓路径，决策逻辑留调用层）

## 关键分歧裁决
- 金标准形式：精确哈希（简单但浮点假失败+错误抵消）vs 账本逐笔对账（语义正确但代码多）→ **两者都要**：小夹具哈希做门禁，完整用账本对账+容忍度
- 夹具规模：最小合成（门禁）vs 全历史（会卷入数据版本变化无法区分数据/引擎问题）→ 最小合成为强制，全历史作 nightly smoke
- 断言位置：assert 会被 -O 移除 → 用显式 validate_state() 方法
- equity 连续性定义：交易执行按成交价重估（只容费用/滑点）vs 日终 mark-to-market（容市场波动）→ 区分两级

## 与 D2 关系（重要）
**market_value 口径不一致**（买入 buy_amount / 卖出 remaining*sell_price）是守恒校验的前置障碍，需先统一。D3 的 manifest/data_version 与 D2 数据版本指纹、D1 instrument_master 合同互相咬合。

## 防复发断言（验收标准）
- 注入 2024-04-24/2024-12-05 孤儿残股 bug → 金标准测试必然失败
- 任何买卖交易后 validate_state() 无违规
- 引擎改动 → 小夹具 equity 哈希不变 或 显式 golden_version 提升（人工复核）
- 回测输出带 manifest，无 run_id 不得引用结论

## meta-review 提示的矛盾
标记「synthesis 在 DataAnalyst 拒绝下仍推进」——实为**误读**：DataAnalyst 为「有条件支持」（条件已纳入）。三轮 council 全部误报同一模式（SystemArchitect/SoftwareDeveloper/DataAnalyst 均被误标 rejection，实为 conditional）。

## 风险
金标准夹具「偷懒从当前引擎生成」是最大诱惑必须抵制；校验器自身需变异测试否则是假自信；数据质量（amount/volume单位）不在引擎不变量内需 data_version 拦截；无 CI 纪律靠 run_backtest.py 硬门禁+人工把关。

相关：[[d2-data-quality-review]]、[[d1-identity-contract-review]]、[[engine-orphan-share-bug]]、[[factor-alpha-validated-postfix]]
