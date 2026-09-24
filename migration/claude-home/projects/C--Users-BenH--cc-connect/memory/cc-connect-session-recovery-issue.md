---
name: cc-connect-session-recovery-issue
description: 会话恢复问题 — 开发者已确认 bug 并规划修复，queue.mode=interrupt 已配置
metadata: 
  node_type: memory
  type: project
  originSessionId: d214d466-8d5c-4e73-b437-f54a5ff30070
---

# cc-connect 会话恢复问题（Issue #1498/#1499）

## 开发者判定结果（2026-07-06）

### Issue #1498
| 子问题 | 判定 | 状态 |
|---|---|---|
| 消息队列 | 已有方案，非 bug | ✅ 已配 `[queue].mode = "interrupt"` |
| auto-reset 清空历史 | 本地脚本问题 | ✅ 已修复 |
| 重启后 busy 标记残留 | **真 bug** | 🔧 派 dev 修复中 |
| --resume 失败无 fallback | **真 bug** | 🔧 派 dev 修复中 |

### Issue #1499
| 子问题 | 判定 | 状态 |
|---|---|---|
| API 400/429 不触发 error hook | **真 bug** | 🔧 复用 #557 错误分类逻辑 |
| Error 全文 append 进 history | **真 bug** | 🔧 将加 is_api_error=true + 120 chars 截断 |
| 连续 error 无检测 | **真 bug** | 🔧 将加 error_loop_threshold=3 |

## 已生效的配置

```toml
[queue]
mode = "interrupt"  # 新消息中断当前处理，不丢弃
```

## 待开发者修复后验收

- is_api_error=true 标记 + 120 chars 截断
- error_loop_threshold=3 连续错误自动重置
- busy 标记残留清除
- --resume 失败自动降级

**Why:** 跟踪开发者修复进度，修复后第一时间验收
**How to apply:** 开发者发布新版本后，逐项验证上述待修复项。我们被认可为 "perfect QA"
