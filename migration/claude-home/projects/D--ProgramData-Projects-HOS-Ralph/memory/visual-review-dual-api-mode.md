---
name: visual-review-dual-api-mode
description: 视觉审查架构 — cc-switch 控制模型→API 映射（opus 编程 / sonnet 视觉），非固定 MaaS API
metadata: 
  node_type: memory
  type: project
  originSessionId: 2d4460fd-222b-4ccc-93ca-8b1b87b1f77a
  modified: 2026-07-28T08:05:28.287Z
---

# 视觉审查：cc-switch 控制的模型映射（当前架构）

## 核心架构

**视觉审查由 cc-switch 控制模型→API 映射**，不是固定 MaaS API：
- **opus 角色 → 编程模型**（代码生成、check-engine 修复）
- **sonnet 角色 → 视觉模型**（视觉审查、截图对比）
- 视觉模型在项目配置时定义，cc-switch 切换模型 API **不影响自动化流程**
- review.js 读取环境变量（MAAS_API_URL / MAAS_API_KEY / MAAS_MODEL 或 ANTHROPIC_*），**不硬编码模型 ID**
- 多后端支持：`--backend maas`（默认）/ `anthropic` / `claude-code`

## 无视觉能力时的处理

- review.js 启动时做 **probe 视觉能力探测**
- 探测失败 → **明确 ABORT** + 告知用户，不执行无用操作
- 可设 `VISUAL_REVIEW_SKIP_PROBE=1` 跳过探测（风险自担）

## 环境变量映射

| 后端 | 环境变量 | 说明 |
|------|---------|------|
| maas | MAAS_API_URL / MAAS_API_KEY / MAAS_MODEL | 默认后端 |
| anthropic | ANTHROPIC_API_KEY / ANTHROPIC_MODEL | 备用后端 |

**Why:** cc-switch 是唯一知道"哪个模型映射到哪个 API"的层，视觉审查工具不硬编码模型 ID 才能保持灵活性。opus/sonnet 角色分离让编程和视觉任务独立运行，零人工切换。
**How to apply:** 运行视觉审查前确保 cc-switch 已配置当前角色的环境变量。参见 [[visual-review-toolchain-status]]
