---
name: visual-review-toolchain-status
description: 视觉审查自动化工具链状态 — cc-switch 控制模型映射 + sharp 压缩 + 多后端（maas/anthropic）
metadata: 
  node_type: memory
  type: project
  originSessionId: 2d4460fd-222b-4ccc-93ca-8b1b87b1f77a
  modified: 2026-07-28T08:04:56.292Z
---

# 视觉审查自动化工具链状态（2026-07-06, updated 2026-07-28）

## 架构原则

**视觉审查工具不硬编码任何模型 ID。模型身份由 cc-switch 管理：**
- cc-switch 控制模型→API 映射，通过环境变量注入配置
- 常规映射：**opus → 编程模型，sonnet → 视觉模型**
- 视觉模型在项目配置时定义好，cc-switch 切换模型 API 不影响自动化流程
- review.js 读取环境变量调用 API，不知道也不关心"当前是哪个模型"
- 如果模型不支持视觉（probe 检测失败），会明确 ABORT 并告知用户，不执行无用操作
- 用户可以随时切换模型 API（opus→GLM-5.1 编程，sonnet→Kimi-K2.6 视觉）

## 端到端链路

```
1. 原型图导出 (prototype-export.js)
   ✅ HTML → Puppeteer → JPEG (quality 90)

2. 模拟器截图 (page-crawler.js)
   ✅ hdc → uitest uiInput click → captureScreenshot → .jpeg

3. 视觉对比 (review.js)
   ✅ MaaS API / Anthropic SDK（模型由 cc-switch 配置）
   ✅ sharp 图片压缩（PNG→JPEG, 2048px上限, quality 80）
   ✅ 极小图片前置检查（< 1KB 报明确错误）
   ✅ prompt 校准（配色注入+文案注入+误判防护）
   ✅ 无硬编码模型 ID（2026-07-20 修复）

4. 修复 (hos-visual-fixer.md)
   ✅ agent 已定义

5. 经验回流 (lessons-to-rules.js)
   ✅ polish 阶段结束自动触发
```

## MaaS API 集成

| 项目 | 详情 |
|------|------|
| API 地址 | `MAAS_API_URL` 环境变量（cc-switch 设置） |
| 模型 ID | `MAAS_MODEL` 环境变量（cc-switch 设置） |
| 格式 | Anthropic Messages API 兼容（image + base64） |
| 环境变量 | MAAS_API_URL / MAAS_API_KEY / MAAS_MODEL（全部由 cc-switch 注入） |

## 图片压缩管线

| 场景 | 原始 | 压缩后 | 压缩比 | 说明 |
|------|------|--------|--------|------|
| JPEG 截图 | 46KB | 45KB | 98% | 已是 JPEG，几乎无需压缩 |
| PNG 原型图 | 533KB | 47KB | **9%** | PNG→JPEG，压缩 91% |
| 极小图片 | < 1KB | - | - | 报错：MaaS API 返回 400 |

## 关键依赖

| 组件 | 路径/状态 |
|------|----------|
| sharp | tools/visual-review/node_modules/sharp (v0.33.5) ✅ |
| Puppeteer | tools/node_modules/puppeteer (v25.3.0) |
| hdc | D:/ProgramData/Huawei/DevEco Studio/sdk/default/openharmony/toolchains/hdc.exe |
| 模拟器 | Mate 80 RS, 1320x2848, API 23 |
| devecocli | 全局安装, 构建+设备交互 |

## cc-switch 模型映射约定

| cc-switch 角色 | 用途 | 视觉模型 ID（示例） |
|----------------|------|-------------------|
| opus | 编程任务（check-engine 修复、代码生成） | GLM-5.1 |
| sonnet | 视觉任务（视觉审查、截图对比） | Kimi-K2.6 |

**review.js 不知道这些映射**——它只认环境变量，由 cc-switch 决定填入什么值。

**Why:** cc-switch 是唯一知道"哪个模型映射到哪个 ID"的层，视觉审查工具不硬编码模型 ID 才能保持灵活性
**How to apply:** 运行视觉审查前确保 cc-switch 已设置 MAAS_API_URL / MAAS_API_KEY / MAAS_MODEL。参见 [[visual-review-model-bias]] [[idiom-v5-project]]


## 2026-08-27 端点分流定论（视觉后端"不可用"的真相）

cc-switch 本地代理按端点分流：openai 格式 `/v1/chat/completions` -> Codex 池；
anthropic 格式 `/v1/messages` -> Claude 池（opus/sonnet/haiku 映射生效处）。
视觉链必须走 anthropic 格式（vision-client.js 默认已改）；Sonnet 映射本身一直可用
（同晚 CLI `claude-sonnet-4-6 -> doubao-seed-2.0-lite [200] x107`，vision-client
走错池 403 x7）。probe 探测图须 >=14px（doubao 最小尺寸门槛）。review.js 已容错
config UTF-8 BOM（b5a7a08）。判定质量校准（自比对仍产观点型 ERROR）留待正式 App。
