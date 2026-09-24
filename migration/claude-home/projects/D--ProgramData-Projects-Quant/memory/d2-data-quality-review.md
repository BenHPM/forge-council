---
name: d2-data-quality-review
description: D2 数据质量保障 多专家评审结论（2026-08-06）——写入防线优先于检测，缓存截止日期进key，单一看门人+回归基建
metadata: 
  node_type: memory
  type: project
  originSessionId: eac0e114-9be0-430f-a3af-2722aa86b483
  modified: 2026-08-06T23:14:58.740Z
---

# D2 数据质量保障评审（2026-08-06，ForgeCouncil 4专家×3轮）

完整报告：`output/discussions/d2-data-quality.md`

## 落地状态（A1+A2+A3 已实施，2026-08-06）
- ✅ **A1 写路径值级校验已落地**：`_validate_kline_records` 供 save_kline + _save_kline_with_conn 共用；tests/regressions/test_regression_kline_ohlc.py 3 用例启用（OHLC倒挂/amount=代码/NULL价格）
- ✅ **A2 缓存 fail-closed 已落地**：`cache_utils.py`（data_cutoff 进缓存 + is_cache_fresh 零容差 + 统一 read/write）；pipeline 因子缓存指纹加 cutoff（修 shape-only 采样弱点）+ 删降级扫描路径 + 删 `_compute_params_key`；wf_cache 指纹显式加 data_cutoff + `_df_hash` 去 to_string（防 6 位舍入→两数据集哈希碰撞）；四缓存点全 fail-closed。test_regression_cache_freshness.py 9 用例（含 07-24 精确复现：shape 不变仅尾日期更新必须 miss）
- ✅ **A3 单一看门人已落地**：`etf_quant/data_health.py` `run_checks()->(exit_code,json)`（0/1/2）；E 节占位符改 11 项结构化断言 + known-issue 豁免清单（NULL价格19.7万/sh.600 OHLC伪影7.1万，仅降 warn 待 A4）+ B3 撞码/sh.前缀孤儿常态化；daily_report --health 聚合 DB+JSON 一致性，失败 exit 1（实测健康 exit 0 / tracker缺3天 exit 1 / DB不可用 exit 2）。顺带修 cron_gaps 排除今天（按日期比较）+ paper_trade 手动跟单缺日期豁免。test_regression_health_gate.py 8 用例
- ⚠️ **契约经真实库校准 v2**：原 D2 契约「成交日 amount≤0 拒绝」在真实库不成立——个股段 265 万行(38%)缺 amount（TDX 只回填了 ETF 池，个股未回填）。**整行拒绝=删除 265 万行真实价格**。校准为：污染（amount=代码/非数值价格/OHLC真倒挂，仅1行）→硬拒绝；缺失（amount=0成交行）→保留+告警，待回填
- ⚠️ OHLC 用相对容差 0.1%（绝对容差误杀浮点伪影；197K 行中真倒挂仅 1 行）
- 真实 4 标的重存冒烟无损失（510300/159915/sz.000061/sh.600519）

## 根因（四专家一致）
数据质量靠一次性修复脚本，缺「可执行、可监控、能防复发」的看门人系统。三个具体缺陷：
1. **缓存新鲜度**：WF 缓存指纹=shape+首尾100行+均值/std 哈希，只保证参数/形状一致不保证数据最新；07-24 降级匹配选中陈旧缓存（to_string 降级路径），预测停在旧日期
2. **两套健康检查并存**：tools/data_health.py（DB体检）与 daily_report --health（cron漏跑+JSON一致性）互不相通；data_health E 节「汇总缺口清单」还是占位符
3. **零回归基建**：无 pytest/CI，所有修复靠一次性脚本+人工验证

## 关键洞察（TheOpponent）
写路径校验比健康检查更优先——amount=code 这类 bug 的根因是 save_kline 写库时无列名校验；健康检查只是「坏了再捞」，写路径校验才是「坏数据进不来」。

## 方案共识（已批准，置信度 High 75-85%，估 3-4 天）
落地顺序：**写入防线 → 缓存 fail-closed → 单一看门人 → 回归测试**（不是先做看板报告）
1. 缓存统一修复：新建 cache_utils.py，data_cutoff_date 写进 key + 命中前校验 + fail-closed（删降级路径），迁移 wf_cache/pipeline/loader/v2_selector 四个缓存点
2. 写路径校验：save_kline 列名定位 + OHLC 关系（high≥max(o,c), low≤min(o,c)）+ amount>0（非停牌）+ kline_daily 加 UNIQUE(code, trade_date)
3. 单一看门人：data_health.py 暴露 run_checks(expected_date)->(exit_code, json)，daily_report --health 调用它，cron 按退出码告警；E 节改结构化断言+known-issue豁免清单
4. 回归基建：标准库 unittest（零依赖）+ tests/regressions/ 每历史 bug 一个文件 + pre-commit hook；「先提交失败测试，再修代码」

## 不变量优先级
- P0：唯一键、缓存新鲜度、OHLC/amount 基础约束
- P1：日期连续性（防节假日误报）、跨源一致性（抽样+容差，先定义源优先级防假阳性）
- P2 warning：行数单调（去重会合法减少，不能硬断言）

## D2 与 D1 关系（关键）
**D2 独立于 D1 可跑**：D2 分层 L0（独立硬断言，不依赖 D1）/ L1（D1 身份类断言，未实施时显式 skipped 并单独报告）。D1 未实施时身份类 bug 会继续存在，不能视为已覆盖。
**顺序建议**：先 D2 P0 再 D1 P0——D2 的回归基建是 D1 侵入性迁移的安全网。

## 最小可交付（若 2 周内做不完）
缓存 fail-closed + 单一看门人 + E 节可执行断言；其余列为文档方案。

## meta-review 提示的矛盾
标记「synthesis 在 SoftwareDeveloper 拒绝下仍推进」——实为**误读**：SoftwareDeveloper 三轮均为「有条件同意」，条件（唯一可执行看门人/缓存截止日期硬约束）已纳入方案。

## 风险
健康检查自身可能写错需自测（注入坏数据确认能检出）；期望交易日用 000300 有循环依赖风险需独立日历交叉校验；无 CI 回归纪律可能滑坡需人工把关；跨源一致有假阳性风险需容差阈值。

相关：[[d1-identity-contract-review]]、[[perf-fix-20260803]]、[[data-amount-gap-exploration]]
