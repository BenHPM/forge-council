---
name: forgecouncil-growth-loop-deadlock-2026-08
description: 自我迭代闭环三层全部断裂的根因与修复：元评审haiku不产JSON+L2零执行+L3数据死锁
metadata: 
  node_type: memory
  type: project
  originSessionId: 1c16171a-35cf-4336-82cc-02cf216088a8
  modified: 2026-08-09T13:35:10.532Z
---

ForgeCouncil 自我迭代闭环（L1经验->L2校准->L3进化）在 2026-08 排查时三层全部断裂，已修复。

**根因（非显而易见）**：
1. **元评审 100% 失败**：`_meta_review` 用 `ModelTier.HAIKU` 调元评审，haiku 几乎从不输出合法 JSON（返回空/思维链/截断），16/16 条 meta_reviews 全 fallback。`raw_response` 列只存异常字符串，fallback 文案 "manual review recommended" 误导成"正常建议人工复核"。**维度覆盖分析->新维度发现这条自动反馈从没生效过**--记忆里 12->15 维度全是人工发现的。
2. **L2 零执行**：109 条经验全部未校准（`calibrated=0`）。校准只有 `discuss --auto-calibrate`（调用方都没带）和 `calibrate --session-id`（从未跑过）两条路径，都没走到。
3. **L3 数据死锁**：`evolve_role` 要求 `calibrated >= min_calibrations(5)`，0 校准->进化永远 None。项目目录无 `role_overrides.yaml`（进化唯一产出），进化从未写过任何东西。校准是进化唯一数据源，校准不动进化永远等。
4. **盲区信号项目隔离 vs L2/L3 跨项目**：`dimensions --signals` 读当前项目 store，但 L2/L3 跨项目聚合--某项目发现的盲区不会被全局角色吸收。

**关键数据结构**：L1 经验在**共享** growth DB（`~/.forge-council/growth/experiences.db`，跨项目），synthesis 在**各项目** DB（`~/.forge-council/projects/<name>/forge_council.db`）。批量校准必须按 session_id 分组、用经验的 `project_name` 字段定位 origin store 的 synthesis 作为 outcome 依据。

**修复**：
- 元评审 haiku->sonnet（`engine.py:676`），fallback 保留 raw 输出+`META_REVIEW_ERROR:` 前缀供诊断，CLI 显式红色警告
- `calibrate --all` 批量校准命令（`calibration.py:calibrate_all_uncalibrated`），按 session 分组跨项目校准，无 synthesis 的 session 显式跳过而非静默
- 批量校准后统计可进化角色（`_roles_eligible_for_evolution`），打通 L2->L3 handoff
- `dimensions --all-projects` 跨项目聚合盲区信号/覆盖率
- `Experience.project_name` 字段加入模型+`_row_to_experience`

**2026-08-09 追加根因 5（更通用，所有 JSON 提取路径）**：cc-switch 代理下 sonnet **强制开 extended thinking 且忽略 `thinking={"type":"disabled"}`**，复杂 prompt 触发超长思考（实测最高 26K 字符≈5500 token）。max_tokens 一旦不足，thinking 吃光预算→text block 不产出 JSON→extract_json "Expecting value char 0"。**calibration/evolution/meta_review 全部中招**——P0 只修了元评审诊断显示，没修 max_tokens 和同款路径。另：校准 outcome summary 只取 synthesis 前 500 字符，最终推荐常落在其后→模型见 "truncated" 只能答 unknown（false unknown 来源）。

**追加修复**：所有模型调用 `max_tokens=16384`（仅上限，按实际 usage 计费，不增成本）：`calibration.py:_calibrate_experience`、`evolution.py:analyze_role`、`engine.py:_meta_review`(原 1024)+`_synthesize`(原 8192)。校准 outcome summary 500→2000 字符。parse 失败保留 raw output 诊断（calibration/evolution 同款）。

**闭环激活实证（真实生产数据）**：初始 109 经验 0 校准 → 清 24 孤儿（store 保存失败的 session，永远无法校准还毒化 count_sessions）→ 70 真实经验全部校准 **0 失败**（partial 25 / confirmed 23 / unknown 19 / superseded 3）→ 5 角色达标（≥5 校准）→ `evolve --auto --apply` 产出第一批 `~/.forge-council/projects/forge-council/role_overrides.yaml`（SystemArchitect/SoftwareDeveloper/TheOpponent/DevOpsEngineer/QaTester）。进化报告质量高（如 SystemArchitect 识别出"条件立场偏见→partial/superseded"、数据有效性/运维生命周期盲区）。L1→L2→L3 闭环首次真实走通。相关：[[forgecouncil-meta-review-impl]] [[forgecouncil-review-actions-2026-08]] [[forgecouncil-p1-architecture-hardening]]

**2026-08-09 P3-6 追加：unknown 桶质量评估（19 条）**——unknown 不是 max_tokens/thinking bug 的产物（19 条均在修复后校准），而是两类真实缺陷：
1. **9/19 prompt 占位符回显**：校准 prompt 的 JSON 示例 `"notes": "brief, evidence-based explanation"` 被模型逐字抄进 notes（只在模型答 unknown 无证据可写时发生；confirmed/partial/superseded 的 76 条 notes 全正常）。**修复**：示例改尖括号占位 `<your evidence-based explanation, citing the position and the outcome>` + 显式 "Never repeat the placeholder text verbatim"。
2. **10/19 源数据真实缺陷**（评估器正确拒绝编造）：① synthesis 开头是模型元评论（"We need produce the Council Lead synthesis... Need follow output format..."），实际推荐落在 2000 字符后甚至 9000 字符后——**头窗口永远看不到裁决**（c0c18b32b73a 实测首 2000 字符全是 "we need/need produce" 元评论）；② L1 记录的 position 是起草/格式笔记（"need use framework"、"produce final with Position/..."）而非实质立场；③ 合成不完整截断。

**修复（P3-6）**：`_build_outcome_summary` 改为**头尾双窗口**——>4000 字符取 头2000+尾2000（尾部承载最终推荐），中间标注省略；`calibrate_all_uncalibrated` 复用同一逻辑（删掉内联头窗口）。**回归测试**：`TestRegressionModelCallFixes` 新增 `_build_outcome_summary` 尾部推荐/短 synthesis 不截断/prompt 占位符不可回显 3 个测试。377 测试全绿。

