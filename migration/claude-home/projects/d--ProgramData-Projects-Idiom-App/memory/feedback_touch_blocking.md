---
name: stack-hittestbehavior
description: Stack中上层组件如果覆盖全屏，必须加.hitTestBehavior(HitTestMode.Transparent)
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 7af246a7-6e4d-455f-85d2-018e87c66620
---

FloatingTabBar 的容器 Column 设了 `.width('100%').height('100%')`，覆盖整个屏幕，拦截了所有触摸事件（点击和滑动）。

**Why:** Stack 中后渲染的子组件会覆盖先渲染的。如果上层组件有全屏尺寸但没有交互内容，它仍然会拦截触摸事件。

**How to apply:**
1. Stack 中的浮层/遮罩必须加 `.hitTestBehavior(HitTestMode.Transparent)`
2. 或者将浮层改为自适应尺寸（不设 width/height 100%）
3. 验收标准：点击浮层下方的按钮能正常响应
