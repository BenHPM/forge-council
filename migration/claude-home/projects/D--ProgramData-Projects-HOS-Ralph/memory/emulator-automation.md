---
name: emulator-automation
description: 模拟器 CLI 自动化已验证 — verify.sh 一键脚本可用（含资源同步+单元测试+数据检查）
metadata:
  node_type: memory
  type: project
  originSessionId: 079ea1f8-4a50-4db5-9ad0-90386388ad71
  modified: 2026-07-28T08:36:46.112Z
---

## 模拟器自动化（2026-06-12 更新）

Mate 80 RS 模拟器可以通过 CLI 完全自动驱动，无需 DevEco Studio GUI。

### verify.sh 完整管线（10 步）
0. check-engine 静态分析
0.5. 资源文件同步检查（sync-resources.sh --check，有差异则自动同步）
1. 模拟器启动 + hdc 连接
1.5. 单元测试（hvigorw test）
2. 应用构建（hvigorw assembleHap）
3. hdc 安装
4. 应用启动
5. 截图捕获
5.5. 视觉审查（visual-review，多模态对比设计规格）
6. 生成报告（含数据文件检查）

### 跳过标志
`skip-check` / `skip-sync` / `skip-emu` / `skip-test` / `skip-build` / `skip-visual` / `skip-install` / `manifest` / `page:HomePage`

### manifest 模式（推荐，2026-06-13 新增）
```bash
bash scripts/verify.sh manifest           # 完整流程 + 截图后生成 manifest，跳过 review.js
bash scripts/verify.sh skip-emu manifest  # 模拟器已运行时
```
- Step 5 截图后生成 `screenshot-manifest.json`（含截图路径列表）
- Step 5.5 视觉审查由 review.js 通过 cc-switch 配置的视觉模型 API 自动处理（MaaS/Anthropic），无需 `claude --print` 外部调用
- VISUAL_RESULT = MANIFEST_READY

### sync-resources.sh 资源同步
- 用法：`bash scripts/sync-resources.sh [--check|--dry-run|--force]`
- 映射：docs/assets/icons → entry/.../media, docs/assets/splash → AppScope/.../media, docs/data → rawfile
- MD5 校验，仅同步有差异的文件

### 关键注意事项
- **bundleName 是项目特定的**（如 Idiom-V5 是 `com.morning.Idiom`），新项目需从 `AppScope/app.json5` 读取
- hdc file recv/install 路径在 Git Bash 下会被转换，必须通过 `cmd.exe //c xxx.bat` 执行
- 模拟器首次连接需要约 30 秒（hdc list targets 轮询）
- 首次安装应用需额外等待数据导入（如 Idiom-V5 的 31240 条成语）

**Why:** 远程开发时可自主验证 UI 改动，不需要用户在电脑前操作。
**How to apply:** 任何 UI 改动后自动运行 verify.sh，截图对比前后差异。
