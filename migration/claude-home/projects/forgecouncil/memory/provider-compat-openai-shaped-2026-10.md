---
name: provider-compat-openai-shaped-2026-10
description: cc-switch 的 OpenAI 形状 provider 要 x-opencode-session 头；Quant/NoteForge 有同族缺口
metadata:
  node_type: memory
  type: project
  originSessionId: 67ab3c63-3eb0-4ea2-9943-21faa4271954
  modified: 2026-10-02T15:30:17.066Z
---

2026-10-02：cc-switch 选中 OpenCode Go（`meta.apiFormat = openai_chat`，四个 tier 都映射到 deepseek-v4.1-flash）时，裸 Anthropic SDK 调用一律 400 `MissingSessionID`。形状转换是 cc-switch 做的，缺的是 Claude Code 客户端会带、SDK 不会带的 `x-opencode-session` 头（实测：裸 400 / `metadata.user_id` 400 / 带头 OK）。

ForgeCouncil 的解法（commit 98b0286）：通用 `proxy_headers` 旋钮（config.yaml，`{uuid}` 每次建 client 解析成 session id）+ 建 client 收敛到 `config.build_async_client()` 单个接缝 + `describe_proxy_failure()` 区分"代理不可达 / 上游拒收(4xx) / 超时"。约定见 docs/model-call-conventions.md 核心约束 3（R7/R8）。

同族缺口（2026-10-02 排查，**均未改动**）：Quant `etf_quant/utils/llm_client.py`（硬编码 `claude-sonnet-4-20250514`、无 default_headers、4xx 也盲退避重试 3 次）；NoteForge `noteforge/core/llm_providers.py`（`generate` 与 `health_check` 各拼一份 headers、config yaml 硬编码模型、代理不可达时静默降级直连但 key 是 PROXY_MANAGED 占位符）。

**Why:** 换 provider 就复发，症状（全量 400）极易被误读成"代理挂了"，而代理其实在正常服务。
**How to apply:** 动这三个项目时先查三件事——模型名是不是裸 tier、建 client 是否只有一个接缝能带上额外头、4xx 是否被当成可重试。相关：[[forgecouncil-tier-alias-mode-2026-08]]、[[forgecouncil-migration-review-2026-10]]。
