---
name: global-vision-skill-setup
description: 全局 vision 技能 ~/.claude/skills/vision/，后端已激活（cc-switch anthropic 路径 -> 当前供应商 sonnet 视觉映射）
metadata: 
  node_type: memory
  type: reference
  originSessionId: 9627e9da-3158-4851-9534-cb3645377d7d
  modified: 2026-08-04T07:01:07.434Z
---

全局识图技能已安装：`~/.claude/skills/vision/`（SKILL.md + vision.js + .env.example），所有项目可用。`~/.claude/CLAUDE.md` 加了自动触发（遇到图片路径用 `node ~/.claude/skills/vision/vision.js "<图>" "问题"`）。

来源：[asuojun/claude-vision-skill](https://github.com/asuojun/claude-vision-skill)，已增强为多后端（cc-switch 本地代理 `http://127.0.0.1:15721/v1` / 千问 dashscope / custom OpenAI 兼容端点），支持 OpenAI + Anthropic 双报文格式，零硬依赖 + 可选 sharp 压缩。

**后端状态（2026-08-04，用户选择暂缓激活）**：cc-switch 代理 Anthropic 路由通但当前 provider（OpenCode Go）无视觉（回复"看不到图片"）；OpenAI 路由 503 未配置供应商；千问需 `DASHSCOPE_API_KEY`（未设置）。激活路径：在 `~/.claude/skills/vision/.env` 填 `DASHSCOPE_API_KEY`（推荐 qwen-vl-max）或用 `--backend dashscope`，之后 `--list` 确认。

关联：HOS-Ralph 的 [[visual-review-dual-api-mode]]（tools/visual-review 独立视觉审查链）与 [[visual-review-model-bias]]。本 skill 面向 agent 层临时看图，二者互补。


## 2026-08-27 后端激活（cc-switch anthropic 路径）

**关键事实：cc-switch 本地代理按端点分流**--
- `/v1/chat/completions`（openai 格式）-> **Codex 池** provider（当时 Grox -> 403 SUBSCRIPTION_NOT_FOUND）
- `/v1/messages`（anthropic 格式）-> **Claude 池** provider（当前供应商的 opus/sonnet/haiku 映射）

vision-client.js 曾默认 openai 格式 -> 永远打不到 Sonnet 视觉映射 -> 被误报"视觉后端不可用"。
已改默认 anthropic；探测图 8×8 -> 64×64（doubao-seed 拒收 <14px）。
实测（火山CodingPlan Sonnet -> doubao-seed-2.0-lite）：probe"红色" ✅、真实截图描述 ✅。
OpenRouter 逃生门模型 gemma-4-26b-a4b-it:free 已死（免费模型全灭，用户已知）。
