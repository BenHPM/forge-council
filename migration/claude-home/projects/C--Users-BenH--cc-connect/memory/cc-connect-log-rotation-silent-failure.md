---
name: cc-connect-log-rotation-silent-failure
description: watchdog 日志轮转静默失效 3 个月的根因（整读+句柄写共享拒绝+假成功日志）与 v2.3 修复设计
metadata: 
  node_type: memory
  type: project
  originSessionId: 8e078fe7-5278-4220-8736-819b5dfd7419
  modified: 2026-09-11T14:02:14.789Z
---

# cc-connect 日志轮转静默失效（2026-09-11 定位，v2.3 修复）

## 根因链（三个问题叠加掩盖 3 个月）

1. **整读不可行**：`Get-Content` 读 747MB/767 万行的 cc-connect-stdout.log 实测需 513-1095 秒，而任务 `ExecutionTimeLimit=PT2M`；但任务日志显示全程 7 秒完成——说明大文件读取在任务上下文被跳过/失败，机制未完全查明
2. **写共享拒绝**：运行中的 cc-connect 由 `cmd /c ... >> log` 持有日志句柄（cmd 的 `>>` 不开放写共享），外部 `Set-Content`/`SetLength` 全部 IOException 失败——**运行中截断活跃日志不可能**
3. **假成功日志**：`$ErrorActionPreference="SilentlyContinue"` 下 Set-Content 失败静默，"INFO log rotation: ... trimmed to 500 lines" 照常打印，每 10 分钟刷一次假成功

**教训：轮转/清理逻辑必须在写回后验证结果再打成功日志；对活跃进程持有的日志文件，"读共享允许≠写共享允许"。**

## v2.3 修复设计（原 commit 8e08fee，2026-09-11 历史抹除后现为 137c33b）

- `Trim-LogTail`（start-cc-silent.psm1）：.NET 流字节级尾部保留（读共享读尾部 → SetLength(0) → 写回）
- 启动前截断钩子：cc-connect 进程 + cmd 包装都已退出后（Start-CcConnectSilent 内）截断 >10MB 的 stdout/stderr——**唯一安全截断时机**
- watchdog 0.5 步体积守护：stdout >50MB 且存在 `logs\.truncate-requested` 标记 → 重启 cc-connect（30min 冷却、触发后删标记）
- 手动触发：`New-Item C:\Users\BenH\.cc-connect\logs\.truncate-requested -Force`

## 顺带发现的同类问题

- **schtasks 输出解析依赖系统语言**：中文系统输出「状态: 正在运行」，英文正则永远不匹配 → session-watcher 每 10 分钟被误判 not found 重注册。修复用 `Get-ScheduledTask` API（枚举状态）。**以后解析 Windows 命令本地化输出前先考虑 API 替代**
- **PS 5.1 无 BOM 的 UTF-8 脚本含中文 = 语法炸弹**：GBK 解码时奇偶配对偶发吞换行/行首字符（报"意外的标记 }"且行号错位）。含中文注释的 .ps1/.psm1 必须带 UTF-8 BOM
- config `[log] level="debug"` 逐 SDK 事件写行是 stdout 膨胀主因，已改 info

## v2.4 追加：retention sweep（原 commit eb82aed，历史抹除后现为 c2b91e6）

watchdog 步骤 X2 按 LastWriteTime 判定活性清理累积产物：孤儿日志 14d、tmp-* 7d、游离 XML/cron 备份/状态残留 30d。明确不碰轮转列表内日志、sessions/*.json 活跃会话、runtime 文件。首轮清扫移除 31 个残留。用户后续问"无用的怎么判定"→ 答：以最后写入时间衡量活性，规则表在 README「累积文件保留策略」节。

关联 [[scheduled-task-popup-investigation]]（同为后台任务静默故障）、[[vscode-extension-patch-history]]
