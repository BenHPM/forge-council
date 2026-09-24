---
name: cc-connect-server-error-not-triggering-reset
description: 讯飞500/额度耗尽走result事件而非error事件，auto-reset hook不触发，会话卡死需手动重置
metadata: 
  node_type: memory
  type: project
  originSessionId: 43070025-cf38-48b4-be59-4189479b8fb3
  modified: 2026-07-24T09:07:47.750Z
---

cc-connect 的 `auto-reset-on-error.ps1` hook 只在 `event="error"` 时触发。但讯飞网关返回的 API 错误（500 EngineInternalError code 10012、403 AccessDenied 免费额度耗尽）在 claude stream-json 里以 `result` 事件的 `server_error`/`isApiErrorMessage=true` 形式返回，**不触发 error hook**。

**症状**：飞书消息发出后机器人长时间无响应（像卡住），日志里 turn_duration 动辄 5 分钟+，turn response 是 API Error 500，但 auto-reset.log 没有对应记录。

**典型场景**（2026-07-24 HOS）：会话 jsonl 历史 1258 行/5.5MB，input_tokens 已达 128005 接近讯飞 128K 上限 → 讯飞返回 EngineInternalError；同一会话早些时候还出现过 `403 AccessDenied: Free quota exhausted`（glm-5.2 免费额度耗尽）。两者叠加。

**手动重置方法**（保留 history，只清 agent_session_id 让下次起新会话）：
1. 备份 `sessions/<project>_<hash>.json` → `.bak3`
2. Python 脚本：把 `sessions.s1.agent_session_id` 移入 `past_agent_session_ids`，置 `agent_session_id=None`（文件有 BOM，用 `utf-8-sig` 读、`utf-8` 写）
3. `scripts/restart-cc.ps1` 重启 cc-connect（强制杀进程，不优雅保存，所以磁盘改动生效）

**Why**：error hook 触发条件与讯飞错误返回路径不匹配，是 [[cc-connect-empty-response-fix]] 同源问题的新表现。

**How to apply**：HOS/任何项目"卡住无响应"时，先 `tail logs/cc-connect-stdout.log | grep "turn response"` 看是不是 API Error，再看 `logs/auto-reset.log` 末尾有没有当次重置记录——没有就说明走了 server_error 路径，需手动重置。相关方法论见 [[scheduled-task-popup-investigation]]。
