---
name: forgecouncil-review-actions-2026-08
description: ForgeCouncil 六专家评审 Action Items 收尾——维度活性(Item5)+L2/L3数据门槛(Item6)+L1失败显性化(Item2)，325测试全绿
metadata: 
  node_type: memory
  type: project
  originSessionId: 82dd88cf-7452-46ed-8e0f-6f10e4a57888
  modified: 2026-08-03T11:46:21.934Z
---

# ForgeCouncil 六专家评审 Action Items 收尾（2026-08，3 提交）

承接 [[forgecouncil-p1-architecture-hardening]]，把评审 Action Items 里剩余的 ForgeCouncil 侧条目全部落地：

| 提交 | 条目 | 内容 |
|------|------|------|
| 078b542 | **Item 5 维度活性** | `dimensions --activity`：以完整 REVIEW_DIMENSIONS 注册表为种子（零命中维度才可见，history 模式只看出现过的不够），聚合 covered/skipped；covered==0 → `deprecated-eligible`，skipped≥50% → `often-skipped`；支持 `--json`。解决"维度注册表只增不减" |
| 755d080 | **Item 6 L2/L3 数据门槛** | `RoleMemory.count_sessions()` 数 growth DB 去重讨论场次；`calibrate --min-sessions N` 与 `evolve --min-sessions N` 门槛（默认 0 保持旧行为）。`--min-calibrations` 单独不够——5 次校准分布在一两场讨论里照样拟合噪声。calibrate 输出会显示 growth DB 已积累场次 |
| f5ce9df | **Item 2 L1 失败显性化** | `_record_experiences` 失败原来从 discuss() 冒泡，CLI 报 `FORGE_COUNCIL_DONE=failed` + API 代理排查指引——误导（讨论已成功，只是 L1 记账失败）。现在标记 session `partial` + 精确原因（partial_reasons 持久化+日志），完成的结果保留并保存。既不静默吞掉，也不谎报全失败 |

**Why**：评审批评（"无数据门槛，拿噪声拟合噪声""维度只增不减""L1 静默失败饿死 L2/L3"）都指向同一个问题——自我提升机制的诚实性。这三项让增长系统既不夸大也不漏报。

**How to apply**：
- 加新维度先看 `dimensions --activity` 的命中率；零命中考虑修剪而非只加。
- 自动化/定时校准进化链路上，给 `calibrate`/`evolve` 传 `--min-sessions` 显式设置地板，别依赖默认 0。
- L1 失败后 session 是 `partial`，消费方按 partial 分支处理（可接受或重试），不要当 clean success。

测试基线：325 passed（Item 5 +2，Item 6 +6，Item 2 +2）。[[forgecouncil-p1-architecture-hardening]] [[forge-council-design-review-2026-07]]
