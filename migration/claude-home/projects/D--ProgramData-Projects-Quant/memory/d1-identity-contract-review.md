---
name: d1-identity-contract-review
description: D1 数据身份与契约 多专家评审结论（2026-08-06）——根因是身份压缩进裸代码，方案是权威注册表+复合身份+写入校验
metadata: 
  node_type: memory
  type: project
  originSessionId: eac0e114-9be0-430f-a3af-2722aa86b483
  modified: 2026-08-07T00:37:03.583Z
---

# D1 数据身份与契约评审（2026-08-06，ForgeCouncil 4专家×3轮）

完整报告：`output/discussions/d1-identity-contract.md`（2857行）

## 落地状态（P0 结构性修复完成，2026-08-07）
- ✅ **instrument_master 建表**（schema.py，自然键 (market,code)）+ instrument_quarantine 隔离区
- ✅ **resolver**（etf_quant/data/instrument.py）：resolve/lookup/get/ensure/quarantine/seed/rebuild；裸代码歧义抛 AmbiguousCodeError、未知抛 UnknownInstrumentError 绝不静默当个股；seed 两遍迭代（先前缀个股后纯数字）防纯槽反向阻塞合法 sz 个股
- ✅ **000 段清洗执行**（tools/clean_instrument_000.py，备份 market.db.bak-instrument-clean-20260807）：31 对双写去重零丢失（27 个股级并入 sz + 4 指数级并入纯数字）+ 12 隔离（内容级污染待外部权威源重拉）
- ✅ **新抓到前缀指数污染**：sz.980027 中证锂电池产业指数带 sz. 前缀双写（旧 B3 启发式把一切 sz. 当个股漏判）→ 升级门禁后暴露，合并 1190 行入纯数字 980027（2021-2026 全历史）
- ✅ **A3 门禁升级**：B3 撞码改 resolver 身份 + 内容级双写检测（纯/前缀槽 close 序列逐行相同即非法）+ 隔离区标的降 warn；实测门禁 exit 0（10 隔离 warn + 27 合法 000 撞码 + 0 非法）
- ✅ **回归测试**：test_regression_instrument_identity.py 11 用例 + health_gate 补 3 用例（内容级双写/隔离区降级/前缀指数双写）；全量 54 passed
- ✅ **12 隔离代码外部权威源重拉完成（2026-08-07，D1 P1 收尾）**：tools/resolve_quarantined_000.py——CSIndex 重拉 9 隔离 + 2 EXTRA（000171/000689）真实中证指数入纯数字槽（2000-2026 全历史）+ BaoStock 个股入 sz 槽 + 000043/000171 无个股删 sz 槽；**隔离区清零（0 残留）**；门禁 exit 0 = 35 合法 000 撞码（指数 vs 个股）+ 0 非法双写；resolve 语义达标（裸代码歧义抛错/sh.=index/sz.=stock）。**经验**：CSIndex 短时间多次调用触发限流需 25s+ 冷却；BaoStock 前复权对高送转+负净资产个股产生负价（数学正确但量化垃圾需清理）；ST 股（000689）免费源无日K线缺口待 TDX 回填
- ✅ **A5 写入路径撞码保护完成（2026-08-07）**：db/kline.save_kline + _save_kline_with_conn 对纯数字 000xxx 槽写入前查 instrument_master 解析身份——(sh)=index 且 close 中位数<100 → warn 告警；(仅 sz)=stock 无 sh 指数 → reject 硬拒绝；未注册/非 000 放行；按 db_path 缓存 + refresh 同步。test_regression_write_collision.py 6 用例。**加载路径结论**：裸 000xxx 传 code_to_market 的调用点全是个股场景（判 sz 正确，不能改默认值会破坏个股查询），指数走 CSIndex 直连不经 code_to_market，故不替换 code_to_market 默认值，指数路径显式化已确认
- **D1 全部收尾完成**：P0 结构修复 + P1 隔离重拉 + A5 写入保护全落地，回归 81 passed

## 根因结论（四专家一致）
问题不是「清洗不干净」，而是**数据模型把标的身份压缩进裸 6 位代码，写入时丢弃市场/类型维度**，下游只能靠启发式猜测还原。身份判定逻辑散落 4 处（net_utils.code_to_market / db.kline._code_type / clean_code_contract.classify / data_health._identity），口径不一致，且未知代码静默默认「个股」——这是撞码污染的兜底开关。

## 方案共识（已批准）
**权威注册表 + 复合身份 + 写入时校验**，置信度：架构方向 High，迁移安全 Medium-High（需按条件执行）。
- instrument_master 统一注册表（指数+ETF+个股，自然键 (market_code, code)，含 type/name/source/status）；index_master 不能作唯一权威（只有指数，且 has_kline 是数据状态非身份）
- 单一 resolver（etf_quant/data/instrument.py），替换四处旧实现
- 写入路径强制校验，未知/歧义代码进 quarantine+告警，绝不静默当个股
- kline_daily 加 market_code/asset_type 列，复合唯一键

## 分歧收敛
1. 存储改造：显式身份列（推荐）而非全量重写前缀字符串（迁移风险低、可回滚）
2. index_master → 退化为 instrument_master 的指数子集
3. 写入严格度：quarantine+告警（新上市标的主表未更新时不硬失败），不是直接拒写
4. **内容级污染**：TheOpponent 独有洞察——身份全对也可能张冠李戴，需 provenance+跨源对账；现有 B3 只查格式不查内容

## 执行计划（P0 防复发 / P1 清存量）
- **P0**：instrument_master 建表+种子脚本 → resolver → 替换4处 → 写入校验 → kline_daily 加列 → B3 升级每日硬断言+回归测试（估 3-5 天）
- **P1**：14 个被污染指数独立权威源重抓 + 内容级跨源对账

## 关键回归断言（"干完"的可验证标准）
- resolve('000001') 抛 AmbiguousCodeError；resolve('sh.000001')=上证指数；resolve('sz.000001')=平安银行
- sh.93 中证指数孤儿=0；写入撞码对互不污染；缓存 (sh,000001)/(sz,000001) 双条目

## meta-review 提示的矛盾
标记「synthesis 在 SystemArchitect 拒绝下仍推进」——实为**误读**：SystemArchitect 三轮均为「有条件同意」，条件（复合身份/统一注册表/迁移原子化）已全部纳入执行条件。

## 风险
注册表本身可能不完整/过期需多源同步；历史歧义行无 provenance 必须重抓或隔离禁止猜测；存储契约变更影响全部下游需兼容层分段发布；sh/sz 不足以表达中证指数 provider 维度。

相关：[[data-code-contract-cleanup-20260805]]、[[factor-validity-falsification-20260724]]
