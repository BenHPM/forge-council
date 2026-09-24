---
name: forgecouncil-call-seam-gap
description: engine可靠性机制只接在_call_model；_synthesize/_meta_review/_summarize_round直连client绕过重试熔断——真实服务稳定性缺口
metadata: 
  node_type: memory
  type: project
  originSessionId: 82dd88cf-7452-46ed-8e0f-6f10e4a57888
  modified: 2026-08-03T09:41:34.584Z
---

# ForgeCouncil 调用接缝缺口（真实的服务稳定性缺口）

2026-08 六专家深度评审后逐行核实代码，发现评审对 engine 可靠性的断言**大部分过时**（"无超时无重试无熔断"失实——`_call_model` 已有 `asyncio.wait_for` + 指数退避重试 + 429 专项 + `_CircuitBreaker`，engine.py:316-375）。但评审方向是对的，**真实缺口在接缝处**：

## 缺口：可靠性机制只覆盖成员调用，未覆盖合成/元评审/摘要

- `_call_model`（engine.py:316）— 全机制：timeout + retry + backoff + 429 + circuit breaker ✓
- `_synthesize`（engine.py:519）— `self.client.messages.create` **直连**，仅 `asyncio.wait_for`，无重试无熔断
- `_meta_review`（engine.py:577）— 同上直连，仅 wait_for
- `_summarize_round`（engine.py:~400）— 同上直连（有截断降级 fallback）

**后果**：代理在合成/元评审阶段抖动 → 无重试直接失败；`_CircuitBreaker` 只被 `_call_model` 记录失败 → 熔断永远不会因合成路径打开。

**Why**：这是评审"对外服务稳定性"维度唯一真实成立的部分，但位置与专家断言不同（专家以为完全没有，实际是只覆盖了 1/4 的调用点）。

## 状态：已修复（2026-08 P1）

1. **接缝收敛完成**：新增 `_call_with_reliability`（engine.py，约 316-380）作为唯一模型调用入口，`_call_model`/`_synthesize`/`_meta_review`/`_summarize_round` 全部收敛于此。timeout/retry/backoff/429/熔断统一生效。
2. **隐藏 bug 被发现并修复**：`from anthropic.types import RateLimitError` 导入的是 **Pydantic 模型类而非异常**（`anthropic.types.shared.rate_limit_error.RateLimitError`），`except RateLimitError:` 子句在异常传播时自身抛 `TypeError` → **原始代码中 ConnectionError/OSError 的熔断与重试从未真正生效**（遇到连接错误直接 TypeError 崩溃，`record_failure()` 永不执行）。修复为 `from anthropic import RateLimitError`（正确的异常类）。
3. **回归测试**：tests/test_call_seam.py 4 断言——合成/元评审/摘要失败都须计入熔断器；5 次失败打开熔断器后所有路径被拒。

**How to apply**：任何新增模型调用必须走 `_call_with_reliability`，禁止再直连 `self.client.messages.create`（否则绕过重试熔断）。`anthropic.types.*` 下是 pydantic 模型不是异常，异常类在 `anthropic` 顶层。

## 关联修复（P0 已完成）

1. **config.py `_config_cache` 缓存键 bug**：原只按 mtime 键控，同秒替换/测试 patch 路径会串档 → 已改为 `(path, content, mtime)` 三元组（config.py:36-68）。
2. **3 个 flaky 测试**：`test_discuss_runs_all_rounds` / `test_library_usage_workflow` 因 `_synthesize`/`_meta_review` 绕过 mock 打真实 API 而间歇 500 → 已在测试中 mock 这两条路径（test_comprehensive.py:424-432, 897-915）。
3. **冒烟基线**：新增 tests/test_smoke_cli.py（10 断言、2.6s、无 API）；quality.yaml 新增 tests job（fresh-install + `forge-council --help` + 冒烟 + 全量）。

[[forgecouncil-design-review-2026-07]] [[forgecouncil-execution-reliability-dimension]]
