---
name: overlay-touch-interception-lesson
description: ArkUI .overlay() 挂载子组件会拦截宿主页全部触摸（即便 hitTestMode.None）——浮层必须用 Stack 子节点挂载
metadata: 
  node_type: memory
  type: project
  originSessionId: 74052338-965a-4fa4-b078-64602b361ccf
  modified: 2026-09-13T09:00:24.254Z
---

**ArkUI 陷阱（2026-09-13 双 AVD 实证）**：`.overlay(this.builder(), { align })` 挂载自定义组件浮层后，宿主页**所有** onClick 失效（行点击/按钮/图标全灭），只有系统级 tab 栏（native 渲染）还能响应——即使浮层子组件加了 `.hitTestBehavior(HitTestMode.None)` 也拦不住。

**Why:** overlay 层是独立于宿主内容树的命中测试域，None 只影响浮层自身绘制节点的命中，不恢复宿主内容的命中链（与直觉相反）。

**How to apply:**
- 浮层（渐隐 shield/角标/底部悬浮件）一律用 **Stack 子节点**挂载：根 `Stack().alignContent(Alignment.Bottom)`，内容 Column 铺满，浮层作最后子节点 + `hitTestBehavior(None)` → 兄弟节点放行点击到下层
- 实例：Idiom-V6 TabFadeShield（16198c1），4 个 Tab 页统一 Stack 包裹；首次 overlay 版在双 AVD 上全页点击死，移除 overlay 即恢复
- 排查口诀：dumpLayout 显示 clickable=true 但点击无响应 → 先怀疑浮层挂载方式，做移除实验最快定位

相关：[[tab-navigation-visual-model-lesson]] [[safe-area-anti-pattern-lesson]] [[avd-transition-verification-limits]]
