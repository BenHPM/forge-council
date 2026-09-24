---
name: idiom-v4-doc-redo
description: Idiom-V4 文档重做决策记录（2026-06-30）
metadata: 
  node_type: memory
  type: project
  originSessionId: 34621b9f-ae13-4a99-9308-2817e42b3298
---

# Idiom-V4 文档重做决策

## 决策摘要
- 文档结构：SPECS 为主（arch/ui/storage），docs/ 仅保留原型+构建脚本
- Tab 实现：标准 Tabs（BarPosition.End），不用 HdsTabs（模拟器不支持）
- 游戏范围：5 个游戏保持不变（接龙/消除/竞答/猜谜/填空）
- P2 延后：暗色模式、分享卡片、学习提醒
- emoji 猜谜：保留自动生成方案（build_emoji_quiz.ts）
- 代码：先不管，后续根据新文档决定

## 重写文件清单
- SPECS/arch.md — 架构规格（标准Tabs + Constants 7表 + 服务层API）
- SPECS/ui.md — UI规格（token体系 + 组件规格表 + 页面结构树）
- SPECS/storage.md — 存储规格（5表 + 7索引 + 21个Preferences键）
- CLAUDE.md — 项目指令（修正文档路径 + ArkTS 8条禁令 + P2标注）
- build_plan.md — 6阶段35任务 + P2延后项

## 关键修正
- 旧 CLAUDE.md 文档引用路径全错（文件名不匹配）
- 旧文档 HdsTabs 引用 → 修正为标准 Tabs
- 旧 QUIZ_TYPES id 不匹配产品规格 → 修正为 usage/sentiment/literal/object
- LEVEL_TABLE 名称/阈值需与 PRD 一致
