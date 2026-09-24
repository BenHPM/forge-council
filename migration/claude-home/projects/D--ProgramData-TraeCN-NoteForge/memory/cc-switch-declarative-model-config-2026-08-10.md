---
name: cc-switch-declarative-model-config-2026-08-10
description: cc-switch 代理场景模型层优化 - 声明式 served_model + model_pricing 配置覆盖 + 缓存警告分级，切换模型无需改代码
metadata:
  node_type: memory
  type: project
  originSessionId: b72c3f62-7ac3-4d62-bcb7-2b172e3701df
  modified: 2026-08-10T00:58:16.884Z
---

2026-08-10 针对"无 Anthropic API，仅 cc-switch 代理映射，后续可能换非 Claude 模型"做模型层声明式优化。12 新测试，1695 全通过。

## 背景
P3 排查发现 cc-switch 把 `claude-sonnet-4-20250514` 请求路由到 `deepseek-v4-flash`，cache_control 失效、成本被高估 10 倍。原代码是"Claude 假设 + 响应检测"模式：第一次调用前按 Claude 价计价，检测后才修正；且缓存警告推"获取 Anthropic API Key"——对该用户是无用建议。

## 三项优化（让模型层声明式、配置驱动）
1. **`claude.served_model` 配置声明**（`llm_providers.py` ClaudeProvider + YAML）：声明代理实际路由到的模型 -> `_served_model` 预置、`_declared_served_model=True`。效果：首次调用即按实际价计价、不触发"被路由"警告、缓存未生效降为 debug。响应检测仍以实际模型优先（ground truth），配置漂移时 info 提示。
2. **`model_pricing` 顶层配置覆盖**（`token_manager.py` + `note_engine.py`）：`TokenManager(pricing_overrides=...)` 与内置 `MODEL_PRICING` 合并，覆盖优先。切换到内置表未收录的新模型时，YAML 追加一条即可，无需改代码。实例级覆盖，不跨实例泄漏。
3. **缓存警告分级**（`_check_caching_effectiveness`）：声明实际模型 -> debug（预期）；直连 Anthropic 无缓存 -> warning（真问题）；代理未声明 -> info（告知成本已按实际计价，不推"获取 API Key"）。删除了无用的"请让代理直连 Anthropic 或配置真实 ANTHROPIC_API_KEY"建议。

## 配置示例（llm_engine_config.yaml）
```yaml
claude:
  model: "claude-sonnet-4-20250514"
  base_url: "http://127.0.0.1:15721"  # cc-switch
  served_model: "deepseek-v4-flash"   # 声明实际模型
  # context_limit: 64000              # 可选覆盖 200K
model_pricing:                         # 顶层，覆盖内置表
  "qwen3-max": {"input": 0.60, "output": 1.20, "cached_input": 0.06}
```

## 当前配置状态
`config/llm_engine_config.yaml` 已设 `served_model: "deepseek-v4-flash"`（匹配 cc-switch 当前映射）。用户换模型时改这两处即可。

关联 [[noteforge-pipeline-test-2026-08-09]]（P3 缓存根因）、[[noteforge-project]]
