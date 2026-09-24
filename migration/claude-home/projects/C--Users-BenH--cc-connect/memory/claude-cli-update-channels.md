---
name: claude-cli-update-channels
description: Claude Code CLI 的 4 种升级渠道（自更新/cc-switch/扩展/watchdog）及各自影响范围
metadata: 
  node_type: memory
  type: project
  originSessionId: abe01073-738c-4296-80d6-2f7478ff4565
  modified: 2026-08-24T02:43:39.855Z
---

Claude Code 有 4 个互相独立的"升级/维护"渠道，别混淆（2026-08-24 排查 2.1.241 坏发布时厘清）：

1. **CLI 内置自更新**（唯一会自动升级 npm 全局 CLI 的渠道）：
   - claude.exe 会话启动时检查最新版（节流），发现新版直接 `npm install -g @anthropic-ai/claude-code@latest`，无人工确认
   - 状态记录在 `~/.claude/.last-update-result.json`（含 version_from/version_to/path=npm-global）
   - **完全受 `DISABLE_AUTOUPDATER=1` 控制**（已设置）。2026-08-24 09:22 就是它把 2.1.238 升到坏发布 2.1.241 的
2. **cc-switch 桌面应用提示**：检测到 CLI 新版本会 UI 提示，需用户手动点击才执行（cc-switch 日志无自动更新动作）。只影响 npm 全局 CLI
3. **Trae (VSCode) 扩展升级**：扩展市场更新 → 只替换扩展自带的 `resources/native-binary/claude.exe`（当前 2.1.240），**不碰 npm 全局 CLI**（扩展代码无 npm install claude-code 逻辑）。因此扩展升级不影响 cc-connect（cc-connect 用 npm 全局 CLI，见 config.toml 每项目 `bin`）。扩展升级后 watchdog 会重新打补丁（patch-vscode-extension.ps1）
4. **watchdog.ps1**：每 10 分钟跑，**从不升级 CLI**。只做进程保活、杀卡死 claude、会话清理、sync-sessions、register-sessions、给扩展 extension.js 打补丁

**Why:** 排查"飞书任务不执行"时先看 `.last-update-result.json`，能立刻判断是否是自更新装了坏版本。
**How to apply:** 手动升级（cc-switch 或 npm）前先 `npm view @anthropic-ai/claude-code@<版本>`，装完 `claude --version` 必须输出 `X.Y.Z (Claude Code)` 而非 Bun 横幅。

**补充：扩展 CLI 与全局 CLI 是"同一个大脑、两份安装"**（2026-08-24 概念澄清）：
- 两者都是 SDK 模式驱动同一个 claude 程序（`--output-format/input-format stream-json`），只是"驾驶员"不同：cc-connect 是 Go 守护进程（飞书↔claude），扩展是 IDE 面板（你的输入↔claude）
- **记忆不按"哪个 CLI"区分，按"工作目录"区分**：`~/.claude/projects/<目录编码>/` 存记忆/会话/子代理数据，谁启动都一样
  - cc-connect 每项目 `work_dir`（如 `D:/ProgramData/Projects/Quant`）↔ 扩展打开同一文件夹 → 共享同一份记忆
  - 例：本会话（扩展启动，cwd=cc-connect 仓库）能看到 cc-connect 项目记忆，因为目录相同
- 真正差异：①工作目录不同→记忆桶不同；②cc-connect 额外维护自己的 sessions/ 层（含 agent_session_id 关联），靠 register-cc-sessions.ps1 同步给扩展可见；③权限模式不同（cc-connect 用 bypassPermissions 无人确认，扩展 acceptEdits 弹 IDE 确认）
- **为何要两份安装**：解耦容错——扩展升级/损坏不影响无头服务，npm CLI 坏了（如今天）也不影响扩展。更新节奏独立

相关：[[claude-code-2.1.241-broken-release]]
