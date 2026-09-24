---
name: tab-navigation-visual-model-lesson
description: Tab栏实现差导致编程式导航失效——视觉模型看图导航才是可靠方案
metadata: 
  node_type: memory
  type: feedback
  originSessionId: d1513c42-f15e-4249-a57f-6299732f58d0
---

# Tab 栏实现差 → 编程式导航全部失效（2026-07-04 教训）

## 现象

Idiom-V5 的底部 TabBar 使用了毛玻璃效果（barOverlap + BlurStyle.BACKGROUND_THICK），导致：

1. **dumpLayout 抓不到 App 内容** — 只返回 7 个系统 UI 节点（时钟、电池），App 内所有文字/按钮/卡片全部缺失
2. **硬编码坐标点击不准** — 视觉模型估算的坐标和实际按钮位置有偏差，23 张截图中 11 张完全相同
3. **反复尝试 3 轮均失败** — 每次换一组坐标，每次截图大面积重复

根因：**TabBar 的毛玻璃/半透明实现让 HarmonyOS 的 uitest dumpLayout 穿透不了自定义组件**，所有编程式定位手段（id 查找、text 匹配、坐标点击）全部失效。

## 为什么视觉模型能解决

视觉模型看截图时：
- **直接看到按钮在哪里** — 不依赖 dumpLayout，不依赖坐标，直接从像素识别"成语接龙"四个字的位置
- **能处理非标准 UI** — 毛玻璃 TabBar、自定义卡片、非标准布局，视觉模型都能理解
- **一次校准，长期有效** — 视觉模型输出坐标后回写 config，后续截图脚本直接用

## 正确的分工

```
导航定位（找按钮在哪里）：
  首选：视觉模型看图 → 输出坐标 → 回写 config
  备选：人工看截图 → 手动标注坐标
  失效：dumpLayout 动态查找（HarmonyOS 自定义组件穿透不了）
  失效：硬编码坐标估算（布局变化就失效）

截图（抓屏幕）：
  hdc shell snapshot_display — 纯设备操作，不需要模型

对比分析（找差异）：
  视觉模型 — 唯一可靠方案
```

## 通用教训

**当 UI 实现使用了非标准效果（毛玻璃、自定义渲染、半透明叠加）时：**
- 编程式 UI 自动化（dumpLayout/Accessibility/坐标点击）大概率失效
- 视觉模型是唯一可靠的"看图导航"方案
- 不要在编程式方案失败后反复重试——直接切换到视觉模型方案

**Why:** Idiom-V5 的 TabBar 毛玻璃效果是 HarmonyOS 常见模式，未来项目也会遇到。记录根因和方案，避免每次都踩同样的坑。
**How to apply:** 遇到 dumpLayout 抓不到内容 / 坐标点击大面积失效时，立即切换到视觉模型看图导航方案，不反复重试编程式方案。参见 [[execution-discipline-visual-model]] [[visual-review-toolchain-status]]
