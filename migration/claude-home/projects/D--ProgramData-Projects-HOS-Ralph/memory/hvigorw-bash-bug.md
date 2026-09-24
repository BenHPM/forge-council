---
name: hvigorw-bash-bug
description: hvigorw bash 版有 DEVECO_SDK_HOME bug，必须用 hvigorw.bat 构建
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 831eb2bd-d322-4adf-bc0e-4b3999add365
---

hvigorw（bash 版，位于 `D:\ProgramData\Huawei\DevEco Studio\tools\hvigor\bin\hvigorw`）在路径含空格时无法正确读取 `DEVECO_SDK_HOME` 环境变量，报错 `00303217 Configuration Error`。这是 hvigor-ohos-plugin 的 `property-get.js` 中 `normalizePathSeparator` + `fs.existsSync` 的组合 bug。

**解决方案**：始终使用 `.bat` 版本：
```
"D:\ProgramData\Huawei\DevEco Studio\tools\hvigor\bin\hvigorw.bat" assembleHap
```

**Why:** 项目 SDK 路径 `D:\ProgramData\Huawei\DevEco Studio\sdk` 含空格，bash 脚本的路径处理无法正确传递。

**How to apply:**
- 构建/验证时只用 `hvigorw.bat`，不用 `hvigorw`
- 项目 `scripts/build.bat` 已封装此命令
- Ralph 自动化流程中编译验证步骤也用 `.bat` 版本
- **HOS-Ralph 已同步修复**（2026-06-06）：
  - `skills/hvigor-build/skill.md` — 更新命令和错误速查表
  - `verification/build-check.ps1` — 改用 `$hvigorwBat` 变量
  - `verification/lint-check.ps1` — 同上
  - `harness/ralph.ps1` — Build-ErrorList 优先用 .bat，allowedTools 改 `Bash(*hvigorw*)`
  - `prompts/PROMPT-{feature,test,bugfix,polish,compile}.md` — 所有构建命令改 .bat
  - `agents/hos-{dev,fixer}.md` — 权限和命令改 .bat
- 项目 `.claude/skills/hvigor-build/skill.md` 已从 HOS-Ralph 同步

**ArkTS 编译常见坑（本次修复经验）：**
- `throw err` → `throw new Error(...)` (arkts-limited-throw)
- `TextDecoder.decodeWithUtf8()` 不存在 → 用 `decode()`
- `new relationalStore.ValuesBucket()` 不是类 → 用对象字面量类型断言
- `db.commit()`/`db.rollback()` 重载解析错误 → 用 `db.executeSync('COMMIT')`
- `readonly T[]` 不能传给 `ForEach` → 移除 readonly
- `textToSpeech.createEngine(params)` 返回 Promise，不是同步
- `engine.on(...)` 不存在 → 用 `engine.setListener({...})`
