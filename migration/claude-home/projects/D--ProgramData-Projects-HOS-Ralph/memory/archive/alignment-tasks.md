---
name: alignment-tasks-2026-06
description: 2026-06-29 完整性审查后的对齐任务清单，支持中断续做
metadata: 
  node_type: memory
  type: project
  originSessionId: cb47419b-3057-4cff-834c-84f48a3f5f55
---

# HOS-Ralph 对齐任务清单

> 审查日期: 2026-06-29 | 状态标记: ✅ 完成 / 🔵 进行中 / ⬜ 待做

## P0 — 直接影响工具链可靠性

- [x] **T1: 补全 12 个空壳配方** — ✅ 2026-06-29 全部补全（ActionSheet, AlertDialog, bindSheet, bindPopup, CalendarPicker, DatePicker, Gesture, Marquee, NavRouter, Stepper, TabBar, Video）
- [x] **T2: 实现 DATA-009 规则** — ✅ 已存在！审查报告有误，三处均已到位（data-rules.js:354-394, defaults.json:116, concern-registry.json:76）
- [x] **T3: 更新 CLAUDE.md.template 规则数** — ✅ 27→76 已更新

## P1 — 数据一致性

- [x] **T4: 解决 faq/ 目录缺失** — ✅ SYNC-LOG 记录有误，sync.js 注释"FAQ SPA 渲染无法抓取"，已修正 SYNC-LOG
- [x] **T5: 对齐 Agent 输出格式** — ✅ hos-fixer.md 补充 JSON+LOOP_COMPLETE 双格式说明
- [x] **T6: phases.json 添加 planning 阶段** — ✅ 新增 planning 阶段 + PROMPT-planning.md
- [x] **T7: README.md 补列 hos-visual-fixer.md** — ✅ 同时更新规则数 75→76、阶段描述、质量维度

## P2 — 清理

- [x] **T8: uitest-framework README 与 init.ps1 矛盾** — ✅ README 改为"自动初始化（推荐）"优先，手动复制降级为备选；修正 import 路径
- [x] **T9: 删除冗余 concern-map.json** — ✅ 已删除，代码 fallback 路径保留
- [x] **T10: 优化计划任务状态同步** — ✅ B2-6/B2-7/C1-1/C1-4 标记 [x]，变更记录追加 2026-06-29

## 完成记录

- 2026-06-29: T3 ✅ CLAUDE.md.template 规则数 27→76
- 2026-06-29: T2 ✅ DATA-009 已存在（审查报告有误）
- 2026-06-29: T1 ✅ 12 个空壳配方全部补全（从 code-samples 提取实际代码）
- 2026-06-29: T4 ✅ SYNC-LOG faq 记录修正
- 2026-06-29: T5 ✅ hos-fixer.md 输出格式对齐
- 2026-06-29: T6 ✅ phases.json + PROMPT-planning.md
- 2026-06-29: T7 ✅ README.md 更新
- 2026-06-29: T8 ✅ uitest-framework README 修正
- 2026-06-29: T9 ✅ concern-map.json 删除
- 2026-06-29: T10 ✅ 优化计划任务状态同步
