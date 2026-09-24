---
name: kline-amount-wipe-20260910
description: 2026-09-10 amount清零事故+09-11修复：TDX断供→fetch降级腾讯fqkline(6字段无amount,800行上限)→292只ETF近800交易日amount清零179,151行(OHLC零损伤)；修复=备份批量恢复+newfqkline补尾；预防=save_kline amount护栏
metadata:
  node_type: memory
  type: project
  originSessionId: 60e4f41c-a27b-45a8-b03b-f31d08b7f8c9
  modified: 2026-09-11T13:46:13.208Z
---

# amount 清零事故（2026-09-09~10）与修复（09-11）：✅ 已修复+护栏落地

**发现路径**：09-11 早盘提前执行 512400 qfq 修复 timer（原定 12:30，无数据依赖可提前）→ repair 标记「802 行缺 amount」→ 对比 09-08 备份坐实系统性损伤。

**根因链**（每环都有实据）：
1. **TDX Docker 断供**：机器重启后 Docker Desktop 未自启（tdx-api 容器 restart:unless-stopped 依赖守护进程）→ 09-09/09-10 每日 fetch 全部降级
2. **降级源=腾讯 fqkline**（`web.ifzq.gtimg.cn/appstock/app/fqkline/get`）：qfqday 数组**仅 6 字段**（date/open/close/high/low/volume，无 amount→解析 0.0），且 **800 行上限=恰好最近 800 个交易日**（2023-05-25 起点=800 交易日回溯，严丝合缝）
3. **触发条件「库内缺当日」**：晨间 fetch DB 最新<今天恒真 → 09-10 一天全量重拉 368 只（fetch_log source=NULL）→ INSERT OR REPLACE 整行覆盖 → **292 只 ETF × 近 800 交易日 amount 清零（179,151 行）**（09-08 备份对比：14 只 5,158 行→292 只 179,151 行）
4. **OHLC 零损伤**（5 只抽样 vs 备份 0.0000% 差异）——腾讯 qfq 与库内值一致，只有 512400/561580 类「近期除权事件」代码才失真（那部分走 [[kline-qfq-pollution-20260908]] 修复链）
5. 深浅端点辨析：**newfqkline**（proxy.finance.qq.com，9 字段 amount 在 [8] 单位万元）有真实成交额；fqkline（web.ifzq.gtimg.cn）没有——08-02 回填用的是前者，fetch 降级走的是后者

**修复（09-11 早盘，12:00 cron 前完成）**：
- ①09-08 备份批量恢复（ATTACH + UPDATE 仅 amount 列，179,151→7,175）
- ②newfqkline 工具 `tools/backfill_amount_tencent.py --apply --all-meta`（416 只 42s，+5,442 行）+ 4 只存量损伤显式窗口（2023-05-01 起 900 行上限）一次性补齐 644 行
- ③终态（09-11 午后补齐后）：ETF 成交日缺 amount = **0 行**（此前残缺 77 行=09-10 当日 bar 降级源写入，newfqkline `--apply --all-meta` 定向补齐；518880 前 2018 古董区在 DATA_START 外不计）
- **磁盘清理（09-11）**：删除 bak_qfq_repair_20260908（1.3GB，恢复源使命已尽，保留 09-11 最新备份作 diff 基线）+ output/wf_cache（1.4GB，修复前数据构建的指纹缓存永不命中）+ 作废时代回测 CSV ~1255 件 + data/ 无引用遗留——合计释放 ~2.7GB
- 512400 修复当日顺带完成：nav 三年分段拉取 2,116 行（**501~1000 行=3 分档实锤**，3 段共 9 分）→ GOLD gate 6.0%<8.3% → 2,110 行重写回读一致 → 注册表 16 只 → 审计复扫 **8/8 全 CLEAN**（561580 除息修复 timer 09-15 不变）

**预防（09-11 两层收口）**：
- ①save_kline amount 护栏：`etf_quant/db/kline.py` INSERT OR REPLACE 前预载库内 amount>0 映射——incoming amount 无效（NaN/None/≤0，NaN 需显式 `x != x` 判定否则漏过）且库内同日期有真实值→保留库内值（停牌日 0 保留 0；TDX/BaoStock 真实源>0 不触发）。回归 `tests/regressions/test_regression_kline_amount_guard.py` 8 例，全量 275 passed
- ②降级源无此列语义：`_fetch_kline_tencent`/`_fetch_kline_sina` 解析改产 **NaN（源无 amount 列）→落库 NULL**（曾写 0.0——0 是停牌合法值，语义污染且回填后无法区分）；NULL 可被 `tools/backfill_amount_tencent.py`（`amount IS NULL OR amount=0`）定向补齐。护栏落地后即使 TDX 再断、fetch 降级 fqkline，amount 不再受伤，新 bar 缺 amount 走 NULL+回填兜底

**Why**: TDX 健康检查只看容器 healthy（连不上 THS 上游也 healthy）；A1 校验不拦 amount=0（合法停牌也是 0）；「缺当日→全量重拉」语义 + 降级源字段缺失 = 慢性数据腐蚀，备份对比是唯一可靠的损伤定位手段。

**How to apply**:
- 排查同款问题：先对最近备份跑「缺 amount 代码数/行数」对比定位损伤时间窗，再查 fetch_log source=NULL 的全量拉日期
- TDX 恢复判据：`curl "http://127.0.0.1:8088/api/kline?code=510300&type=day"` 返回 code=0（THS 上游被拦时返回 HTML 解析错误，容器仍 healthy；命中容器缓存的代码如 159915 会假阳性成功）
- 长期建议（部分已做）：**cron 前置 `tools/ensure_tdx.py` 按需拉起 TDX**（2026-09-11 落地，用户不开机自启）——降级窗口大幅缩短；可选深化：fetch 降级链上把 fqkline 的 amount=0 视为「该源无此列」而非 0 值，或 TDX 不可用时 Step1 只做增量不做全量重拉

相关：[[kline-qfq-pollution-20260908]] [[kline-amount-bug-20260802]] [[data-amount-gap-exploration]] [[tdx-api-data-source]] [[finchina-mcp]]
