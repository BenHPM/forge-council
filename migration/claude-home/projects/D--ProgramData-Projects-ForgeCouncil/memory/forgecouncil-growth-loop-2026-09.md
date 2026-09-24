---
name: forgecouncil-growth-loop-2026-09
description: 2026-09-09自我迭代：L1标签分裂brain修复、-t修复落地、calibration 400毒化47条修复（raise替代假unknown）、去thinking参数、L2完成127/132
metadata: 
  node_type: memory
  type: project
  originSessionId: 01c29169-ddfb-42cf-b6b7-5232353408f8
  modified: 2026-09-09T08:02:21.949Z
---

2026-09-09 自我迭代（距上轮 [[forgecouncil-growth-loop-deadlock-2026-08]] 约一个月）。

**触发数据**：hos-ralph 两个真实评审（2026-09-07 b33f7cbf、09-08 7c31bd86）+ documents 名下 3 条错标经验。385→396 测试全绿。

**修复的缺陷**（commits 3646d2a, e69b508, 6999a34）：
1. **L1 标签分裂**：`memory.record` 用 env/CWD autodetect 打 project_name，而 store 走显式 `--data-dir`——HOS 会话落在 hos-ralph 库、经验却标 `documents`，L2 按 `documents` 找 origin store 必失败。修复：`CouncilEngine(project_name=resolved.name)`，cli `_make_engine` 传入，L1 用 store 的真实归属。3 条错标已 SQL 改正。
2. **-t 修复落地**（8月13日遗留未提交的 engine.py 改动有回归：CLI 恒传 `tier or "fable"`，压平所有角色所有轮次，杀掉 R1默认/R2升级/R3≥sonnet 的智能分配）。最终语义：无 -t → 智能分配；有 -t → 全员同 tier 平铺（设计原则4）。
3. **calibration 400 毒化**：cc-switch 现映射到严格上游（智谱/方舟风格），`thinking.type=disabled` 被 400 拒绝；`_calibrate_experience` 捕获后返回假 `unknown` → 47 条被永久标 calibrated。修复：**失败必须 raise**（调用方 skip+report，经验保持未校准可重试）；calibration/evolution **不发送 thinking 参数**；两者模型改走 `resolve_model_id`（tier-alias 约定），不再硬编码 `claude-sonnet-4-6`。
4. **综合静默截断**：HOS 元评审 gut_feeling 报"综合在句中静默截断"。`_call_with_reliability` 现检查 `stop_reason==max_tokens` 并追加可见截断标记。
5. **contradiction 信号降噪**：TheOpponent 必然反对+综合必须裁决 → 信号几乎每场必触发（跨项目12+次）沦为噪音。现在仅当综合完全未承认异议（无角色名/异议词）时触发。
6. `.agents/skills/council/SKILL.md` 是 Codex 导入产生的过期副本：已删除并确立**单一来源策略**（commit 92c2552）——`skills/` 唯一维护源，Codex 经 `forge install` 部署到 `.codex/`，AGENTS.md 写明禁止 `.agents/` 类副本，`.gitignore` 忽略之；`engine.py.bak_20260813` 已删。

**成长环执行结果**：growth DB 132 条经验；首轮47条全灭（400毒化）→ 修复后重跑 **48/48 校准成功0跳过**（真实验证了修复）；最终 **127/132 calibrated (96%)**，余5条为无综合证据的诚实跳过。outcome分布：confirmed 59 / partial 49 / superseded 3 / unknown 16（真实评估）。L3：8 角色达门槛全部扫描，**全部 0 建议 = 已收敛**——2026-08 进化的 role_overrides.yaml（cost-ledger/可证伪/3am静默腐蚀审计/条件通过路径）仍在生效并加载进 ROLE_PERSPECTIVES，模型看过当前基线后无需再改。

**Why**: 成长环的健康取决于失败路径的诚实性——假 unknown 比 no-op 更糟（不可重试）；标签必须跟随 store 而非 CWD。

**How to apply**: 下次迭代先跑 `forge-council calibrate --all --min-sessions 10`（L2 重试未校准条目），再 `forge-council evolve --auto --min-sessions 10`（dry-run 后 --apply）；检查 `dimensions --signals --all-projects` 时注意信号是否在重复触发（重复=该修引擎而非修数据）。
