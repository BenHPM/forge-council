---
name: hds-tabs-floating-bar-official-recipe
description: HdsTabs 浮动栏沉浸光感官方配方——systemMaterialEffect(ADAPTIVE/ADAPTIVE)+gradientMask(maskHeight 单位=px)；禁手搓遮罩组件
metadata: 
  node_type: memory
  type: project
  originSessionId: 74052338-965a-4fa4-b078-64602b361ccf
  modified: 2026-09-13T14:17:00.629Z
---

**HdsTabs 浮动玻璃栏官方配方（2026-09-13 实弹返工定稿，Idiom-V6 commit 0d0442c）**：

```
.barFloatingStyle({
  barBottomMargin: ...,
  adaptToHandedness: true,
  systemMaterialEffect: {
    materialType: hdsMaterial.MaterialType.ADAPTIVE,   // 跟随系统材质策略
    materialLevel: hdsMaterial.MaterialLevel.ADAPTIVE  // =10 跟随系统档位策略，SDK 默认值
  },
  gradientMask: {
    maskColor: $r('app.color.background'),             // 沉浸光感官方配方的一部分，非 hack
    maskHeight: uiContext.vp2px(Math.max(navIndicatorVp, 8) + 24)
  }                                    // ★ 单位实锤=px，必须 vp2px 运行时换算；定稿=底边距+半栏体
)                                      // （用户对照应用市场：溶解只占栏体下半段至圆角中点，上半段仅磨砂不溶解；
)                                      //  1.0.29 150vp→1.0.30 88vp→1.0.31/32 74vp 盖满→1.0.33 半栏体定稿）
)                                      // ★ AVD 验证陷阱：install -r + aa start 可能仍跑旧进程，先 aa force-stop
})
```

**关键事实（三源对拍实证）**：
- `materialLevel` SDK 默认=ADAPTIVE（@hms.hds.hdsBaseComponent.d.ets SystemMaterialParams）；Spatialization 样例用 ADAPTIVE+ADAPTIVE（在其 titleBar 上）。EXQUISITE/GENTLE/SMOOTH=强/均衡/弱三档
- `gradientMask`=官方 GradientBlurTabBar 样例（ComponentUXExamples）同型配方，用于浮动栏下内容渐隐——**它不是 hack，是沉浸光感设计的一部分**；maskHeight 只收 number 且单位=px（150 常数在 x2.19 AVD 恰好只盖 y1690 以下实锤；vp 语义应盖 y1512）
- AVD 上任何材质档位都会透出栏后内容（材质渲染与真机有差异）→ 平板横屏落地态内容落进栏区时，gradientMask 是必须件

**Why:** 用户裁定手搓 TabFadeShield（16198c1）=假遮罩：①页内容与玻璃采样链之间塞独立层，玻璃映出的是遮罩层而非内容溶解结果；②挡不住材质模糊的界外采样域（栏上方半淡出内容仍被模糊采样映进玻璃）。这已是第 N 次"手搓平台已有能力"翻车（7 月自绘栏调参 8 轮同类）——**平台 UI 效果先查 SDK d.ts + 官方样例，找到第一方 API 再动手**。

**How to apply:** 浮动玻璃栏一律用上面配方；调 maskHeight 必须 vp2px；观感验收上真机（AVD 材质渲染失真）。相关：[[overlay-touch-interception-lesson]] [[tab-bar-visual-tuning-lesson]] [[hallucinated-api-judgment-lesson]]
