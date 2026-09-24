---
name: interaction-profiles-methodology
description: 品类交互画像方法论——把隐性先验显性化为 KB 资产，阅读类试点已落地（4a62505），后续 init 注入+规则下沉
metadata: 
  node_type: memory
  type: project
  originSessionId: 74052338-965a-4fa4-b078-64602b361ccf
  modified: 2026-09-13T06:37:38.973Z
---

品类→交互方法论（用户 2026-09-13 提问驱动）：把"模型即兴发挥的涌现式好细节"（如阅读类导航栏自动变暗）显性化为品类画像，挂 HOS-Ralph 四条现有轨道：

1. **画像资产** `knowledge-base/harmonyos/interaction-profiles/<品类>.md`：导航/转场词汇表 + 验收条款，三段式（触发→实现→验收断言）。阅读类试点已落地（框架 commit 4a62505）
2. **init 注入**（待做）：init.ps1/PRD 模板加品类定位字段 → 画像词汇表作为设计规格硬约束
3. **规则下沉**（待做）：可静态检查条款 → check-engine 规则（如栏位稳定=兄弟节点架构不变量）
4. **模式收割**（待做）：打磨轮验收后固定动作，涌现好细节按三段式入库

**Why:** 先验不可复现、样例覆盖不全；画像让新 App 的交互从"看模型心情"变"画像钦定"，框架自我丰富靠 KB 资产累积。
**How to apply:** 新增品类时复制 reading.md 结构；Idiom-V6 打磨轮新教训按三段式回填；推广顺序=多品类→init 注入→规则下沉。相关：[[loop-engineering-framework]] [[avd-transition-verification-limits]]
