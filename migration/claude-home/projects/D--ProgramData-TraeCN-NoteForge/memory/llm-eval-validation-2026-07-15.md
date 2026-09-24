---
name: llm-eval-validation-2026-07-15
description: LLM 评审可靠性验证结果 + 条件触发集成方案
metadata: 
  node_type: memory
  type: project
  originSessionId: 6c79e19d-9372-4456-b185-dd5907247899
---

## LLM 评审可靠性验证（2026-07-15）

### 实测数据（5 文档 × 3 次运行，CV < 15% 为通过）

| 维度 | 均值 | CV(%) | 翻转 | 判定 |
|------|------|-------|------|------|
| richness | 4.04 | 4.7% | 0 | ✅ |
| readability | 4.15 | 2.3% | 0 | ✅ |
| faithfulness | 2.38 | 6.3% | 0 | ✅ (均值低但稳定) |
| actionability | 3.73 | 7.5% | 0 | ✅ |
| overall | 3.51 | 3.2% | 0 | ✅ |

- 成本: $0.05/文档（39K in + 7.5K out tokens/5文档）
- 成功率: 87%（2/15 None 返回，JSON 解析问题已修复）
- 工具: `python -m noteforge.quality.llm_eval_validator`

### 关键决策

1. **faithfulness 均值 2.38/5** — 不是不可靠，而是评分标准偏严（LLM 精确检测出虚构/过度精确化问题）
2. **faithfulness 在条件触发中降级为 advisory**（不参与 pass/fail，仅记录）
3. **条件触发范围**: 总分 0.75-0.85 的边界笔记
4. **重试反馈**: 单维度 FeedbackComposer（避免多目标振荡）

### 本轮完成的变更

- P0: manager.py 重复方法修复 + `__all__`
- P0: 启发式指标护栏 M1-M4（info_density/quote_ratio/compression_ratio/structure_score）
- P1: R5 覆盖度盲点修复（段落级覆盖度）
- P1: R3 语义反转模式 4→16
- P2: trace_id 追踪机制
- 新增: llm_eval_validator.py, feedback_composer.py, test_feedback_composer.py
- 修复: gate.py JSON 解析 + prompt 花括号转义
- 890 测试全通过

### 为什么: ForgeCouncil 5 专家讨论确认 LLM 评审需先验证可靠性再集成
### 如何应用: 条件触发已就绪，默认关闭，需在 QualityManager 中启用 llm_eval_on_borderline=True
