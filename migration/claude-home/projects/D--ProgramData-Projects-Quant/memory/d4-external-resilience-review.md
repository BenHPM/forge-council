---
name: d4-external-resilience-review
description: D4 外部依赖韧性 多专家评审结论（2026-08-06）——静默空返回是根因，超时+熔断止血，fetch_log 变漂移检测源，熔断独立于 D2
metadata:
  node_type: memory
  type: project
  originSessionId: eac0e114-9be0-430f-a3af-2722aa86b483
  modified: 2026-08-06T09:16:56.483Z
---

# D4 外部依赖韧性评审（2026-08-06，ForgeCouncil 4专家×3轮）

完整报告：`output/discussions/d4-external-resilience.md`

## 根因（四方一致）
**静默空返回 = 失败与无数据不可区分**。两个病灶实证：TDX `except: return pd.DataFrame()`（data/__init__.py 107-108，完全静默）与 `fetch_eastmoney_datacenter return []`（net_utils.py）。多层降级链每层失败都静默进入下一层，最终空 DataFrame 无法区分「真没数据」/「全源失败」。nb_holdings（东财 RPT_MUTUAL_HOLD_DET 字段漂移）是完整案例：字段契约写死在 docstring、channel='003' 过滤后恒空、修复只是「连续3空页快速失败」（2s）但取数仍缺。

## 关键裁定（四裁决）
1. **修复范围**：FetchResult 信封只约束「降级链入口 + fetch_log 审计点」两层边界；底层单源 fetcher 保留裸返回但异常上抛。先做 data/__init__.py + net_utils.py 两个咽喉点，其余源后续迁移（不触碰 100+ 调用点）
2. **D2 关系**：D4 熔断器**必须在适配器层独立运行**（每源 healthy/degraded/circuit_open 状态机），D2 只**消费**健康指标作数据质量裁决的一个输入特征——把 D4 并入 D2 会让「一个源故障触发 D2 质量闸门→阻塞整条管线」制造新单点故障（TheOpponent 最强反驳，已被采纳）
3. **漂移检测两层并行**：结构层字段指纹（每次 fetch 便宜计算）+ **值级校验**（防 amount-bug 类：字段名不变但 74% 行值变成 ETF 代码，指纹抓不住语义漂移）。值级校验只对 P0-P1 源启用
4. **双轴风险排序**：「静默污染风险」（东财 datacenter #1，值级校验应对）与「可用性/性能风险」（TDX #1，超时熔断应对）分开排；30 天埋点基线校准最终排序

## 已批准分阶段交付
- **阶段一（止血，1 周内）**：每源超时 5s + 熔断器（连续 N 次失败短路+半开恢复）+ 降级链显式状态机，全管线总耗时上限 ≤15 分钟（当前 TDX 未启动串行降级 55 分钟）；nb_holdings 3 空页后抛 `SourceDriftError`/返回 `schema_drift` 而非静默空
- **阶段二（检测基建）**：扩展 fetch_log 表（`schema_fingerprint/rows_raw/rows_after_filter/filter_drop_ratio/status/latency/chain_id`，现表无 filter 前后行数，nb_holdings 失败信号「2000行→filter 后 0 行」记录不下来）；schema 契约注册表（东财 dc/TDX/腾讯三源）
- **阶段三（治理闭环）**：连续空页+过滤丢弃率告警（用「历史上是否有成功记录」区分合法空场景）；值级校验器；接入 daily_report --health 作读模型看板；data_version+每源健康摘要嵌入信号输出物

## 明确不做
不新建独立健康监控服务；不做自动改解析器的自愈（漂移检测自动化、修复合约人工化）；不把 D4 熔断状态并入 D2 闸门。

## 防复发断言（验收标准）
- 任一源失败不再以空容器静默传递——适配器层返回结构化 status
- TDX 不可用时全管线降级 ≤15 分钟（当前 55 分钟）
- nb_holdings 边界抛 SourceDriftError 而非静默空；字段漂移能在 fetch_log 的 rows_raw/filter_drop_ratio 上看到信号
- 每日信号/日报输出物携带 data_version + 每源健康摘要

## 风险
契约维护责任缺位（谁更新东财 schema 契约？建议写入 SLA≤4h）；告警疲劳（22 个无数据指数/节假日等合法空场景，需历史成功记录作基线）；FetchResult 重构回归（强制前置调用点清单）；ground truth 脆弱（schema 契约从历史响应反推非官方文档）；**LLM 源未被任何角色评估**（CC Switch 非结构化输出格式漂移，建议单独立项）；data_version 进引擎未闭环（D3 manifest 需与 D4 数据血缘接口方案）。

## meta-review 矛盾（第 4 次稳定误报）
标记「Synthesis 在 TheOpponent 拒绝下仍推进」——实为**误读**：TheOpponent Round 3 立场是「Flawed but salvageable」（有条件的可挽救，含 7 条 salvage conditions），非 rejection。D1（SystemArchitect）/D2（SoftwareDeveloper）/D3（DataAnalyst）/D4（TheOpponent）四次全部误报同一模式：条件同意被标记为拒绝。meta-review 的 contradiction 信号在「条件同意」型立场上不可信。

相关：[[d2-data-quality-review]]、[[d1-identity-contract-review]]、[[d3-engine-correctness-review]]、[[perf-fix-20260803]]
