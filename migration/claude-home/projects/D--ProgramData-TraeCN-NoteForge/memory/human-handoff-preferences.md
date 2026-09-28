---
name: human-handoff-preferences
description: "用户对装配流程中\"人工环节\"的要求——只记提示与验证，不追下载地址"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: b72c3f62-7ac3-4d62-bcb7-2b172e3701df
  modified: 2026-09-24T14:14:55.455Z
---

新机器装配（NoteForge bootstrap）中，凡需要人工配合的第三方软件（典型：cc-switch
这类无 winget 包的 GUI 应用），用户的要求是：**记一条人工项 + 一句提示 + 装好后能验证**
就够了。不要为了补 `download_url` 去费力核实——用户明确说过"cc-switch 我知道怎么下载"。

用户的总立场：能 AI 驱动的全部由 AI 执行（愿意投入成本）；不能的拆分清楚，人工先配合，
AI 再接着执行。

**Why:** 人工环节的价值在于**交接清楚**，不在于替用户把软件下载好——用户自己会装。
追下载地址是低价值的好奇心，不是需求。

**How to apply:**
- 人工项必备字段是 `detect`（怎么判断装好了）+ 提示文案；`download_url` 可选。
- 人工项能设计成**二选一**就二选一，减少硬性依赖。例：LLM 通路要么 cc-switch 代理、
  要么 `ANTHROPIC_API_KEY` 直连，任一条通即算过。
- 退出码区分"卡在人工"（2）与"真失败"（1），让 AI 能据此分支而不必解析文本。

相关：[[noteforge-bootstrap]]
