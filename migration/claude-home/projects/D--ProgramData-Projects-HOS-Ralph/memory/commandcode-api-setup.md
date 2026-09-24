---
name: commandcode-api-setup
description: Command Code Provider API 接入规则与 cc-switch 修复状态（2026-08-29）
metadata: 
  node_type: memory
  type: project
  originSessionId: a05d4cb7-a424-4e19-8700-9391985bdacf
  modified: 2026-08-29T04:38:29.939Z
---

Command Code（commandcode.ai）Provider API 接入要点（2026-08-29 实测诊断）：

**API 结构**：base_url `https://api.commandcode.ai/provider/v1`，只有 3 条路由——`/chat/completions`（OpenAI）、`/messages`（Anthropic）、`/models`（GET 目录）。无 `/responses` 路由。认证一律 `Authorization: Bearer user_...`。

**套餐边界（关键）**：Provider plan（$15/月）只能调 OSS 模型（`deepseek/*`、`z-ai/glm-*`、`moonshotai/*`、`MiniMaxAI/*`）；Claude 官方模型（`claude-sonnet-5`、`claude-opus-5`、`claude-haiku-4-5-20251001` 等）全部 403 `MODEL_NOT_IN_PLAN`，需 Pro 及以上 plan 或按需加购。

**端点规则**：`/messages` 只收 Anthropic 原生模型；OSS 模型走 `/messages` 会 400（"Use /provider/v1/chat/completions for OpenAI and OSS models"）。OSS 模型必须走 `/chat/completions`。

**cc-switch 接入**：Claude Code 只讲 Anthropic 协议，靠 cc-switch 本地路由（127.0.0.1:15721）转协议。provider 的 meta.apiFormat 决定转换目标：`openai_responses` → 发 `/responses`（Command Code 404！）；`openai_chat_completions` → 发 `/chat/completions`（正确）。配置动态读取，改 DB 后即时生效无需重启。

**[1M] 标记真相**（源码 model_mapper.rs + forwarder.rs 实证）：`[1M]` 是 Claude Code 客户端本地上下文声明，不是 API 模型 ID 的一部分；cc-switch `strip_one_m_suffix_for_upstream` 在转发前统一剥掉（带测试用例），配置带不带均可。Anthropic 原生路径剥完会转成 `context-1m-2025-08-07` beta 头；OpenAI Chat 协议无此机制但不需要——Command Code OSS 模型原生 1M（glm-5.3-flash=1048576，deepseek-v4-flash=1000000），开箱即得。实测带上 beta 头发 /chat/completions 也 200 无害。

**当前状态**：cc-switch providers 表 ID `9067e6e4-9794-44ed-8119-d45ea460e28c`（Command Code, claude 型）已修复：apiFormat=openai_chat_completions + 模型映射去 [1M]（opus=z-ai/glm-5.3-flash, sonnet=deepseek/deepseek-v4-flash-vision-exp, fable/haiku=deepseek/deepseek-v4-flash）。备份 cc-switch.db.bak-20260829-114938。相关：[[visual-review-dual-api-mode]] [[ccswitch-proxy-auth-lesson]]
