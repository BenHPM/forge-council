---
name: feedback_ui_quality
description: UI 开发三大类低级错误——硬编码颜色、布局溢出、风格不一致——及预防方法
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 5fac2e02-97cc-4815-a3c2-6bc3de57c0c7
---

UI 开发必须遵循三步法，不能凭"经验"直接写代码。

**Why:** 2026-05-24 两个会话中出现 3 个低级错误：硬编码颜色 `#FDF8F0` 导致深色模式失效、进度条 `width('100%')` + margin 溢出卡片、按钮边距不合理。设计文档定义了完整的设计 token（颜色/间距/字体），但代码全部用了硬编码值，规范形同虚设。

**How to apply:**

### 颜色硬编码
- ❌ `.backgroundColor('#FDF8F0')` 或 `.backgroundColor('rgba(...)')`
- ✅ `.backgroundColor($r('app.color.background'))`
- 检查点：grep `#` 或 `rgba(`

### 布局溢出
- ❌ 父容器 `width('100%')` + 子元素 `width('100%')` + `margin`
- ✅ 子元素用 `layoutWeight(1)` 或不设 width

### 风格不一致
- 新增组件先 grep 类似组件写法（卡片、按钮、列表）
- 不"凭记忆"写代码，要"看代码"写代码

### 设计 Token 落地
- 开发前在 `color.json`/`font.json` 中定义所有 token，同时定义 light/dark 变体
- 调用 `harmonyos-design` Skill 审查每个页面
