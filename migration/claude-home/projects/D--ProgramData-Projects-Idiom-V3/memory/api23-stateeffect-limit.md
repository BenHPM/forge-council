---
name: api23-stateeffect-limit
description: API 23 中 stateEffect 仅 Button 支持，Column/Row/Text 调用会编译报错
metadata: 
  node_type: memory
  type: feedback
  originSessionId: b1dd1723-3898-44e8-bae0-d58c1942f155
---

## API 23 stateEffect 兼容性（2026-06-12）

**现象**：`stateEffect(true)` 在 HarmonyOS 6.1.0 (API 23) 中不支持以下组件：
- `Text` → `Property 'stateEffect' does not exist on type 'TextAttribute'`
- `Column` → `Property 'stateEffect' does not exist on type 'ColumnAttribute'`
- `Row` → `Property 'stateEffect' does not exist on type 'RowAttribute'`

**正确用法**：`stateEffect(true)` 仅在 `Button` 组件上有效。

**替代方案**：
- 需要点击反馈的 `Text`/`Column`/`Row`：直接用 `.onClick()`，不需要 `stateEffect`
- 如需视觉反馈：使用 `.backgroundColor()` + `.stateStyles()` 或改用 `Button`

**发现过程**：2026-06-12 编译 hvigorw 时发现 4 处错误（MergePage.ets ×2, TabBar.ets ×1, ProfilePage.ets ×1），全部修复后 BUILD SUCCESSFUL。

**Why:** CLAUDE.md 的触控规范提到"按钮使用 stateEffect 提供按压反馈"，但只适用于 Button。对非 Button 组件误用会导致编译失败。
**How to apply:** 写 UI 代码时，`stateEffect` 只用在 `Button` 上；其他组件的点击反馈用 `.onClick()` 即可。check-engine 目前不检查此规则，需要手动注意。
