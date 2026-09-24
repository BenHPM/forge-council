---
name: claude-code-2-1-241-broken-release
description: claude-code 2.1.241 win32-x64 发布包损坏（claude.exe 实为 Bun 1.4.0），已降级 2.1.238 并禁用自动更新
metadata: 
  node_type: memory
  type: project
  originSessionId: abe01073-738c-4296-80d6-2f7478ff4565
  modified: 2026-08-24T02:26:49.365Z
---

2026-08-24 上午 09:22，claude CLI 自更新把 npm 全局 @anthropic-ai/claude-code 升到 2.1.241，该版本 win32-x64 发布包损坏：`claude.exe` 实际是 Bun 1.4.0 运行时（官方 registry integrity 与镜像一致，是 Anthropic 端坏发布，非镜像问题）。结果 `claude --output-format stream-json` 报 `Script not found "stream-json"`，cc-connect spawn 的 claude 进程秒退，飞书消息全部不执行。

修复（已验证）：
1. `npm install -g @anthropic-ai/claude-code@2.1.238`（2.1.238 为已知正常版本；损坏的 2.1.241 二进制备份在 bin/claude.exe.broken-241）
2. 设置 User 级环境变量 `DISABLE_AUTOUPDATER=1`（setx，已验证 Task Scheduler 启动的进程能继承）
3. config.toml 每个 project 的 provider env 加入 `DISABLE_AUTOUPDATER = "1"`（双保险，防止计划任务进程 env 继承失败）

**Why:** 2.1.241 是损坏发布，自动更新再跑一次会再次破坏服务。
**How to apply:** 若未来发现 `claude --version` 输出 Bun 横幅（而非 `X.Y.Z (Claude Code)`），说明又中了坏发布：降级回 2.1.238 并保持 DISABLE_AUTOUPDATER。升级前先 `npm view @anthropic-ai/claude-code@<版本>` 对照 win32-x64 integrity，或直接等版本号跳过 2.1.241。

相关：[[cc-connect-session-recovery-issue]]、[[cc-connect-server-error-not-triggering-reset]]
