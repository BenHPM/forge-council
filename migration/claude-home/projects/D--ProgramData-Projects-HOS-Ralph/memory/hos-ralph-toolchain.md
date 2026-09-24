---
name: hos-ralph-toolchain
description: HOS-Ralph 工程化工具链架构——check-engine、visual-review、uitest-framework
metadata: 
  node_type: memory
  type: project
  originSessionId: c871537f-9af1-4032-9e14-cb73d0ebcade
  modified: 2026-09-17T14:22:59.633Z
---

HOS-Ralph（`d:\ProgramData\Projects\HOS-Ralph`）已完成四层工程化工具链建设：

> **当前状态注记（2026-09-14，计数另见下）**：规则数以 `tools/check-engine/rule-manifest.generated.json` 为单一事实源（**勿在本文件记数字**，2026-09-17 已到 108 条：新增 INTERACT-007 navigation-transparent-hit-test-leak（1.0.36 展示卡乱跳转实锤）与 SPEC-RULE-STALE（页面规则与 SPECS/ui.md 不一致 = 生成物陈旧））；新增 **`tools/ui-tour/`**（P0：声明式全页面走查，hdc spawnSync argv 数组 + hilog 页面真伪 + 主窗口过滤 + scrollToBottom 前置 + AVD 掉线自恢复，发布回归 7 仪器坑全部代码化，见 [[regression-tour-instrument-gaps]]）与 **`tools/watchdog/`**（P2-2：模拟器常驻看门狗——在线+探活巡检、失联自动拉起、指数退避+1 小时熔断状态持久化、事件 JSONL+通知钩子；实弹含杀 AVD 真实恢复闭环）。ui-tour 已升级至坑 #11-14（hilog 时间戳下限过滤替代文本尾差分 + waitPage(none) 负断言 + hilogMark + wakeScreen 锁屏守卫 + pidof 就绪轮询 + dump 空壳校验 + 分辨率自适应 swipe + --device/--outDir 覆盖）；`idiom-fallthrough-probe.json`（24 步正/负双向自证）为 Navigation 命中模式改造的常驻回归探针。

## 工具链架构

### Layer 1: Check Engine（`tools/check-engine/`）
- ArkTS 静态分析规则（`rule-manifest.generated.json` 为唯一事实源，勿手写计数），Node.js 零依赖
- 双格式输出：`verification-reports/check-engine.json` + `.md`
- CLI: `node tools/check-engine/index.js --project <path>`
- 退出码：0 = PASS, 1 = FAIL（pre-commit hook 依赖此机制拦截违规提交）

### Layer 2: Visual Review（`tools/visual-review/`）
- **uitest-dump.js**：`hdc shell uitest dumpLayout` 纯文本结构审查（不依赖多模态）
- **screenshot.js**：hdc 截图（正确的 snapshot_display 发现流程）
- **page-crawler.js**：遍历页面/Tab 逐页截图
- **review.js**：多模态视觉对比，支持 `--backend claude-code` 或 `--backend anthropic`
- **⚠️ review.js 的 `claude --print` 外部调用路径已废弃**（Windows 上 ETIMEDOUT 不兼容）

### 视觉审查方案（2026-06-13 更新）

**新方案：manifest + Agent(model:"haiku")**
```bash
# Step 1: verify.sh manifest 模式截图
bash scripts/verify.sh manifest
# → 生成 screenshot-manifest.json + 截图

# Step 2: 在 Claude Code 会话中，读取 manifest 后用 Agent 审查
Agent(model: "haiku") → 读取截图 → 产出 visual-review.json
```

**为什么废弃 `claude --print` 外部调用**：
- Windows 上 `execSync('claude --print --model haiku')` 始终 ETIMEDOUT
- 子进程认证问题（非交互模式无法复用当前会话的认证）
- review.js 修复了 3 个 bug：PASS/FAIL 逻辑假阳性、Windows sleep 不兼容、超时不足

### Layer 3: UiTest Framework（`tools/uitest-framework/`）
- PageObject/TestCase/Screenshot/TestSuite 四个 .ets 模板
- init.ps1 自动复制、重命名、替换占位符和 import 路径

### 集成
- `verify-all.ps1`：check-engine 作为 step 0（非 skeleton 阶段）+ **crash marker 检测**（.ce-crash/.vr-parse-error/.ud-parse-error 不再静默 PASS）
- `integration-verify.ps1`：Check 7 分 7a（dumpLayout）+ 7b（multimodal，自动选后端）+ **Check 6.5 baseline-compare 自动集成** + **SKIP→ERROR 语义修正**
- `phases.json`：feature 和 polish 阶段都已添加 verification_script
- `init.ps1`：自动脚手架 hos-check.config.json + visual-review.config.json + UiTest 模板
- `CLAUDE.md.template`：新增验证工具链说明

### 2026-07-02 管道修复（3 卡点 + 5 摩擦）

**卡点修复**：
1. **Visual-Review 字段名映射**：review.js 输出 `description/fixSuggestion`，Read-VisualReviewIssues 现有 fallback 到 `message/fixHint`，修复了整个 visual-review→fix 循环断裂
2. **Crash markers 消费**：verify-all.ps1 + integration-verify.ps1 现在检测 .ce-crash/.vr-parse-error/.ud-parse-error，报 ERROR 而非静默 PASS
3. **Dedup 实际过滤**：新增 `Apply-Dedup` 函数，按 concern-registry dedupStrategy 实际移除重复 issues（不再仅注释）

**摩擦修复**：
4. **SKIP→ERROR 语义**：integration-verify 中 hvigorw 缺失/设备准备失败/device-manager.js 缺失/uitest-dump 无设备 → ERROR（不再 SKIP）
5. **Baseline-compare 自动集成**：Check 6.5 在设备交互后、视觉审查前自动调用 baseline-compare.js
6. **结构化上下文提取**：从"最后 800 字符"改为提取决策行（fixed/changed/implemented 等）+ fallback 200 字符
7. **Requirement-sync 每迭代运行**：从循环前移到循环内，60s 节流避免不必要 I/O
8. **Knowledge-search.js 集成**：优先用语义搜索，旧关键词匹配作为 fallback

## 模型映射
- mimo-2.5-pro → Claude Code 的 opus/sonnet（强推理，无多模态，用于代码生成）
- mimo-2.5 → Claude Code 的 haiku（弱推理，有多模态，用于视觉审查）

**Why:** Ralph 能写代码但不能看结果，需要工程化工具链弥补感知盲区。
**How to apply:** 每次迭代结束后自动运行 check-engine，结果注入 ralph.ps1 prompt 形成闭环修正。
