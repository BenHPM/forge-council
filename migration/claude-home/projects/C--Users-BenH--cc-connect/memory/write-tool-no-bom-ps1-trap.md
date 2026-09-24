---
name: write-tool-no-bom-ps1-trap
description: Write 工具生成的 .ps1 无 BOM，PS 5.1 按 GBK 读 → 含中文的测试脚本会静默产出乱码，验证结论不可信
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 8e078fe7-5278-4220-8736-819b5dfd7419
  modified: 2026-09-19T14:52:33.127Z
---

Write 工具写出的文件**不带 UTF-8 BOM**（实测首字节即 `70 6c 61`）。而 PS 5.1 对无 BOM 的 .ps1 按 ANSI（本机 GB2312/936）解码 —— 于是临时测试脚本里的中文字面量进内存时就已经是乱码（`中文` → `涓枃`），随后无论怎么修传输层都救不回来。

**Why**：2026-09-19 修 cc-connect 飞书通知乱码时踩到。生产的 `Send-FeishuAlert` 已经改对（传 `UTF8.GetBytes`），但我用 Write 生成的验证脚本 `tmp-e2e3.ps1` 没 BOM，它自带的测试文案在内存里就坏了，发出去全乱、只有 `[cc-connect]` 这类 ASCII 幸存。据此我向用户误报"修好了"，实际是自己的验证工具坏了——**验证脚本的编码缺陷会伪装成被验证代码的缺陷**。

**How to apply**：
- 任何含中文字面量的临时 .ps1，要么先补 BOM（前置 `EF BB BF` 三字节），要么**根本不写中文字面量**：把文本存成 UTF-8 文件，用 `[System.IO.File]::ReadAllText($p, [System.Text.Encoding]::UTF8)` 读进来，或直接用 `[char]0x4E2D` 拼。
- 写"生产代码编码是否正常"的验证脚本时，**验证脚本本身必须是 ASCII-only**，否则实验变量没被隔离。
- 判定乱码根因要看**线上字节**（回环 TcpListener 抓 `Invoke-RestMethod` 实际写出的 body），不要看终端回显——终端会二次编码，恰好把问题盖住。
- 同类坑：[[ps51-json-bom-node-consumers]]（BOM 是 Node 侧的坑，这条是 PowerShell 读入侧的坑，方向相反）。
