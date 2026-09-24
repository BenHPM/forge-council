---
name: msys64-cmd-openwith-popup
description: 裸写 cmd 会解析到 msys64 的无扩展名脚本并弹出"如何打开"对话框，根因与规避方法
metadata:
  type: project
---

# msys64 环境下裸 `cmd` 触发 OpenWith 弹窗

本机 Claude Code 所有会话的 bash 都是 `C:\msys64\usr\bin\bash.exe`（CLAUDE_CODE_GIT_BASH_PATH 未设置，claude 自动探测到 msys64；系统 PATH 里没有 msys64）。msys2 bash 会把 `/usr/bin`（= `C:\msys64\usr\bin`）自动前置到 PATH，因此所有子进程的 PATH 第一项都是 msys64\usr\bin。

**后果**：在 PowerShell 工具/PowerShell 子进程里裸写 `cmd`（不带 .exe）时，解析到的是无扩展名的 `C:\msys64\usr\bin\cmd` 脚本（MSYS2 官方 filesystem 包文件，仅转发给 $COMSPEC）。经 ShellExecute 调用时会弹出 Windows"你要如何打开这个文件？"（OpenWith.exe）对话框，命令本身静默失败（无输出、重定向文件不生成）。

**实例**：2026-08-28 23:34 HOS-Ralph 循环（Idiom-V6 iteration 12）的 agent 在 PowerShell 工具里跑 `cmd /c "hvigorw.bat assembleHap ... > build-out.log 2>&1"`，0.7 秒后 OpenWith.exe 弹窗，build-out.log 从未生成，agent 重试 5 次都失败。用户次日早上用记事本打开以为是木马。

**规避**：
- PowerShell 里永远写 `cmd.exe`，或直接调用 .bat 全路径（PowerShell 原生支持 `& "path\x.bat" args`）
- bash 里裸 `cmd` 没问题（脚本会正确转发给 cmd.exe，但 $COMSPEC 未设置时会报 line 8 command not found）

排查弹窗类问题延续 [[scheduled-task-popup-investigation]] 的方法论：先对齐时间线（进程 CreationDate 精确到秒）再查命令内容；OpenWith.exe 的 CreationDate 可与 agent 会话 jsonl 时间戳对齐。
