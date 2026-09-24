---
name: factor-alpha-validated-postfix
description: "bug修复后重测证明V1因子alpha真实(+73%年化)，推翻\"随机≈真实/因子无alpha\"误判"
metadata: 
  node_type: memory
  type: project
  originSessionId: f5b80f41-c3a6-4e7c-b34d-260f5a99b259
  modified: 2026-08-02T12:02:38.633Z
---

# 因子 alpha 验证（2026-08-02 bug 修复后）

## 核心结论
**V1 因子选股有真实且巨大的 alpha**：V1-real 77.94% vs V1-random 4.65% = **+73% 年化 alpha**。
随机选股(同 regime+vol+ts5% 风控)仅 4.65%/夏普0.15/回撤25.29%，证明收益主要来自因子选股而非风控。

## 验证方法
`--random-signal --random-seed 42` 在调仓日注入均匀随机 U(0,1) 替换模型 pred_prob，跑完整 pipeline。
V1(no-tsf)选股走 else 分支（run_backtest.py:949 `nlargest(TOP_N,'pred_prob')`），用的是被随机化的 pred_prob -> **V1-random 有效**。
- 原 pred_prob std=0.0315（V1区分力弱）-> 随机后 std=0.0743，覆盖 18372 个调仓日预测

## ⚠️ V2-random(hybrid) 无效（方法学 bug）
V2 hybrid 选股（run_backtest.py:892）用 `pred_prob_raw`（随机注入前在 line525 保存的副本），不是被随机化的 `pred_prob`。
所以 V2-random 72.47% ≈ V2-real 73.62% 是**假象**--随机根本没生效，不能据此判 V2 无 alpha。
- 若要测 V2 alpha，需用 `--tsf-mode standalone`（选股用 pred_prob 本身，line833）跑 random

## 推翻的旧结论（baseline-rebuild-20260802）
旧"随机≈真实(57.56 vs 57.63) -> 因子无alpha"被**三重推翻**：
1. 孤儿残股 bug 使绝对数全错（[[engine-orphan-share-bug]]）
2. 旧随机测试用的 V2 hybrid，random 注入失效（本文件上述）
3. V1 random(4.65%) 远低于 V1 real(77.94%)，因子 alpha 真实存在

## 配套发现（同批重测）
- V1(无tsf)是最优配置：77.94%/5.49/4.14%，超所有 V2 变体（详见 [[best-config]]）
- tsf/P7/max-single-pct 全是净负贡献（此前对抗幻影回撤而设）
- 因子被 regime beta 淹没的旧判断需修正：随机基线 4.65% 说明风控自身收益有限，因子贡献才是主力

## 补充验证（2026-08-02 晚）：V2-standalone random 有效
V2-hybrid random 失效（选股用 pred_prob_raw），改用 `--tsf-mode standalone`（选股用 pred_prob 本身，line 833）重测：
- V2-standalone real: 18.06% / 1.15 / 11.52%
- V2-standalone random: 7.27% / 0.40 / 12.27%（627 笔交易证明 random 生效）
- **V2 因子 alpha = +11% 年化**（真实，但远小于 V1 的 +73%）

**关键洞察**：V2-hybrid(73.62%) >> V2-standalone(18.06%)，说明 hybrid 收益主要来自 0.3×V1_rank 部分，V2（超额收益时序预测）独立贡献有限。这彻底解释了 V1 base 为何优于所有 V2 变体，也推翻了"V2 突破 V1 天花板"的旧认知（[[factor-model-ceiling]] 需修正）。

## How to apply
判断因子价值用 V1-real vs V1-random 对比（有效）。**不要用 V2-hybrid random**（注入失效会误判因子无alpha）。
未来加随机证伪测试前，先确认目标模式的选股列是否就是被随机的 `pred_prob`。

相关：[[engine-orphan-share-bug]]、[[baseline-rebuild-20260802]]、[[best-config]]、[[factor-model-ceiling]]、[[factor-validity-falsification-20260724]]
