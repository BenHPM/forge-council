---
name: arkui-layout-spacing-pattern
description: ArkUI width(100%)+margin 溢出问题 — 父 Column padding 替代子 margin 方案
metadata: 
  node_type: memory
  type: feedback
  originSessionId: dd7377c9-88e8-432e-9d6f-672c14cb9468
---

**问题**：ArkUI 中子组件同时设置 `width('100%')` + `margin({ left/right })` 会导致组件溢出父容器，margin 被裁剪，内容贴边。

**根因**：`width('100%')` 基于父容器内容区计算宽度，margin 在此基础上额外增加，总宽度超出父容器。

**正确方案**：在父 Column 上统一用 `padding({ left/right })` 控制水平间距，子组件只设 `width('100%')` 不再单独设 left/right margin。

```typescript
// ✅ 正确
Column() {
  CardA().width('100%').margin({ top: 8 })    // 只有 top margin
  CardB().width('100%').margin({ top: 12 })
}
.width('100%')
.padding({ left: 16, right: 16 })             // 父容器统一水平间距

// ❌ 错误（margin 被裁剪）
Column() {
  CardA().width('100%').margin({ left: 16, right: 16, top: 8 })
}
.width('100%')
```

**涉及文件**：HomePage.ets, InteractivePage.ets, CategoryPage.ets（2026-06-14 修复）

**Why:** 首页/互动页所有卡片贴边，用户反馈基础间距错误。
**How to apply:** 新页面开发时，始终在最外层 Column 设置水平 padding，子组件不要设 left/right margin。参考 [[emoji-to-symbolglyph-migration]]。
