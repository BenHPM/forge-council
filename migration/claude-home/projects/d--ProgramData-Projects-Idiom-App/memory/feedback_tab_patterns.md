---
name: feedback_tab_patterns
description: Tab 组件三个不可妥协的规则——条件渲染不用Swiper、AppStorage切Tab不用router、export组件不写占位符
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 5fac2e02-97cc-4815-a3c2-6bc3de57c0c7
---

Tab 类 App 有三个反复被违反的规则，每次违反都造成返工。

**Why:** 三个独立事故：
- Swiper 水平滑动和页面内 Scroll 垂直滑动冲突（Swiper 不是 Tab 容器）
- 首页"进入互动"按钮 `router.pushUrl` 跳转到独立页面，而非切换到互动 Tab
- 页面组件没有 export/import，Index.ets 中出现空占位符 Column

**How to apply:**
1. **不用 Swiper 做 Tab 容器**：用 `if/else if` 条件渲染，代价是无切换动画但交互可靠
2. **子页面切 Tab 用 AppStorage**：`AppStorage.set('targetTabIndex', n)`，禁止 `router.pushUrl`（创建新实例、丢失状态）
3. **Tab 页面组件必须 export**：`export struct HomePage {}`，禁止在 Index.ets 中写占位符
4. 开发 Tab 类 App 前先确定页面层级关系，再动手编码
