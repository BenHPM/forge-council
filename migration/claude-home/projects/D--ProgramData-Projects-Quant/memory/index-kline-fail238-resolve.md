---
name: index-kline-fail238-resolve
description: index_kline fail=238 排查根因链与三层修复（2026-08-07 收尾）
metadata: 
  node_type: memory
  type: project
  originSessionId: eac0e114-9be0-430f-a3af-2722aa86b483
  modified: 2026-08-07T09:36:25.779Z
---

# index_kline fail=238 根因链与修复（2026-08-07 commit 59ff28d）

## 现象
fetch_data Step7 指数 K 线每次全量重拉误报 238 失败；门禁 b3_collision/index_orphan 暴露 8 个 sh.000xxx 前缀槽非法双写。

## 根因链（层层牵出）
1. **35 个上证/中证指数纯数字槽从未注册** instrument_master('sh',code,'index') -> A5 `_check_000_collision` 拒绝写入（注册表无 index 身份）-> ValueError 被 `except Exception` 静默吞 -> batch 全记 'fail' + DB 永远无 K 线
2. **BaoStock 对纯数字 000xxx 按市场规则判 sz.000xxx 拉取** -> 撞码指数（000510=中证A500+新金路、000987=中证全指原材料+越秀金控）返回深主板个股数据（close 5.9 等）-> A5 旧版只 warn 放行 -> 40 个指数槽被个股数据污染（28 纯 + 12 混合）
3. **to_bs_code 对 000 段撞码 code 返回指数市场 sh** -> ETF 持仓里的深市个股成分（000807 云铝）被误标 sh.000807 -> fetch_data 把个股数据写 sh.000807 槽（8 个前缀槽，与 sz.000804 个股槽内容级双写）

## 三层修复
- **A5 写路径**：`_check_000_collision` 注册指数但 close 中位数<100 -> warn 升级 **reject**（000 段指数点位 >500，close<100 必为个股）
- **降级链**：`fetch_index_kline._looks_index_close` BaoStock 返回 close<100 判个股丢弃 -> 走 CSIndex/东财拿真指数
- **门禁**：`data_health._check_index_slot_value` 指数槽任何 close<100 行 -> fail（抓存量混合污染，AVG/中位数漏网型）
- **撞码个股**：sh.000xxx 归位 sz.（6 个 sh个股+sz污染 UPDATE，2 个 sh冗余删）+ fetch_data `_fix_collision_bs_code`（注册 sz stock 的 000 段 sh.->sz.）

## 验证
- 40 个污染槽清理删 111326 行 + 重拉真指数零残留（89 个指数槽 0 close<100 行）
- 门禁实测 exit 0：b3_collision pass（72 合法撞码+0 非法）/ index_orphan pass / index_slot_value pass
- 回归套件 120 passed

## 契约要点
- 000 段撞码：纯数字 = 上证/中证指数（sh），sz.000xxx = 深主板个股（如 000029 上证180价值指数 vs sz.000029 深振业A）
- to_bs_code 对撞码 code 优先返回指数市场 sh（契约设计），持仓个股场景需 `_fix_collision_bs_code` 修正为 sz.
- `_normalize_code` 对 sh.000xxx 保留前缀（"指数带前缀为历史孤儿，读取走纯数字"），故写路径必须用对的前缀

关联：[[d1-identity-contract-review]] [[d2-data-quality-review]] [[data-code-contract-cleanup-20260805]]
