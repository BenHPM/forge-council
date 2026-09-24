---
name: data-code-contract-cleanup-20260805
description: kline_daily 代码契约清洗（6089→4917 code）+ 000段撞码根因 + 2026-08-06遗留三项 + sh.93孤儿53个 + 000段14个指数被撞码个股污染修复
metadata: 
  node_type: memory
  type: project
  originSessionId: 1512f0df-9f83-4d53-9942-2502f66cd8e8
  modified: 2026-08-06T06:20:03.233Z
---

# kline_daily 代码契约清洗（2026-08-05）

**背景**：体检发现 kline_daily 6089 个 code 中 988 个标的存在 2-3 份并存（纯数字/带前缀/错前缀），且个股纯数字份（000001=平安银行）大量缺失（600519 仅 2 行残留），导致持仓因子/黑马选股拿不到个股K线。

**根因（000 代码段撞码，最关键认知）**：
- `000xxx` 同时是**上证/中证指数**（000001上证综指、000012中证全债、000300沪深300）和**深市主板个股**（000001平安银行、000012南玻A、000860顺鑫农业）
- `_normalize_code` 旧逻辑把 `000` 开头一刀切当指数 → 341 只深主板个股被误存成纯数字
- `net_utils.to_bs_code` 的 `_SH_INDEX_000` 集合把 000001 判为 sh（指数场景）→ 个股场景误用返回 sh.000001
- 同一数字在不同上下文身份不同，**无法仅凭代码段判断，必须依赖元数据表或场景**

**已执行**（备份 market.db.bak-contract-clean-20260805）：
1. 修 `_normalize_code`（db/kline.py）：带前缀 code 默认是个股保留前缀，只有命中 etf_fund_meta 的 ETF 才去前缀；不再用代码段硬编码
2. 清洗 6089→4917 code：343 个股纯数字→正确前缀、633 ETF带前缀孤儿删、33 错前缀删、167 指数双写删、70 孤立指数迁纯数字；**77 个真撞码保留**（sh.000012上证企业债 vs 000012中证全债 vs sz.000012南玻A 等）
3. 消费方对齐（data/loader.py）：新增 `_stock_to_bs`（000/30/15/16→sz.），`load_stock_kline`/`preload_stock_kline` 内部纯数字→带前缀查询、返回 key 保持纯数字；持仓因子 K线命中率 342/342，动量非空

**遗留待办 → 全部完成（2026-08-06）**：
- ✅ 指数 000300/399006 落后 → 修 `batch_fetch_index_kline` 加 `reference_date` 参数（最近交易日=ETF池最新K线日期），替代"距今≤7天"日历规则；000300/399006 补拉到 08-05
- ✅ 上证综指 000001 缺失 → 数据早被 fetch_data index_kline 自动入库；补 index_master 行（上证指数 has_kline=1）；删 sh.000001 孤儿；etf_holdings 14 行 sh.000001→sz.000001
- ✅ has_kline=1 无K线 → 补拉 399012（2084行）；5 只（931264/931270/931374/931632/931781）置 has_kline=0（全源无K线，走 ETF 兜底）；has_kline=1 无数据归 0
- ✅ **新发现根治**：etf_holdings 97 个 distinct bs_code 把深市A股错标 sh.000xxx（旧 _SH_INDEX_000 误判残留），导致 stock_kline 每日用 sh.000xxx 拉取 → BaoStock 返回上证指数 → 重建 40 个 sh.000 指数孤儿（7.9万行）。BaoStock 校验后全部改 sz.000xxx（89 拉取正确 / 8 港股退市拉取失败无害），删 7.9万孤儿。B3 并存 150→122 全为合法撞码（指数 vs 深主板个股，不同标的保留）
- 工具：tools/data_health.py（体检）+ tools/clean_code_contract.py（清洗，dry-run/apply 两模式）
- 备份：market.db.bak-contract-clean-20260806（本次改动前）

## 2026-08-06 延续修复（B3 改进暴露的两批深层污染）

**1. data_health B3 区分合法/非法撞码**（commit 90156c4）：
- 用 index_master/etf_fund_meta 判定每个 code 标的身份（指数/ETF/个股），同标的双写标⚠️、000段撞码（指数vs深主板个股）标ℹ️合法保留
- 顺带暴露 **53 个 sh.93/sz.399 中证指数孤儿**（930606~932366 全是指数，4.8万行，昨天 sh.000 段清理漏掉本段）→ clean_g 按代码段区分判定后删除（commit 7dd0ee8）
- clean_g 修正要点：sz. 前缀永不判指数孤儿（sz.000819 是深市个股非指数双写）；930/931/932/933/950/951/399 无个股冲突段直接删、close 比对只留给 000 段撞码

**2. 000 段 14 个指数 K 线被撞码个股污染**（commit 22f7eb1）：
- B3 归零后顺藤摸瓜发现 has_kline=1 但纯数字份存的是个股/ETF 价：000012中证全债存南玻A(3.95)、000016上证50存深康佳A(2.58)、000688科创50(29.1)、000930中证工业(4.65) 等
- 根因：_normalize_code 旧逻辑把 000 开头深主板个股误存纯数字，撞码后指数K线从未拉成功、纯数字位置被个股占用；增量更新只补后端不覆盖历史 → 污染一直潜伏
- **auto 降级链缺陷**：CSIndex 分支只匹配 930/931 等前缀，000 开头 BaoStock 失败后直接跳东财 → 000688/000930 等 auto 恒空（数据源实际有）。修复：纯数字指数在 BaoStock 失败后补试 CSIndex（BaoStock 与 CSIndex 对 000xxx 返回值一致，已实测）
- 重拉修复 14 个：DELETE 污染纯数字份 → auto 拉 2018 至今 → save_kline 覆盖（000016 2.58→2924、000688 29.1→1693、000930 4.65→3334 等）；撞码个股 sz.000001 等完好；工具 tools/_fix_idx_pollution.py

**经验**：数据格式契约断裂会在"数据源→存储→消费方"三层各自产生变体，靠"体检→逐层追代码→清洗→消费方对齐→回测复核"闭环才能根治。**同标的 bs_code 错标（sh.000xxx 深市股）会让 fetch_data 每日把上证指数误拉成个股孤儿**，根因在 etf_holdings 元数据而非拉取逻辑。详见 [[factor-model-ceiling]] [[engine-orphan-share-bug]]
