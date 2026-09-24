---
name: vscode-extension-patch-history
description: "Claude Code 扩展（装在 Trae）各版本更新与 watchdog 自动重打补丁的历史映射，排查\"插件又更新了\"的入口"
metadata: 
  node_type: memory
  type: project
  originSessionId: 8e078fe7-5278-4220-8736-819b5dfd7419
  modified: 2026-09-17T01:49:19.813Z
---

# VS Code/Trae 扩展补丁 — 版本更新映射史

扩展实际装在 **Trae**（`~/.trae-cn/extensions/anthropic.claude-code-*`，不是 .vscode），patch-vscode-extension.ps1 把面板类硬编码的 `includeProgrammaticSessions=!1` 改为 `!0`，使 cc-connect 的 sdk-cli 会话在 IDE 面板可见。原版文件固定为 **1x!0（CLI/引擎类）+ 1x!1（UI 面板类）**，补丁后 2x!0。watchdog 每 10 分钟检测重打。

## 版本时间线（watchdog 日志 500 行轮转，早期事件已丢失，此表为准）

| 日期 | 版本 | 事件 | 补丁方式 | 结果 |
|---|---|---|---|---|
| 2026-08-01 | 2.1.220 | 用户首次报告飞书会话在 IDE 不可见；定位到 includeProgrammaticSessions | 手动 patch | ✅ |
| 2026-08-02 | — | patch 脚本 + watchdog 集成上线（commit 501fe7c、1d7c556） | — | ⚠️ 有隐性 bug |
| 2026-08-05 | 2.1.222 | 扩展自动更新覆盖补丁，用户报告"又不见了" | watchdog **静默失败** | ❌ |
| 2026-08-06 | — | 根因：`Get-Content -Path` 对 `.trae-cn`（点开头隐藏目录）首读返回 null，脚本误判"结构已变"退出；修复为 `-LiteralPath`（commit 45512a2） | 手动修复 | ✅ |
| 2026-08-29 | 2.1.248 | 11:32 安装，11:40 自动重打（部分状态 1x!1+1x!0 → 2x!0） | **watchdog 全自动（首次验证成功）** | ✅ |
| 2026-09-01 | 2.1.252 | 16:43 安装，16:50 自动重打（延迟 6.5 分钟，一个周期内） | watchdog 全自动 | ✅ |
| 2026-09-15 | 2.1.265 | 17:50 自动重打（部分状态 1x!1+1x!0 → 2x!0） | watchdog 全自动 | ✅ |
| 2026-09-16 | 2.1.273 | 16:21 安装，16:30 自动重打；目录名带 `-win32-x64` 平台后缀 | watchdog 全自动 | ✅ |

## v2.6 复查（2026-09-17，2.1.273 更新后）

补丁机制本身健康（2 处赋值站点均为 `!0`；另 2 处是 `includeProgrammatic:this.includeProgrammaticSessions` 引用，不是补丁目标——grep 计数看到"4 处"时别误判结构变了）。复查中发现**会话同步链路**的真问题：

- **228 个注册表 JSON 带 UTF-8 BOM**（PS 5.1 `Set-Content -Encoding UTF8` 的产物），Node 侧 `JSON.parse` 拒绝 → CLI/Desktop 读不了；已改无 BOM 写入 + 自愈清理（详见 [[ps51-json-bom-node-consumers]]）
- 3 个 Desktop 会话因缺 title 属性导致整条更新失败（PSCustomObject 需 Add-Member -Force）
- 新增：补丁重打时飞书提醒重启 IDE；目录按语义版本选择（原字典序有位数陷阱）；清理 2.1.133 解压残骸

## 排查要点

- 更新后 IDE 需 reload/restart 才加载补丁后的 extension.js（磁盘上已是 2x!0 但 UI 可能还旧）
- 日志：`logs/patch-vscode-extension.log`，事件行 grep `Patched|Partial|Backup|WARN|ERROR`
- 版本目录创建时间 = 扩展安装时间（`stat -c %w`）
- `WARN No includeProgrammaticSessions found` = 上游改了代码结构（flag 改名/移位），需人工跟进；至今（2.1.252）未发生
- 扩展更新频率约每 3-7 天一次，全自动闭环，无需手动干预

关联 [[cc-connect-slash-commands]]、[[msys64-cmd-openwith-popup]]（同为 cc-connect 自动化排查）
