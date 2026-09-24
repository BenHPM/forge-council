---
name: cc-connect-noreply-gotcha
description: cc-connect 的 NO_REPLY 只抑制标记本身，前面的说明文字照常投递；停用定时任务用 enabled=false 而非提示词自我约束
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 74052338-965a-4fa4-b078-64602b361ccf
  modified: 2026-09-13T01:54:39.941Z
---

cc-connect 对 `NO_REPLY` 的处理：**只剥离标记本身，标记之前写的任何文字都会作为正常消息投递给用户**。

**Why:** 2026-09-13 Idiom-V6 简报哨兵（cron 7feba3a4）触发时，我在 NO_REPLY 前写了"状态未变……"的说明，结果被照常推送到飞书，用户看到"为什么还在发简报"。此前一天只改了提示词（加"循环已结束应长期静默"）试图让模型自我静默，任务仍保持 enabled，每 2h 唤醒一次——靠模型自律的静默不可靠。

**How to apply:**
- 哨兵/定时任务判定"无需回复"时，回复必须是**裸 NO_REPLY**，一个字都不能写在它前面。
- 要让 cron 任务永久安静，用 `cc-connect cron edit <id> enabled false`，不要指望改提示词让模型每次自己闭嘴。
- Idiom-V6 哨兵现状（2026-09-13 更新）：7feba3a4 已按实弹#37 新协议**重新启用**——读 `.ralph/exit-report.json` kind 分类决定上报（验证连败/配额/致命→立即上报后 rename `.reported.json` 确认；milestone/completed→静默，循环退场时已自发通知）。看门狗 e525268e 仍停用勿复启。
