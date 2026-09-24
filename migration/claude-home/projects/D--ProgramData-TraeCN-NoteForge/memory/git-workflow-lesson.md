---
name: git-workflow-lesson
description: 本地是主开发环境，远程只是脱敏备份，绝不应该 reset 本地去对齐远程
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 960bc4b3-c787-4eef-84fe-1e4360c664f4
---

2026-07-10 教训：`git reset --hard origin/main` 导致本地开发历史丢失，需要用 force push 恢复。

**规则**：
- 本地 main 是唯一的事实来源（source of truth）
- 远程只是脱敏后的在线备份
- 如果需要同步远程内容，用 `git pull --rebase` 或 `git fetch + git rebase`
- 绝不用 `git reset --hard` 对齐远程
- 推送时用 `git push --force`（本地优先）
- 两个窗口并行开发时，各自提交后 force push 即可，不用先 merge/rebase

**为什么这次出问题**：
- 另一个会话的提交（0540f93/e7ac4ee/1d7eb6f/5dc1604）只在本地
- 远程版本落后
- 我错误地 reset 本地到远程，丢失了这些提交
- 最终通过 quality-engine-work 分支恢复，再 force push 修复

**How to apply**:
下次遇到推送冲突时，直接 `git push --force` 而不是调整本地。
