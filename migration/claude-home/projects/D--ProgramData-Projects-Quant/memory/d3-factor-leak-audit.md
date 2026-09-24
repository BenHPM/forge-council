---
name: d3-factor-leak-audit
description: D3 因子泄漏审计——2026-08-07 V2 hybrid/filter 先知泄漏 fail-closed；2026-08-08 重大修正：V1 的 cross_section _RANK 默认开启且含未来标签泄漏，74.2% 虚假 alpha，真实 V1 无选股 alpha（纯基线 22.11%≈beta / 完整机制 -2.14%）
metadata:
  node_type: memory
  type: project
  originSessionId: eac0e114-9be0-430f-a3af-2722aa86b483
  modified: 2026-08-08T01:29:46.129Z
---

# D3 因子泄漏审计（2026-08-07，2026-08-08 两次重大修正）

完整报告：`docs/d3-factor-leak-audit-20260807.md`

## 🚨🚨 2026-08-08 二次修正：V2 特征含 SHARPE_RET_20D/MOM_PERSIST_20D 原始列泄漏（V2 全部作废）

_RANK 泄漏修复只排除"生成 _RANK 列"，但 combined 仍保留 SHARPE_RET_20D/MOM_PERSIST_20D **原始列**，
V2 特征白名单（从全列推断）漏排 → **V2 模型直接用未来20天标签做特征**。实测：
- V2 top5（泄漏）：年化 **360%**/Spearman 0.387/57期2负 → 干净18特征后 **14.83%**/0.037/30负
- run_backtest 修复后：V2-force-top2 **4.69%**（≈随机）、V2 standalone **14.48%**（<等权 24.31%）
- **V2 路线无真实 alpha**（选股≈随机、standalone 弱信号低于等权）；V2 standalone 28.93%/53-55%、区分力 0.436/0.387、V1+V2 组合 7.87% 全部作废
- 对照排除：纯动量 8-12%、持仓因子单独 -0.9% → 泄漏源锁定价格因子里的未来标签列
- 修复：pipeline 导出 `FUTURE_LABEL_COLS` + `build_feature_cols()`；run_backtest v2_feat_cols 走白名单 + 硬断言；V1 主链（feat_cols）不受影响
- 详见 [[cross-section-off-truthy-bug]]

## 🚨🚨 2026-08-08 重大修正：V1 冻结基准含 _RANK 未来标签泄漏（推翻 74.2%）

深挖 V1+V2 组合对照发现两个级联 bug（详见 [[cross-section-off-truthy-bug]]）：
1. **cross_section 'off' truthy bug**：`--cross-section` 默认值 `'off'` 是字符串，`if cross_section:` truthy 误判 → **14 个 _RANK 截面排名因子一直开着**（32 特征非 18），D3 审计（2026-08-07）的"V1 主线无泄漏"结论漏检此路径。
2. **未来标签 _RANK 泄漏**：`exclude_from_rank` 漏掉 SHARPE_RET_20D/MOM_PERSIST_20D → `SHARPE_RET_20D_RANK`/`MOM_PERSIST_20D_RANK` 先知特征（未来 20 天收益排名预测未来 5 天收益排名）。

**修正后真实图景（18 特征干净）**：
- 纯基线（无机制）：**22.11% / 回撤 30.71% / C**——≈2023-26 市场 beta，**无选股 alpha**
- 完整机制（regime+vol+ts）：**-2.14% / D**——机制在随机选股上造成摩擦损耗
- 泄漏 V1（32特征含_RANK）+ 机制：74-75%——**大部分是泄漏虚假 alpha**
- 结论：74.2%/71%/64% 全部作废；V1 选股 alpha 建立在新先知上；**机制必须依赖 alpha，无 alpha 时机制是摩擦**

## 结论（2026-08-07 原版，已被 2026-08-08 修正部分覆盖）
- ✅ ~~V1 冻结基准 74.04% 主线无直接泄漏~~ → **推翻**：_RANK 路径含未来标签泄漏（见上）
- ✅ **硬泄漏已 fail-closed（2026-08-07）**：V2 hybrid/filter 的 `v1_rank_pct` 误用 FUTURE_RET_5D 未来收益截面排名混入信号——hybrid + filter 两分支已改抛 `[D3泄漏]` 退出，选股层 fallback 改 raise。CLAUDE.md/experiments 全部 --tsf 数字标注作废。**2026-08-08 复核仍成立**。
- ✅ **paper_trade 实盘不泄漏**：纯 V2 模型分选股，无先知混合。
- ✅ **轻度前瞻已处置（2026-08-07）**：ETF_SCALE_RANK + NB_HOLDING_OVERLAP 已删除（34→32 特征）。⚠️ 该处置的"~64%"数字仍含 _RANK 泄漏（当时 truthy bug 未修），已一并作废。
- 🔍 存疑保留：①全期 IC 过滤选择偏差（用未来选择特征集，温和泄漏，未处置） ②持仓报告期映射。**③V2 用 T 日因子已排除**（2026-08-08 验证：v2_selector.py walk_forward train_mask < date + forward_buffer=5 严格截断，T 日特征 + T+1 执行干净；V2 的 360% 来自特征列含未来标签，非训练截断问题）。

## 处置纪律
- **恢复 V2 hybrid/filter 必须先接入真实 V1 模型截面排名**，勿再直接用 label 兜底。
- --tsf 系列命令现在跑即报错（fail-closed），这是有意的防复发，不是 bug。
- **cross_section 相关**：默认 'off' 已修复；cs:add/only 需确认 _RANK 不再含未来标签（2026-08-08 已修 exclude_from_rank）。

相关：[[cross-section-off-truthy-bug]]、[[d1-identity-contract-review]]、[[d3-engine-correctness-review]]、[[d5-strategy-causality-review]]
