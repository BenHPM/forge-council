---
name: ccswitch-proxy-auth-lesson
description: cc-switch 代理下 ANTHROPIC_API_KEY env 覆盖无效（PROXY_MANAGED 管 key），测坏 key 要走 base_url 覆盖
metadata:
  node_type: memory
  type: reference
  originSessionId: 27f776c4-3ce5-4573-8d69-68a37c42e772
  modified: 2026-08-11T07:29:46.523Z
---

cc-switch 控制 API key 的 claude 环境，认证路径是：claude CLI → 本地代理(127.0.0.1:15721) → 后端。`~/.claude/settings.json` 里 `ANTHROPIC_AUTH_TOKEN: "PROXY_MANAGED"` 是占位符——代理读到它就知道"key 由我管理"并注入真实 key。

**后果**（2026-08-11 V4 人工验证 W-M2 实测）：
- `ANTHROPIC_API_KEY=坏key` env 覆盖**无效**——claude 仍用代理注入的真实 key，评审照样 PASS（实证）
- `ANTHROPIC_AUTH_TOKEN=坏token` 很可能同样无效（代理忽略）
- claude CLI 在坏后端（`ANTHROPIC_BASE_URL=127.0.0.1:1`）下**不快速报错**，而是静默启动自治会话 / 挂起——"30 秒内清晰报错"在代理环境下不成立，框架自己的超时兜底（专家 10min / claude-code 2h）是唯一挂起保护

**测"过期 key / 后端不可达"的正确姿势**：覆盖 `ANTHROPIC_BASE_URL` 到死端口，且预期是"挂起而非快速报错"；或直接停 cc-switch / 断代理。相关：[[manual-verification-guide-p2]]、[[vision-unification-2026-08]]
