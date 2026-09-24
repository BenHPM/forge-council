---
name: transparent-dev-mode
description: 透明开发模式实践记录——当前会话直接作为 agent 替代 ralph.ps1 后台 loop
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 6a6e4c3f-4508-476d-aaf0-52f75833019b
---

# 透明开发模式 vs ralph.ps1 后台 loop

## 实践结论

**透明开发模式更高效**，尤其在功能开发阶段。

## 对比

| 维度 | ralph.ps1 后台 loop | 透明开发模式 |
|------|-------------------|-------------|
| 可见性 | ❌ 黑盒，只能看 git log | ✅ 每步可见可审查 |
| 可控性 | ❌ 只能等迭代结束 | ✅ 随时干预调整 |
| Token 效率 | ❌ 每次迭代重建上下文 | ✅ 上下文持续积累 |
| 编译验证 | ❌ 需等 verify-all | ✅ 随时 devecocli build |
| 并行能力 | ❌ 串行单 agent | ✅ 可用 Agent tool 并行 |
| 适合场景 | 大量重复性修复（如 any→具体类型） | 功能开发 + 质量改进 |

## 关键发现

1. **ralph.ps1 的 8 次迭代**（184→0 ERROR）花了约 1 小时，但没推进任何新任务。因为 integration 阶段的 prompt 让 agent 优先修 ERROR 而非做 T048+。
2. **透明模式 1 次会话**完成了 T048（触感反馈）+ 编译修复（15→0 编译错误），约 30 分钟。
3. **devecocli build** 是关键能力——编译反馈从 5 分钟降到 10 秒级。
4. **Agent tool 并行**让 6 个游戏页面的触感集成同时进行，而不是串行逐个改。

## ralph.ps1 仍适合的场景

- 夜间无人值守的批量修复
- 编译错误自动修复循环
- check-engine ERROR 清零循环

## ralph.ps1 摩擦优化（2026-07-03）

已实施的 5 项优化：
1. phases.json / build_plan.md 内存缓存 — 避免每轮迭代 5+ 次 Get-Content+ConvertFrom-Json
2. AutoCommit 3 次重试 + 退避 — 解决 Windows git 锁定 (exit=141)
3. knowledge-search 结果缓存 — 同一任务描述不重复调 node
4. requirement-sync 文件变更检测 — SPECS/ 无变更时跳过
5. 缓存失效：agent 运行后自动 Reset-FixPlanCache

## How to apply

功能开发阶段用透明模式（当前会话=agent）；批量质量修复阶段可启动 ralph.ps1 后台 loop。两者不矛盾，按场景选择。参见 [[loop-engineering-framework]]

## 框架修复记录（本次会话）

3 卡点 + 5 摩擦已修复：
- 卡点1: visual-review 字段名映射 description→message
- 卡点2: verify-all/integration-verify 消费 crash markers
- 卡点3: Apply-Dedup 实际过滤（非仅注释）
- 摩擦1: 结构化上下文提取（非尾部 800 字符）
- 摩擦2: knowledge-search.js 集成 + fallback
- 摩擦3: requirement-sync 移入循环 + 60s 节流
- 摩擦4: SKIP→ERROR 状态区分
- 摩擦5: baseline-compare 集成到 integration-verify

额外修复：PowerShell `??` 操作符兼容性（5.1 不支持）、Apply-Dedup null 防护
