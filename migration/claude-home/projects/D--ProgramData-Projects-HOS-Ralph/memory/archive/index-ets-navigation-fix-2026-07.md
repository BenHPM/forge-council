---
name: index-ets-navigation-fix-2026-07
description: Index.ets 导航架构3缺陷修复记录 — expandSafeArea缺少TOP + barOverlap切换
metadata:
  type: project
  originSessionId: current
---

# Index.ets 导航架构3缺陷修复 (2026-07-14)

**项目**: D:\ProgramData\Projects\Idiom-V5
**文件**: entry/src/main/ets/pages/Index.ets
**Commit**: d5e7599

## 三个缺陷及修复

### 缺陷1: expandSafeArea 缺少 SafeAreaEdge.TOP
- **问题**: 4个TabContent + 外层Column容器，expandSafeArea 只配置了 BOTTOM，缺少 TOP
- **影响**: 内容区域延伸到顶部安全区，但非安全区内容未正确扩展
- **修复**: `.expandSafeArea([SafeAreaType.SYSTEM], [SafeAreaEdge.BOTTOM])` → `[SafeAreaEdge.TOP, SafeAreaEdge.BOTTOM]`
- **修改位置**: 5处（Home/Interactive/Category/Profile 4个TabContent + 外层Column）

### 缺陷2: barOverlap: false → true
- **问题**: Tabs组件设置 `barOverlap(false)`，TabBar不悬浮在内容之上
- **影响**: TabBar与内容并列而非叠加，无法实现沉浸式毛玻璃效果
- **修复**: `barOverlap(false)` → `barOverlap(true)`
- **位置**: Tabs组件链式调用

### 缺陷3: 外层Column容器expandSafeArea缺少TOP
- **问题**: StandardTabsContent的Column容器expandSafeArea同样缺少TOP
- **影响**: 与缺陷1相同，容器未正确延伸到顶部安全区
- **修复**: 与缺陷1一致，补齐TOP

## 验证结果
- BUILD SUCCESSFUL ✅
- check-engine: 0 ERROR / 34 WARN / 12 INFO ✅

## 经验教训
- 导航架构的三层结构（Navigation + Tabs + Column）各自都需要独立的 expandSafeArea 配置
- barOverlap 是沉浸式TabBar的核心开关，配合 barBackgroundBlurStyle 实现毛玻璃效果
- 默认值检查很重要：expandSafeArea 默认只扩展指定边，必须显式列出所有需要的边

**Why**: 三个导航架构缺陷导致TabBar悬浮效果和内容区域扩展不正确
**How to apply**: 涉及Navigation+Tabs嵌套时，检查每层的expandSafeArea配置和barOverlap设置