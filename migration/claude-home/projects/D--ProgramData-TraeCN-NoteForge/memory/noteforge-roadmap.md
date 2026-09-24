---
name: noteforge-roadmap
description: v5.1 后续迭代路线 — 5 梯队优化方向，按收益/风险排序
metadata: 
  node_type: memory
  type: project
  originSessionId: f587377f-c375-4d4a-9d18-49ba28943861
---

## NoteForge 后续迭代路线（v5.1.0 基线，2026-07-09）

### 梯队 1：测试继续补全（零风险，高收益）

| 模块 | 行数 | 新增测试 |
|------|------|---------|
| `cli/commands.py` | 610 | 36（mock engine，验证各 run_xxx 路由） |
| `intelligence/knowledge_index.py` | 344 | 31（mock jieba，验证搜索/标签/列表） |
| `batch/auto_pipeline.py` | 486 | 30（mock engine，验证断点续传逻辑） |
| `batch/bilibili.py` | 248 | 23（验证 load_urls + 进度追踪） |
| `sources/asr.py` | 461 | 36（验证路径解析 + 环境检测） |

目标：425 → 581 ✅（超出目标 ~475）

### 梯队 2：大文件拆分（低风险，中等收益）✅

| 文件 | 原行数 | 拆分方案 | 状态 |
|------|--------|---------|------|
| `cli/commands.py` | 610 | 按功能域拆为子包 `cli/commands/{_shared,check,search,sources,synthesis,podcast,batch_cmd,single_note}.py` | ✅ |
| `core/prompt_builder.py` | 581 | `CONTENT_TYPE_CONFIG` 拆到 `core/prompts/content_types.py` | ✅ |
| `integration/feishu.py` | 498 | `md_to_blocks` → `feishu_blocks.py`，`match_category` → `feishu_category.py` | ✅ |
| `batch/auto_pipeline.py` | 486 | subprocess → 直接 `LLMNoteEngine` API 调用 | ✅ |

### 梯队 3：测试文件重组（零风险，可维护性提升）✅

| 原文件 | 行数 | 拆分结果 |
|---------|------|---------|
| `test_extracted_modules.py` | 888 | 拆为 8 个文件（test_models/test_domain_classifier/test_quality_manager/test_audio_handler/test_batch_processor/test_external_sync/test_media_downloader/test_module_integration） |
| `test_pipeline.py` | 714 | 拆为 15 个文件（test_bilibili/test_transcript_preprocessor/test_note_formatter/test_quality_gate/test_quality_gate_rules/test_quality_gate_config/test_category_match/test_md_to_blocks/test_chunking/test_clean_config/test_validate_structure/test_video_mapping/test_platform_detection/test_domain_detection/test_prompt_building） |

### 梯队 4：架构级优化（中风险，长期收益）

| 优化 | 状态 |
|------|------|
| `auto_pipeline` 去 subprocess | ✅ 直接调用 LLMNoteEngine API |
| `noteforge/config.py` | ✅ NoteForgeConfig 集中配置 + PathConfig |
| `sources/local.py` + SourceRegistry | ✅ LocalSource + 4b BatchSource 抽象（YouTube/Bilibili/音频平台/Podcast 统一路由） |
| 依赖注入 | 🔄 进行中 — engine.__init__ 直接 import/实例化子系统，需改为构造函数注入 |
| 类型标注强化 | 🔄 进行中 — 关键接口需添加 Protocol/ABC |
| 4b BatchSource 抽象 | ✅ 5 个 Source 实现 + SourceRegistry.match() + CLI/auto_pipeline 统一接入 + 47 新测试 |

### 梯队 5：质量系统增强（领域驱动）✅

| 优化 | 状态 |
|------|------|
| R5 覆盖度模糊匹配改进 | ✅ 滑动窗口 → jieba 分词 + 连续词拼接匹配 + 滑动窗口回退 |
| LLM 评审自动化 | ✅ 已就绪 — QualityManager._record_trend() 已集成，QualityTrend.record() 支持 llm_eval 字段，等待首次 LLM 调用填充 |
| 质量趋势追踪 | ✅ QualityTrend flat JSON 持久化（output/logs/quality_trend.json），原子写入，支持 domain/since/min_score 过滤 + 统计摘要 |
| 规则可配置化 | ✅ R5 阈值（fatal/major）从 YAML 加载，非硬编码 |

### 已归档（v5.0-v5.1 重构期间已完成）

- ✅ 包骨架 + 基础设施统一（Commit 1）
- ✅ 模块迁移 + import 路径替换（Commit 2）
- ✅ PipelineContext + CLI 解耦 + Source ABC（Commit 3）
- ✅ engine 瘦身 + Pipeline stages 提取（Commit 4）
- ✅ quality/gate.py 深度拆分为 9 个文件
- ✅ scripts/ 兼容层删除（仅剩 README.md）
- ✅ feishu_sync.py + compare_notes.py 迁入 noteforge 包
- ✅ 324 → 581 测试（新增 cli_commands/knowledge_index/auto_pipeline/bilibili_batch/asr 共 156 题）
- ✅ v5.1.0 版本发布
- ✅ 复审修复（2026-07-09）：
  - critical: auto_pipeline `mode=ct` 应为 `engine.configure(content_type=ct)`（mode 只在 meeting 时有效）
  - should-fix: config.py base_dir 默认值 `.parent` → `.parents[1]`（指向 video-to-text/ 而非 noteforge/）
  - should-fix: SYNC_SCRIPT 指向已删除的 scripts/ 目录 → 改为模块名检查
  - should-fix: _create_engine() 每次重建 → 加全局缓存
  - minor: R5 major-issue 描述硬编码 "低于80%底线" → 改为 `{major_threshold:.0%}`
- ✅ ASR 发现 2 个 bug：process_episode 未定义 disable_speaker 变量、load_config 中文引号 regex 不匹配实际中文引号

**Why:** 新会话可直接按梯队推进，无需重新探索
**How to apply:** 按梯队 1→5 顺序推进；每个梯队独立可交付；完成后更新此文件

[[noteforge-project]]
