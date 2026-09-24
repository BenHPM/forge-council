---
name: ps51-json-bom-node-consumers
description: PS 5.1 写 JSON 会带 UTF-8 BOM，Node 的 JSON.parse 拒绝——本机两处注册表曾积累 228 个不可解析文件；检测 BOM 必须按字节
metadata: 
  node_type: memory
  type: project
  originSessionId: 8e078fe7-5278-4220-8736-819b5dfd7419
  modified: 2026-09-17T01:49:19.879Z
---

# PS 5.1 的 UTF-8 BOM vs Node 消费者（2026-09-17 定位，v2.6 修复）

## 事实

- **PS 5.1 的 `Set-Content -Encoding UTF8` / `Out-File -Encoding UTF8` 会写入 UTF-8 BOM**（PS 7 才改为无 BOM）。`[System.IO.File]::WriteAllText($p,$s,(New-Object System.Text.UTF8Encoding($false)))` 才是无 BOM 写法。
- **Node 的 `JSON.parse` 对 BOM 直接抛错**（`Unexpected token ﻿`），Go 的 `encoding/json` 同理。所以 PowerShell 写、Node/Go 读的 JSON 文件必须无 BOM。
- 本机受害面：`~/.claude/sessions/*.json`（CLI 索引 88 个）+ `AppData\Local\Claude-3p\claude-code-sessions\**\local_*.json`（Desktop 存储 132 个）共 228 个文件由 `register-cc-sessions.ps1` 写成带 BOM，消费者解析不了 → "飞书会话在 IDE/Desktop 列表不可见或信息陈旧"。
- **检测 BOM 必须读字节**：`[System.IO.File]::ReadAllText($p, [Text.Encoding]::UTF8)` 会自动消费掉 BOM，字符串首字符拿不到 U+FEFF，基于字符串的判断永远不成立（v2.6 第一版自愈逻辑就是这么失效的）。正确做法：`ReadAllBytes` 判断前三字节 `EF BB BF`，重写时 `UTF8.GetString($bytes,3,$len-3)`。

## 同类但**无需处理**的地方

- `~/.claude/projects/**/*.jsonl`（SDK 写，无 BOM）✓
- `.cc-connect/sessions/*.json` 有 2 个带 BOM，但 cc-connect（Go）解析正常，且项目规矩是不碰活跃会话状态——不动，出现"会话失忆"再查

## 教训

写任何被其他语言消费的 JSON/配置文件前，先确认写法的 BOM 行为；只在本机被 PS 自己读的（`.circuit-breaker-*.json` 等，`ConvertFrom-Json` 容忍 BOM）无所谓。

关联 [[vscode-extension-patch-history]]（本次复查的触发场景）
