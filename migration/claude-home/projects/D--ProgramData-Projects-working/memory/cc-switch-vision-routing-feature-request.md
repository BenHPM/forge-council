---
name: cc-switch-vision-routing-feature-request
description: CC-Switch Feature Request：内容感知模型路由，自动检测 image_url 切换多模态模型
metadata: 
  node_type: memory
  type: project
  originSessionId: a38e7335-7dc3-4ec4-898a-91cb9a43f7bc
---

# CC-Switch Feature Request：内容感知模型路由

**提交日期**：2026-06-25
**CC-Switch 版本**：v3.16.3
**当前配置**：讯飞 Coding Plan 后端
**仓库**：https://github.com/farion1231/cc-switch
**提交方式**：在已有 issue [#4233](https://github.com/farion1231/cc-switch/issues/4233) 上补充讯飞场景评论（避免重复开 issue）

## 需求背景

使用讯飞 Coding Plan 时，不同模型的能力不同：
- **GLM-5.1** (`xopglm51`)：编程能力强，但不支持图片输入
- **Kimi-K2.6** (`xopkimik26`)：支持图片/视觉输入，编程能力稍弱

当前 CC-Switch 只支持单一模型路由（`astron-code-latest` → 一个固定模型），无法根据请求内容自动切换。

## 问题场景

1. Claude Code 对话中默认使用 GLM-5.1（编程强）
2. 用户粘贴截图或 Claude Code 读取项目中的图片文件
3. 请求中包含 `image_url` 类型的 content
4. GLM-5.1 不支持图片 → 讯飞 API 返回 400 错误：`Invalid content type. image_url is only supported by certain models`
5. 用户必须手动在 CC-Switch GUI 切换模型 → 体验中断

## 请求的功能

### 核心功能：内容感知模型路由

在 CC-Switch 的请求转发逻辑中增加内容检测：

```
接收 API 请求
  → 检测 messages[].content 数组
    → 包含 type="image_url" 的元素？
      → 是：将 model 改写为「多模态模型」（用户配置）
      → 否：保持 model 为「默认模型」（用户配置）
  → 转发请求到后端
```

### 配置界面建议

在 CC-Switch Settings 页面增加：

```
[内容感知路由]  ☑ 启用

默认模型：     [xopglm51        ▼]  (编程/文本场景)
多模态模型：   [xopkimik26      ▼]  (图片/视觉场景)
触发条件：     ☑ image_url  ☑ image  ☐ 自定义关键词
```

### 技术实现要点

1. **检测逻辑**：遍历请求 body 中 `messages` 数组的每个 `content`，检查是否有 `type === "image_url"` 或 `type === "image"` 的元素
2. **model 改写**：如果检测到图片内容，将请求的 `model` 字段替换为用户配置的多模态模型 modelId
3. **透传模式**：当使用具体 modelId（如 `xopglm51`）而非 `astron-code-latest` 时，CC-Switch 应将 modelId 原样转发给讯飞 API，而不是强制覆盖为 `astron-code-latest`
4. **响应标记**：在响应 header 或日志中标记实际使用的模型，方便调试

### 当前阻碍

经测试，CC-Switch 当前会**强制覆盖** model 参数：
- 请求发送 `model: "xopglm51"` → 实际到达讯飞的 model 被替换为 `astron-code-latest`
- 这使得即使有中间代理做内容检测，也无法通过修改 model 参数来切换模型

**建议**：增加「透传模式」选项，允许 model 参数原样转发到后端 API。

## 备选方案（如果 Feature Request 无法实现）

在 CC-Switch 前面加一个轻量 Python 代理（约 80 行代码），检测 image_url 自动改写 model，但需要 CC-Switch 支持 model 透传才能生效。

**Why:** 讯飞 Coding Plan 不同模型能力互补，但 CC-Switch 当前不支持按内容自动路由，导致图片场景报错。
**How to apply:** 通过 CC-Switch GUI 内反馈入口提交此需求；同时可先实现中间代理方案作为临时解决。
