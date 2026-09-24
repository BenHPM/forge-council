---
name: cc-connect-watchdog-process-leak
description: cc-connect watchdog 进程泄漏（实测 70 个/4.1GB，顶穿 verify-all 内存预检）——2026-09-18 已根治，本条留作判据与清理口径
metadata: 
  node_type: memory
  type: project
  originSessionId: 6621f257-f6cd-44e6-9d14-aaf569a241e9
  modified: 2026-09-18T00:24:48.746Z
---

本机 `C:\Users\BenH\.cc-connect\scripts\watchdog.ps1`（由计划任务每 10 分钟触发一次）**每个 tick 都不退出**，
进程无界累积。2026-09-18 实测：**70 个 powershell 进程、合计 4.1 GB**，每个还持续吃 ~0.6% CPU
（0.6%×70 ≈ 44% 单核），从 21:00 一直堆到次日 08:24。

**根因（2026-09-18 10:07 已定位并根治，cc-connect 仓 commit 988fae3，本仓与其无关）**：计划任务 Action 是 `wscript.exe run-watchdog.vbs`，而 VBS 用 `Run(..., 0, True)` **等待** powershell 返回；任务的 `ExecutionTimeLimit=PT2M` 到点只杀掉 wscript.exe，**孙进程 powershell.exe 逃逸存活**，`IgnoreNew` 的占位也随任务实例一起消失 → 下一个 tick 再起一个。触发源是 quant 项目的 156KB 会话被判 critical、清理卡在无超时的 `cc-connect daemon stop`/`taskkill` 上永不返回。修法：VBS 第三参数 True→False + watchdog.ps1 Global 互斥体单实例 + >20 分钟陈旧实例回收 + 外部调用全部改成带超时的 `Start-Process -PassThru + WaitForExit`。**所以本机现在的判据变了**：`Get-Process powershell` 数量回到个位数（实测 2）即正常。

原（现已推翻的）排查结论：脚本本身**没有** `while`/`Start-Sleep`/`WaitForExit`（458 行，结尾是 Summary 段就结束了），
`start-cc-silent.psm1` 的 `Start-CcConnectSilent` 也是 `Process.Start` 后直接 `return $proc`。
所以根因未定位——只确认了现象与安全的处置方式。

**为什么它会挡住验证轮**：`verify-all.ps1` 的 `[PREFLIGHT#10d]` 要求**空闲 ≥ 4608MB**，
4.1GB 的泄漏正好把空闲内存压在阈值下（实测空闲 4395MB），整轮卡在预检里 240s×3 次后中止。

**处置（已验证安全、可逆）**：只杀 `CommandLine -like '*watchdog.ps1*'` 且**启动超过 10 分钟**的实例，
保留最近 2 个。实测释放 3.62 GB（空闲 4.20→7.81 GB），下一步的 tick 会自然重建。
- **不要**动 `session-watcher.ps1 -AsService`（那是长期驻留的会话看守，杀了会影响会话）
- **不要**动 `cc-connect` 自身进程（独立进程，本会话的通道）

**How to apply:** 验证轮卡在 `[PREFLIGHT#10d]` 且空闲内存贴线时，先数 `powershell.exe` 里
`watchdog.ps1` 的实例数——超过个位数就是又堆起来了，按上面的口径清一遍再跑。
相关：[[monitoring-cron-lifecycle-discipline]]（同类病：周期任务没有收口）、[[emulator-textreader-stub]]
