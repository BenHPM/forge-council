---
name: form-criterion-vs-size-lesson
description: 判据要按形态写、别按尺寸写；回归锚若与实现共用判据就会替债背书（2026-09-21 债①/债③）
metadata: 
  node_type: memory
  type: project
  originSessionId: 6c8fb2e0-7225-4c96-814a-da75f9398ce1
  modified: 2026-09-21T07:06:27.643Z
---

**两条纪律（2026-09-21 从 Idiom-V6 2in1 左栏这笔债里抽出，已落框架 skills）**

**① 判据要按形态写，别按尺寸写。** 官方 `WidthBreakpoint` 按**窗口**宽度分档、不带形态（SDK `ets/component/enums.d.ts`：原文 "based on **window** width breakpoints … Device manufacturers may customize these thresholds"），所以「窗口够宽」**推不出**「这是 2in1」——一台 2880px 宽、density 320（2.0）的平板正好落 1440vp 踩线。凡「某形态才有的行为」，判据里必须有 `deviceInfo.deviceType` 那一半（官方 `ResponsiveLayout` 样例本身也是 `(LG||XL) && deviceType==='2in1'`，偏离的只是门槛取 lg 还是 xl）。判据收进**唯一出口函数**，跨组件消费走 `AppStorage` 广播，别让消费方各自按档位重推。

**② 回归锚若与实现共用判据，锚就会替债背书。** 债③ 的实证：2in1 左栏的回归锚与实现当时**都**只按窗口宽度设门 ⇒ 实现漏了形态那一半时，锚无论怎么跑都是绿的。同源判据只能证明**自洽**，证明不了**正确**；锚的价值全在判据独立。故 `assertAnchor` 现在同时提供 `onlyIfForm`（形态门）与 `onlyIfWindowPx*`（尺寸门），可叠加、也可只留其一（「平板横竖屏都贴底」的锚就只声明 `onlyIfForm: "tablet"`、**不设宽度门**）。

**③ 元教训（这条债为什么长期看不见）**：代码注释宣称的是「只按 2in1 判」，而**实现只判宽度**，两者恰好在本机设备群上一致（唯一平板 MatePad 11 S 横屏 1120vp，距 XL 差 320vp）⇒ 结论是**从设备群推**出来的，不是代码断言的。审计这类"声明 vs 判据"的偏差，办法只有一个：**去读判据本体，别看注释，也别看它在本机跑得绿不绿**。

**④ 形态前提门读不到形态时不静默跳过**：`onlyIfForm` 遇到 `const.product.devicetype` 为空直接报失败——"跳过的样子和通过一样"，跳过型断言是平凡的。

**事实源**（正文随项目走，勿在此复述）：
- `skills/device-verification/skill.md`（形态前提门 + 形态增量表 + 梯队裁定）、`skills/harmonyos-design-system/skill.md#响应式断点`（断点只描述窗口）
- `tools/ui-tour/README.md` 第 18 条（锚与实现同判据的坑）
- 实例：[[idiom-v6-1-0-43-2in1-batch]]（旧实现落地）→ [[idiom-v6-1-0-47-batch]]（收起判据 + 取证）
