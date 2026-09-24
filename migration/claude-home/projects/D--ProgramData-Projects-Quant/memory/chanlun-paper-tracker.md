---
name: chanlun-paper-tracker
description: 方案A模拟盘闭环打通+信号命中率track子命令+跨周期对账预注册设计（2026-08-19）
metadata: 
  node_type: memory
  type: project
  originSessionId: a1b65954-bbe4-4bb0-9668-ca297f8e6399
  modified: 2026-08-28T12:44:13.490Z
---

# 方案A模拟盘闭环 + 跨周期对账设计（2026-08-19）

## 背景矛盾（用户指出）
- 08:00 数据更新只维护数据新鲜度；需要时间积累的实盘验证（D轨卖点/方案A收益/命中率）没有模拟盘操作 → 矛盾
- 根因：V1 15:30 任务停用后没有替换；方案A `chanlun signal` 只建了 CLI 没建定时任务；**且状态文件从未 init**（`data/structural_bull_chanlun_paper.json` 不存在）

## 完成项
1. **15:30 任务替换**（20fe4a1d，原 V1 模拟盘已停用）：改为「缠论方案A盘后诊断+调仓信号」，工作日 15:30 跑 `chanlun signal` 写状态+推送，用户手动下单+fill（卖出带 --d-track high/close）
2. **方案A 模拟盘初始化+建仓完成（2026-08-20 实盘价成交）**：`paper_trade init --file data/structural_bull_chanlun_paper.json --capital 10000` + 3 条 BUY 建仓信号。**✅ 2026-08-20 已用真实成交价 fill 建仓**：512400 600股@1.899（滑点-2.52%）、512690 2900股@0.426（-0.93%）、512880 1100股@1.059（-3.11%），持仓3只/现金6444.9/成本-15元。参考价 08-19 数据刷新后：512400 1.948→1.864 / 512690 0.430→0.425 / 512880 1.093→1.062。⚠️ 教训：plan_a_build.sh 环境变量在 cc-connect Bash 工具下两次传不进去（占位价被当真成交价写过，已回滚重录）——**自动化执行 fill 应直接 --price 传值，勿依赖环境变量**
3. **`chanlun track` 子命令新增**（chanlun.py，2026-08-19）：方案A信号命中率回验，独立于 V1 signal_tracker（语义不同不污染）。两口径：`ref_return`=信号日收盘→N天收盘、`exec_return`=次日开盘→N天收盘（回测假设）。BUY 命中=收益>0、SELL 命中=收益<0。阈值 `MIN_TRACK_SIGNALS=20` 条才出完整统计。两口径计算已手动对照验证 + 17 测试无回归
4. **周一任务**（0472a2b0）追加 `chanlun track`：未达标 1 句简报，达标出完整命中率
5. **跨周期对账预注册文档**：[docs/chanlun-cross-cycle-preregistration.md](D:/ProgramData/Projects/Quant/docs/chanlun-cross-cycle-preregistration.md)
6. **建仓脚本** `tools/plan_a_build.sh`：三阶段（信号检查/现金校验/用户确认门，确认拒绝退出1）+ PLAN_A_P1/P2/P3 环境变量传实际成交价（防止滑点0污染）。⚠️ 真实状态文件 08-19 曾测试误写建仓（用参考价当成交价），已彻底回滚（清 fills/positions/trades + **清除 signals executed 标记**——cmd_fill 消费者会标 True，回滚必须一并清，否则脚本误判"无待执行信号"拒绝建仓）。现状=待执行状态，待用户明日真实下单
7. **portalocker 缺失**（paper_trade 可选排他锁，降级 save_json 正常）；降级仅"无目录相对路径"才 os.makedirs('') 报错，真实路径安全，未扩大范围安装
8. **「按上午收盘价自动记录」已落地 = `chanlun fill-auto`（2026-08-20，方案A）**：TDX 30分钟K线（minute_kline.py，D轨基建）今日数据到 11:30，首日实测三只 11:30 收盘价 1.899/0.426/1.059 与用户实际成交价**完全一致**。`fill-auto` 子命令：未执行信号 → 执行日（信号后最近交易日）11:30 30分钟K收盘价 → 自动 fill（BUY=现金×weight一手取整 / SELL=清仓、d_track='close' 对照基准）。**幂等**（只处理未执行信号，fill 后自动 executed，用户手动 fill 后自动跳过）。15:30 任务链已接入（signal → fill-auto）。⚠️ 关键实现细节：**fetch_one 只拉不存库**（min30 表还停在 08-07），fill-auto 必须实时 fetch_one 取价不能只查表。预注册文档 H_P0 口径已修订为「上午收盘价代理」（L2 滑点不再精确测量，合并为信号日收盘→执行日上午收盘总偏差）。✅ 226 passed（chanlun 21 含 4 新 fill-auto 测试）
9. **当日K线自动刷新（2026-08-28，盘后诊断不再滞后一天）**：`_refresh_pool_kline()`（chanlun.py）——15:05 时间闸门后（当日 bar 完整）增量拉 8 池当日K线，接入 `cmd_plan_a_signal`（dry-run 也刷）`/ cmd_plan_a_fill_auto` / `structural_bull.cmd_fill_auto` 三入口；失败静默降级（asof 显示旧日期）；15:05 前跳过刷新（**防盘中 partial bar 写库污染**——08-24 事故教训：增量逻辑跳过已有当日记录的 code，partial 写入永久不补）。用户诉求："当天收盘后能拿到数据就当天出评估，不拖到下一交易日"。效果：15:30 诊断 asof=当日（原来恒滞后一天）；昨天信号→今天执行→今天 15:30 即可成交记录（原来拖到后天）。cron prompt 20fe4a1d 已同步说明。⚠️ 盘中手动跑 signal 会跳过刷新，用库内数据（防污染优先）。

## 历史预评估关键发现（8池2018-26回放）
- **L1 跳空**（信号日收盘→次日开盘）：BUY(130条) -0.057%≈0；SELL(65条) -0.394% 系统性低开（S1 及时）
- **S1 次日日内**：开盘低开 64.6% 但盘中冲高≥0.5% 达 73.8%（中位+0.96%）；收盘卖 +0.877% > 开盘卖(回测假设) +0.394%（60% 更优）
- **核心发现**：回测假设「次日开盘卖」是三种卖法最差的 → 实盘落实 D 轨，方案A 收益可能优于回测（+0.5pp/次卖点改善空间）
- 预注册检验：H_P0 滑点<0.3%（20笔）、H_P1 D轨增量≥+0.3%（15笔SELL）、H_P2 SELL命中率≥55%（20条）

**Why**：唯一正贡献策略缺实盘跟踪闭环；回测假设（次日开盘成交）需实盘验证。
**How to apply**：15:30 任务跑 `chanlun signal` → 用户看到信号手动 fill（SELL 带 --d-track）→ 周一 `chanlun track` 回验 → 每20笔里程碑对账（L2滑点/D轨增量/命中率），校准执行策略。

关联：[[structural-bull-research]] [[chanlun-signal-research]] [[paper-trade-system]] [[cc-connect-cron-jobs]]
