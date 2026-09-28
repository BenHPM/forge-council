# 量化项目记忆索引

> 三层结构：🔴 当前任务（短期）→ 🟢 项目知识（长期）→ 📦 历史归档（已完成里程碑）
> 每次新会话优先看🔴，再查🟢，📦仅在回顾时参考
> 实验结论和架构决策已迁移至独立文档，详见 CLAUDE-experiments.md 和 CLAUDE-decisions.md

---

## 🔴 当前任务（短期 — 本轮要完成的事）

**在跑的日常**：12:00 cron fc5970b2（前置换 TDX → fetch_data → nav-check → 深史补齐，**已改工作日 1-5**）｜21:00 缠论方案A盘后诊断 +（周一）例行六动作（1-5）｜模拟盘三轨并行（V1 已停用 / 结构性牛影子账户 / 方案A缠论）｜长期方向=结构性牛等权 10 池核心 + D 轨卖点优化，全部"新增进攻路线"已证伪

- ✅ **第八波：ETF 深史审计 + 补齐（2026-09-24，用户追问「会不会还有哪些指数或 ETF…因为因子需要多少前置历史而导致缺失的」）**：`DATA_START` 泄漏成采集地板的**第三例**（前两例：2026-08-12 指数侧、2026-09-24 BTK）；**131 只 ETF 前端截断 / 约 12.2 万行 → 已补 123 只 / 111,876 行**（0 积分、TDX 全史），复核 **121/131 `ok`**。两机制＝池内 42 只地板恒 `2018-01-02`（**配置指纹**）＋池外 77 只「腾讯 fqkline 单次 800 行上限」；指数侧**只 4 只**（H30318 已补 1,583 行／0 分／自动入选／CAC40·DAX·DJI 付费／NI225 源侧真无）。**收尾（用户批准「按你的建议处理，能清的顺带清掉」）**：① 3 处活跃采集起点**收敛成共享判据**（`resolve_kline_start`：0 行码首拉 1990-01-01，2018-01-01 降级为增量下限；`None`≠空集合）② `save_kline` qfq 护栏改按既有日期过滤 ③ 46 只 `probe_failed` 复探（2 只翻 `db_empty`）④ **A 类非交易日行 62 行已清**（B 类 8,120 行按规范 11 不动）⑤ 新建 ETF 侧尾部工具 `tools/refresh_stale_etfs.py`（124 只 → 7,283 行）⑥ `931787` 补 29 行/0 分。**收尾（2026-09-25，commit 9ae6c83）**：原「缓办 8 只 qfq 前端 12,544 行」**已补**（复用 09-08 管线，0 积分，重叠段 2,120 日对账 0.0000%；外部证据＝东财事件清单＋权威除息日：2018+ 48/48 对、前端 3 条差 1 交易日且无消费者 ⇒ 登记不改；**教训：内部一致性闸门证不了「库内本身是否错」**）｜「待决策 DAX/CAC40/DJI＋BTK」**已结**（48 分补到 2004-01-02 共 10,676 行；BTK 0 分结案；⚠️ 三码全序列 amount=0 把 B1 放大）｜C1 `159987`/`159990` 前端 642 行 + 新浪 `datalen` 参数化。**`docs/pending-items.md` 的「需财汇积分」整组已清空删除**。**B 组 2026-09-25 晚收口**：B1 已落库（①真缺口 36,116 行 → amount NULL ／ ③财汇 None→0 8,962 行 → amount+volume 同 NULL，合计 45,078 行、写后回读 ①0/③0、重跑被期望行数闸门拒绝；②类 81,091 行刻意不动；**判据：`amount=0` 单看没语义，必须同时看 `volume`**）｜B2 已落地（`59476b0`）｜**B3·B4 是「陈旧重复登记」不是待决策**（B3 实测「一行都不缺」；B4 早在 2026-09-23 已执行）｜新增 **B5＝前复权两套口径**（[[qfq-two-conventions]]，待签核）。⇒ 决策类只剩 **B1 的 ② 类政策问题 + B5** ＋ C1 例行维护。**同日深夜再收口**：**B1 ② 类裁决「不动」**（全部消费者都不区分 0/NULL ⇒ 迁存量零收益；而写路径 `_fetch_csindex` 今天仍折 0 ⇒ 只迁历史必被**下次日更自我回滚**；**口诀：清理存量前先看写路径今天写什么**）⇒ 条目删除、记录搬进 audit §8｜**B5 选项 A 已落地**（`data_health` 新门禁项 `nonpositive_prices`：ETF 侧未登记/超量 → `fail`、个股侧 → `warn`；回归 7 条；**只让缺陷可见，未修数据**）⇒ 新增**规范 23**（判据要覆盖「非正/非有限」全体）｜**B6 已结案（写路径 + 存量双修）**：`_fix_collision_bs_code`（按注册表）→ **`_component_bs_code`（按个股码段判市场）**，旧函数与它那 4 条**锁住 bug 本身**的回归一并删除（规范 22）；存量 `migrate_sh000_orphan_slots.py`（迁移 42 / 删 12,586 / 六槽归零）+ 连带 `migrate_holdings_zfill_rot.py`（港股 zfill 伪码 396 行）；三条门禁 FAIL→ PASS/PASS/WARN、`data_health` **exit 0**｜同轮查清 **2026-08-14 事故全貌是 15 槽不是 5 槽**（另 10 码不在 `index_master` ⇒ 候选面漏 1/3，**规范 19 在同一工具上又犯一次**）→ 候选面改两册并集 411→511、判据抽成 `etf_quant/data/index_slot_audit.py` 共用（**规范 13⑦ 第二次实证**）、删 30 行 + CSIndex 回填 30 行｜**新病灶 B7（未修，待签核）**：**指数数据占领「个股槽」23 个 `sz.<code>` 槽 / 33,548 行**，判据＝与同码裸槽**逐位相同**（**量级判据已证伪**：`close≥100` 误伤高价个股、`close<100` 漏债指 2,538 行 ⇒ 规范 23）；BaoStock 核身份分 **Class A 16 码**（有真个股 ⇒ 槽合法内容错、须 **delete+refill**）/**Class B 7 码**（无此个股 ⇒ 槽非法可删 + 撤 `sz/stock` **幻影登记**，它正是门禁放行的原因）；**有真消费者**（`loader._stock_to_bs` → 持仓动量/黑马用 `sz.<code>`，`000063` 中兴通讯涉 49 只 ETF）；**前缀槽自锁**（`save_kline` 增量 `last_date+1` ⇒ 删错行后**真值必须当场补**）⇒ **规范 24**。→ [[data-start-collection-floor]]（起点指纹判据）、`docs/etf-history-audit-20260924.md`、`docs/stock-slot-index-pollution-20260925.md`、规范 22/23/24、[[index-governance-waves-202609]]、[[qfq-two-conventions]]
- ✅ **第二波：ETF 价格副本占指数槽 + 财汇查询名 + 队列外尾部（2026-09-23 晚）**：删 10,356 行 ETF 价副本（11 槽 + `399251`）；**规范 20 第四态「名字问错了」**（财汇名带「指数」后缀）；`--scope all` 补 355 行/43 码。详见 [[index-governance-waves-202609]]、[[index-name-link-errors]]、[[finchina-mcp]]
- ✅ **第三波：内部空洞 + 静默换源 + 孤立坏行 + NaN 盲区（2026-09-23 晚，commit ce7ed02）**：内部空洞 11 码 / 2,621 行；`931993` 槽静默换源；**规范 21（NaN 不是 None）**；用户工单 5 码结案。详见 [[index-governance-waves-202609]]、[[index-name-link-errors]]、`docs/index-ambiguity-open-items-20260921.md` §5.1~§5.7
- ✅ **第四波：Batch H 用户定名 3 只 ETF 归位（2026-09-23 晚）**：`513120`→`931787`、`588060`/`588150`→`000688`、新发现 `512220`→`H30318`；`931066` volume ×100 台阶**不是本码专有**（全库 55 码候选、约 12 万行，原「本码专有」来自**恰好免疫的控制组**）→ 详见 [[index-governance-waves-202609]]
- ✅ **第六波：BTK / HSHCI50 空槽补数落地（2026-09-24）**：财汇入库 BTK 1433 行 / HSHCI50 1643 行，五道闸门全过。方法论三条（单一 `limit=1000` 跨多年会截断 ⇒ 探地板必须**逐年查**；自证锚用**复权净值**不用交易价；`source` 落 `fetch_log`）＋两个未修项见 [[index-governance-waves-202609]]
- ✅ **第七波：代码级三修（2026-09-24）**：兜底链补**新浪第三腿**（教训：腿数按「同时失效」设计，不是「单点失效」）／新浪 volume 股→手 ÷100（**先修再挂腿**，否则 ×100 台阶写进库）／缠论明日预告 no-op 抑制。详见 [[index-governance-waves-202609]]，规范 12
- ✅ **第五波：volume 量纲台阶方案 A 落地（2026-09-23 晚）**：55 码 → 判改 54 / 拒改 1、覆盖 **82,522 行**，幂等连跑 `changed == 0`；三条可复用判据（**判据落在「编制方 vs 库内」每日比值上**／**闸门在码级不在日级**／段画像只进报告不当判据、改用**边界归因**）＋ `399494` 清槽 / `399929`+`399930` 登记镜像见 [[index-governance-waves-202609]]
- ✅ **指数日更 A+B 双保险 + 深史补齐（2026-09-19~09-21 已结案）**：A 日更只判尾部、B 写入闸门 `_drop_source_head_junk`（判据刻意不含交易日历＝规范 11）；CSIndex 配额节奏敏感 ⇒ 逐码 10s + 最陈旧优先 + 封禁不连坐；**规范 13/14**。详见 [[index-governance-waves-202609]]、[[finchina-mcp]]
- ✅ **错名污染 ETF→指数链路 —— Batch A/C1/C2/D/D2/E/E3/E4 全批次落地（2026-09-20~09-23）**：权威源＝编制方官网（0 积分）；**槽位数据是对的、错的只是名字 ⇒ 零数据迁移**；两条写入路径必须收敛（全 1284 只 ETF `DIFF 0`）。详见 [[index-name-link-errors]]、[[index-governance-waves-202609]]
- ⚠️ **qfq/amount 两起数据事故已修复，护栏就位（2026-09-08~11）**：qfq 污染 15/15 修复（腾讯 qfq 对高分红 ETF 失真；修复=新浪 raw × 财汇因子）+ amount 清零 179,151 行 → save_kline 双层护栏。详见 [[kline-qfq-pollution-20260908]] / [[kline-amount-wipe-20260910]]、[[index-governance-waves-202609]]
- 🧭 **每日拉取噪声清理（2026-08-26/27）**：fetch_data 四类每日误报根因修复。详见 [[daily-fetch-noise-cleanup-20260826]]、[[index-governance-waves-202609]]

### 已证伪路线速查（结论稳定，勿重做；实证见 CLAUDE-experiments.md）
- ❌ **选股 alpha 不存在**：V1 74.2% 系三层泄漏作废，干净 18 特征 V1 纯基线 22.11%≈等权 24.31%、完整机制 -2.06%、V2 standalone 14.48%。V1 模拟盘 111 条回验 10d alpha -1.90%（p=0.035 显著为负）→ 定时任务已停用。详见 [[cross-section-off-truthy-bug]] / [[d3-factor-leak-audit]] / [[d5-strategy-causality-review]]
- ❌ **全部"新增进攻/防守路线"**：网格（剥 beta 增量 +0.11%/年≈噪声）/ 政策事件 overlay（无事件日+同识别器对照 C 反而 +3.24%>真实事件）/ 黄金配置（完整熊市卡玛 0.07 vs 现金 0.18）/ 配对交易（剥 beta 单腿 +4.22%，收益全在 beta）/ 趋势跟踪 9 变体（牛市卖飞 > 熊市躲过）/ 突破追高（对照 C 全显著负）/ 风险工程扫描（止损反恶化到 -49.56%）。详见各 topic 文件
- ✅ **唯一正贡献 = 结构性牛等权 10 池 + D 轨卖点优化 + 缠论择时层**（方案A 16.09%/-25.16%/0.94 vs 纯等权 14.69%/-43.14%/0.62）；黄金走纯持视角（择时层在单边慢牛频繁卖飞）。详见 [[structural-bull-research]] / [[chanlun-signal-research]] / [[gold-buyhold-vs-chanlun]]
- 🧭 **方法论标配**：任何新策略必须带**剥 beta / 剥方向对照**；对照 A 正而对照 C 负 = 只有 beta 无 alpha 指纹。详见 [[experiments-index]]

### 北向个股持仓（nb_holdings）— ✅ 已废弃（2026-08-07，C2）
- RPT_MUTUAL_HOLD_DET 自 2024-08 改版仅返回港股通南向数据（无北向通道），channel='003' 过滤后恒空；政策失效+无下游消费者 → 维度废弃：fetch_data Step6 跳过，flow.py 保留函数（南向 004/005 可复用）。详见 [D3泄漏审计](d3-factor-leak-audit.md)

---

## 🟢 项目知识（长期 — 始终有效的认知）

### 用户与偏好
- [用户画像](user-quant-profile.md) — BenH偏好：数据驱动、风险中等、不依赖不稳定服务
- [项目内容纯度](quant-project-purity.md) — 非量化临时产物（尽调/法律/报告类）用后即清或放项目外；output/ 只放策略/回测产物，临时依赖用完卸载
- [全局office四件套](global-office-skills.md) — 2026-09-14 装好官方 docx/pdf/pptx/xlsx skill（旧xlsx备份 ~/.claude/skills_backup/），依赖按需装不预装

### 系统架构
- [系统架构](system-architecture.md) — 完整量化系统12层架构 + DB层架构 + 模块划分
- [指数/数据治理波次台账](index-governance-waves-202609.md) — 2026-09-17~09-25 第二~九波（ETF 价格副本/闸门/量纲台阶/BTK 空槽/三腿兜底/ETF 深史审计/B6 双修 + B7 新病灶）细节，MEMORY.md 只留一行
- [TDX 数据源](tdx-api-data-source.md) — 通达信协议免费源，Docker :8088（源码内嵌vendor）；**用户关自启→cron 前置 `tools/ensure_tdx.py` 按需拉起，金丝雀 510300，不自动关闭**
- [CC-Connect cron调度](cc-connect-cron-jobs.md) — 12:00 fetch+nav 合并（幂等自愈）/ 21:00 缠论诊断 + 周一例行合并；自检补跑解决晚开机漏跑；12:00 盘中跑安全=save_kline 盘中护栏剔当日 bar
- [ETF持仓采集源重构](holdings-source-em-direct.md) — 2026-08-10：东财 Referer 强校验打破 AKShare（静默崩溃）⇒ 自实现东财 jjcc 直连 + read_html（A股/港股/美股）；遗留：`report_date=''` 存量 + 港美股 zfill 伪码

### 最优配置（随时可能更新）
- [最优策略配置](best-config.md) — ⚠️ **V1 ~74.2% 已作废**（泄漏发现，见 [[cross-section-off-truthy-bug]]）；干净 18 特征后系统无选股 alpha；当前唯一稳健配置=**结构性牛等权行业暴露**（等权 11 只代表 ETF + 季度调仓）
- [引擎 open/close 列序错位 bug](engine-prepare-index-open-close-bug.md) — B2 手工金标准抓到：_prepare_index tup[1] 取 open 非 close，净值/止损/跟踪止损全用开盘价；修复后 V1 ~71%->~74.2%（作废前）

### 关键结论（已验证，跨版本有效）
- [实验库双索引约定](experiments-index.md) — CLAUDE-experiments.md（结论索引）+ experiments/README.md（脚本分类索引）；新增实验先登记，证伪路线勿重做
- [前复权两套口径](qfq-two-conventions.md) — 库内**减法/乘法并存**，减法在高分红品种退化成零价/负价（ETF 侧只有 510050）；2018 后 0.1pp/年、2015 前灾难级；乘法码与减法码不可截面混比
- [因子与模型天花板](factor-model-ceiling.md) — V2超额收益标签+41特征突破V1天花板；含无效方向汇总表（因子+模型+策略+风控四维度）
- [风控组合结论](risk-control-conclusions.md) — regime+vol+ts5%是最优风控组合；P7收紧ts回撤-58%（基于已作废的泄漏数字）
- [因子有效性证伪验证](factor-validity-falsification-20260724.md) — 4项阻断性验证：因子alpha真实(随机-3.4% vs 真实+60%)，β归因α年化53%，2%滑点崩盘
- [ForgeCouncil元评审框架](forgecouncil-meta-review-framework.md) — 评审维度盲区检测+元评审机制+知识管理维度补充

### 工程经验
- 🔴 [shell `>>` 在本机会毁文件](shell-append-loses-o-append.md) — 本机 MSYS 外部命令的 `>>` **退化成从偏移 0 原地覆盖**且文件不增长（bash 内建 echo/printf、`tee -a`、Python 'a' 正常）；2026-09-20 已毁掉未入 git 的回归测试文件与 `.env`；写文件一律走 Edit/Write/Python，`>>` 后必须核对 `wc -l` 与首行
- 🔴 [迁移脚本必须带幂等指纹闸门](migration-idempotency-fingerprint-gate.md) — 「读库→写回同库」且变换非幂等时必须检测**原始态指纹**并**拒绝**重跑（不是跳过）；2026-09-21 `migrate_990001.py` 多跑一次 --apply 把 2019 段 vol 二次×1e4，结构核查全绿、只有量纲体检能抓到
- [定时任务性能经验](perf-fix-20260803.md) — 因子缓存必须校验新鲜度/TDX未启动K线全降级串行慢55分钟/东财API字段静默变更需连续空页快速失败/SQLite批量写
- [ETF amount补齐](data-amount-gap-exploration.md) — ✅已执行：腾讯newfqkline补2023-12至今 + TDX全量回填2015至今真实成交额
- [融资融券+份额补齐](data-margin-share-backfill-20260804.md) — ✅已执行：margin_market重建3965行+fetch源修复；etf_share_change回填717,806行；**因子接线双证伪**：资金面因子排名无 alpha

### 工具与基础设施
- [模拟盘跟踪系统](paper-trade-system.md) — 1万本金手动跟单，验证滑点/成交偏差/信号质量
- [方案A缠论模拟盘](chanlun-paper-tracker.md) — 8 池+独立缠论状态机（B1/B2 买 S1 卖、固定 1/8 仓），15:30 盘后诊断 cron 已启用；`chanlun track` 两口径回验
- [等权池影子账户 fill-auto](equal-weight-shadow-fillauto.md) — 零人工自动成交（次交易日 11:30 价，幂等），与方案A同口径可直接横向比
- [财汇 MCP](finchina-mcp.md) — 积分制（每日 300 分当日过期）；**优先用免费源，财汇只查它们覆盖不到的维度**；配额/深史补齐/身份闸门详见 🔴 与 [[index-governance-waves-202609]]
- [黑马个股接入paper_trade](stock-mining-paper-trade-integration.md) — 方案2：signal顺带挖持仓内个股（510300→3只验证通过）
- [黄金基本面模块](gold-fundamentals-module.md) — 六锚面板（TIPS主锚+央行购金+SPDR+内外盘+通胀预期+DXY），gold_analyzer --fundamental；逐维度独立刷新；含数据源可用性清单
- [数据源接线轮 20260818](data-source-wiring-20260818.md) — TURN_*/PREMIUM_* 因子死代码→真实；+ paper_trade 信号 executed 标记 + --side 显式方向
- [fund_meta抹除+盘中K线双事故](fund-meta-wipe-incident-20260824.md) — INSERT OR REPLACE 抹掉全表 short_name；盘中拉取写脏日K。教训：**多写入方共表禁整行覆盖 / 盘中运行产生脏日K**

---

## 📦 历史归档（已完成里程碑 — 回顾时参考）

- **2026-08-17 技术债收敛轮**（2 提交，全量 218 passed）— [技术债收敛轮 20260817](tech-debt-round-20260817.md)：补 6 模块测试 + 快照保留策略 + 依赖锁版本 + 废弃/休眠表标注 + factor 两处修复。**遗留 3 项**：cmd_fill 信号残留劫持 / turn+iopv 未接线 / daily_report 漏跑检测无假日历

- **2026-08-12 指数历史回填** — [指数历史回填](backfill-index-history-20260812.md)：**根因**＝BacktestConfig.start_date=2018 泄漏为采集起点（**同一病灶的第一次，第三次在 2026-09-24 ETF 侧**，见 [[data-start-collection-floor]]）+ skip_existing 不回填前端；000/399 全量 BaoStock 回填 41 个 + 930xxx CSIndex 补全，≤2013 从 48→133；**踩坑**：CSIndex amount 量级污染触发 A1 整行拒绝

- **2026-08-13 指数数据治理** — [指数数据治理](index-data-governance-20260813.md)：东财 push2his 修复（根因=CNAME IPv6导向+本机无IPv6）；245 行业指数新鲜度补拉；20 脏指数量级污染重拉；CSIndex 重拉必 drop amount；剩余不可修：7 无源 + 19 海外停更

- **2026-08-06 kline_daily 契约清洗** — [代码契约清洗](data-code-contract-cleanup-20260805.md)：6089→4917 code 清洗 + 000段撞码根因 + sh.93孤儿53个删除 + 000段14个指数被撞码个股污染重拉修复。**关键经验**：000段指数与深主板个股撞码 → 指数K线缺失且增量更新不覆盖历史 ⇒ 污染潜伏

- **2026-08-03 定时任务性能修复**（commit 0453d01）— [定时任务性能修复](perf-fix-20260803.md)：缓存新鲜度/TDX可靠性/并发拉取/批量写/质量检查提速，冒烟8/8

- **2026-08-02 🔥 回测引擎孤儿残股 bug（颠覆性）** — [引擎孤儿残股bug](engine-orphan-share-bug.md)：部分卖出后 del 丢弃残股，制造 -25.9% 幻影回撤；修复后 V1 基线真实 77.94%/5.49/4.14%（该数字后因泄漏作废）
- [因子alpha验证](factor-alpha-validated-postfix.md) - V1-real 77.94% vs V1-random 4.65%（含泄漏，作废前）
- [条件夏普重判](conditional-sharpe-postfix.md) - 牛市回撤-24.8%是幻影(真实-2.2%)
- [regime实盘一致性](regime-live-consistency.md) - 实盘detect()缺维度bug，已修复对齐回测，一致率68.9%→80.5%

- **2026-08-02 ETF 数据质量修复** — [kline amount bug修复](kline-amount-bug-20260802.md)：save_kline 列索引 bug 导致 amount 误存为 ETF 代码；修复后 500万门槛 ETF 从 18 只增至 217 只
- [RAPS多专家评审](raps-review-20260802.md) - 网格+轮动融合方案评审：当前实现有硬伤未合并
- [P9实验](p9-sideways-trend-adjustment.md) - sideways按trend_score方向调仓位，未验证已回退暂存

- **2026-08-01 P8 regime优化 + 波动率预警证伪** — [regime-vol-warning-falsified.md](regime-vol-warning-falsified.md)：P8（MA平滑过渡+趋势衰减预警，commit 06589fc）已提交；5日波动率百分位预警假阳性 68%，**已证伪**

- **2026-07-29 设计评审修复** — [设计评审结论](design-review-20260729.md)：10 项已修复，5 项待修复（多已被后续轮覆盖）

- **2026-08-06~07 排查重构 D1~D5**：见 [merged-implementation-plan](D:/ProgramData/Projects/Quant/docs/merged-implementation-plan-20260806.md) + [D1](d1-identity-contract-review.md)[D2](d2-data-quality-review.md)[D3](d3-engine-correctness-review.md)[D4](d4-external-resilience-review.md)[D5](d5-strategy-causality-review.md)

### 研究存档（结论已固化，详见 CLAUDE-experiments.md）
- [交易方式空间勘探](trading-methods-council.md) — 5 路跨模型；综合 P0=现金 carry+买点 maker / 缠论事件日志基建 / 份额极端反转
- [政策事件驱动](policy-event-transmission.md) — 事件 overlay 止损；**对照 C（无事件日+同识别器）比真实事件还高** ⇒ 无 alpha
- [AI 产业趋势多专家讨论](ai-industry-council-synthesis.md) — 四模型高收敛；515880 纳入核心池净正贡献 +8.34%
- [牛市进攻信号证伪](bull-attack-falsified-20260813.md) — B3 全池 0 信号；突破信号对照 C 全负
- [趋势跟踪证伪](trend-following-falsified-20260813.md) — 9 变体全跑输等权，牛市卖飞 > 熊市躲过
