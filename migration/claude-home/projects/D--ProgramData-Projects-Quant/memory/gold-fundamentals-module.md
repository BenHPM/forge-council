---
name: gold-fundamentals-module
description: 黄金基本面维度模块落地（实际利率+央行购金），V反vs中继判定的宏观锚；含数据源可用性清单
metadata: 
  node_type: memory
  type: project
  modified: 2026-08-20T07:17:42.495Z
  originSessionId: daa6bf06-7f72-482a-8a6b-9e06e87f9e82
---

黄金基本面维度模块落地（2026-08-16），独立模块 `etf_quant/data/gold_fundamentals.py`（数据源层新增，非 ETF 池分组）。接入 `experiments/gold_analyzer.py --fundamental`。2026-08-17 扩展三个新维度（SPDR 资金流/伦敦金实时/内外盘价差）。

**标准称呼（2026-08-17 定，已登记 CLAUDE.md 文件结构）**：「黄金基本面面板」——单资产定价层分析辅助。六锚 = 实际利率（TIPS真实主锚+合成对照）+ 央行购金（官方需求）+ SPDR持仓（投资需求）+ 内外盘价差（国内情绪）+ 通胀预期（密歇根）+ 美元指数 DXY → 判定黄金深回撤「V反 vs 中继」。**只做人工决策辅助，不进 ETF 因子管线、不产生交易信号**。以后讨论引用此称呼即可，入口恒为 `experiments/gold_analyzer.py --fundamental`。

**架构定位**：基本面是**单资产定价层**（黄金自身）辅助，**不是组合配置层**分组——分组会被误用作轮动因子，且基本面低频+同天全局同值违反工程规范5（市场级信号不能做排名因子）。只服务 gold_analyzer 的"V反 vs 中继"判定。

**数据源可用性（akshare 2026-08-16/17 实测）**：
- ✅ `bond_zh_us_rate` — 中美国债收益率（日频，到 08-14）：美债10Y=4.68% / 中债10Y=1.70%
- ✅ `macro_usa_cpi_yoy` — 美 CPI 同比（月频，最新 2026-07=3.4%）
- ✅ `macro_china_foreign_exchange_gold` — 央行黄金储备（月频，**外管局官方口径 万盎司**）：2026-07=7608 万盎司，近12月 +212 万盎司，连续3月增持
- ✅ `spot_golden_benchmark_sge` — 上海金基准价（日频，08-12=956.4 元/克）
- ✅ `macro_cons_gold` — **实为 SPDR GLD 黄金 ETF 持仓**（日频，吨）！接口名像"消费"，2004-11-19 上市首日 57.85 吨可验证。08-14=1023.5 吨，近30日 +22 吨（资金流入利多）。资金流维度由此可用（推翻上版"SPDR 无接口"结论）
- ✅ `forex_hist_em(symbol='USDCNH')` — 离岸汇率（日频，08-17=6.7428；取 col3 最新价）
- ✅ tradingeconomics `commodity/gold` — 伦敦金实时（网页干净可爬，`re.findall(r'"value":([0-9.]+)')` → 4388.63 USD/oz @08-17 09:43）
- ✅ **FRED fredgraph.csv（2026-08-17 集成，无需 API key）**：
  - `DFII10` 10Y TIPS 实际收益率（日频）→ **真实市场实际利率主锚**（替代合成代理）
  - `MICH` 密歇根大学 1 年通胀预期中位数（月频）→ 通胀预期维度
  - `DTWEXBGS` 美联储广义美元指数（日频，滞后约 1 周）→ DXY 历史代理
- ✅ tradingeconomics `united-states/currency` — **DXY 实时快照**（rtsMeta 含 `"DXY:CUR"`，08-17=99.49，页面干净可爬）
- ❌ 美元指数 DXY 完整历史 — stooq(dx.f) 404 / 新浪 DINIW 接口失效 / 东财本机 IPv6 不可达 / TE 历史需 API key → 用「TE 实时快照 + FRED 广义美元指数」组合（广义非 ICE DXY，趋势方向一致，标注代理）
- ❌ CFTC 黄金持仓 — 三个 cftc 接口只覆盖货币/能源/农产品，无 COMEX 黄金
- ❌ **全球央行购金总量** — tradingeconomics 央行储备列表页有 JS 数字混淆反爬（country-list 页 333333/5.2.3 类混淆值）；WGC goldhub JS 渲染/需注册；IMF IFS 需登录 → 用中国央行+SPDR 覆盖官方/投资两大需求侧，全球总量标注局限
- ❌ **密歇根通胀预期（akshare 源）** — `macro_usa_michigan_consumer_sentiment` 停更 2025-09 且无通胀预期子项；TE 该页反爬混淆 → **改走 FRED MICH（✅已补）**
- **实际利率主锚升级（重要）**：合成代理（美债10Y 4.68% − CPI 3.4% = 1.35%）系统性偏低。真实 **TIPS 10Y = 2.39%**（DFII10，08-13），差 +1.04pp = 市场隐含通胀（盈亏平衡 2.29%）低于 CPI 同比（3.4%）→ 当前 CPI 被高基数/滞后抬高，市场实际利率定价比公式近似高。**面板主锚改用 TIPS，合成代理保留作对照**（差异 >0.5pp 时输出源差异信号）。黄金定价真锚 = TIPS 实际收益率

**数据质量教训（重要）**：
- ⚠️ `macro_china_fx_gold` 2025 前段与官方吻合（2025-06 ~2430吨），但 **2026-01 起数据失真**（1月+15.7%/3月-11.6%/6月-10.9% 暴增暴减，单月抛售10%+与官方矛盾）→ 弃用，改用外管局 `macro_china_foreign_exchange_gold`（2026-01~07 稳步 +2.5% 与央行购金叙事一致）。**央行数据务必交叉验证外管局口径**
- `(df > 0).all()` 返回 numpy.bool_，`numpy.bool_(True) is True` 为 False → 分支永不进入。三态判断用 truthy `if x:` 不用 `is True`
- 终端 GBK 不支持 U+2212（−）和 U+2022（•），打印用 ASCII 减号/横杠
- tradingeconomics **部分页有 JS 数字混淆反爬**（country-list 页 333333/5.2.3），commodity 页干净 → 只爬验证过的干净页
- `forex_hist_em` 偶发 RemoteDisconnected（东财限流）→ 全部 fetch 走 `_safe_fetch`（2 次重试+降级空 DF 跳过维度不阻塞面板）；空 DF 不落库，下次自动重拉
- **内外盘价差日期核对**：-1.32% 是同日真实（SGE 08-12=956.44 vs GC 08-12=4468.6×6.7465/31.1035=969.26），非日期错配；GC 最新可到 08-17（4457）而 SGE 只到 08-12，合并取共同日期
- ⚠️ **FRED 按 User-Agent 过滤（2026-08-17 根因锁定，先前误判为"限流"）**：真正根因是 FRED 屏蔽 python-requests UA 和 Mozilla/5.0 模拟 UA（ReadTimeout/空响应黑洞），放行默认 curl UA（curl/8.x）。修复：`_fetch_fred` 改走 `_curl_text`（subprocess curl 不带 -A，用 curl 默认 UA，天然不读 Windows 系统代理直连）。**教训：FRED 对 UA 敏感，必须 curl 直连；多系列请求返回 zip（PK 头），单系列才返回纯 CSV → 三个系列逐一拉**；失败降级面板用合成代理兜底。`experiments/_fred_backfill.py` 保留可后台补拉。同类源（stooq 无 DXY、东财本机 IPv6 不可达）已排除
- 快照表（gold_fund_london/gold_fund_dxy_snap）列是 `snapshot_at` 非 date/month，`_load_tables` 转换需按列名分支（否则 KeyError 'month'）；FRED 序列统一用 date 列（MICH 也是 date 非 month）

**当前基本面（2026-08-20，逐维度刷新修复后，TIPS 已刷新到 08-18）**：
- **get_fundamentals 逐维度独立刷新已落地（2026-08-20，commit 1d50956）**：原「任一维度过期→全量重拉 9 系列」耗时 >110s 被定时任务 timeout 杀、数据长期不落地（TIPS 停在 08-13）。改 `_stale` 逐维度独立判断（日频表 date 列、月频 cpi/cb 用 month 列兜底）+ 独立 `to_sql(if_exists=replace)` 保存，实测 15.9s 只拉过期维度，TIPS 刷新到 08-18（2.41%）、london/dxy_snap 快照追加到当日。**周一例行任务（0472a2b0）已接入黄金基本面刷新步骤**（第5步，`gold_analyzer.py --fundamental`，逐维度独立刷新通常 10-30s 在 timeout 15min 内安全）。⚠️ 教训：cpi/cb 是 month 列非 date，`_stale` 必须按列名兜底否则 KeyError
- **实际利率 = TIPS(DFII10) +2.41%**（2026-08-18），**近3月 +0.28pp / 近6月 +0.62pp / 近12月 +0.56pp 三窗口全部上行**——实际利率持续上行压制黄金（2026-01 顶 1249→07-01 底 870 回撤 -24.5% 的宏观解释）；盈亏平衡通胀 2.27%（名义 4.68-TIPS 2.41），市场隐含通胀 < CPI 同比 3.4%
- 合成对照 +1.35%（名义-CPI），差 **+1.06pp** → 合成代理系统性偏低、趋势方向不可靠
- 密歇根通胀预期 **4.6%**（2026-06）> 实际 CPI 3.4% → **预期未降温**（通胀粘性，实际利率难快速下行）
- 美元指数 DXY **98.9**（2026-08-20 15:04 实时，TE 快照）；广义代理 DTWEXBGS 119.06，近30日 -2.1（美元走弱利多）
- 央行连续 3 月增持（2026-07=7608 万盎司，近12月+212 万盎司）→ 结构性支撑
- SPDR 持仓 **1024 吨**（08-14），近30日 +22 吨（资金流入利多）
- 上海金基准价 936.2 元/克（08-13）；伦敦金实时 **4482 美元/盎司**（08-20）；沪金 vs 伦敦金 -2.05%（近30日均 -0.68%）
- **综合判定：偏空（中继风险偏高）**（利空主导：TIPS 实际利率三窗口全上行 + 通胀预期未降温；利多：央行增持 + SPDR 流入 + 美元走弱）——注意 2026-08-16 合成口径曾判"偏多"，TIPS 主锚落地后翻转，合成代理仅作对照
- 与 [[gold-buyhold-vs-chanlun]] 互补：价格行为无法区分 V反 vs 中继，基本面面板补上宏观锚；判定是定性辅助非预测

**How to apply：** 判断黄金"深回撤是 V反还是中继"时跑 `gold_analyzer.py --fundamental`（加 `--fetch` 强制重拉）；看实际利率趋势（近3月>近6月方向）+ 央行增持连续性 + SPDR 资金流 + 内外盘价差方向；合成实际利率是近似（CPI 滞后），需与名义利率走势对照。价差正=国内溢价（强需求），负=国内折价（降温）。
