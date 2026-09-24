---
name: noteforge-gate-fp-fix-2026-08-10
description: 2026-08-10 谢赛宁 7h 访谈实测——质量门禁误报否决忠实笔记的 4 个规则缺陷修复
metadata:
  node_type: memory
  type: project
  originSessionId: b72c3f62-7ac3-4d62-bcb7-2b172e3701df
  modified: 2026-08-10T08:18:21.262Z
---

2026-08-10 用 B站 7h 访谈（BV1tew5zVEDf，谢赛宁/世界模型/AMI Labs）实测，发现**质量门禁规则误报否决了忠实笔记**（0.80 → 0.70 → 0.75 → 修后 0.9848 通过并保存）。核心教训：**门禁误报不是"笔记质量差"，是规则逻辑缺陷**。修复了 4 类规则缺陷：

1. **R3 语义反转逻辑缺陷**（rules_factual.py）：原逻辑"笔记有正向词 + 原文无反向词 → 判反转"天然误报（6 条 medium/fatal：创新/融合/独特，原文不需要出现相反词）。重写为**双方极性都在场且互相矛盾**才判定 + 否定词感知（"不是黑箱"≠对"黑箱"的断言）；合并同义极性对（非黑箱↔可解释性强 不是反转）；**medium=低置信疑似只上报不评分不拦门禁**，仅 fatal 级高置信反转评分/拦门禁。

2. **R9 引用原话被打分**（rules.py）：忠实引用嘉宾原话（"每个人都应该…"）被当"过度泛化"降级 medium 仍扣分，7 条打穿 R9 分数。修复：**in-quote 泛化 = 说话人原话，直接跳过**（引用保留是正确行为）。

3. **R11/R12 人名提取碎片误报**（names.py，两轮）：贪婪正则把句子碎片当人名 → major+medium 误报风暴。修复：`is_plausible_person_name()` 结构过滤器 = 剥离尾"自/不" + `_FRAGMENT_SUBSTR` 强子串（原文/明确/人名/的人/前面/当时/担心/要求/说法/原话/自己）+ 首字黑名单（+可）+ 尾字黑名单（+才）+ startswith 非人名词。**关键设计：子串过滤用针对性集合而非全 NON_PERSON_WORDS**，否则会误杀"于老师/马毅老师/沈教授"等称谓。

4. **gate fatal 判定过严**（gate.py）：`fatal_passed = all(rule.passed)` 把任意严重度 issue 当致命。改为**只统计 fatal 级 issue**——对齐文档（R5 仅 <30% 为 fatal、R3 medium=低置信需人工确认）。

附带修复：
- **ASR 同音对扩充**：贾樟柯(真名) vs 原文"贾樟科"（柯/科同音）→ FUZZY_PAIRS 加 柯↔科，正确降级为 medium ASR 差异提示。
- **token_manager 负成本**（8/10 上午已修）：cached>input 时 clamp 为 0，见 commit 62c784a 之后。

**Why**: 门禁的设计目标是拦截虚构/失真，但规则误报会把 6h 流水线的产出全部拒掉（零产出）。修复后单条忠实笔记 0.98 通过。
**How to apply**:
- 新增规则/正则过滤时：先在真实笔记上跑 R11/R12 提取，确认不误杀真实称谓（于老师等）。
- R3 若未来要恢复 medium 评分，需先解决跨主题共现噪音（笔记"合作" vs 原文"制裁"在不同语境）。
- 相关：[[noteforge-pipeline-test-2026-08-09]] [[cc-switch-declarative-model-config-2026-08-10]] [[noteforge-project]]
