---
name: check-engine-false-positive-fix-2026-07
description: check-engine 12 条误报修复 + 4 项框架经验强化（规则关联/模式聚合/规则统计/WARN注入）
metadata: 
  node_type: memory
  type: project
  originSessionId: bd94c2b3-3d71-4e03-b37c-2438b119795e
---

# check-engine 误报修复 + 框架经验强化（2026-07-04）

## 误报修复（commit d52262d）

| 规则 | 问题 | 修复 |
|------|------|------|
| DATA-002 | 小数组 ForEach `break` 无效 bug | `isSmallArray` 标志 + `continue` |
| ARCH-009 | `!!` 布尔转换被误报为非空断言 | 改为检测 `x!`/`x!.prop`，排除 `!!` |
| ARCH-005 | `getContext(this)` 被误报 | 排除参数传递/typeof/比较/return this |
| STRUCT-004 | 图片轮播 Swiper 被误报 | 检测 Swiper 内有 Image 则跳过 |
| SEC-004 | `fs` 未 import 运行时崩溃 | 添加 `require('fs')` |
| SEC-005 | @StorageProp 有默认值保护被误报 | 改为只检查 @StorageLink |
| COLOR-001 | #000/#fff 变体和注释中 hex 误报 | 扩展排除规则 |
| DATA-009 | color/title/name/type 太泛 | 精简关键词 + 写操作验证 |
| INTERACT-002 | 祖先 animation 扫描范围过大 | 40→20 行 + @Component 边界 |
| PERF-001 | ForEach UI 组件和命令式循环未区分 | 分离检测逻辑 |
| COMPAT-007 | @Observed→V2 迁移建议太激进 | WARN→INFO |
| RES-003 | 设计参考注释流程性检查噪音 | WARN→INFO |

## 框架经验强化（commit e0f1909）

1. **约束清单↔规则 ID 关联** — PROMPT-feature.md C1-C14 标注对应 check-engine 规则
2. **fix_errors.md 模式聚合** — ralph.ps1 统计同类规则≥3次时提示 replace_all 批量修复
3. **规则触发统计** — engine.js byRule + reporter.md 规则命中率表格
4. **polish 阶段 WARN 注入** — polish/polish-review/integration 注入可选修复的 WARN 级违规

## 待推进

- lessons-learned 管道自动触发 ✅ 已写入 PROMPT-polish.md（polish 结束时运行 lessons-to-rules.js，auto-generated 规则追加到 hos-check.config.json）
- spec-rule-generator 误报问题（默认禁用，需用真实项目校验）
- KNOWN_RULE_MAP 仅 8/84 条 ✅ 已改为自动加载 defaults.json，覆盖全部 89 条规则

**Why:** 误报是 ralph.ps1 loop 效率的最大敌人——每次误报都消耗一轮迭代
**How to apply:** 每次项目结束后审查规则触发统计(byRule)，识别死规则和高噪音规则，持续迭代
