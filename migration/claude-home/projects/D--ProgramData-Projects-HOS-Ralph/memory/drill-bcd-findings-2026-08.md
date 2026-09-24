---
name: drill-bcd-findings-2026-08
description: "续跑演练 B/C/D（Ralph-Sandbox-B）9 缺口清单（已全修，见 drill-bcd-fixes-2026-08）：乒乓回滚/[!!]不可达/级联空转/resume穿透blocked/git泄漏.ralph等，报告在 docs/reviews/sandbox-drill-bcd-2026-08-25.md"
metadata: 
  node_type: memory
  type: project
  originSessionId: 31c51d65-a9b7-4df2-90af-38b89697e0a0
  modified: 2026-08-26T03:02:47.596Z
---

续跑演练场景 B/C/D（2026-08-25，沙箱 D:\ProgramData\Projects\Ralph-Sandbox-B，报告 docs/reviews/sandbox-drill-bcd-2026-08-25.md）：

9 个缺口未修（按严重度）：
1. **GAP-1** entry-check 失败→rollback 无上限 → 无限乒乓烧完迭代，无 BLOCKED
2. **GAP-2** `_skipCurrentTask` 正则只认 `[ ]` → retries 恒=1，`[!!]` 不可达；且 `[!]` 不算 pending → 带 `[!]` 的阶段照常"完成"推进（任务静默遗忘）
3. **GAP-3** `isPhaseComplete()` 用全局唯一 build_plan.md 判所有阶段 → 任务全勾后下游阶段全部 0 迭代级联"完成"，专家评审一次不跑就到里程碑门（Smoke-App 20ms 级联的受控复现）
4. **GAP-4** resume 对 blocked 只警告不阻止，循环继续消耗
5. **GAP-5** git-manager addPaths `'*.md'/'*.json'` 是递归 pathspec → `.ralph/` 状态文件全进版本库（状态漂移源）
6. **GAP-6** entry-check「自查清单全勾」正则仍 `T\d+`，语义 ID pending 被无视（a9a7699 漏网）
7. **GAP-7** loop.js 读 `detect.buildCli` 但 deveco-cli 返回 `{type,path}` → 无项目 hvigorw.bat 时 compile 阶段空转无 BLOCKED
8. **GAP-8** resume 时 max-iterations < 已有 iteration → 静默退出无提示
9. **GAP-9** phase_state.json 惰性落盘（仅阶段变更时写），缺失时与 resume iteration 错位

通过项 20+（崩溃阈值/三态门禁/stale-report/锁/里程碑确认门等），详见报告。修复建议 GAP-1/2/3 作为"完成判定+回滚上限"语义簇一起修。

演练基建可复用：Ralph-Sandbox-B/{stub-claude.js,drill-runner.js,reset-sandbox.js}，stub 模式 complete/kill-self/silent/ghost。

相关：[[smoke-app-drill-findings-2026-08]] [[hos-ralph-toolchain]]
