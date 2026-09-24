---
name: forgecouncil-hos-blindspot-upgrade
description: HOS-Ralph暴露3盲区→新增3维度+2信号+4角色检查项
metadata: 
  node_type: memory
  type: project
  originSessionId: 82dd88cf-7452-46ed-8e0f-6f10e4a57888
  modified: 2026-08-01T11:18:53.766Z
---

HOS-Ralph 项目讨论后暴露3个未解决风险，推动 ForgeCouncil 升级：

## 新增3个评审维度
1. **ai_completion_honesty** (AI完成诚实性) — AI是否过早声明完成、是否承认不确定性、建议是否附带可验证的完成标准。默认角色: TheOpponent, QaTester
2. **review_boundedness** (评审有界性) — 评审范围是否有明确边界、完成标准是否可判定、超时是架构约束还是运维绕过。默认角色: SystemArchitect, TheOpponent, ProductManager
3. **verification_feasibility** (验证可行性) — 提出的验证手段本身是否已验证、checksum/断言是否在目标环境可执行、验证假设是否成立。默认角色: QaTester, DevOpsEngineer, TheOpponent

## 新增2个盲区信号
1. **premature_completion** — synthesis声明"完成"但无角色提出ground-truth gate，severity=high
2. **unvalidated_verification** — 提出验证方法(checksum/test/gate)但无人质疑其在目标环境的可行性，severity=medium

## 角色框架新增4个检查项
- TheOpponent #6: Reflexive Verification — 验证手段本身是否可行
- QaTester #6: Verification Feasibility — checksum在目标环境是否可执行
- DevOpsEngineer #7: Review Boundedness — 评审范围是否有界
- SystemArchitect #7: AI Completion Honesty — AI声明完成时是否有ground-truth gate
- ProductManager #5: Review Boundedness — 无界评审是scope creep

## 元模式
三个盲区的共同模式：**建议的自反性验证** — 讨论产出了"应该做X"的建议，但没人追问"X本身是否可行/可靠"。这比维度缺失更深，是元问题。

**Why:** HOS-Ralph真实使用暴露了ForgeCouncil维度注册表的盲区，这些不是理论推演而是实战反馈。
**How to apply:** 后续项目使用ForgeCouncil时，这3个维度会自动出现在meta-review的维度覆盖检查中，2个新信号会自动检测。[[forgecouncil-execution-reliability-dimension]] 是同类升级的先例。
