---
name: kline-qfq-pollution-20260908
description: 2026-09-08 全池K线审计→黄金仲裁→修复完成：15只qfq系统性损坏根因=腾讯qfq算法失真，15/15全部修复写库（163208二轮净值指纹），等权8池ETF口径干净11.05%（污染虚增~4.5pp），方案A回测=指数口径不受影响
metadata: 
  node_type: memory
  type: project
  originSessionId: 60e4f41c-a27b-45a8-b03b-f31d08b7f8c9
  modified: 2026-09-08T10:24:37.156Z
---

# 全池 K 线健康审计与修复（2026-09-08）：✅ 已修复落地

**审计发现**：`experiments/audit_adjust_scale.py` 全量 237 只新浪 raw 收益率一致性检验——**15 只系统性损坏** + 51 只局部（除息日孤立缺口=合法）。最重 512690 25.2%（db_ret≈4×raw_ret，-11.5% 单日超跌停板物理不可能）。

**根因（黄金仲裁终审，推翻拼接漂移旧理论）**：`experiments/qfq_arbitrate.py` 用财汇 adj_nav_per_shr（复权净值日收益=真实经济收益）做黄金基准——新浪=干净市场价（sina/nav 比值恒定），**腾讯当前 qfq 全史坏天分布与 DB 完全一致**（512690 2019-21 坏天 80.5%/78.6%/56.6%）→ 根因是**腾讯 qfq 算法本身对高分红/份额折算 ETF 在最近一次除权事件之前的历史平滑失真**（复权因子无事件日也缓变），DB 忠实继承；事件日当天跳变方向正确、越远越歪。**整段重拉腾讯 qfq 不是修复**（拉回来还是坏的）。

**修复（2026-09-08 落地，`experiments/repair_qfq_pollution.py`，15/15 全部完成）**：
- 构造：rb = 新浪 raw × 财汇除权事件因子（div=(C_prev−D)/C_prev、split"1:x"=1/x、停牌日吸附下一交易日）
- 黄金闸门：rb 收益 vs 财汇 adj_nav 收益，自校准阈值 min(max(3%, sina噪声×1.3+0.5pp), 10%)（cap 防 QDII LOF 溢价噪声退化）
- 双重 NAV 确认豁免 MISMATCH：①nav 跌幅≈D（平静日）；②price_cc−adj_ret≈−D/C（**市场波动免疫**，159905 九二四牛市 2024-09-27 除息靠此豁免，515180 靠①）
- 同口径纪律：close-to-close 对 adj_nav；open-to-open 会产生 ~80% 假 MISMATCH
- **14 只首轮写库 + 163208 二轮写库 = 15/15 完成**（备份 `etf_quant/db/market.db.bak_qfq_repair_20260908` 1333MB；复检不一致日 512690 25.2%→0.1%、163208 12.6%→0.2%，残日=除权日合法缺口）
- **⚠️ 512690 回写事故（同日 15:31）与三道写入防线**：修复写库后 15:31 方案A盘后诊断 cron `_refresh_pool_kline` 因「库内缺当日」全量拉腾讯 qfq（cfg.start_date 起全史）+ INSERT OR REPLACE 整行覆盖 → 512690 的 649 行修复值被打回污染值（修复列表∩8池唯一交集；次日 08:11 fetch_data 会对全部 15 只做同样覆盖）。防线：①**`save_kline` qfq 修复注册表**（`data/qfq_repaired_codes.json`，注册表内代码默认只追加新日期——腾讯 qfq 最新日=raw 与修复口径一致——历史覆盖需 `allow_history_overwrite=True`，回归测试 test_regression_qfq_repair_guard.py 4 例+真库攻击模拟）②**repair 写后回读逐行校验**（DB vs rb 不符即 raise）③**amount tiny(0<a<100)→None** 走 A1 软标记（163208 QDII-LOF 极端不流动日 7 行曾整行被硬拒）。注册表在 gitignore 的 data/ 下——repair --run 每次自动重登记，误删后重跑即恢复
- **修复质量实证**：159905 除息日真实收益精确还原 +3.9954%=(1.873+0.074)/1.875（raw 口径 -0.11% 被除息掩盖）；512690 拆分吸附 05-13=raw×1/1.04 连续、05-17 真实 +4.0% 保留
- **163208（诺安油气 QDII-LOF）第二轮修复（同日晚）**：场内溢价噪声 71%（>cap）使黄金闸门结构性失效 → 新增**测试③ nav_ret−acum_ret≈−D/nav_prev（净值口径内部指纹）**：acum=nav+累计分红在除息日连续，差分剥离市场波动与场内溢价——确认 2 个除息（2023-12-22/2024-04-11，误差万分之一级）+ suspect 2023-12-26 指纹排除（nav 平稳无分红→溢价跳变非漏事件）+ EXEMPT_GOLDEN 豁免表（要求确认链非空）→ gate 通过写库，复检 **12.6%→0.2%**
- **方案ABC回测干净重跑（方案A 16.1/-25.2/0.94 vs 等权 14.7/-43.1/0.62）与历史数字一致——方案A/B 用指数 K 线（load_index_kline）不受 ETF qfq 污染影响，历史数字无需打折扣**；受影响的只是 **ETF 口径**等权（chanlun_512690_pollution_impact.py 直读 kline_daily）

**Why**: 比值恒定判据对分红代码误报；收益率一致性是正确判据；但最终仲裁必须上黄金基准（复权净值），因为「新浪 raw」本身也需先判定口径（db/sina 比值漂移曾被误判为新浪有问题，实际是 DB 损坏+新浪干净）。

**How to apply**:
- 等权 8 池（方案A池）干净数据 **11.05%/-40.5%/夏普0.54**（污染时 15.56%，虚增 ~4.5pp）；512690 边际贡献 **-0.36pp**（7池对照 11.41%）→「留酒 +1.57pp」旧结论反转维持
- 2022+ 段全部干净 → 2025+ 模拟盘/D轨/信号不受影响；510300 污染集中 2018-20（EVAL 2023+ 不受影响）
- 含 512690 等修复标的的 **ETF 口径**等权历史数字引用需打折扣；**方案A/B 回测=指数口径不受影响**（16.09 vs 14.69 干净重跑一致）；重跑现库即可刷新 ETF 口径数字
- **维护**：未来新除息事件后 qfq 锚点变化 → 重跑 repair_qfq_pollution.py（事件列表自动刷新，--plan 先行）；515450 2026-09-09（明日）除息已记录 div_future，除息后重跑即可填缺口
- 财汇积分消耗：14 只 nav 缓存（2023+ 窗口各 894 行×3 分 + 515180 补窗 1 分）= 当日 131/300
- 数据源教训：腾讯 fqkline WAF 临时风控、东财 push2his 间歇断连，新浪（AKShare fund_etf_hist_sina）最稳；akshare date 列 merge 前 astype(str)

相关：[[engine-prepare-index-open-close-bug]] [[kline-amount-bug-20260802]] [[finchina-mcp]]
