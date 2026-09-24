---
name: pre-commit-hook
description: Git pre-commit hook 已创建，自动运行 check-engine 拦截违规代码
metadata: 
  node_type: memory
  type: project
  originSessionId: b1dd1723-3898-44e8-bae0-d58c1942f155
---

## Pre-commit Hook 状态（2026-06-12）

**脚本位置**：`scripts/pre-commit`（模板）
**安装方式**：`cp scripts/pre-commit .git/hooks/pre-commit`
**当前状态**：脚本已创建，需用户手动安装（auto mode 拦截了直接写入 .git/hooks/）

### 工具链串联状态

| 环节 | 工具 | 状态 | 自动触发 |
|------|------|------|---------|
| ① 静态分析 | check-engine (27 规则) | ✅ PASS | pre-commit hook |
| ② 编译验证 | hvigorw assembleHap | ✅ BUILD SUCCESSFUL | 手动（CLI） |
| ③ 端到端验证 | verify.sh (模拟器截图) | ✅ 脚本就绪 | 手动（阶段审查时） |

### Hook 逻辑
- 只在 .ets 文件变更时触发（`git diff --cached --name-only --diff-filter=ACMR -- '*.ets'`）
- check-engine 输出 JSON，解析 `status`、`ERROR`、`WARN` 字段
- ERROR > 0 → 阻止提交（exit 1）
- WARN → 警告但放行
- 无 .ets 变更 → 直接放行
- check-engine 不存在 → 跳过（放行）

### 串联闭环
```
代码变更 → git commit → [pre-commit hook] → check-engine
  ├─ 有 ERROR → 拒绝提交 → 修复后重试
  └─ PASS → 允许提交
  → hvigorw assembleHap（手动验证编译）
  → verify.sh（阶段审查时端到端验证）
```

**Why:** 确保"质量优先"不是靠自觉，而是靠工具链强制执行。
**How to apply:** 每次代码变更后，pre-commit hook 自动拦截静态分析违规；编译和端到端验证在任务完成前必须手动执行。
