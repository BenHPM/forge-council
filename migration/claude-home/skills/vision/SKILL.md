---
name: vision
description: 识图能力。当当前模型无原生视觉、需要分析用户分享的图片/截图/附件（本地路径、网络 URL、"Saved attachments:" 列表）时使用。用 vision.js 调用外部视觉模型把图片转成文字描述。
compatibility: claude-code-only
---

# Vision — 识图能力

当前会话模型可能不具备原生识图能力。**遇到图片时不要用 Read 工具读图片**，改用 vision.js 调外部视觉模型：

```bash
node ~/.claude/skills/vision/vision.js "<图片路径>" "<问题，用中文>"
```

## 使用规则

- **一张图 = 一次调用**：拿到文字描述后再回复用户，所有图片处理完再发言
- **网络图片**：`node ~/.claude/skills/vision/vision.js --url "<链接>" "描述"`
- **默认走 cc-switch 本地代理**（复用当前 provider，零配置）；失败换千问：
  `--backend dashscope`（需 `DASHSCOPE_API_KEY` 已配置）
- **查看后端状态**：`node ~/.claude/skills/vision/vision.js --list`

## 触发场景

- 用户分享图片路径（本地或网络 URL）
- 消息中出现 "Saved attachments:" 并列出图片
- 用户要求分析、描述、识别、对比图片内容（UI 截图、报错截图、设计稿等）

## 失败处理纪律

识图失败时**不要盲目重试**。先看错误类型：
- 模型不支持图像 / 400 → 换后端（`--backend dashscope`）
- 代理未启动 → 启动 cc-switch 或配置 `CC_SWITCH_BASE_URL`
- key 未设置 → 配置 `DASHSCOPE_API_KEY`
找到根因再处理，重试同参数不会成功。

## 当前状态（2026-08-04）

- 后端尚未激活（用户暂缓）。cc-switch 代理 Anthropic 路由可用，但**当前 provider（OpenCode Go）无视觉**；
  OpenAI 路由返回 503 未配置供应商。可靠路径是配置 `DASHSCOPE_API_KEY` 走千问（`--backend dashscope`）。
- 配置后运行 `node ~/.claude/skills/vision/vision.js --list` 确认。

