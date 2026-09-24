---
name: forgecouncil-tier-alias-mode-2026-08
description: 硬编码claude-fable-5在cc-switch+火山CodingPlan上404/401；改发裸tier名让cc-switch按订阅映射
metadata: 
  node_type: memory
  type: project
  originSessionId: 1c16171a-35cf-4336-82cc-02cf216088a8
  modified: 2026-08-10T14:08:06.468Z
---

ForgeCouncil 硬编码 4 个 Claude 模型 ID（`claude-haiku-4-5`/`claude-fable-5`/`claude-sonnet-4-6`/`claude-opus-4-8`），通过 cc-switch 路由到非 Anthropic provider 时失败。

**根因**：`claude-fable-5` **不是真实的 Anthropic 模型名**（没有 Claude Fable 产品线）。cc-switch 不认识它属于 "fable" tier，**直接透传**给上游 provider。火山 CodingPlan 收到 `claude-fable-5` -> 404 `UnsupportedModel: The requested model does not support the coding plan feature`。部分 provider 上还触发 401（实测 76 次）。

**关键证据**（cc-switch `proxy_request_logs`）：
- 裸 tier 名 `fable` -> 100% 映射到 `deepseek-v4-flash-ga-260731`（status=200）
- `claude-fable-5` -> 76 次 401 + 不一致映射到多个模型 + 偶尔 404
- 同理 `haiku`/`sonnet`/`opus` 裸名都 100% 正确映射；完整 ID 映射不一致

cc-switch 通过 `ANTHROPIC_DEFAULT_*_MODEL` 环境变量映射裸 tier 名，但完整 Claude ID 需要 cc-switch 从模型名推断 tier——对 opus/sonnet/haiku 有效（是真实 Anthropic 模型），对 fable 无效（ForgeCouncil 自造的名字）。

**修复**：`config.use_tier_aliases()` 检测 cc-switch 代理（`127.0.0.1:15721`）-> 自动返回 True -> `resolve_model_id()` 返回裸 tier 名。cc-switch 按用户订阅映射到实际模型。用户在一处（cc-switch）配置模型，ForgeCouncil 自动适配。

- `model_alias_mode: tier|full_id` config 选项显式覆盖
- `forge-council config --model <tier>=<id>` / `--alias-mode` CLI 命令
- 直连 Anthropic API（非 cc-switch）-> 自动 full_id 模式
- 冒烟测试通过：裸 `fable` 经 cc-switch 返回 OK

**约定**：`docs/model-call-conventions.md` R5/R6。**测试**：`TestUseTierAliases`（4）+ `TestConfigModelMapping`（5）+ `test_tier_model_mapping_alias_mode`；387 全绿。相关：[[forgecouncil-growth-loop-deadlock-2026-08]] [[forgecouncil-call-seam-gap]]
