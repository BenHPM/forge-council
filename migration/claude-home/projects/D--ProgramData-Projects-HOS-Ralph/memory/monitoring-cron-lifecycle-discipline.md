---
name: monitoring-cron-lifecycle-discipline
description: 完结任务必须删除其监控 cron；周期提醒仅用于未完结任务（用户多次强调）
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 74052338-965a-4fa4-b078-64602b361ccf
  modified: 2026-09-13T06:35:53.794Z
---

用户多次要求（2026-09-13 再次明确）：自动化任务**完成后必须停止其周期监控/提醒**；周期提醒只用于**未完结**任务的进度防遗忘。

**Why:** 2026-09-13 Idiom-V6 循环已完结数日，循环哨兵 cron 仍在按 2h 周期投递消息打扰用户（7feba3a4 简报 + e525268e 看门狗，已删）。NO_REPLY 协议只能抑制单次内容，挡不住周期本身。

**How to apply:**
1. 建 cc-connect cron/timer 时，在描述里写明终止条件（何时该删）
2. 任务完结的同一回合（exit-report kind=completed/blocked-*、用户确认收尾），主动 `cron del` 对应监控，不留"下次再说"
3. 用户报告"还在收到消息"时，第一步 `cron list` 清理，而不是解释协议设计
4. 周期监控的合理形态：未完结任务 → 周期提醒；完结任务 → 立即删除
