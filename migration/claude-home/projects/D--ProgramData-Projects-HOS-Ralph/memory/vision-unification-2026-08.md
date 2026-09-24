---
name: vision-unification-2026-08
description: 视觉能力统一 — vision-client.js 单一事实源（全局 skill），review.js 委托，OpenRouter 逃生门，fail-closed 门禁
metadata:
  node_type: memory
  type: project
  originSessionId: 9627e9da-3158-4851-9534-cb3645377d7d
  modified: 2026-08-05T00:42:26.180Z
---

# 视觉能力统一（2026-08-05）

用户需求：视觉模型能力统一，规范时 + 临时看图都要能用同一套后端链。**核心约束（务必遵守）**：
- **不固化 MAAS_*/ANTHROPIC_* env**。用户 cc-switch 不固定 MAAS Coding plan（套餐用完会切火山等）。只要切 cc-switch 供应商，sonnet→视觉模型映射就保证可用。
- **OpenRouter 逃生门**：从 cc-switch 现有 OpenRouter 供应商提取 key 配置，不切 cc-switch 也能走通。
- **fail-closed 门禁是业务要求**：迭代依赖"从截图提取有效信息"，视觉缺失时迭代无意义，应在不满足的节点停下来，绝不静默降级冒充。

## 实现

`~/.claude/skills/vision/vision-client.js`（新建，**单一事实源**）——后端链（优先级固定）：
1. `cc-switch` 本地代理（默认）— 端点恒定 `http://127.0.0.1:15721/v1`，逻辑模型名 `claude-sonnet-4-5`（sonnet 角色恒映射视觉模型）。**零套餐 env 依赖**，切供应商代理自动跟随。
2. `openrouter`（逃生门）— 从 cc-switch.db 提取：`OPENROUTER_BASE_URL=https://openrouter.ai/api/v1`，key 存 `~/.claude/skills/vision/.env`（不回显），模型 **`google/gemma-4-26b-a4b-it:free`**（实测颜色探测通过；gemma-4-31b:free 上游限流 429，qwen2.5-vl-72b:free 该 key 不可用 404）。
3. `dashscope`（qwen-vl）/ 4. `custom` — 未配置时跳过。

- `probe()` 沿链实测（fail-closed）：任一后端返回颜色词 → 具备视觉；全失败 → 不具备。探测图运行时生成 8×8 红 PNG（零文件依赖），也可传真实截图。
- `analyze(images, prompt, opts)` 沿链 failover，多图（截图+原型图）对比。
- `vision.js` 改为薄 CLI（`--list`/`--backend`/自动 failover）；`--backend maas` 等未知名降级为整链。

`tools/visual-review/review.js`（重构，commit `9da9783`）：
- `probeVisualCapability`/`reviewWithMaaS`/`reviewWithAnthropic` → 委托 vision-client（沿链）。
- 删除 463 行 MAAS_*/@anthropic-ai/sdk 硬编码（净 -310 行）。
- **probe 失败 → ABORT（exit 2）**，不再对 maas/anthropic warn-and-continue——门禁改严到全后端（用户业务要求）。
- 历史别名 `reviewWithMaaS`/`reviewWithAnthropic` 保留（委托 `reviewWithVisionClient`，签名兼容）。
- 旧 probe 曾"无测试图即跳过=通过"（fail-open 洞），新实现永远实探（内置探测图兜底）。
- 残余 MAAS_* 清理（commit `a145c49`）：cross-validate.js 文案、run-benchmark.js 环境门禁改 visionClient.probe()、pre-run-checklist.md 环境就绪项统一链。全工具链零 MAAS_* env 硬编码。

## 实测结果

- `vision.js` 端到端：cc-switch 503 → OpenRouter gemma → 正确描述模拟器桌面+"暂无可用打开方式"弹窗。
- `review.js --backend maas`：probe 沿链 ✅ → 审查 home 页（截图 vs 原型图）→ JSON issues FAIL/55 分 → 报告写入 → exit 1。
- `review.js --backend dashscope`（无 key）：probe 失败 → ABORT 横幅 → exit 2。✅ fail-closed。
- check-engine 全套无回归（91+14+9，registry-validate 通过）。

## 排查要点

- cc-switch 当前激活供应商是 OpenCode Go（非视觉配置）→ 代理 503 "未配置供应商"，此时走 OpenRouter 逃生门。
- OpenRouter 免费模型探测坑：`:free` slug 可能 404 "unavailable for free" 或 429 上游限流，需实测选型，不能只看 models 列表。
- vision-client 注释里不能写 `MAAS_*/`——`*/` 会提前终止 JSDoc 块注释（本次踩坑）。

**Why**: 视觉是迭代有效性的前提；统一链让"切供应商"与"不切供应商"两场景都通，门禁 fail-closed 保证不做无用功。
**How to apply**: 新增视觉调用方一律 require `~/.claude/skills/vision/vision-client.js`；配逃生门改 `.env` 的 OPENROUTER_* 即可，勿回显 key。参见 [[global-vision-skill-setup]] [[framework-hardening-p2-5-2026-08]] [[ai-execution-protocol-plan-2026-08]]
