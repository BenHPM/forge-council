---
name: step7-8-drill-qualification-2026-08
description: 步骤 7-8（2026-08-26）：中断恢复演练 4 场景全过 + 启动资格切片 Gates 1-3 过、Gate 4 全环两轮复跑；共修 7 缺口：锁泄漏(853301f)、部署竞态+假阳性(ba6ec29)、管道死锁/max-turns误判/评审豁免/专家max_turns(37b829a)；报告 docs/reviews/step7-8-drill-and-qualification-2026-08-26.md
metadata: 
  node_type: memory
  type: project
  originSessionId: 48af1f07-66b6-4afa-a93c-5e23abc94446
  modified: 2026-08-26T15:41:39.315Z
---

步骤 7-8（2026-08-26，延续 [[drill-bcd-findings-2026-08]] / [[drill-bcd-fixes-2026-08]]）：

**步骤 7 中断恢复演练**（Ralph-Smoke-Drill-A）4 场景全过：
- C4 crash-marker 两态（有/无标记）；C5 回滚乒乓上限（4 迭代后 BLOCKED，不再 spawn claude）
- GAP-8 零工作量 resume 提示；S5b `--phase` 显式覆盖被阻阶段
- 新缺口：启动期 BLOCKED `process.exit(1)` 跳过 finally → 锁泄漏（853301f 修）

**步骤 8 启动资格切片**（Ralph-Smoke-Qual-A，a4e2138 干净克隆）：
- Gate 1 构建 ✅ / Gate 2 静态 ✅（97/97，0 ERROR，1 WARN SEC-004）
- Gate 3 部署：2 连环缺口 → 根因级修复（ba6ec29）
  - waitForApp 假阴性：dumpsys 是 Android 命令，HarmonyOS 不存在 → 改 `aa dump -a`
    按 mission 块解析（同块 bundle + FOREGROUND）
  - **reinstall 竞态**：devecocli run 对"正在运行的实例"重装+启动，App ~0.5s 内被
    移入后台销毁（hilog: onBackground→onWindowStageDestroy→onDestroy，无崩溃）；
    旧进程已停时同一操作稳定前台。竞态只发生在旧进程存活时。
    → 修复：install+launch 前 `aa force-stop`（≠卸载不丢数据）+ waitForApp 连续
    2 次探测稳定（排除 ~0.4s 瞬时前台假阳性）
  - 连带：iterate-deploy installToDevice 裸 `devecocli run` 无条件 return true →
    假阳性上报 → 委托 device-manager.setupApp 统一部署路径
- Gate 4 全环 smoke：`--quick --max-iterations 5 --phase compile` 专家门禁开

**Gate 4 复跑（37b829a）逮到 4 个真实框架缺陷**（管道死锁/max-turns 误判/评审
豁免/专家 max_turns 过低），均在环内确认修复：
- **Windows 管道继承死锁**：verification-orchestrator 用 execSync pipe 等 EOF，
  hvigor java daemon 冷启动持有句柄 → EOF 永不达 → 无限挂起（实测杀 java 即解卡）。
  修复：cmd 层文件重定向。**注意：任何 spawn/execSync 等待子进程输出的调用若链上
  有长驻进程（daemon）都可能中招**——专家管道（spawn+close 事件）同理受威胁，
  本轮靠温 daemon 未复现，正式 App 若见专家卡死先查此。
- **max-turns 耗尽≠崩溃**：claude exit 1 + "Reached max turns (N)" 是预算耗尽，
  做了真实工作；不能计入 BLOCKED 崩溃阈值。主循环 agent 与专家管道两处都有此坑，
  均已修（agent: loop.js maxTurnsExceeded 分类；专家: max_turns 30→50 可配置）。
- **review 阶段 ground-truth 豁免**：`*-review` 阶段交付物是结论非代码，零源码
  变更合法；豁免后 compile-review 无码推进成功（Qual-A 实测）。
- **isPhaseComplete 是全局检查**：build_plan.md 中任何 `[ ]`/`[!]` 阻塞所有阶段；
  预构建项目无 ERROR → `_ensureBuildPlan` 不生成计划 → 需操作者按阶段节奏供计划
  （正确 fail-closed）。

**验证**：setup/iterate-deploy 连跑 4 次（干净+reinstall）全稳定前台；dumpLayout
PASS 确认捕获 App 本体（TabBar 结构）；复跑 4+ 迭代无挂死、compile→feature 推进。

**诚实标注**：视觉后端不可用（cc-switch 403/openrouter 429）→ 视觉节点 fail-closed，
截图已采集待补视觉确认（追记 2026-08-27：cc-switch 视觉已恢复，实测识图正常，此标注解除）；竞态在 Mate 80 RS 模拟器验证，真机建议正式 App 首轮复验。

**纪律**：完成无误即停，等用户指令再启动正式 App 迭代（勿自行初始化 Idiom-V6）。
相关：[[smoke-app-drill-findings-2026-08]] [[visual-review-toolchain-status]] [[execution-discipline-visual-model]]
