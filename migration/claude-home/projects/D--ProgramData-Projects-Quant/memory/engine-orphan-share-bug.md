---
name: engine-orphan-share-bug
description: 回测引擎部分卖出丢弃残股的bug，制造-25.9%幻影回撤，2026-08-02已修复
metadata: 
  node_type: memory
  type: project
  originSessionId: f5b80f41-c3a6-4e7c-b34d-260f5a99b259
  modified: 2026-08-02T11:18:58.259Z
---

# 回测引擎孤儿残股 bug（2026-08-02 发现并修复）

## bug 本质
`etf_quant/backtest/engine.py` 两条卖出路径在流动性约束触发部分卖出后，直接 `del holdings[code]` 丢弃未卖出的残股：
- **主调仓卖出**（原 517 行，action=SELL）：7 次孤儿事件
- **跟踪止损卖出**（原 359 行，action=TRAILING_STOP）：4 次孤儿事件
- C2 回撤节流路径（557-561 行）反而是**正确**的（`holding['shares'] -= reduce_shares`，仅 ≤0 才 del）

## 触发条件
`_estimate_max_fill_shares()` 限制卖出不超过当日成交量的 10%。低流动性 ETF（如白银LOF 161226、油气 517520）持仓 >10% 成交量时被迫部分卖出，残股被 del 从组合价值消失。

## 修复方案
镜像 C2 路径写法：部分卖出时 `holdings[code]['shares'] = remaining` + 更新 market_value，仅清仓时 del。残股保留后在次日日初 portfolio_value 重算（255-261 行）被正确估值，并在后续调仓/止损逐步出清（如 562550 连续 5 日 trailing-stop 把 11100 股减到 400）。

## 影响量化（V1基线：regime+vol+ts5%，217 ETF，3.5年）
| 指标 | 修复前 | 修复后 |
|------|--------|--------|
| 年化 | 57.56% | 77.94% |
| 夏普 | 2.36 | 5.49 |
| 最大回撤 | 25.90% | 4.14% |
| 终值 | 4.6373 | 6.9581 |

11 次孤儿事件累计残股估值 ¥89,075（成本），修复后这些残股被保留并增值，贡献 ¥232k 终值。

## 两个最大幻影回撤（均已被消除）
- 2024-12-05：517520 SELL 部分卖出，孤儿 35800 股 ¥40,219 -> 单日 -24.74% 幻影。修复后当日 +0.24%
- 2024-04-24：161226 TRAILING_STOP 部分卖出，孤儿 20600 股 ¥18,019 -> 单日 -12.16% 幻影。修复后当日 -0.55%
- 161226（白银LOF）当日实际 +1.5%，517520 当日 -0.88%，均无大波动，回撤纯属引擎 bug

## 颠覆性影响（关键！）
**所有历史优化都建立在这个 bug 之上**：
- best-config（[[best-config]] 的 63.83%/4.65/8.76%）是 buggy 数据
- P7（nb-shock-sell）、P8（趋势衰减预警）都是为对抗幻影回撤而加
- P8（commit 06589fc）专门针对"牛市 -24.8% 回撤"，但那是幻影 -> P8 可能是伪需求
- 修复后 V1 基线(77.94%/5.49/4.14%)已超过 buggy 的 V2 推荐配置 -> 需在干净引擎上重新评估 tsf/P7/30%上限 是否仍有正贡献

## 诊断工具
- `experiments/drawdown_bug_scan.py` - 扫描交易日志检测孤儿残股（注意：修复后"部分卖出"是正常行为，需区分残股被保留vs被丢弃）
- 验证方法：对比修复前后 equity_curve 在回撤日的 daily_return

相关：[[baseline-rebuild-20260802]]（其 25.90% 回撤结论已被本修复推翻）、[[regime-vol-warning-falsified]]、[[best-config]]、[[factor-model-ceiling]]
