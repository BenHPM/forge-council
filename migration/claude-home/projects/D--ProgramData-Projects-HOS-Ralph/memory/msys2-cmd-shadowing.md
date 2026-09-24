---
name: msys2-cmd-shadowing
description: 本机 MSYS2 使 C:\msys64\usr\bin 居 PATH 首位、裸 cmd 被 shim 截胡——规则已迁入框架 skill，本文仅作指针
metadata: 
  node_type: memory
  type: user
  originSessionId: a4b2318b-849b-4df4-9b96-f39239c25d48
  modified: 2026-09-17T04:03:16.901Z
---

**唯一事实源已迁入框架仓库**（2026-09-17，防双源漂移）：

`<框架根>/skills/hvigor-build/skill.md` → 节「Windows 命令解析（本机陷阱，必须遵守）」，
并已落到框架仓 `CLAUDE.md`、`templates/new-app/CLAUDE.md.template`（`_injectClaudeMdGuard` 全迭代覆盖）
与 Idiom-V6 现场（首个落地 commit `564e71e`）。

规则：本机 `C:\msys64\usr\bin` 居 PATH 首位（MSYS2 filesystem 包的转发 shim 会截胡裸 `cmd`），
PowerShell 语境一律写 `cmd.exe`（带扩展名），调 `.bat` 用全路径直呼、不套 `cmd /c`；
Claude 会话的 bash 就是这层 MSYS2 bash。

**Why:** 裸 `cmd` 命中的不是 System32 的 cmd.exe，语义有差异——静默走错解释器比报错更难查。

**How to apply:** 需要细节读上面那个 skill，本文刻意不复述以免分叉。相关：[[msys2-append-redirect-corruption]] [[hvigorw-bash-bug]]
