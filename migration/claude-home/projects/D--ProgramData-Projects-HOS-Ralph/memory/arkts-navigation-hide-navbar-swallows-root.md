---
name: arkts-navigation-hide-navbar-swallows-root
description: ArkUI Navigation 花括号内容就是 NavBar 本体——.hideNavBar(true) 让首页整页不渲染（节点树完整、像素为空）；配套元纪律：像素为空先问自己的树，别把「环境不支持」当结论
metadata: 
  node_type: memory
  type: project
  originSessionId: 6621f257-f6cd-44e6-9d14-aaf569a241e9
  modified: 2026-09-19T10:23:49.719Z
---

**ArkUI `Navigation(stack) { … }` 的花括号内容 = 导航栏（NavBar）本体**，`.hideNavBar(true)` 隐藏 NavBar
就等于隐藏这段内容 —— **栈为空时也一样**。后果不是「少 52vp」，而是**首页整页不渲染**
（2026-09-19 Idiom-V6 手表端实测，commit `5d9f623`）。

**指纹（极易误判为环境问题）**：编译通过、静态扫描零命中、日志无异常，`dumpLayout` 里
**节点树完整正确**（bounds 全对、`visible=true`、`opacity=1`、backgroundColor 有值），**像素一个不画**；
`uitest uiInput click` 也点不中东西。推入的 NavDestination 不受影响（Stack 模式下栈非空时
NavBar 本就自动让位给栈顶），所以**只测子页会假绿**。

**对拍证据**（同一个构建前后各一次，手机模拟器能截图）：
`.hideNavBar(true)` 留着 = 手机模拟器**纯白空页**、手表模拟器**全黑**（截图 4227B）；
删掉 = 首页 + 每日练习答题/判定 + 猜谜答题/判定 **5 态全部正常渲染**，手表模拟器也能
`snapshot_display` 到应用窗口了。

**修法**：带内联根内容的 Navigation 不要加 `.hideNavBar(true)`。真要「无导航栏」观感，
就把根内容也做成 NavDestination 首推，而不是隐藏 NavBar。改完必须**全状态**复测渲染 + 几何。

**元纪律（比这条 API 陷阱更贵）**：**像素为空时先问自己的树，再问设备**——节点 `visible=true`
却没有像素 ⇒ 这是「页面没画」，不是合成/截图问题；此时立刻做**最小对拍**（把可疑修饰符删掉
重编一次看像素是否出现）。并且**在拿到「最小可渲染页面也失败」的对拍证据之前，不许把
「环境不支持」写成结论**。本次就是因为缺这一步，白绕了一整轮：写了重绘脚本、改临时入口页、
判了「手表模拟器截图/输入都不行」，真因一直没动。教训已回流框架
`tools/check-engine/lessons/LESSON-090.json`（知识型）。

相关：[[wearable-emulator-verification]]、[[idiom-v6-1-0-45-tier2-watch-batch]]、[[arkts-layoutweight-definite-parent]]
