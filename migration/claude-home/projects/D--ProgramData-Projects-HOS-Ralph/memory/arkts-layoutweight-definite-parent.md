---
name: arkts-layoutweight-definite-parent
description: ArkUI layoutWeight(1) 的父容器没有定高时子节点会撑满整页——结果面板实测 434px 撑出圆屏；修法是父容器定高，不是给子节点加 maxHeight
metadata: 
  node_type: memory
  type: project
  originSessionId: 6621f257-f6cd-44e6-9d14-aaf569a241e9
  modified: 2026-09-19T09:42:26.688Z
---

**ArkUI layoutWeight 陷阱：父容器无定高 ⇒ 子节点撑满整页**（2026-09-19 Idiom-V6 手表第 2 梯队实测）

- **症状**：结果面板根 `Column` 只有 `.layoutWeight(1)`（无 height），放进页面根 `Column().height('100%')` 里 ⇒
  面板吃掉整页高度。圆屏（233vp）上实测内容块 **434px**，四角距圆心最远 **270.2px**（r=233）——
  **5 个节点出圆，最远超出 37.2px**（`‹` 与「下一题」按钮的角）。
- **为什么答题态不发作**：同页答题态内容自然高（328px）**小于**容器，靠根 `justifyContent(Center)` 居中，
  看不出问题；一旦内容要"撑满剩余空间"（结果面板的滚动解析区正是这种），无定高父容器就把它一路撑到底。
  ⇒ **只有结果态/滚动区会暴露**，答题态复测全绿会骗人。
- **修法**：给**父容器**定高，不是给子节点加 `constraintSize({maxHeight})`——maxHeight 下父高仍不定，
  layoutWeight 拿不到分配上界。本次改 `Column().height(CONTENT_HEIGHT=164)`（圆屏倒推值）。
- **验证**（同一构建前后对拍）：结果态 434px→328px、最远角 270.2px→229.8px（出圆 37.2px→余 3.2px）；
  每日练习答题态顺带修掉出圆 2.6px（内容 344px→328px，靠同行把选项行高 28→26vp）。
- **配套**：`layoutWeight(1)` + 定高父容器时，注意给该子节点补 `margin` 也要算进分配（本次面板补 4vp 上与上方元素的间距）。
  全文取证见 [[wearable-emulator-verification]]、[[idiom-v6-1-0-45-tier2-watch-batch]]。

**Why:** 这类缺陷不崩不报错，静态分析全绿，只在"内容需要撑满"的那个状态显形；不看 dump 实值就发现不了。

**How to apply:** 写 `layoutWeight(1)` 前先问"父容器高度是谁定的"。父容器是 wrap 或 maxHeight ⇒ 必撑满/或塌成 0。
圆屏类受限画布（手表）改父容器定高最省事；通用场景也可给父容器 `constraintSize` + 子节点 `layoutWeight` 组合前先 dump 实测。
