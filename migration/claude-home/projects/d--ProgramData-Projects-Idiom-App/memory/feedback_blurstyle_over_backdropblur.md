---
name: blurstyle-over-backdropblur
description: HarmonyOS 玻璃材质必须使用 backgroundBlurStyle(BlurStyle) 而非 backdropBlur(N)，避免采样偏移
metadata: 
  node_type: memory
  type: feedback
  originSessionId: fecb86d2-499a-4ae9-943e-c4a39c8df82b
---

## 玻璃材质用 backgroundBlurStyle 而非 backdropBlur

`backdropBlur(N)` 是 Web 时代的 CSS 兼容模糊，在 ArkUI 中坐标采样可能偏移（"左斜"现象）。`backgroundBlurStyle(BlurStyle)` 是 HarmonyOS 原生材质管线，坐标映射正确。

**Why:** 之前 FloatingTabBar 用 `backdropBlur(20)` 出现模糊内容左斜偏移。底层原因是 `backdropBlur` 在屏幕空间做 2D 高斯采样，某些布局下采样坐标与组件实际位置不同步。`backgroundBlurStyle` 走 GPU 原生材质管线，无此问题。

**How to apply:** 
- 悬浮页签/卡片：`.backgroundBlurStyle(BlurStyle.COMPONENT_THIN)`
- 弹窗/底部抽屉：`.backgroundBlurStyle(BlurStyle.COMPONENT_REGULAR)`  
- 警告弹窗/FAB：`.backgroundBlurStyle(BlurStyle.COMPONENT_ULTRA_THICK)`
- `BlurStyle` 自带系统主题染色，不需要手动叠加半透明 `backgroundColor()`
- 相关：[[openharmony_docs_source]]
