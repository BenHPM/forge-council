---
name: loop-engineering-framework
description: HOS-Ralph 的架构定位是「Loop 工程框架」—— 以循环为一等公民，工程化围绕循环构建
metadata:
  node_type: memory
  type: project
  originSessionId: 6045feb9-e2c2-480d-a8e0-17b0190770de
  modified: 2026-07-28T08:36:19.687Z
---

# Loop 工程框架

HOS-Ralph 的架构定位是 **Loop 工程框架**。

## 与 Ralph Loop / Ralph 工程的区别

- **Ralph Loop**：只有循环，没有工程化支撑。写代码→验证→修复→再验证。
- **Ralph 工程**：工具链独立存在，循环只是其中一环。
- **Loop 工程框架**：循环是一等公民，每个组件的存在理由都指向循环。

## 每个组件如何服务循环

| 组件 | 服务循环的方式 |
|------|--------------|
| check-engine (94 规则) | 循环迭代后的质量验证 |
| visual-review (cc-switch 控制模型映射) | 循环迭代后的视觉确认 |
| uitest-dump | 循环迭代后的布局审查 |
| knowledge-base | 循环 prompt 的知识注入 |
| phases.json (10 阶段) | 循环的状态机 |
| visual_review: true | 循环的视觉审查检查点（cc-switch 自动映射视觉模型，无需手动切换） |
| build_plan.md | 循环的任务消费队列 |
| init.ps1 | 创建可进入循环的项目 |
| lessons-learned.md | 循环的经验沉淀 |
| .ralph.state / -Resume | 循环的中断续做 |

## visual_review 检查点机制

cc-switch 控制模型→API 映射（opus → 编程，sonnet → 视觉）。visual_review 标记的阶段在循环中自动触发视觉审查，无需手动切换模型。

**流程**：开发模型写代码 → 循环自动触发 visual_review → review.js 通过 cc-switch 注入的环境变量调用视觉模型 API → 输出审查结果

**Why:** 参见 [[visual-review-dual-api-mode]]