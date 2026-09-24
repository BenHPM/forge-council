---
name: drill-bcd-fixes-2026-08
description: "B/C/D 演练 9 缺口已全修（commit 16412aa）：乒乓回滚上限/[!!]可达/phaseIterations>0 门禁/blocked 硬退/git 排除 .ralph/等，task-contract 18→28"
metadata: 
  node_type: memory
  type: project
  originSessionId: 31c51d65-a9b7-4df2-90af-38b89697e0a0
  modified: 2026-08-26T03:00:38.512Z
---

续跑演练 B/C/D 的 9 个缺口已全部修复（2026-08-26，HOS-Ralph master commit 16412aa）：

1. **GAP-1** 入口检查回滚计数 `_entryCheckRollbacks` ≥2 → BLOCKED（原无限乒乓）
2. **GAP-2** `TASK_PENDING_RE` 把 `[!]` 计入待办（isPhaseComplete + 自查清单全勾共用）；`_skipCurrentTask` 匹配 `- [([ !])]` 两种形态 → retries 可累积到 `[!!]`
3. **GAP-3** 完成短路附加 `(phaseIterations[currentPhaseId] || 0) > 0` 门禁 —— 0 迭代阶段不得凭全局共享 build_plan.md 判"完成"级联跳过
4. **GAP-4** resume 命中当前阶段 blocked → `process.exit(1)` + 处置指引
5. **GAP-5** git-manager glob 三项合并一条命令 + `:(exclude).ralph/`（pathspec magic 必须同命令生效；实测 `:(glob)*.md` 锚到文件系统根不可用）
6. **GAP-6** 自查清单正则统一语义 ID 契约（TASK_ID_RE 单一事实源）
7. **GAP-7** loop.js 两处改读 `detect.{type,path}` 按 type 分派：hvigorw→assembleHap 直调、devecocli→委托 `deveco-cli build` 子命令
8. **GAP-8** 启动时 iteration≥max 显式警告
9. **GAP-9** PhaseStateManager 构造即落盘 phase_state.json

验证：task-contract 28/28、test:all 全绿；沙箱端到端复验 4 场景（乒乓→BLOCKED、blocked resume→exit 1、链路每阶段真实 1 迭代、超限→警告）。

关键教训：
- `validateEntryChecks(phaseConfig, projectPath)` 第一个参数是阶段配置对象（读 .entry_checks），传数组会走"无入口检查"早退假 PASS —— 写测试时踩过
- 沙箱演练每轮含真实构建 2-4 分钟，drill-runner 550s 超时只够 1 轮；链路复验要后台跑 + 手动 stale lock 清理

相关：[[drill-bcd-findings-2026-08]] [[smoke-app-drill-findings-2026-08]] [[hos-ralph-toolchain]]
