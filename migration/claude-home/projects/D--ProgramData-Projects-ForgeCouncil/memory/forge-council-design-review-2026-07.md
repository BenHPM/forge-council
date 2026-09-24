---
name: forge-council-design-review-2026-07
description: ForgeCouncil 多专家设计评审结果 — 12项未发现的设计不合理+3项Opponent补充
metadata: 
  node_type: memory
  type: project
  modified: 2026-07-29T07:22:06.295Z
  originSessionId: ff376b74-1a26-4dc7-9716-f11f0bbe0919
---

## ForgeCouncil 设计评审 (2026-07-29)

4 专家并行评审：SystemArchitect / DevOpsEngineer / SecurityArchitect / TheOpponent

### P0 — 必须立即修复
- **C1 经验孤岛**：RoleMemory per-project 隔离导致 L1/L2/L3 阈值永远达不到。修复：两层存储——DiscussionStore per-project，RoleMemory cross-project（~/.forge-council/growth/experiences.db）
- **H1 Persist-Only L1 死代码**：session.rounds=[] 导致 _record_experiences() 立即返回。Skill 路径（主要入口）零 L1 经验。修复：新增 --member-responses 参数或 synthesis-based recording

### P1 — 高优先级
- **C2 API Key 明文持久化**：store.py:124 model_dump() 含 api_key。修复：ModelConfig 序列化排除 api_key
- **H2 _model_allocation 猴子补丁**：Pydantic model_dump() 丢弃该属性。修复：正式字段
- **H3 2-tier/4-tier 直接矛盾**：defaults.yaml TheOpponent=strong(opus) vs ROLE_TIER_DEFAULT TheOpponent=HAIKU。修复：统一到 4-tier

### P2 — 中优先级
- **H4 L1/L2/L3 认知闭环**：position=reasoning_summary 相同值，L2 同模型自评，无外部 ground truth。修复：L2 引入第三方评估或人类反馈
- **H4a Calibration 慈善偏差**：prompt 说"for your own growth"诱导 confirmed/partial。修复：中性化 prompt
- **H5 提示注入无边界标记**：topic/context 直接拼入 prompt。修复：用 <user-topic> 边界标记
- **M3 Evolution 写全局源树**：pip upgrade 销毁进化，跨项目污染。修复：per-project role_overrides.yaml
- **N1 TheOpponent=HAIKU 压制异议**：异议者用最弱模型。修复：至少 FABLE 或 SONNET

### P3 — 低优先级
- **M1** rounds 表 INSERT OR REPLACE 累积重复行
- **M2** time.sleep 阻塞 async
- **M4** 项目名称 CWD 深度目录误检测
- **N3** _sanitize_name 跨平台大小写不一致
- **L1** 双 Markdown 生成器+混合语言

### 核心洞察
数据架构的根本错误：把**讨论历史**（项目上下文）和**角色经验**（角色属性）混在同一隔离层。正确拆分：DiscussionStore per-project + RoleMemory cross-project + Evolution per-project override。此拆分同时解决 C1+H1+M3。

**Why:** 之前审计修复的都是表层 bug（CLI 绕过、双重工厂等），这次评审发现了架构级设计矛盾——数据隔离哲学、成长系统认知闭环、配置双源矛盾。这些是"反复修复同类问题"的根因。
**How to apply:** 后续开发按 P0→P1→P2→P3 顺序修复。C1（两层存储）是解锁成长系统的前提，应最先实施。
