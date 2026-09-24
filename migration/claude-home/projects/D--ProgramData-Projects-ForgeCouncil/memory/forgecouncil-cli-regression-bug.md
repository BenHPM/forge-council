---
name: forgecouncil-cli-regression-bug
description: CLI effective_roles 类型混淆导致 auto_roster 模式崩溃，暴露迭代无冒烟测试的流程缺陷
metadata: 
  node_type: memory
  type: feedback
  modified: 2026-07-30T05:03:54.388Z
  originSessionId: 8abec665-bb44-4315-a412-84d8f5e0ac9f
---

# ForgeCouncil CLI 回归 Bug

**Bug**：`cli.py:955` — `effective_roles = parsed_roles if parsed_roles else session.members`
- `parsed_roles` 是 `list[AgentRole]`，`session.members` 是 `list[CouncilMember]`
- auto_roster 模式下 `parsed_roles=[]`（falsy），fallback 到 `session.members`
- 后续 `r.value` 对 `CouncilMember` 调用 → `AttributeError: 'CouncilMember' object has no attribute 'value'`

**修复**：`effective_roles = parsed_roles if parsed_roles else [m.role for m in session.members]`

**附带修复**：`ProgressDisplay.__init__` 参数名 `members` → `roles`，防止未来混淆

**根因**：元评审框架迭代中修改了 cli.py，但没有对 auto_roster 路径做冒烟测试

**历史错误**（cc-connect 日志 2026-07-29）：
1. `file_ok_path=False` → 应为 `file_okay=False`（Click 参数名）— 已修复
2. `self.memory` AttributeError — 测试脚本问题，非 CLI bug
3. `effective_roles` 类型混淆 — 本次修复

**Why**：迭代功能时只测了默认路径（显式 -r），没测 auto_roster 和 persist-only 等分支路径
**How to apply**：每次修改 cli.py 后必须冒烟测试：(1) 默认 -r (2) -r auto (3) --persist-only (4) --no-meta-review。考虑添加 CI smoke test

[[forgecouncil-meta-review-impl]] [[forge-council-usage-audit-2026-07]]
