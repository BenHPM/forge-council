---
name: tabbar-bottom-gap-fix-2026-08
description: TabBar底部空白根因与修复 — Navigation包裹截断 + uitest-dump阈值修复
metadata:
  type: feedback
  originSessionId: current
  modified: 2026-08-01T16:15:44.276Z
---

## 教训：TabBar 底部大面积空白 — 根因是 Navigation 包裹截断

### 问题
Tab 栏（练习/互动/分类/我的）和手机屏幕底部之间有大面积空白（472px ≈ 56vp），8 次迭代未修好。

### 根因链
1. **Navigation 包裹截断内容区** — V5 用 `Navigation(NavPathStack) { HdsTabs }` 结构，Navigation 在非沉浸式模式下自动避让底部导航条，将 NavBarContent 截断到 2376px（屏幕底 2848px - 472px 空白）
2. **HdsTabs 在截断的容器内无法延伸到底部** — TabBar 被限制在 NavBarContent 范围内
3. **V2 没有这个问题** — V2 的 HdsTabs 直接作为根组件（无 Navigation 包裹），Tabs 占满全屏 [0,132][1320,2848]

### 正确解法（参照 V2 Idiom-App）
- **HdsTabs 直接作为根组件**，不用 Navigation 包裹
- 子页面用 `router.pushUrl()` / `router.back()` 导航（不用 NavPathStack）
- barFloatingStyle 参数：barBottomMargin: 28, EXQUISITE, barOpacity: 0.95
- 不开沉浸式模式（setWindowLayoutFullScreen），系统自动避让状态栏
- @Component（不是 @ComponentV2），@StorageLink + @Watch 做 Tab 切换

### 修改范围
- Index.ets: 完全重写（Navigation+Stack+TabBar → HdsTabs 直接作根组件）
- EntryAbility.ets: 去掉 setWindowLayoutFullScreen + getMainWindow
- 18 个子页面: navPathStack.pushPath → router.pushUrl, navPathStack.pop → router.back
- 新增 constants/PagePath.ets: 路由常量
- 删除 components/TabBar.ets: 不再需要自定义 TabBar

### uitest-dump 检测能力修复
之前 LAYOUT-002/LAYOUT-014 的阈值设得太宽松（30% 屏高 = 854px），472px 的空白无法被检测到。
修复后阈值改为 8% 屏高（≈228px），472px 空白会触发 ERROR，189px 正常间距不触发。

### 视觉审查 prompt 增强
- layout-check.md: 新增"底部 TabBar 贴紧检查"检查项
- visual-check.md: 新增"底部 TabBar 贴紧"检查维度

**Why**: Navigation 包裹 HdsTabs 会导致内容区截断，这是之前 8 次迭代都没发现的根因
**How to apply**: HdsTabs 必须直接作为页面根组件，不要用 Navigation 包裹。子页面导航用 router.pushUrl。参见 [[idiom-v5-project]]
