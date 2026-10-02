---
name: forgecouncil-p1-architecture-hardening
description: ForgeCouncil 2026-08 P1架构加固完成——可靠接缝+健康检查+评审有界性+项目身份碰撞检测，311测试全绿
metadata: 
  node_type: memory
  type: project
  modified: 2026-08-03T10:22:43.550Z
  originSessionId: 82dd88cf-7452-46ed-8e0f-6f10e4a57888
---

# ForgeCouncil P1 架构加固（2026-08，4 次检查点提交）

六专家深度评审（本会话）的对外服务稳定性 Action Items 已按迭代模式（每步先测后提交）全部落地。提交轨迹：

| 提交 | 内容 |
|------|------|
| 5042268 | **可靠接缝** `_call_with_reliability` 统一所有模型调用（详见 [[forgecouncil-call-seam-gap]]） |
| 50af074 | **fail-fast 健康检查** `check_health()` haiku探针(max_tokens=1, 15s封顶)喂熔断器；CLI `--no-health-check`；`iscoroutinefunction` 守卫跳过 mock 引擎 |
| a1adb80 | **评审有界性** `DiscussionSession.completion`(complete/partial/failed)+`partial_reasons`+`DiscussionRound.was_partial` 一等公民；`discussion_timeout` 整场截止（到期干净收尾仍合成）；`response_budget_words` 协议级输出预算注入每个成员 prompt；CLI `--discussion-timeout`/`--max-words`；`FORGE_COUNCIL_DONE=partial` 标记；store v4 迁移持久化有界状态 |
| 0037daf | **项目身份** origin=git repo root（`rev-parse --show-toplevel`）修复深目录误检测(M4)；`.project-marker` 存 sha256 origin 指纹，同名不同 origin 自动隔离到 `<name>-<hash8>` 并记 `redirected_from`；显式命名（project_name/env FORGE_COUNCIL_PROJECT）绝不重定向；`forge-council project` 诊断命令 |

**Why**：评审指出的核心问题——"30min 墙钟是运维绕过不是架构约束""目录名推断会碰撞/误检测"。P1 把超时/预算/身份全部从外部约定变成引擎内的一等架构约束。

**How to apply**：
- 新增模型调用必须走 `_call_with_reliability`；新增讨论级上限走 `discussion_timeout`/`response_budget_words` 而非外部 kill。
- 消费方（skill/cron）按 `session.completion` 分支：partial 可接受或重试，勿当 clean success。
- 项目隔离永远以 origin 指纹为准，目录名只是显示名；碰撞时数据在 hash 目录，marker 里 `redirected_from` 指回原名。

测试基线：311 passed（P1 前 289，+22：11 有界性 + 2 CLI + 9 身份/碰撞）。

[[forgecouncil-call-seam-gap]] [[forge-council-design-review-2026-07]]
