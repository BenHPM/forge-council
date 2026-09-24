---
name: agent
description: CLAUDE.md 列了7个文档路径但Agent从不读取，文档变成摆设
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 7af246a7-6e4d-455f-85d2-018e87c66620
---

CLAUDE.md 第17-23行列出了 `docs/01-07` 全部文档路径，但 Agent 实际工作流是：读 PROMPT.md → 读 CLAUDE.md → 读代码 → 写代码。不会主动去读 `docs/` 下的任何文件。

**Why:** 文档存在 ≠ 文档被使用。Agent 的上下文窗口有限，只会加载显式指令中要求读取的内容。如果 PROMPT.md 没有在任务步骤中要求"先读 docs/01-PRD"，Agent 就不会读。

**How to apply:**
1. **只保留 Agent 会读的文档**：PROMPT.md（入口）+ CLAUDE.md（规范）+ 必要时在 PROMPT.md 任务步骤中显式要求读取的文档
2. **删除无人读取的文档**：技术文档（信息已在代码中）、迭代计划（用 git log 替代）、已知问题（bug 已修复）
3. **如果文档对开发有影响，必须在 PROMPT.md 的任务步骤中写明"读取 xxx.md 后再开发"**
4. **文档精简原则**：一个文档如果 Agent 不读、你也不常参考，就不该存在
