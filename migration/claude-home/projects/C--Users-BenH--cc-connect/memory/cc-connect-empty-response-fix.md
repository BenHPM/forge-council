---
name: cc-connect-empty-response-fix
description: 讯飞 MaaS 超 token 返回 HTTP 200 空响应 — 已通过 auto-reset 修复
metadata: 
  node_type: memory
  type: feedback
  originSessionId: d214d466-8d5c-4e73-b437-f54a5ff30070
---

## 根因
讯飞 MaaS API 在上下文超 ~196K-202K token 时，有时返回 HTTP 200 空响应（而非 400/429）。

## 已修复
`auto-reset-on-error.ps1` 匹配 `empty or malformed response` 和 `context_window_exceeded`，自动清空会话。

## 仍存在
- cc-switch `auto_failover_enabled = 0`，讯飞挂掉不自动切 DeepSeek
- cc-switch 不验证 200 响应体是否为空

**Why:** 关键故障模式记录，避免重复排查
**How to apply:** 遇到 "empty or malformed response" 先查是否超 token，auto-reset 应自动触发。长上下文工作建议切 DeepSeek（1M context）
