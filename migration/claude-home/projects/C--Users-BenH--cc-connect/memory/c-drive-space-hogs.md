---
name: c-drive-space-hogs
description: C 盘空间被谁吃掉——失控的后台任务输出单文件 5GB、28 个 Electron *-updater 残留 6.4GB、Temp 垃圾 13GB；以及 C 盘标红的排查入口
metadata: 
  node_type: memory
  type: project
  originSessionId: 27cb2969-4ed6-4a56-9ee4-89ff17d07606
  modified: 2026-09-26T14:58:49.473Z
---

2026-09-24 实测排查 C 盘（200 GB / 剩 18 GB，92% 标红）。三大来源，都在 `C:\Users\BenH\AppData`（约 102 GB）：

**1. 失控的后台任务输出（最刺眼，单文件级别）**
`%TEMP%\claude\<项目 slug>\<session-id>\tasks\<task-id>.output` 是 Claude Code 后台 Bash 任务的 stdout 落点，**无大小上限**。2026-09-21 09:45，HOS-Ralph 会话 `6c8fb2e0` 的任务 `bi0cnrlc7` 写出 **5.02 GB**，内容只有一行重复：`META: <title>文档中心</title>`（约 1.58 亿次）——某个抓 `<title>` 的脚本死循环重试且每轮打一行。
排查入口：`find %TEMP%/claude -type f -size +500M`。会话目录下其余 296 个文件都是 KB 级，所以**异常的 session 目录一眼可辨**（正常 session 目录 <10 MB）。

**2. Electron 应用的 updater 残留（最系统，量最大）**
`%LOCALAPPDATA%\<app>-updater\installer.exe`：每个 Electron 应用（Trae/Qoder/OKX/Cherry Studio/AnythingLLM/Motrix/draw.io/B站/Binance…）升级时下完安装包就不删。本机 **28 个目录合计 6.36 GB**，最老的 2024-08（motrix）。部分还有 `pending\<app>-<ver>.exe` + `update-info.json`。删掉零风险（要更新时应用会重下）。

**3. 其余可清垃圾**
`%TEMP%\DockerDesktop\`（每次 Docker 升级解压残留，9 个目录 2.7 GB）；`Claude-3p\vm_bundles\claudevm.bundle\*.zst`（rootfs.vhdx.zst 2.34 GB 等，解压后的 `.vhdx`/`initrd`/`vmlinuz` 就在同目录，纯冗余）；`%TEMP%\hdc-*.log`（DevEco/HarmonyOS 设备日志，封顶 100 MB/个，约 4 个/天）；`C:\$360Section` 1.3 GB；Trae 系安装包残留在 Temp。

**看着大但别手删**：`Roaming\npm`（含 `claude.cmd`，config.toml 里 7 个项目全指向它）、`Claude-3p` 的 `rootfs.vhdx` 10.46 GB（在用）、`Windows\Installer`、`Trae CN`/`TRAE SOLO CN` 的 `ModularData\ai-agent\`（database.db 1.47 GB，含对话历史）、`Roaming\LarkShell` 7.58 GB。

**Why:** 这些全会随使用重新长出来，跟迁移无关，但新机器装完同一批应用后会重现 —— 装机后第一次"C 盘标红"不必惊慌，先按上面三条清。

**2026-09-26 已按此清过一轮，回收 27 GB（C: 剩 16 → 43 GB）**。删掉：那个 5.02 GB 死循环文件、28 个 `*-updater`、30 个 hdc 日志、`$360Section` 1.3 GB、`claudevm.bundle\*.zst` 2.53 GB、Trae/SOLO 安装包、QoderWork、DevEco 日志 zip、crx_cache、Trae 扩展 `.trash`；另 `yarn cache clean`（6.7 GB）+ `pip cache purge`（1.43 GB）。

**唯一没清掉的**：`%TEMP%\DockerDesktop\` 2.69 GB —— owner 是 `BUILTIN\Administrators`、`Users` 只有 ReadAndExecute（Docker 安装器提权建的），非提权进程全 `Permission denied`。要清得提权：

```powershell
takeown /f "$env:LOCALAPPDATA\Temp\DockerDesktop" /r /d y
icacls "$env:LOCALAPPDATA\Temp\DockerDesktop" /grant "$env:USERNAME:(F)" /t
Remove-Item "$env:LOCALAPPDATA\Temp\DockerDesktop\*" -Recurse -Force
```

Docker Desktop 每次升级还会再生成同类目录，属**可复现的卫生问题**，不是一次性垃圾。

**How to apply:** 用户说"C 盘红了/满了"时，直接跑 `find %TEMP%/claude -type f -size +500M`（找失控输出）+ `du -csm %LOCALAPPDATA%/*updater*`（找 updater 残留），这两条命中率最高。别一上来扫全盘（`find` 全盘要 7 分钟以上）。参见 [[cc-connect-log-rotation-silent-failure]]（同类：无人管的日志无限增长）。
