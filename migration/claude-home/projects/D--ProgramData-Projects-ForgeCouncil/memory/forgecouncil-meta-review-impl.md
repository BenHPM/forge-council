---
name: forgecouncil-meta-review-impl
description: 元评审框架三层实现：自检+盲区信号+维度发现，以点带面让审查体系自我发现盲区
metadata: 
  node_type: memory
  type: project
  modified: 2026-07-30T01:35:17.719Z
  originSessionId: 8abec665-bb44-4315-a412-84d8f5e0ac9f
---

# ForgeCouncil 元评审框架实现

**灵感来源**：Quant 项目评审后发现"知识管理"维度完全被遗漏——不是个别遗漏，而是结构性不可见。角色定义决定视野，没人被指派看"知识组织"。

**核心洞察**：任何形式化框架都无法从内部发现自身未定义的维度（哥德尔不完备定理映射）。解法不是"消灭盲区"，而是"让盲区可被发现"。

## 三层机制

1. **元评审自检（Layer 1）**：每次评审后自动运行 haiku 模型自检覆盖维度，有意跳过替代无意遗漏
2. **盲区信号检测（Layer 2）**：被动告警——同质化意见、无意遗漏维度、综合结论与角色反对矛盾、跨会话重复遗漏
3. **维度发现机制（Layer 3）**：`forge-council dimension-add` 让用户从痛点反推缺失维度

## 修改文件

| 文件 | 变更 |
|------|------|
| `models.py` | 新增 MetaReview, DimensionCoverage, BlindSpotSignal；DiscussionSession.meta_review |
| `engine.py` | META_REVIEW_PROMPT, `_meta_review()`, `_detect_signals_intra_session()`, 维度检查项注入 |
| `roles.py` | REVIEW_DIMENSIONS 加载, `get_dimension_checks()` (含去重逻辑) |
| `roles_data.yaml` | REVIEW_DIMENSIONS 12维度注册表；7角色第5检查项 |
| `store.py` | meta_reviews 表, save/load 扩展, `load_meta_reviews()`, markdown 元评审章节 |
| `cli.py` | `--meta-review/--no-meta-review`, `--meta-review-json`, `dimensions`, `dimension-add` 命令 |
| `skills/_shared/SKILL.md` | Step 6.3 元评审自检 |
| `skills/council/SKILL.md` | 元评审说明 + 新 CLI 选项 |
| `CLAUDE.md` | 更新命令文档和项目结构 |

## 设计关键决策

- **不新增角色枚举值**：给现有角色追加检查项，避免角色列表无限膨胀
- **haiku tier 元评审**：结构化分析不需要深度推理，最小化成本
- **去重逻辑**：`get_dimension_checks()` 只处理项目级维度（`dimension-add` 写入 `role_overrides.yaml`），内置维度已直接在 YAML prompt 中的维度不再通过此函数追加，彻底消除中英文 display_name 匹配问题
- **12 维度注册表**：code_architecture → documentation，含 display_name + description + default_roles
- **项目级扩展**：`dimension-add` 写入 `role_overrides.yaml`，不污染全局

**Why**：评审盲区是形式化框架的内生属性，只能迭代发现不能预知消除
**How to apply**：每次评审后查看 Meta-Review 章节，关注"Skipped/Omitted"和"Blind-Spot Signals"；跨会话反复出现的遗漏维度用 `dimension-add` 注册

[[forgecouncil-design-review-2026-07]] [[forgecouncil-usage-audit-2026-07]]
