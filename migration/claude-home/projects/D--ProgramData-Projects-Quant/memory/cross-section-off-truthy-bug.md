---
name: cross-section-off-truthy-bug
description: "双重泄漏——--cross-section默认'off'字符串truthy误启用14个_RANK截面排名因子（32特征非18），且_RANK含未来标签泄漏（SHARPE_RET_20D_RANK/MOM_PERSIST_20D_RANK）；冻结V1的74.2% alpha大部分是泄漏虚假值，真实V1=-2.14%亏损"
metadata: 
  node_type: memory
  type: project
  modified: 2026-08-08T01:24:49.543Z
  originSessionId: eac0e114-9be0-430f-a3af-2722aa86b483
---

# cross_section 'off' truthy bug + 未来标签 _RANK 泄漏（2026-08-08 发现并修复）

## 🚨🚨 2026-08-08 第三层泄漏：SHARPE_RET_20D/MOM_PERSIST_20D **原始列**未被 V2 特征白名单排除

`_RANK` 泄漏修复只阻止了未来标签生成 `_RANK` 列，但 **combined 里仍保留 SHARPE_RET_20D/MOM_PERSIST_20D 原始列**。V2 特征构建（run_backtest.py v2_feat_cols + 所有 d6 实验脚本）用「combined 全列 − v2_exclude」推断，v2_exclude 漏排这两列 → **V2 模型直接用未来 20 天标签做特征**。

**实测影响（决定性验证，2026-08-08）**：
| 特征集 | 截面Spearman | V2 top5年化 | 回撤 | 57期负 |
|---|---|---|---|---|
| 泄漏版（含2未来列，共22） | **0.387** | **360%** | 1.8% | 2 |
| 干净18特征 | 0.037 | **14.83%** | 42.6% | 30 |
| 干净 V2-force-top2（run_backtest） | 0.0375 | **4.69%** / 夏普0.16 C级 | 24.6% | — |
| 干净 V2 standalone | — | **14.48%** / 夏普1.03 B+ | 15.2% | — |

- **360%/0.387 全部是泄漏幻影**：SHARPE_RET_20D = 未来20天夏普、MOM_PERSIST_20D = 未来20天动量持续性，模型学到即完美预测。
- **V2 选股无 alpha**（force-top2 4.69% ≈ 随机）；standalone 14.48%（swap bug 分散持仓）弱信号但低于等权 24.31%。
- **D5 记忆中所有 V2 数字作废**：standalone 28.93%/53-55%、区分力 0.436/0.3868、V2 择时 +20pp、"V2 超额收益预测选股价值≈0"（实际就是泄漏）；干净后 Spearman 0.037 ≈ V1 的 0.039。
- **对照也排除**：纯动量 MOM_10/20/60D top5 仅 8-12%年化（2023-26 A股 ETF 动量本身弱）；持仓6因子单独 -0.9% 无 alpha → 泄漏源锁定在价格因子里的未来标签列。

**修复（run_backtest.py）**：v2_exclude 加 `'SHARPE_RET_20D', 'MOM_PERSIST_20D'` + 硬断言 `_leak_check`（含即 exit 1）。V1 主链不受影响（feat_cols 白名单干净）。⚠️ 根治未做：pipeline 未把这两列从 combined 移出/加前缀，任何未来从全列取特征的新代码都可能重蹈覆辙 → 需 `FUTURE_LABEL_COLS` 常量 + 统一白名单。



## Bug 描述（两个级联 bug）
`run_backtest.py` 的 `--cross-section` 默认值是**字符串 `'off'`**（非 `False`）。`pipeline.py` 旧代码 `if cross_section:` 对非空字符串 `'off'` 判断为 **True** → **默认配置一直在启用 _RANK 截面排名因子**（14 列：MOM_10D_RANK/MOM_20D_RANK/.../VOL_TREND_RANK）。

**影响：冻结 V1 基准（74.2%）实际基于「32 特征 = 12 基础 + 14 _RANK + 6 持仓」，而非文档/CLAUDE.md 描述的 18 特征纯动量**。cross-section 是实验性因子，文档认为默认关闭，实际一直开着。

## 更严重的泄漏：_RANK 含未来标签（2026-08-08 深挖确认）
`exclude_from_rank = {'FUTURE_RET_5D','FUTURE_RET_20D','label'}` **漏掉了 SHARPE_RET_20D 和 MOM_PERSIST_20D**（两个未来 20 天收益标签）→ 截面 rank 产出 **SHARPE_RET_20D_RANK / MOM_PERSIST_20D_RANK 先知特征**（用未来 20 天收益排名预测未来 5 天收益排名）。bbf7ff 缓存（32 特征）feat_cols 明确含这两列。

**→ 冻结 V1 的 74.2%/5.79/4.31% 大部分是泄漏虚假 alpha**。修复 truthy bug + 泄漏后真实 V1（18 特征纯动量）**年化 -2.14%，D 级亏损**，甚至低于随机基线均值 7.8%。V1 选股 alpha 建立在新先知上，机制协同结论（D5）被推翻。

## 修复（pipeline.py 三处）
1. **指纹归一化**：`cs_norm = cross_section if cross_section and cross_section != 'off' else False` → cs:'off' 与 cs:False 指纹一致 → 命中 18 特征缓存，旧 32 特征缓存自然失效。
2. **条件判断**：`if cross_section and cross_section != 'off':` → 默认关闭 _RANK。
3. **未来标签排除**：`_future_tag = lambda c: c.startswith('FUTURE_') or c.startswith('SHARPE_RET_') or c.startswith('MOM_PERSIST_') or c == 'label'` → 前缀/关键字排除，未来新增标签也自动防护。

## 附带结论（V1+V2 组合被证伪）
- 修复后 V1/V2 相关 0.822→0.078（正交），但组合年化 **7.87%**，远低于纯 V1。V2 择时打断 V1 动量（46% 天 <0.5）。
- **V1/V2 标签截面等级等价**：FUTURE_EXCESS_RET_5D = FUTURE_RET_5D - 当日截面均值，常数偏移不影响排序 → V1/V2 预测同一目标，无正交选股/择时视角。组合要正交需 V2 用绝对方向标签。
- 区分力（V2 std 0.074 vs V1 0.032）提升不转化为收益：V2-force-top2 8.53% ≈ 随机。

## 待办（重要）
- [ ] **全量数字失效标注**：CLAUDE.md 最优配置、best-config.md、experiment-registry、D5 记忆中的 74.2%/71%/64% 全部作废，需标注"含 _RANK 泄漏虚假 alpha"
- [ ] 干净基准重建：18 特征 V1 = -2.14%（已确认），需重跑 cs:add（只含 trailing _RANK）看真实 _RANK 贡献
- [ ] 真实 alpha 重新评估：V1（-2.14%）vs 随机（7.8%）→ 动量选股 alpha 可能为负，机制协同结论待重新验证
- [ ] 确认 -2.14% 可复现性（±0.5pp 噪声）

相关：[[d3-factor-leak-audit]]、[[d5-strategy-causality-review]]

## 为什么重要（三个后果）
1. **冻结 V1 配置与文档不符**：74.2% 数字含 _RANK 截面排名因子的贡献，修复后基准会变（待重跑确认）。
2. **V1+V2 组合实验无效的根因**：V1（32特征含_RANK）与 V2（50特征也含_RANK）共享 _RANK → 预测日 pred_prob 与 v1_rank_real 相关 0.822 → V1 动量 top2 恰好也是 V2 高分（mean=0.96, <0.5 仅1%）→ V2 择时从不触发 → 组合 75% = 纯 V1 策略。修复后 V1 用 18 特征（无_RANK），V2 需重训，组合才真正正交。
3. **复现噪声来源之一**：修复前 18 特征缓存（00:07）与 32 特征缓存（17:43）都存在，指纹因 `cs:'off'` vs `cs:False` 不同而命中不同缓存，同一配置可能命中含/不含 _RANK 的缓存。

## 修复（pipeline.py 两处）
1. **指纹归一化**（`_compute_factor_fingerprint`）：`cs_norm = cross_section if cross_section and cross_section != 'off' else False` → cs:'off' 与 cs:False 指纹一致 → 命中 18 特征缓存，且旧 32 特征缓存自然失效。
2. **条件判断**（`compute_etf_rotation_factors` 截面标准化块）：`if cross_section and cross_section != 'off':` → 默认关闭 _RANK。cs:'add'/'only' 仍正常工作。

## 待办（修复后）
- [ ] 冻结 V1 重跑确认新基准（18特征无_RANK，命令不变：`--etf-only --etf-pool --regime --vol-adjust --trailing-stop 0.05`）
- [ ] V1+V2 组合重跑（V2 需重训，观察 V1/V2 相关是否降、择时是否触发）
- [ ] V2 standalone / TSF 系列数字因特征变化需复核
- [ ] cross-section add/only 实验数字需重跑（旧 add 缓存指纹已变）

## 附带澄清
- V2 的 FUTURE_EXCESS_RET_5D 标签 = FUTURE_RET_5D - 当日截面均值，其截面排名与 FUTURE_RET_5D 排名**等价**（常数偏移不影响排序）→ V1/V2 预测同一目标（未来5天收益排名），天然不提供正交的选股/择时视角。组合实验要正交，需 V2 用绝对方向标签而非截面排名。

相关：[[d5-strategy-causality-review]]、[[d3-factor-leak-audit]]
