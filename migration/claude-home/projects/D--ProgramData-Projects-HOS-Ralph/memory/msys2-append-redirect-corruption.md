---
name: msys2-append-redirect-corruption
description: MSYS2 bash 的 >> 会偏移 0 字节覆写文件（状态文件禁用 shell 追加）——正文已迁入框架 skill，本文仅作指针
metadata: 
  node_type: memory
  type: feedback
  originSessionId: b61660c9-ad3b-4aae-a8b0-974676e5b488
  modified: 2026-09-17T04:03:12.822Z
---

**本机 shell 陷阱的唯一事实源已迁入框架仓库**（2026-09-17，防双源漂移）：

`<框架根>/skills/hvigor-build/skill.md` → 节「本机 shell 陷阱（踩过，会毁文件/静默改参数）」。
该 skill 由 `init.ps1` 整体复制进每个项目的 `.claude/skills/`，是**唯一随项目走的代理可见通道**。

内容：MSYS2 `>>` 追加曾把 4039 字节 heredoc 写到文件偏移 0（未截断、尾部完好）、
状态文件一律用 node `appendFileSync`/Write 工具、以及"字节级重建"的恢复手法。

**Why:** 循环状态文件（build_plan/phase_state/state.json）是引擎的唯一事实源，损坏即假推进/丢历史。

**How to apply:** 需要细节时读上面那个 skill 文件，不要凭本文的记忆版本操作——本文刻意不再复述内容，
以免与 skill 分叉。相关：[[msys2-cmd-shadowing]] [[hdc-gitbash-path-traps]] [[hvigorw-bash-bug]]
