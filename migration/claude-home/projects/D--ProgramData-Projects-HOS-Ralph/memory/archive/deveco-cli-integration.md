---
name: deveco-cli-integration
description: deveco-cli 整合到 HOS-Ralph — Level 1-6 全部完成
metadata: 
  node_type: memory
  type: project
  originSessionId: f3b1ed54-1d0a-410e-8028-b6e178fc7ec2
---

## 整合状态

devecocli v1.0.0 已全局安装（`npm i -g @deveco/deveco-cli@latest`），作为 HOS-Ralph 的首选 CLI 工具。
Level 1-6 渐进式整合全部完成。

## 架构

- **辅助模块**: `tools/deveco-cli/index.js` — 统一封装 detectCli/build/run/listDevices/log/emulator/docs/create
- **模拟器管理**: `tools/emulator-manager/index.js` — auto 模式 + 表格解析 + 生命周期管理
- **MCP 配置**: `tools/deveco-cli/setup-mcp.ps1` — 一键配置 ArkTS/C++ 语法检查
- **优先级**: hvigorw.bat 优先（编译快 2x）→ devecocli fallback（设备交互能力强）
- **职责分离**: 编译用 hvigorw.bat（快），设备交互用 devecocli（device/emulator/run）
- **环境变量控制**:
  - `RALPH_HVIGORW=<path>` — 指定 hvigorw.bat 路径
  - `RALPH_CLI=<path>` — 强制指定 CLI 路径

## Level 完成情况

| Level | 内容 | 状态 |
|-------|------|------|
| 1 | 替换构建命令 — devecocli build 优先 + hvigorw.bat fallback | ✅ |
| 2 | 替换设备交互 — devecocli run 优先 + hdc fallback | ✅ |
| 3 | 模拟器自动化 — emulator-manager auto + verify-all/integration-verify 集成 | ✅ |
| 4 | 增强脚手架 — init.ps1 先 devecocli create 再叠加配置 | ✅ |
| 5 | MCP 集成 — setup-mcp.ps1 + 文档说明 | ✅ |
| 6 | 文档检索双通道 — knowledge-search.js 增加 devecocli docs search fallback | ✅ |

## 已改造文件

| 文件 | 改造内容 |
|------|---------|
| `harness/ralph.ps1` | Build-ErrorList: devecocli build 优先 + hvigorw.bat fallback |
| `verification/integration-verify.ps1` | Check 1: devecocli build 优先 + Check 6: 模拟器自动启动 |
| `verification/verify-all.ps1` | 集成验证前自动启动模拟器 |
| `verification/lint-check.ps1` | lint 仍用 hvigorw（devecocli 无 lint 子命令） |
| `tools/visual-review/device-manager.js` | buildHap → cli.build(); installAndLaunch → cli.run() 优先 |
| `tools/doc-sync/knowledge-search.js` | 新增 searchDevecoDocs fallback（本地结果不足时补充） |
| `init.ps1` | fresh 模式先 devecocli create → 再叠加 HOS-Ralph 配置 |
| `skills/hvigor-build/skill.md` | 升级为涵盖 devecocli 全命令的参考 |
| `agents/hos-dev.md` + `hos-fixer.md` | tools 增加 devecocli，构建命令改用 devecocli build |
| `harness/orchestrator.md` | 构建验证 + 模拟器自动启动描述更新 |
| `harness/phases.json` | exit_checks 更新 |
| `README.md` | 工具链架构 + 目录结构 + 命令参考 + MCP + 模拟器更新 |
| prompts/*.md | "不要运行 hvigorw" → "不要运行构建命令" |

## 新增文件

| 文件 | 用途 |
|------|------|
| `tools/deveco-cli/index.js` | CLI 检测 + 构建设备模拟器日志文档检索 |
| `tools/deveco-cli/README.md` | API 文档 |
| `tools/deveco-cli/setup-mcp.ps1` | MCP 一键配置脚本 |
| `tools/emulator-manager/index.js` | 模拟器生命周期管理 + auto 模式 |
| `tools/emulator-manager/README.md` | 用法文档 |

## devecocli 不支持的功能

- **lint** — 仍需 hvigorw.bat lint（code-linter）
- **截图** — 仍需 hdc shell uitest dumpLayout / screenshot

**Why:** deveco-cli 是官方 CLI 封装，统一了 ohpm+hvigor+hdc+emulator，消除了硬编码路径和分散调用的问题。
**How to apply:** 所有构建/设备/模拟器操作优先通过 `tools/deveco-cli/index.js` 调用，保留 hvigorw.bat 作为 fallback。模拟器自动化通过 `tools/emulator-manager/index.js --action auto` 集成。

## 审查修复（2026-07-02）

### 已修复的 CRITICAL/HIGH 问题

| 问题 | 严重度 | 修复 |
|------|--------|------|
| operator precedence `err.stdout \|\| '' + err.stderr` | CRITICAL | 改为 `(err.stdout \|\| '') + (err.stderr \|\| '')` |
| emulator start/stop 命令注入 | HIGH | 参数引号包裹 `"${a}"` |
| devecocli build 成功检测 | HIGH | 增加 `build success` / `Build finished` 匹配 |
| emulator 无自动清理 | HIGH | 注册 exit/SIGINT/SIGTERM 回调 + `_autoStartedEmulators` 跟踪 |
| build timeout 不一致 | HIGH | 统一 300s（ralph.ps1 + integration-verify.ps1） |
| init.ps1 模板覆盖冲突 | HIGH | `$script:protectExisting` 机制 + 验证 build-profile.json5/app.json5 |
| integration-verify 无 build timeout | HIGH | 改用 Start-Process + WaitForExit(300s) |
| buildHap timeout 检测 | HIGH | 增加 TIMEDOUT/ETIMEDOUT 匹配 |
| emulator busy-wait | HIGH | 替换为轻量级 `while(Date.now() < waitUntil)` 循环 |
| knowledge-search shell 注入 | MEDIUM | query 正则过滤 `[^a-zA-Z0-9\s\-_@.]` |
| knowledge-search DEVECO_CLI 不可刷新 | MEDIUM | 改为函数级缓存 `getDevecoCli()` |
| 真机设备检测只匹配 emulator | MEDIUM | 改为检测非空非 `[Empty]` 非 `No active` |
| DEVICE_TYPES 未定义 | MEDIUM | 导出 9 种设备类型常量 |

### 待后续迭代处理（扩展性方向）

1. **init.ps1 -DeviceType 参数** — 支持 phone/tablet/wearable 等多类型项目创建
2. **phases.json device_overrides** — 按设备类型定制 exit_checks 和 prompt 变体
3. **check-engine DEVICE 规则扩展** — DEVICE-004(TV D-pad) / DEVICE-005(wearable小屏) / DEVICE-006(2in1窗口)
4. **缺失封装补全** — createEmulator/listEmulatorImages/docsCatalog/test/initMcp
5. **preferType 传递链** — 项目配置 → ralph.ps1 → emulator-manager autoStart

## 运维修复（2026-07-03）

| 问题 | 根因 | 修复 |
|------|------|------|
| spec-coverage-check.ps1 无法执行 | UTF-8 无 BOM，PS 5.1 中文乱码 | 添加 BOM (EF BB BF) |
| integration-verify.ps1 同上 | 同上 | 添加 BOM |
| SPEC 覆盖率 FAIL | 脚本无法执行 → 0% 覆盖率 | BOM 修复后 100% (35/35) |
| devecocli 构建 stderr 丢失 | 未 RedirectStandardError | 添加 stderr 捕获 + 合并输出 |
| auto-commit exit=141 | 管道信号问题（非阻塞） | 记录但不影响流程 |

**关键经验**: Windows PowerShell 5.1 要求含中文的 .ps1 文件必须有 UTF-8 BOM，否则按系统编码(GBK)解析导致脚本崩溃。所有新创建的 PS1 文件必须带 BOM。

## 构建策略集中化（2026-07-03）

### 双优先级策略

| 场景 | 优先工具 | fallback | 函数 |
|------|---------|---------|------|
| 构建 | hvigorw.bat（快 2x） | devecocli | `getBuildCli()` / `build()` |
| 设备交互 | devecocli（全功能） | hdc | `getCli()` / `run()` / `listDevices()` |
| lint | hvigorw.bat | 无 | `getBuildCli()` |

### CLI 入口点（供 PS 脚本调用）

```bash
node tools/deveco-cli/index.js detect --build --json  # 构建场景（hvigorw优先）
node tools/deveco-cli/index.js detect --json           # 通用场景（devecocli优先）
node tools/deveco-cli/index.js build --project <path>
node tools/deveco-cli/index.js device-list
```

### PowerShell 统一调用模式

ralph.ps1 / integration-verify.ps1 / lint-check.ps1 不再内联 hvigorw 路径列表：
```powershell
$cliJson = & node $devecoCli detect --build --json 2>$null | Out-String
$cliInfo = $cliJson | ConvertFrom-Json
```

内联路径列表降级为 fallback（Node.js 模块不可用时才使用）。

### 优先级统一

- 之前: ralph.ps1 用 hvigorw优先, deveco-cli/index.js 用 devecocli优先（矛盾）
- 现在: 构建= hvigorw优先, 设备交互= devecocli优先（场景区分）
