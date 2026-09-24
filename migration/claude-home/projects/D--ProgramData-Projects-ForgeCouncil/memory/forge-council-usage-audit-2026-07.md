---
name: forge-council-usage-audit-2026-07
description: ForgeCouncil 实际使用场景评估结果 — 7个集成项目仅Quant有真实使用数据
metadata: 
  node_type: memory
  type: project
  originSessionId: 13abc969-fc28-4dc7-9259-d891ee889c84
  modified: 2026-07-29T05:54:21.558Z
---

## ForgeCouncil 使用审计 (2026-07-29)

### 实际使用数据
- **Quant**: 4次正式讨论 (7/13-7/24)，效果极突出 — 阻止错误决策、发现隐藏风险、催生验证实验
- **Idiom/Idiom-App/V3/V4/V5**: 配置了CLAUDE.md但0次使用
- **HOS-Ralph**: 配置了CLAUDE.md但0次使用
- **BalloonStamp**: 有Workflow脚本但0次使用

### 关键架构问题
1. **CLI绕过engine.discuss()的bug** — `_run_discuss_with_progress()`直接调用私有方法，L1经验记录被跳过，Quant DB的experiences表为空证实了此bug
2. **Skill/CLI双路径无桥接** — 6个领域skill走Agent路径，数据不进入持久化体系，L1/L2/L3断裂
3. **双重工厂** — engine.create_member()和members.create_member()并行，后者在CLI流中是死代码
4. **配置/模型分配断裂** — defaults.yaml修改不影响model_allocation.py的硬编码_TIER_MODEL_MAP
5. **VaultOrganizer角色不存在** — KnowledgeCouncil引用但AgentRole枚举无此项
6. **过期skill副本** — .claude/skills/council/SKILL.md比项目版本缺失关键功能

### 为什么6/7项目零使用
- Skill触发词广但不覆盖领域特定场景
- 领域skill走Agent路径不调用CLI，数据无法进入成长体系
- Workflow需用户主动触发，无自动机制

### Quant项目效果验证
- Council一致判定年化72.49%/夏普5.36与Spearman 0.039构成数学矛盾
- 否决7阶段因子×阶段矩阵方案
- 催生5+项验证实验(E1-E5)
- E3证实回测不可复现性(279.92% vs 261.23%)

### P0修复优先级
1. 修复CLI绕过engine.discuss()bug
2. 统一Skill执行路径到CLI（添加--type和--mode参数）
3. 删除过期.claude/skills/council/SKILL.md

### 测试覆盖缺口（QA代理补充）
- HIGH: members.py的auto_select_roster()/categorize_topic()无测试 — 控制专家选择和经验分类
- HIGH: json_utils.py的extract_json()无测试且有嵌套花括号bug（正则r'\{[\s\S]*?\}'遇{"a":{"b":1}}会截断）
- HIGH: test_model_allocation.py和test_e2e.py是非pytest脚本（用print+bare assert），15个检查CI不可见，e2e会发真实API调用
- MEDIUM: calibration._calibrate_experience()、engine._synthesize()/_record_experiences()、config._normalize_api_key()均无测试
- MEDIUM: test_library_usage_workflow发真实API调用，代理宕机会超时（导致165测试需109秒）
- 无conftest.py共享fixture；test_core.py和test_comprehensive.py大量重复

**Why:** ForgeCouncil的服务效果已在Quant项目上验证（9/10），但触达率极低（2/10），核心原因是架构-实际使用之间的鸿沟。
**How to apply:** 后续开发优先修复P0问题，统一执行路径，让所有skill产出进入持久化+成长体系。

### 修复状态 (2026-07-29 已完成)
**P0-1 已修复** — engine.discuss()添加on_progress参数，cli._run_discuss_with_progress()改为调用公共API，L1经验记录不再被跳过
**P0-2 已修复** — CLI添加--type(debate/developer/product/hiring/knowledge/research)和--mode(standard/checkpoint/autonomous/interactive/quick)参数，COUNCIL_TYPE_ROSTERS映射定义在cli.py，checkpoint/interactive模式发射FORGE_COUNCIL_MODE marker
**P0-3 已修复** — 过期.claude/skills/council/SKILL.md已用主版本覆盖（保留文件而非删除，因Claude Code从.claude/skills/加载）
**P1-4 已修复** — members.py移除create_member()/build_session()双重工厂，只保留auto_select_roster()/categorize_topic()；新增hiring/research/knowledge关键词策略；__init__.py更新导入
**P1-5 已修复** — config.py新增get_tier_models()桥接函数（读defaults.yaml providers.claude.models+env vars+DEFAULT_TIER_MODELS），model_allocation.resolve_model_id()使用它作为fallback
**P1-6 已修复** — json_utils.extract_json()用平衡花括号扫描替换lazy regex，正确处理嵌套对象和字符串内花括号
**P1-7 已修复** — skill文档tier默认值从"fast"改为"fable"，新增--type/--mode到options表，已同步到.claude/skills/
**验证:** 全部165个测试通过(152秒)，extract_json()嵌套用例单独验证通过

### P2修复状态 (2026-07-29 已完成)
**P2-8 已修复** — 新增roles_data.yaml作为规范数据源，roles.py改为从YAML加载(硬编码保留为fallback)，EvolutionWriter现在写YAML而非对roles.py做源码文本操作；requirements.txt新增pyyaml>=6.0；242测试通过
**P2-9 已修复** — engine.py新增_summarize_round()方法，用haiku模型对R2+前轮讨论摘要后注入(SUMMARIZE_FROM_ROUND=2)，_synthesize()仍接收完整逐字记录；截断fallback健壮；241测试通过
**P2-10 已修复** — 三个改进：(1)所有6个领域skill新增Step 6.5持久化桥接步骤，调用`forge-council discuss --persist-only --synthesis`将Agent路径结果写入持久化层；(2)CLI新增--persist-only和--synthesis参数实现该桥接；(3)council skill新增"When NOT to Use"和"Trigger Refinement"章节区分强/弱触发词；KnowledgeCouncil修复引用不存在的VaultOrganizer角色(改为DatabaseEngineer)
**项目扫描发现:** 8项目都配置了ForgeCouncil触发词，但只有Quant有实际使用数据；根因是CLAUDE.md触发词是"描述性"的("以下表达会自动触发")而非"指令性"的，Claude Code实际依赖skill的USE WHEN描述匹配；HOS-Ralph缺少/council skill引用
**验证:** 全部242测试通过(196秒)，--persist-only桥接功能单独验证通过
**测试覆盖:** 新增tests/conftest.py共享fixture，tests/test_coverage_gaps.py(50测试覆盖members/json_utils/config/engine)，tests/test_model_allocation.py重写为pytest类(15测试)

**Why:** ForgeCouncil的服务效果已在Quant项目上验证(9/10)，但触达率极低(2/10)，核心原因是架构-实际使用之间的鸿沟。P2修复后持久化桥接打通了Agent路径，触发词改进提升了匹配精度。
**How to apply:** 后续开发优先修复P0问题，统一执行路径，让所有skill产出进入持久化+成长体系。
