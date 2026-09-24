---
name: low-priority-tasks-completed
description: 低优项已处理 + Review Gate 重定义为 visual_review + cc-switch 引用清除
metadata: 
  node_type: memory
  type: project
  originSessionId: 35e601ec-0957-4498-9446-bf433b080d37
---

# 低优待验证项 + 架构对齐（2026-07-06）

## 1. devecocli 缺失 API — ✅ 已补全

新增 5 个函数 + CLI 入口：createEmulator, listEmulatorImages, docsCatalog, installApp, uninstallApp

## 2. Review Gate 自动化 — ✅ 已验证完成

MaaS API 直接调用替代了旧 cc-switch 双 API 模式，零人工切换。

## 3. Phase entry_checks — ✅ 已实现

ralph.ps1 循环开头添加 entry_checks 验证逻辑，phases.json 中 skeleton-review/compile-review/feature-review 添加了 entry_checks。

## 4. Review Gate → visual_review 重定义 — ✅ 已完成

核心概念重命名，消除"半迁移"状态：

| 旧概念 | 新概念 | 语义变化 |
|--------|--------|----------|
| `review_gate: true` | `visual_review: true` | 从"暂停点"变为"视觉审查检查点" |
| `-ReviewGate` 参数 | `-VisualReview` 参数 | 从"门控暂停"变为"标记检查" |
| `Read-Host` 暂停 | 信息性 banner | 不再阻断自动化流程 |
| "循环暂停点" | "视觉审查检查点" | 不再暗示需要人工干预 |

## 5. cc-switch 引用清除 — ✅ 已完成

所有文件中的 cc-switch 引用已清理（仅 orchestrator.md 历史对比段保留一处）

## 6. MaaS API key 安全修复 — ✅ 已完成

review.js 中 3 处硬编码 key 全部移除，改为必须设置 MAAS_API_KEY 环境变量

**Why:** 项目从 cc-switch 双 API 模式迁移到 MaaS API 只做了一半，文档/概念/代码存在大量不一致
**How to apply:** 新项目直接走完整流程，visual_review 标记阶段自动运行视觉审查，零人工干预。参见 [[deveco-cli-integration]] [[visual-review-toolchain-status]]
