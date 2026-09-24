---
name: ralph-framework-gaps
description: HOS-Ralph 框架审计 8 个问题 — 全部已修复 ✅
metadata: 
  node_type: memory
  type: project
  originSessionId: 9444e45f-4414-4429-bd9d-f17285d7c2e7
---

## HOS-Ralph 框架审计结果（2026-07-02）— 全部修复 ✅

来源：feature 阶段完成后对 ralph.ps1 + prompts + phases.json 的全面审计

### 🔴 关键卡点 — 全部修复 ✅

1. **Review Gate 阻塞自动化** ✅ — phases.json `model` 字段 + MaaS API 直接调用
2. **`git add -A` 提交垃圾** ✅ (commit e499d80) — targeted git add，只提交源码目录
3. **无输出验证** ✅ (commit e499d80) — _quickCompileCheck() + _revertLastCompletedTask()

### 🟡 显著摩擦 — 全部修复 ✅

4. **Prompt 无 token 预算** ✅ (commit bfbffb6) — 280KB 自动截断
5. **编译阶段双构建** ✅ (commit e499d80) — 直接 hvigorw assembleHap，不再调 verify-all.ps1
6. **知识库注入靠关键词匹配** ✅ (commit cf1cb2a) — top3+5KB+别名映射
7. **`entry_checks` 未执行** ✅ (commit e499d80) — loop.js:172 + ralph.ps1:1249 + check-engine.json 验证
8. **Prompt 未强制读 CLAUDE.md** ✅ (commit e499d80) — _injectClaudeMdGuard() 内联关键约束

### Why:
- 8 个问题全部修复，ralph.ps1 自动化闭环已打通
- 剩余：端到端验证（需跑完整 P0→P4 项目）

### How to apply:
- 新项目可直接用 ralph.ps1 无人值守循环
- 编译守卫会自动回退未实现的 [x] 标记
- 参见 [[deveco-cli-integration]] [[transparent-dev-mode]]
