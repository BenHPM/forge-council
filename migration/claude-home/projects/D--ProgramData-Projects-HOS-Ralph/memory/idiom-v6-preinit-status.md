---
name: idiom-v6-preinit-status
description: Idiom-V6 启动前状态（2026-08-27 更新）：框架已就绪（步骤 7-8 完成，Gates 1-4 全过，16 缺口全修），视觉后端已恢复实测可用；仅剩用户人工审查 4 项（PRD/原型/图标/包名）后 init.ps1；Idiom-V3 在 rawfile 铺入前勿删
metadata: 
  node_type: memory
  type: project
  originSessionId: 48af1f07-66b6-4afa-a93c-5e23abc94446
  modified: 2026-08-27T10:05:33.813Z
---

Idiom-V6 正式 App 启动序列（用户已批准执行，2026-08-27）：

**框架就绪（2026-08-27 确认）**：步骤 7-8 完成无误（见 [[step7-8-drill-qualification-2026-08]]），
B/C/D+步骤7-8 共 16 缺口全修，中断恢复 4 场景全过，启动资格 Gates 1-4 全过。
**视觉后端已恢复**（2026-08-27 实测 cc-switch sonnet-4-5 正常识图，此前 403 状态解除），
正式迭代视觉门禁可用。

**已完成**：离线数据从 Idiom-V3/docs/data/ 迁移至 V6/docs/data/ 并全量校验通过
（31,240 条成语，JSON↔DB 集合零差异，核心字段 ≥99% 完整，语录池 short≈10k/full≈11k
充足）。报告：`Idiom-V6/docs/DATA-VERIFICATION.md`；构建脚本（build_quotes/build_emoji_quiz）
随迁至 docs/data/，设计输入在 entry rawfile（init 后才可运行，属预期）。

**等用户人工审查**（ASSET-INVENTORY §四清单）-- 唯一剩余前置：
1. PRD 通读确认 D1-D9 裁定（重点 D2 竞答题型=V4 恰当用法系 / D4 练习10题挑战无限 / D8 无排行榜）
2. 浏览器过 assets/prototype/prototype.html（视觉事实源，visual-review 对比基准）
3. assets/icons/ 图标确认（app=V3 版 / Tab=V5 版）
4. 包名 com.morning.idiom 点头

**审查通过后**：`init.ps1 -ProjectName "Idiom-V6" -BundleName "com.morning.idiom"`
-> 铺 icons/prototype/data（此时 rawfile 才有 idioms.json，之后可跑构建脚本）
-> PROMPT.md 定稿（用户手动编辑区）-> 首迭代。

**首迭代 3 个观察项**（不阻塞）：视觉判定质量校准（自比对有观点型误报，见
[[visual-review-model-bias]]）、planning 阶段首次真实运行（近期演练均用预制计划）、
真机部署复验（如有真机；模拟器已验证 force-stop 前置修复）。

**纪律**：Idiom-V3 是数据唯一源，V6 rawfile 铺入完成前勿删；沙箱（Ralph-* 5 项）
用户自行删除已批准。REQUIREMENTS-REVIEW D1-D8 表格待用户确认 PRD 后回填同步。
相关：[[step7-8-drill-qualification-2026-08]] [[visual-review-toolchain-status]]
