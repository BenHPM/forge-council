---
name: framework-experience-review-2026-07
description: Idiom-V5 全周期开发后的 HOS-Ralph 框架经验审查——9 项修复 + 审计发现 + 迭代进展
metadata:
  node_type: memory
  type: project
  originSessionId: 326983f3-5aab-4c8b-a21a-55478d9f4d64
---

# HOS-Ralph 框架经验审查（2026-07-03）

## 审查背景

Idiom-V5 完成了 P0-P4 全周期开发，P0/P1 在 DevEcoCLI 集成前用 ralph.ps1 loop，P2+ 逐步转向透明开发模式。这为框架提供了两种自动化方式的实战对比。

## 已修复的 9 项（commit 44e950a）

1. PROMPT-compile.md standalone this 修复提示错误
2. PROMPT-feature.md C10→C14 约束清单扩展
3. ANIM-005 springMotion/spring 参数范围区分
4. ARCH-011 fixHint 与 ARCH-003 矛盾（as const）
5. ARCH-005 fixHint 补充 AppStorage context 模式
6. defaults.json fontScale 扩展 + DATA-005 排除
7. ralph.ps1 Build-ErrorList $header/$guide 未定义 bug
8. phases.json max_iterations 校准
9. init.ps1 spec-rule-generator 默认禁用

## 第二轮迭代（commit bc96432 + 3712a62）

### 高优 ✅
- **透明模式文档**: orchestrator.md 补充双模式开发指南 ✅
- **ARCH-013**: import 必须在文件顶部（修复 TDZ bug）✅
- **ARCH-014**: ArkTS 禁止索引签名 [key: string]/Record<> ✅（来自 PITFALL #28）
- **ARCH-015**: ArkTS 禁止数组/对象解构 ✅（来自 PITFALL #29）
- **DATA-010**: RDB delete 必须用 RdbPredicates ✅（来自 PITFALL #31）
- **构建策略集中化**: detectBuildCli() + CLI入口点 + PS脚本统一调用 ✅
- **behavioral-spec 模板陷阱**: spec-coverage-check.ps1 排除 .template. 文件 ✅
- **agent 构建矛盾**: hos-dev.md/PROMPT-polish.md 明确 Loop 模式不自行构建 ✅

### 中优 ✅
- **check-engine 回归测试**: test.js 14 条规则全覆盖 ✅
- **ANIM-005**: 修复 stiffness/damping 变量未定义 bug ✅
- **PERF-001**: 修复 ForEach 未被识别为循环的 bug ✅

### 中优 ✅
- **lessons→rules 传导管道**: lessons-to-rules.js 解析行内/多行格式，37/37 转换 ✅
- **dark float.json 对称检查**: RES-004 规则 ✅
- **agent prompts 遗漏**: hos-dev.md/PROMPT-polish.md 已修 ✅

### 低优 🔵 需实战验证
- **devecocli 缺失 API**: signtool/test/install/clean 未封装
- **Review Gate 自动化**: API 服务端限制，非框架能解决
- **Phase entry_checks 未执行**: 需跑完整 P0→P4 验证

## 已提取的新规则（from lessons-learned）

| # | PITFALL | 规则 | 状态 |
|---|---------|------|------|
| 22 | dark/float.json 缺失暗色 token | RES-004 | ✅ 已做 |
| 28 | 索引签名 [key: string] | ARCH-014 | ✅ 已做 |
| 29 | 数组/对象解构 | ARCH-015 | ✅ 已做 |
| 31 | RDB delete 用 SQL 字符串 | DATA-010 | ✅ 已做 |
| 32 | main_pages.json 页面需 @Entry | DATA-011 | ✅ 已做 |
| 33 | sys.symbol 不用 _fill 后缀 | COMPAT-008 | ✅ 已做 |
| 34 | Promise.all 返回类型 | ARCH-016 | ✅ 已做 |

规则总数: 76 → 84

## 关键洞察

**构建策略双优先级**：
- 构建= hvigorw.bat 优先（快 2x）
- 设备交互= devecocli 优先（全功能 CLI）
- 统一入口：`node tools/deveco-cli/index.js detect --build --json`

**Why:** 开发经验必须持续回流到框架，否则每个项目重复踩坑
**How to apply:** 每个项目结束后运行框架审查，按 P0→P3 优先级修复。参见 [[deveco-cli-integration]] [[transparent-dev-mode]]
