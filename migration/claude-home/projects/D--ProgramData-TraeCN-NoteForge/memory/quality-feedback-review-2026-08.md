---
name: quality-feedback-review-2026-08
description: 两轮 ForgeCouncil 评审 + 10 项改进实施完成（B1-B3 + P0-1~P0-4 + P1-1~P1-3）
metadata: 
  node_type: memory
  type: project
  originSessionId: 1808d03a-c69a-4fd6-b319-f711751fe1f6
  modified: 2026-08-01T16:59:40.817Z
---

# 质量系统+反馈循环 综合评审及修复（2026-08-01/02）

## 评审结果
两轮 ForgeCouncil（SystemArchitect + SoftwareDeveloper + QaTester + TheOpponent）识别了 5 个 P0 + 多个 P1/P2 问题。核心结论：P0 修复方向正确但运营不完整，需 B1-B3 Blocker 解锁无人值守部署。

## 已完成的 10 项改进

| # | 项目 | 核心变更 |
|---|------|---------|
| B1 | EvalFailure discriminated subtypes | FailureClass 枚举（RETRYABLE/TERMINAL/DEGRADED），reason→class 自动推导 |
| B2 | auto_pipeline 显式状态机 | STOP/SKIP/DEGRADE/ABORT 四策略 + ERROR_POLICY_MAP + degraded 状态 |
| B3 | feishu_sync can_sync() | 5 项独立验证（长度/section/拒绝/标记/实体密度），不信任上游 |
| P0-1 | Token 估算校准 | 15% SAFETY_MARGIN + _last_input_chars 遥测 |
| P0-2 | Provider-native 拒绝信号 | Claude stop_reason / OpenAI finish_reason + content_filter 检测 |
| P0-3 | Experience Log 生命周期 | 90天抑制/180天归档/60天未触发降权 + experience_lifecycle.py |
| P0-4 | MockLLMProvider | 可编程响应/序列/错误模拟 + 预定义工厂 |
| P1-1 | 跨块实体漂移 | _check_entity_drift（人名消失>2 + 术语未延续>2） |
| P1-2 | 温度策略外化 | note_generation_rules.yaml temperature_policy + GenerationConfig.should_freeze_temperature() |
| P1-3 | Provider 契约测试 | anthropic-version 固定 + 13 项响应格式契约测试 |

## 关键文件
- `noteforge/quality/models.py` — EvalFailure + FailureClass
- `noteforge/quality/gate.py` — FailureClass 路由
- `noteforge/batch/auto_pipeline.py` — 状态机 + ERROR_POLICY_MAP
- `noteforge/integration/feishu_sync.py` — can_sync()
- `noteforge/core/llm_providers.py` — stop_reason/finish_reason + 遥测
- `noteforge/core/prompt_builder.py` — SAFETY_MARGIN + experience 过滤
- `noteforge/engine/stages/generate.py` — should_freeze_temperature + _check_entity_drift
- `noteforge/engine/stages/config.py` — temperature_policy
- `noteforge/quality/experience_lifecycle.py` — 新模块
- `noteforge/quality/mock_llm.py` — 新模块

## 测试
- 新增 113 个测试，总计 1540 全通过
- 新测试文件: test_eval_failure, test_auto_pipeline_policy, test_feishu_sync_can_sync, test_experience_lifecycle, test_mock_llm, test_entity_drift, test_temperature_policy, test_provider_contract

## 未覆盖风险 → 已全部实现（2026-08-02）

| # | 风险 | 实现方案 | 关键文件 |
|---|------|---------|---------|
| Risk-1 | ASR 错误传播 | assess_transcript_quality() 噪声密度/重复/短文本/说话人标记 | transcript_preprocessor.py |
| Risk-2 | Prompt Caching 失效 | _check_experience_cache_impact() hash 变更检测 | prompt_builder.py |
| Risk-3 | 飞书 API 部分失败 | _mark_partial/_clear_partial 半同步状态追踪 | feishu_sync.py |
| Risk-4 | 重试成本爆炸 | DEFAULT_TOKEN_BUDGET=500K + 分块预算追踪 | generate.py |
| Risk-5 | Experience Log 注入 | is_entry_safe() 注入模式/控制字符/超长拦截 | experience_lifecycle.py |
| Risk-6 | 多 Provider 阈值 | _PROVIDER_PROFILE 配置化过滤阈值 | llm_providers.py |
| Risk-7 | 8-12h 运行恢复 | _validate_progress + 原子写入 + 损坏备份 | auto_pipeline.py |

## Why: 评审发现原始 P0 修复方向正确但运营不完整，尤其是无人值守场景缺乏显式失败策略
## How to apply: 无人值守部署前需确认 B1-B3 已覆盖；can_sync() 在飞书同步前自动执行；MockLLMProvider 用于 CI 回归测试
