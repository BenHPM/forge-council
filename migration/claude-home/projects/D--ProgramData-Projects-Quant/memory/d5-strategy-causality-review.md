---
name: d5-strategy-causality-review
description: D5 策略因果 多专家评审结论（2026-08-06）——因子alpha可因果引用，配置级74.04%不可（选择偏差未校正），需冻结holdout+实验registry+泄漏审计
metadata:
  node_type: memory
  type: project
  originSessionId: eac0e114-9be0-430f-a3af-2722aa86b483
  modified: 2026-08-08T01:27:18.033Z
---

## 🚨🚨 2026-08-08 重大推翻：上述所有数字（74.2%/28.9%/随机7.8%对比）含 _RANK 未来标签泄漏

深挖 V1+V2 组合对照发现（详见 [[cross-section-off-truthy-bug]]）：
- cross_section 'off' truthy bug → 14 个 _RANK 默认开启；其中 SHARPE_RET_20D_RANK/MOM_PERSIST_20D_RANK 是未来 20 天收益标签 rank（先知特征）。
- **修正后真实图景（18 特征干净，2026-08-08 实测）**：
  | 配置 | 年化 | 评级 | 含义 |
  |---|---|---|---|
  | 纯基线（无机制） | 22.11% | C | ≈2023-26 市场 beta，**无选股 alpha** |
  | +regime | 11.05% | C | 机制减仓吃收益 |
  | +regime+vol | 9.80% | C | 再减 |
  | +regime+vol+ts | -2.06% | D | 机制在无 alpha 上纯摩擦 |
  | cs:add（+12 trailing _RANK） | 16.22% | B | trailing _RANK **负贡献 -6pp** |
  | 泄漏 32 特征（含 2 未来标签 _RANK）+ 机制 | 74-75% | A+ | **泄漏贡献 +52pp** |
- **核心结论**：V1 选股 alpha **全部来自 2 个泄漏特征**；截面排名方法本身无 alpha（trailing _RANK 负贡献）。"alpha 来自机制协同"（D5 原结论）被推翻——机制必须依赖 alpha，无 alpha 时机制是摩擦（22%→-2%）。**V1 冻结基准作废，12 个月冻结决策建立在虚假 alpha 上**。
- 待跑：V2 standalone 干净确认（18 特征，进行中）；绝对方向标签 V2（方向 2）。

## 🚨🚨 2026-08-08 二次推翻：V2 全部数字含 SHARPE_RET_20D/MOM_PERSIST_20D 原始列泄漏（V2 路线作废）

_RANK 泄漏只排除了"生成 _RANK 列"，但 combined 仍保留 SHARPE_RET_20D/MOM_PERSIST_20D **原始列**（未来20天标签），V2 特征白名单（v2_exclude 全列推断）漏排 → **V2 模型直接用未来20天标签做特征**。详见 [[cross-section-off-truthy-bug]]。

**实测（决定性）**：泄漏版 V2 top5 年化 360%/Spearman 0.387/57期2负 → 干净18特征后 **14.83%/0.037/30负**；run_backtest 修复后 V2-force-top2 **4.69%**（≈随机）、V2 standalone **14.48%**（swap bug 分散下仍低于等权 24.31%）。
- **作废清单**：V2 standalone 28.93%/53-55%、V2 区分力 0.436/0.3868、"V2 择时 +20pp"、"V2 超额收益预测选股价值≈0"、V1+V2 组合 7.87%（V2 侧泄漏）——全部作废。
- **干净真相**：V2 选股无 alpha（force-top2 4.69% ≈ 随机），standalone 14.48% 弱信号来自 swap bug 意外分散+择时，低于等权。**V2 路线（超额预测）整体无 alpha，方向 2 也失去依据**。
- 对照排除：纯动量 MOM_10/20/60D top5 仅 8-12%（2023-26 A股 ETF 动量弱）；持仓6因子单独 -0.9% 无 alpha → 泄漏源锁定价格因子里的未来标签列。
- 修复：run_backtest.py v2_feat_cols 改走 `build_feature_cols` 白名单（FUTURE_LABEL_COLS 常量）+ 硬断言；pipeline 导出 FUTURE_LABEL_COLS/build_feature_cols。V1 主链（feat_cols）不受影响。



## 2026-08-08 补充：完整 pipeline 三档对比（D5 加速实证）
**区分力提升 ≠ 策略收益提升**（决定性实证，回答"区分力弱能否提升"）：
- V1(无tsf)+风控：年化 ~74.2% / 夏普 5.79 / 回撤 4.31% / Spearman **-0.028** / std 0.004
- V2 standalone+风控：年化 28.93% / 夏普 2.11 / 回撤 9.59% / Spearman **+0.436** / std 0.074（区分力 18 倍）
- 随机选股+风控（5 seed：42/123/456/789/2024）：年化 13.52/9.60/6.27/13.03/-3.64，均值 ~7.8%，无一超 13.5%
- **核心结论**：alpha 来自「动量追踪+15天调仓+ts锁利」机制协同，不来自单期 IC/Spearman。V1 弱信号带确定性的动量偏向被复利放大；V2 强区分力预测"未来5天超额"（均值回归标的）被 ts 频繁止出，机制错配。区分力技术上可提升（V2 已验 18 倍）但提升反损收益 → 冻结 V1 12 个月决策正确。
- 样本内 D5 验证（experiments/d5_in_sample_validation.py）：top2 裸持有 5/15/20d alpha 全负（-0.5%~-0.9%，p=0.87+）→ 选股价值不在"信号后裸持有"，在完整 pipeline 机制（随机均值 7.8% vs V1 74.2% = +66pp）。
- 保留项：V2 standalone 用 buy_threshold 自适应持仓（可能>2只+高换手），与 V1 top2 集中持仓不完全可比；如需分离"分散度 vs 区分力"两变量，需 V2 top2 集中持仓对照（未跑）。
- 🚨 2026-08-08 更正：本段所有数字含 _RANK 泄漏（见顶部推翻段），仅保留为实验方法记录。

## 2026-08-08 追加：V2-force-top2 对照（run_backtest 加 --tsf-force-top-n 参数）
**V2 信号塞进 V1 完全同款壳（恒2只+永远满仓+无阈值换手）→ 年化仅 8.53% / 夏普 0.44 / C级**，比 V2 standalone（28.9%）更低，几乎贴随机基线（7.8%均值）：
- **核心归因**：V2 standalone 28.9% 的收益**几乎全部来自"择时减仓"（信号弱时空仓/退出）**，不是选股。把 V2 强制满仓 top2 后收益崩到 8.53% ≈ 随机 → **V2 超额收益预测的选股价值 ≈ 0**。
- **区分力与收益完全脱钩**：V2 区分力 0.436（远强于 V1 的 -0.028），但 V2 信号在 top2 集中壳里 8.53%，V1 动量信号同样壳 74.2% → **Spearman 强弱与策略收益无关**，关键是"信号特征 × 策略壳"匹配：V1 动量排名适配"满仓top2+ts锁利"，V2 超额预测适配"择时减仓"。
- regime suggested_top_n（牛市/震荡低分化时=3）让 V2 standalone 分散到 3 只，但**分散度不是 V2 收益低的主因**（force-top2 恒2只反而更低）。
- 未来方向（未测试）：V1 选股（动量top2）+ V2 择时（减仓/空仓）组合可能互补——V1 提供选股（74.2%来源），V2 提供择时（+20pp来源）。
- 参数变更记录：run_backtest.py 新增 `--tsf-force-top-n`（仅实验用，不传不影响冻结管线）；对照组用 `--tsf --tsf-mode standalone --tsf-force-top-n --buy-threshold 0.001 --sell-threshold 0.001 --swap-threshold 0.001`。

# D5 策略因果有效性评审（2026-08-06，ForgeCouncil 4专家×3轮，首轮合成失败重跑成功）

完整报告：`output/discussions/d5-strategy-causality.md`（Round1/2/3 + Synthesis，1552 行）

## 核心结论（四方一致）
**因子层 alpha 可因果引用（有条件），配置层 74.04% 不可**。
- **可因果引用**：V1 因子相对随机基线存在显著 alpha（real 77.94% vs random 4.65% = +73pp；1000 次 bootstrap 均值 11.6%；V2-standalone +11%）；训练逻辑「特征全 trailing + walk-forward + forward_buffer=5/20 截断」未发现前瞻错误（models/__init__.py:178 训练严格 `d < date`）
- **不可因果引用，只能作候选假设**：74.04% 年化/夏普 5.41/回撤 5.28% 的预期表现；尾部 regime（熊/高波动 <5% 样本）；26 条实盘信号命中率 34.6%/5d alpha +1.38%（p=0.707）
- **根本问题**：Optuna 100 次超参搜索在 2018-2026 全期跑 walk-forward OOF，与最终评估期（2023-2026）重叠 = **「选择在评估期上发生」**（自适应数据分析，非经典泄漏）；40+ 实验挑最优的 best-of-N 选择偏差无量化

## 关键分歧裁决
1. **后验统计校正 vs 运行证据重建**：White Reality Check/Deflated Sharpe/CSCV 可作诊断给出有界估计，但**缺完整 trial registry 时 N 未知，事后校正制造「精确的错误」**——不可作因果确认；若历史不可恢复，声明「偏差下界未知」
2. **实盘监控 vs 结构性证据**：只等实盘是「在噪声中等待」（功效分析约需 ~1600 信号日，按 σ=20%/δ=1.38% 算）；需并行改进模型区分力（V2）+ OOF 结构性证据
3. **D3 优先**：孤儿残股 bug/守恒校验缺失让所有回测结论失去地基，D5 报告只能在「假设引擎正确」下成立
4. **冻结 holdout 有效性**：看到 74.04% 之后再划的 holdout 已受选择污染；真正干净的 holdout 只能**从今天开始积累**，预注册评估规则

## 已批准 6 项行动（防复发机制）
1. **冻结当前最优配置**，预注册未来确认期（12 个月或达预指定信号数），期间禁止调参
2. **重建实验 registry**：无法恢复完整 Optuna trial/grid_search/CLAUDE-experiments 负结果 → 明确声明 N 未知
3. **best-of-N 选择偏差诊断**：随机标签/随机特征重放完整选择流程，产出 null 分布 + Deflated Sharpe（仅诊断，非因果）
4. **泄漏审计**：逐特征查全期归一化/全期截面 rank/停牌/拼接边界；每行数据加 data_quality 字段
5. **run_id + data_version + config_hash 作回测强制字段**（与 D3 manifest 统一），缺失即报告无效
6. **signal_tracker 预注册**主检验/最小经济效应量/显著性边界；当前 26 条信号不用于任何因果结论

## 风险
泄漏审计可能发现因子 alpha 被高估（随机基线无法排除管线泄漏）；D3 污染范围未知（孤儿 bug 影响可能超 30 天）；尾部 regime 永远无法充分验证（转为压力测试+仓位约束而非统计验证）；实验历史不可恢复则偏差不可量化。

## meta-review 矛盾（第 5 次稳定误报）
标记「Synthesis 在 DataAnalyst 拒绝下仍推进」——DataAnalyst Round 3 立场是「支持……但要加测量学红线」（条件支持，含三层时间窗/White/DSR/功效分析），非 rejection。D1-D5 五次全部误报同一模式：条件同意被标记为拒绝。**已确认该 meta-review contradiction 信号系统性不可信。**

## 工程备注
首轮 D5 评审合成失败（Round 3 成员输出退化思考文本），重跑成功。超时/退化多为瞬时，重试可解。

相关：[[d3-engine-correctness-review]]、[[d2-data-quality-review]]、[[d1-identity-contract-review]]、[[d4-external-resilience-review]]、[[factor-alpha-validated-postfix]]、[[factor-validity-falsification-20260724]]
