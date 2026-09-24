---
name: session-model-native-vision-2026-09
description: 2026-09-01 实测当前会话模型（claude-fable-5 映射）具原生视觉，Read 工具直接识图成功；先试 Read 再回退 vision.js
metadata: 
  node_type: memory
  type: reference
  originSessionId: 76bc2d2f-b6ca-4583-aa4f-5b2f5174da05
  modified: 2026-09-17T03:52:33.411Z
---

2026-09-01 实测：当前 cc-switch 映射的会话模型（claude-fable-5）**具备原生视觉**。用 Read 工具读本地 PNG（knowledge-base 截图 1316×2691），图片本体直接渲染进上下文（返回 `[Image: ...]` 块），无需 [[global-vision-skill-setup]] 的 vision.js 中转，描述准确。

**注意映射会变**：全局 CLAUDE.md 预设"当前会话模型可能不具备原生视觉"（2026-08-27 时走火山 doubao-seed 映射确实无原生视觉，靠 vision.js）。用户切换 cc-switch 供应商后此结论可能失效。

**How to apply（2026-09-17 修订）：以全局 CLAUDE.md 为准——遇图片一律走 `node ~/.claude/skills/vision/vision.js`，不要用 Read 试读。**
本文原写「先试 Read，返回 `[Image:]` 即原生视觉可用，否则回退 vision.js」——那是当时的试探口径，
与用户随后明确写进全局 CLAUDE.md 的「**不要用 Read 工具读图片**」冲突（`CLAUDE.md` 是权威、会随供应商切换更新，
本条只是某一次映射的观察）。保留本文仅为记录映射可变这一事实，不作为操作指引。
