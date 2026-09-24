---
name: claude-p-autonomous-side-effect
description: claude -p "模糊 prompt" 会启动完整自治编码会话并可能实际修改仓库代码——测试命令必须精确，改动前确认
metadata:
  node_type: memory
  type: feedback
  originSessionId: 27f776c4-3ce5-4573-8d69-68a37c42e772
  modified: 2026-08-11T07:57:36.877Z
---

2026-08-11 V4 人工验证 W-M2 实测：`claude -p "测试后端不可达的报错"` 这个"测试命令"**不是报错返回**，而是让 claude CLI 里的 AI **自主跑了一段完整调试会话**——它读了框架代码、跑探针、**实际修改了 `tools/visual-review/review.js`**（+43/-10 修 CJK 横幅 bug）、还请求改全局 skill 文件。

**Why**：`claude -p "<prompt>"` 就是给一个自主 agent 的任务指令。prompt 若含糊（像"测试 XX 的报错"），agent 会理解为"去把 XX 测了"，从而展开完整工具调用（Bash/Read/Edit），可能改仓库。它静默工作、最终才输出——看起来像"挂起"，实为 agent 在干活。

**How to apply**：
- 用 `claude -p` 做**快速 AI 调用测试**时，prompt 必须精确限定行为（如"只输出当前 ANTHROPIC_BASE_URL，不要执行任何工具"），否则默认会执行工具
- 任何 `claude -p` 触发后，先 `git status` 确认仓库没被动过
- 自治会话改的代码要按框架流程重新验证（本次 review.js 修复经语法+单测+fault-injection 复核后收编）

相关：[[ccswitch-proxy-auth-lesson]]、[[manual-verification-guide-p2]]
