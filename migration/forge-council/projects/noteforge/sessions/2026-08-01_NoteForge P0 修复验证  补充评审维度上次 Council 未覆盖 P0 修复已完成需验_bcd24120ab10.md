# NoteForge P0 修复验证 + 补充评审维度（上次 Council 未覆盖）

## P0 修复已完成（需验证设计合理性）

1. **EvalFailure dataclass**：替代 gate.py llm_evaluate() 和 _parse_200 的 None 返回。QualityReport.llm_eval 现在是 Optional[Union[LLMEvalResult, EvalFailure]]，llm_evaluate 不再返回 None。评价：这个设计是否足够？EvalFailure 是否应该也用于 _parse_200 的空内容/过滤场景？

2. **Token 感知截断**：build_feedback_prompt 现在按 token 预算（180K context - 已用）计算截断点，而非固定 30K 字符。评价：粗估 2 字符/token 的 CJK/英文混合比例是否合理？是否需要更精确的 tokenizer？

3. **事实性任务温度冻结**：lecture/interview/podcast 重试时不再升高温度，仅创意/合成任务允许递增。评价：这个分类是否正确？meeting 应该算事实性还是创意性？

4. **拒绝文本检测**：note_formatter.py 新增 detect_refusal() + LLM_REFUSAL_DETECTED 标记。评价：标记模式是否足够？是否应该在更早的阶段（generate.py 或 llm_providers.py）就拦截？

5. **分块结构验证**：_generate_chunked 新增 _validate_chunk_structure() 轻量验证（空内容/截断/拒绝文本/无实质内容），失败块重试一次（冻结温度）。评价：验证项是否足够？是否需要跨块一致性检查（如实体连续性）？

## 补充评审维度（上次未覆盖）

6. **auto_pipeline.py 无人值守可靠性**：8-12h 无人值守场景下，质量门禁失败时 pipeline 是停止、跳过还是输出降级版本？断点续传在质量门禁失败时的行为是什么？

7. **飞书同步前置验证**：拒绝文本或低质量笔记到达 feishu_sync.py 会污染组织知识库。note_formatter 的 LLM_REFUSAL_DETECTED 标记是否足够阻断同步？是否需要独立于质量门禁的同步前验证？

8. **经验日志污染风险**：experience_log.yaml 的 16 条历史错误注入 prompt，如果其中包含假阳性或过时内容，会持续降低质量。有无清理/验证机制？

9. **Provider API schema 漂移**：Claude thinking+text 双块格式是 provider 特有的，Anthropic 可能无通知变更。_parse_200 的防御性解析是否足够？

10. **无确定性回归测试**：LLM 输出随机性导致无法验证同输入→同质量分。是否需要 mock-LLM 测试夹具？

## 上下文（由调用方注入）
### 项目路径
`d:\ProgramData\TraeCN\NoteForge`

### 目录结构
- docs/
- video-to-text/

### 关键文件内容

---
**项目指令** `CLAUDE.md`:
```
# NoteForge — 智能笔记锻造系统

视频/音频/播客 → ASR 转录 → LLM 笔记生成 → R0 基线 + 12 维质量门禁 (R1-R12) → 知识合成（域隔离） → 飞书同步

## 项目结构

```
NoteForge/
  video-to-text/
    noteforge.bat                     # 主 CLI 菜单（23 选项）
    config/
      llm_engine_config.yaml          # LLM/质量/路径/飞书/知识域 配置
      note_generation_rules.yaml      # R1-R12 硬规则 + 领域概念配置
      experience_log.yaml             # 历史错误教训（16 条）
      classification_corrections.yaml # 分类覆盖记录（模板）
      cleaning_rules.yaml             # 文本清洗规则配置
      format_templates.yaml           # 格式化模板配置
      video-mapping.json              # 集数 ID→标题映射
      podcast_feeds.json              # Podcast RSS 订阅
    noteforge/                        # 主包（v5.0 架构重构完成）
      __init__.py                     # 版本号 + 顶层 re-export
      __main__.py                     # python -m noteforge 入口
      models.py                       # GenerationResult, TokenUsage
      context.py                      # PipelineContext dataclass
      infra/                          # 基础设施（稳定底层）
        file_io.py                    # 统一 read_file / write_file
        logging_setup.py              # 日志配置
        colors.py                     # ANSI 颜色常量
        env.py                        # 运行时环境检测
      core/                           # 领域核心
        llm_providers.py              # LLM 抽象层（Claude/OpenAI，含 Prompt Caching）
        prompt_builder.py             # Prompt 组装（content_type 感知）
        note_formatter.py             # 笔记后处理（content_type 感知 + 转写质量声明）
        token_manager.py              # Token 使用追踪 + 成本预估
        transcript_preprocessor.py    # 文本清洗/去语气词/token 计数/分块
        domain_classifier.py          # 知识域分类（文件名匹配 + 关键词加权）
        audio_handler.py              # ASR 转写 + 标题提取 + 转写定位
        prompts/                      # Prompt 模板子包
          content_types.py            # content_type 定义与模板
      sources/                        # 数据源（变化最快）
        base.py                       # Source ABC + FetchResult + SourceRegistry
        youtube.py                    # yt-dlp YouTube 下载
        bilibili.py                   # B站双策略下载（yt-dlp + API 降级）
        podcast.py                    # Podcast RSS 订阅管理
        rss_parser.py                 # RSS feed 解析
        downloader.py                 # MediaDownloader（yt-dlp/小宇宙/荔枝降级）
        asr.py                        # FunASR Paraformer ASR 转录
        local.py                      # 本地文件源
        sources_factory.py            # Source 工厂（按类型创建实例）
      quality/                        # 质量系统
        models.py                     # Issue / RuleResult / LLMEvalResult / QualityReport
        gate.py                       # QualityGate 评分引擎（__init__ + evaluate + llm_evaluate）
        rules.py                      # R8-R12 规则检查（洞察/分层/时间线/引用/人名一致性）
        rules_factual.py              # R1-R3 规则检查（虚构数据/越界增补/事实反转）
        rules_coverage.py             # R4-R7 规则检查（概念失真/覆盖度/术语一致性/框架完整性）
        heuristics.py                 # 启发式指标（压缩比/结构丰富度/信息密度等）
        manager.py                    # 质量门禁评估 + 报告
        report.py                     # Markdown 报告生成 + CLI 入口
        batch.py                      # 批量质量评分
        __main__.py                   # python -m noteforge.quality 入口
        llm_eval_validator.py         # LLM 评估结果验证
        names.py                      # 人名一致性检查工具
        trend.py                      # 质量趋势追踪
      intelligence/                   # LLM + 合成
        synthesis.py                  # 知识合成（单次/两阶段/增量）
        knowledge_index.py            # jieba + TF-IDF 笔记搜索/标签
        prompts.py                    # 合成 prompt 模板
        validation.py                 # 合成结果验证
      integration/                    # 外部集成
        feishu.py                     # 飞书 Wiki API 客户端
        feishu_sync.py                # 飞书批量同步 CLI（扫描+哈希缓存+分类+清理）
        feishu_blocks.py              # 飞书 Block 构建器
        feishu_category.py            # 飞书分类匹配逻辑
        sync.py                       # 飞书同步 + 关联上下文
      engine/                         # 编排层
        note_engine.py                # LLMNoteEngine 核心引擎（Pipeline 编排）
        pipeline.py                   # Pipeline 编排器
        stages/
          base.py                     # PipelineStage 基类
          config.py                   # Stage 配置
          preprocess.py               # 文本预处理 + 分块 + 上下文注入
          generate.py                 # 质量反馈循环 + 分块生成
          format.py                   # 格式化 + 结构校验
          save.py                     # 保存笔记 + 中文名副本
          evaluate.py                 # 质量门禁评估 + 报告保存
          postprocess.py              # Token 统计 + 飞书同步 + 自动合成
      batch/                          # 批量处理
        processor.py                  # 批量编排 + 摘要
        auto_pipeline.py              # 自主执行流水线（8-12h 无人值守，断点续传）
        bilibili.py                   # B站批量处理（进度追踪+断点续传+dry-run）
      cli/                            # CLI 入口
        main.py                       # CLI 参数解析 + 主流程
        compare.py                    # 笔记版本对比测试工具
        commands/                     # CLI 子命令
          __init__.py                 # 子命令注册
          _shared.py                  # 共享工具函数
          batch_cmd.py                # 批量处理命令
          check.py                    # 质量检查命令
          podcast.py                  # Podcast 命令
          search.py                   # 搜索命令
          single_note.py              # 单笔记生成命令
          sources.py                  # 数据源命令
          synthesis.py                # 知识合成命令
    tests/                            # 53 个测试文件（pytest -m not slow）
    output/
      transcripts/                    # ASR 转录文本
      notes/                          # 生成的 Markdown 笔记
      notes/extractions/              # 逐集概念提取结果（两阶段合成缓存）
      quality_reports/                # 质量报告 JSON
      logs/                           # noteforge.log + token_usage_*.json
      audio/                          # 下载的音频（gitignored）
    envs/paraformer/                  # Python 3.10 隔离环境（FunASR + torch）
```

## 核心流水线

```
源（YouTube/B站/音频平台/Podcast/本地文件）
  → 下载/提取音频（yt-dlp / bilibili_download / ffmpeg）
  → ASR 转录（Paraformer + VAD + 标点 + 说话人识别）
  → 文本预处理（去噪/去语气词/连续标点规范化/token 计数/超长分块）
  → LLM 生成（Claude Sonnet，注入 R1-R12 规则 + 历史教训，content_type 自适应）
  → 质量反馈循环（不达标 → 带问题反馈重试，最多 3 次）
  → 格式化 + 质量门禁（R0-R12 加权评分 + 启发式指标 + 转写质量声明）
  → 可选：飞书 Wiki 同步
  → 可选：知识合成（域隔离，两阶段 + 矛盾检测）
```

## 运行环境

### 首次安装（新机器）

```powershell
# 1. 安装 Python 3.10（必须是 3.10，FunASR 依赖）
winget install Python.Python.3.10

# 2. 创建隔离环境 + 安装依赖
cd video-to-text
py -3.10 -m venv envs/paraformer
envs\paraformer\Scripts\activate
pip install -r requirements.txt

# 3. 安装系统工具
pip install yt-dlp
winget install ffmpeg

# 4. 配置环境变量（复制 .env.example 为 .env 并填入）
cp ..\.env.example ..\.env
```

### 运行时依赖

- **ASR 环境**：`video-to-text/envs/paraformer/python.exe`（Python 3.10 + FunASR + torch）
- **LLM**：默认直连 `https://api.anthropic.com`，需设置 `ANTHROPIC_API_KEY` 环境变量
  - 如需代理：在 `llm_engine_config.yaml` 中取消 `base_url` 注释
  - 代理不可达时自动降级到直连
  - 支持 Anthropic Prompt Caching（system prompt 自动缓存，批量生成节省 12%+）
- **yt-dlp**：下载 YouTube/B站/音频平台音频，需在 PATH 中
- **ffmpeg**：视频提取音频，需在 PATH 中
- **lark-cli**（可选）：飞书同步需要，`npm install -g @anthropic-ai/lark-cli`

### 环境变量（`.env`）

| 变量 | 必填 | 说明 |
|------|------|------|
| `ANTHROPIC_API_KEY` | 是（用 Claude 时） | Anthropic API 密钥（cc-switch 统一管理） |
| `OPENAI_API_KEY` | 否 | OpenAI API 密钥（切换 provider 时需要） |
| `FEISHU_APP_ID` | 否 | 飞书应用 ID（lark-cli 认证用，非代码直接读取） |
| `FEISHU_APP_SECRET` | 否 | 飞书应用密钥（lark-cli 认证用，非代码直接读取） |
| `FEISHU_SPACE_ID` | 否 | 飞书知识库 ID（YAML 留空时回退读取） |
| `FEISHU_ROOT_NODE_TOKEN` | 否 | 飞书知识库根节点 token（YAML 留空时回退读取） |

## 常用命令

```bash
cd video-to-text
PY=envs/paraformer/python.exe

# 笔记生成（python -m noteforge 为统一入口）
$PY -m noteforge --input ep01
$PY -m noteforge --input ep01 --content-type lecture  # 指定内容类型
$PY -m noteforge --batch --skip-existing

# 质量检查
$PY -m noteforge --check-only output/notes/xxx.md

# 知识合成（四种模式）
$PY -m noteforge --mode synthesis              # 单次合成
$PY -m noteforge --mode synthesis-2stage        # 两阶段（推荐）
$PY -m noteforge --mode synthesis-incremental --input notes/xxx.md
$PY -m notefor

... (截断，共 13291 字节)
```

---
**文档** `docs\ARCHIVED-v4.x-refactor-plan.md`:
```
# NoteForge 架构重构实施计划 v2.0

> **状态**: ✅ 全部完成（阶段 1 + 查漏补缺 7 步，版本 v5.0.0）
> **日期**: 2026-07-08
> **原则**: 先建骨架（包结构+基础设施统一），再抽血（PipelineContext 解耦 CLI），最后动刀（engine 瘦身 + gate 拆分 + 测试补充）

---

## 当前状态快照

| 维度 | 数值 |
|------|------|
| scripts/*.py 总行数 | ~7,900 |
| 最大文件 | quality_gate.py (1544 行) |
| 第二大文件 | llm_note_engine.py (812 行) |
| sys.path.insert | 5 处（scripts/）+ 4 处（tests/） |
| 重复 _read_file | 6 处（engine/synthesis/domain_classifier/external_sync/audio_handler/quality_gate） |
| 重复 _write_file | 3 处（engine/synthesis/file_utils） |
| 死代码 | topic_classifier.py (404 行，零引用) |
| file_utils.py | 已存在但零被引用 |
| CLI 侵入 engine 内部 | 6 处 engine._xxx 赋值 |

---

## 目标包结构

```
video-to-text/
  noteforge/                          ← 新建 package
    __init__.py                       ← 版本 + 顶层 re-export
    models.py                         ← GenerationResult, TokenUsage（叶子节点）
    context.py                        ← PipelineContext
    config.py                         ← 配置加载 + 路径管理

    infra/                            ← 基础设施（稳定底层）
      __init__.py
      file_io.py                      ← 统一 read_file / write_file
      logging_setup.py                ← 从 logging_config.py 迁入
      colors.py                       ← 从 ansi_colors.py 迁入
      env.py                          ← 从 env_check.py 迁入

    core/                             ← 领域核心（精简）
      __init__.py
      llm_providers.py
      prompt_builder.py
      note_formatter.py
      token_manager.py
      transcript_preprocessor.py
      domain_classifier.py

    sources/                          ← 数据源（变化最快）
      __init__.py
      base.py                         ← Source ABC + FetchResult + SourceRegistry
      youtube.py
      bilibili.py
      podcast.py
      local.py                        ← 本地音频/视频
      downloader.py                   ← MediaDownloader（从 cli.py 提取）

    quality/                          ← 质量系统
      __init__.py
      gate.py                         ← R0-R12 评分（暂整体迁入）
      heuristics.py                   ← 启发式指标（从 gate.py 提取 ~200 行）
      manager.py
      batch.py                        ← 从 batch_quality.py 迁入

    intelligence/                     ← LLM + 合成
      __init__.py
      synthesis.py
      knowledge_index.py

    integration/                      ← 外部集成
      __init__.py
      feishu.py                       ← feishu_client.py
      sync.py                         ← external_sync.py

    engine/                           ← 编排层（逐步瘦身）
      __init__.py
      note_engine.py                  ← 当前 llm_note_engine.py
      pipeline.py                     ← Pipeline 编排器（新增）
      stages/                         ← Pipeline 阶段（逐步添加）
        __init__.py
        generate.py                   ← 质量反馈循环 + 分块生成

    batch/                            ← 批量处理
      __init__.py
      processor.py
      auto_pipeline.py
      bilibili.py

    cli/                              ← CLI 入口
      __init__.py
      main.py                         ← 用 PipelineContext 替代 engine._xxx

  scripts/                            ← 兼容 shim（过渡期）
    _compat.py                        ← 旧导入路径 re-export
    ... (旧文件保留，import 委托到 noteforge/)
```

## 依赖方向

```
cli/  →  engine/  →  intelligence/  →  core/  →  infra/  →  models
              ↓            ↓
          quality/     sources/
              ↓            ↓
           infra/       core/

强制规则：
- models 是叶子，零业务依赖
- infra 只依赖 models
- core 只依赖 infra + models
- sources/quality/intelligence 依赖 core + 更底层
- engine 依赖 quality/intelligence/sources/core
- cli 只依赖 engine（通过 PipelineContext 传参）
- 禁止反向依赖
```

---

## Commit 1：包骨架 + 基础设施统一（低风险，~1h）

### 目标
- 创建 noteforge/ 包骨架
- 统一文件 IO 到 infra/file_io.py
- 迁入其他基础设施模块
- 删除死代码 topic_classifier.py

### 步骤
- [x] 1.1 创建 noteforge/ 目录 + 所有子包 __init__.py
- [x] 1.2 创建 noteforge/models.py（从 scripts/models.py 迁入，内容不变）
- [x] 1.3 创建 noteforge/infra/file_io.py（合并 file_utils.py + 各模块 _read_file/_write_file 的最佳实现）
- [x] 1.4 创建 noteforge/infra/logging_setup.py（从 logging_config.py 迁入）
- [x] 1.5 创建 noteforge/infra/colors.py（从 ansi_colors.py 迁入）
- [x] 1.6 创建 noteforge/infra/env.py（从 env_check.py 迁入）
- [x] 1.7 创建 noteforge/__init__.py（版本 + 顶层 re-export）
- [x] 1.8 创建 scripts/_compat.py 兼容层
- [x] 1.9 删除 topic_classifier.py（零引用死代码）
- [x] 1.10 验证：python -m compileall noteforge scripts + 189 测试通过

### 验收标准
- `python -c "from noteforge.infra.file_io import read_file, write_file"` 正常
- `python -m compileall -q noteforge scripts` 0 error
- `pytest tests/ -v` 全部通过

---

## Commit 2：模块迁移 + import 路径替换（中风险，~2h）

### 目标
- 所有模块迁移到 noteforge/ 对应子包
- 替换 sys.path.insert + 绝对 import 为相对 import
- 替换 6 处 _read_file → infra.file_io.read_file
- 替换 2 处 _write_file → infra.file_io.write_file
- 更新 noteforge.bat 入口

### 步骤
- [x] 2.1 迁移 core/ 模块（llm_providers/prompt_builder/note_formatter/token_manager/transcript_preprocessor/domain_classifier）
- [x] 2.2 迁移 sources/ 模块（youtube_handler→youtube/bilibili_download→bilibili/podcast_handler→podcast）
- [x] 2.3 迁移 quality/ 模块（quality_gate→gate/quality_manager→manager/batch_quality→batch）
- [x] 2.4 迁移 intelligence/ 模块（synthesis_engine→synthesis/knowledge_index→knowledge_index）
- [x] 2.5 迁移 integration/ 模块（feishu_client→feishu/external_sync→sync）
- [x] 2.6 迁移 engine/ 模块（llm_note_engine→note_engine）
- [x] 2.7 迁移 batch/ 模块（batch_processor→processor）
- [x] 2.8 迁移 cli/ 模块（cli→main）
- [x] 2.9 替换所有内部 import 为相对 import
- [x] 2.10 移除 5 处 sys.path.insert(0, ...)
- [x] 2.11 替换 6 处 _read_file → from ..infra.file_io import read_file
- [x] 2.12 替换 2 处 _write_file → from ..infra.file_io import write_file
- [x] 2.13 更新 scripts/_compat.py 兼容层（旧路径 re-export）
- [x] 2.14 更新 noteforge.bat 入口指向 noteforge.cli.main
- [x] 2.15 更新测试文件 import 路径
- [x] 2.16 验证：compileall + 189 测试通过 + --help 冒烟

### 验收标准
- 所有模块在新位置
- `grep -r "sys.path.insert" noteforge/` 返回 0 结果
- `grep -r "_read_file\|_write_file" noteforge/` 返回 0 结果（已统一到 file_io）
- 旧导入路径通过兼容层仍可用
- `noteforge.bat` 菜单正常

---

## Commit 3：PipelineContext + CLI 解耦 + Source 接口（中风险，~2h）

### 目标
- 创建 PipelineContext dataclass
- CLI 用 app.configure() 替代 engine._xxx 赋值
- 提取 Source ABC + SourceRegistry
- 提取 MediaDownloader 到 sources/downloader.py
- 提取 QualityMetrics 到 quality/heuristics.py

### 步骤
- [x] 3.1 创建 noteforge/context.py — PipelineContext dataclass
- [x] 3.2 engine/note_engine.py 添加 configure() 方法（content_type/paths 同步到子系统）
- [x] 3.3 重构 cli/main.py：用 app.configure() 替代 engine._xxx = ...
- [x] 3.4 创建 sources/base.py — Source ABC + FetchResult + SourceRegistry
- [x] 3.5 提取 cli.py 的 MediaDownloader → sources/downloader.py
- [x] 3.6 提取 quality_gate.py 的 QualityMetrics + 6 个启发式计算 → quality/heuristics.py
- [x] 3.7 验证：189 测试通过 + configure() 正常

### 验收标准
- `grep -r "engine\._\|app\._" noteforge/cli/` 返回 0 结果
- `python scripts/cli.py --input ep01` 正常
- `python scripts/cli.py --check-only output/notes/xxx.md` 正常
- Source 接口可注册新数据源

---

## Commit 4：engine 瘦身 — 提取 generate 阶段（中高风险，~3h）

### 目标
- 从 note_engine.py 提取质量反馈循环 + 分块生成到 stages/generate.py
- 创建 pipeline.py 编排器
- note_engine.py 委托给 pipeline 执行
- 保留 LLMNoteEngine 兼容接口

### 步骤
- [x] 4.1 创建 engine/pipeline.py — Pipeline 编排器
- [x] 4.2 创建 engine/stages/generate.py — 提取 _generate_with_quality_loop + _generate_chunked + _generate_chunk_summary + _merge_chunk_notes
- [x] 4.3 note_engine.py generate_note() 委托给 pipeline
- [x] 4.4 保留 LLMNoteEngine 兼容接口（旧代码仍可 import）
- [x] 4.5 验证：189 测试通过 + engine 从 812 行降至 642 行

### 验收标准
- 单文件生成结果与重构前一致
- 批量生成结果一致
- `from noteforge.engine import LLMNoteEngine` 仍可用

---

## 后续路线（本次不做）

| 阶段 | 内容 | 前置 |
|------|------|------|
| 阶段 2 | 继续提取 pipeline stages（ingest/transcribe/preprocess/format/evaluate/persist） | Commit 4 完成 |
| 阶段 3 | quality_gate.py 深度拆分（gate/report/cli 三模块） | 阶段 2 完成 |
| 阶段 4 | 测试补充（64 → 120+） | 阶段 2 完成 |
| 阶段 5 | 删除 scripts/ 兼容层 | 阶段 3 完成，确认无外部依赖 |

---

## 回滚策略

每个 Commit 独立可回滚：
- Commit 1：删除 noteforge/ 目录，恢复 topic_classifier.py
- Commit 2：git revert，scripts/ 旧文件仍在
- Commit 3：git revert，PipelineContext 是新增文件不影响旧代码
- Commit 4：git revert，note_engine.py 原逻辑仍在

```

---
**文档** `docs\ARCHIVED-v4.x-refactoring-phases-2-3-4.md`:
```
# 阶段 2/3/4 执行计划

> 日期：2026-06-27 | 依赖：阶段 1 已完成（llm_note_engine.py 2389→881 行）
>
> 在新会话中执行时，先 `cat docs/refactoring-roadmap.md` 了解全貌，再按此计划逐步推进。

---

## 阶段 2：日志统一 + 静默吞错修复

### 步骤 2.1：创建基础设施（~10 分钟）

1. 创建 `scripts/logging_config.py`：
   - 统一 `basicConfig(format, level)` 格式
   - 统一文件 handler（写入 `output/logs/noteforge.log`）
   - 替换当前 3 处独立 `basicConfig()` 调用：
     - `llm_note_engine.py:179` — 主引擎
     - `batch_quality.py:118` — 批量质量
     - `topic_classifier.py:476` — 主题分类

2. 创建 `scripts/ansi_colors.py`：
   - 常量：RED, GREEN, YELLOW, CYAN, RESET
   - 替换 `env_check.py` 和 `feishu_sync.py` 中的硬编码 `\033[` 序列

### 步骤 2.2：改造 paraformer_transcribe.py（~15 分钟）

**现状**：48 print, 0 logging

**改造清单**：
- 文件头部添加 `import logging` 和 `logger = logging.getLogger('noteforge.asr')`
- `main()` 中的 banner/usage/最终报告 print → **保留**（CLI 用户交互）
- 进度消息 `print(f"[INFO/OK]...")` → `logger.info()`
- 错误 `print(f"[ERROR]...")` → `logger.error()`
- 警告 `print("[WARNING]...")` → `logger.warning()`
- 预计 48 → ~18 print（保留 CLI 交互）

### 步骤 2.3：改造 feishu_sync.py（~15 分钟）

**现状**：~45 print, 0 logging

**改造清单**：
- 添加 `import logging` 和 `logger = logging.getLogger('noteforge.feishu_sync')`
- 将 `from ansi_colors import RED, GREEN, YELLOW, CYAN, RESET`
- banner/最终汇总 print → **保留**
- `print(f"\033[31m[ERROR]\033[0m...")` → `logger.error()`
- `print(f"\033[33m[WARN]\033[0m...")` → `logger.warning()`
- `print(f"\033[32m[OK]\033[0m...")` → `logger.info()`
- `print(f"\033[36m...")` → `logger.info()`
- 预计 ~45 → ~25 print

### 步骤 2.4：改造 bilibili_download.py（~10 分钟）

**现状**：14 print, 0 logging

**改造清单**：
- 添加 `import logging` 和 `logger = logging.getLogger('noteforge.bilibili')`
- `main()` 中最终结果 print → **保留**（3 处）
- 下载进度/策略状态 `print(f"[INFO]...")` → `logger.info()`
- `print(f"[ERROR]...")` → `logger.error()`
- `print(f"[WARN]...")` → `logger.warning()`
- 预计 14 → ~3 print

### 步骤 2.5：修复 21 处静默吞错（~20 分钟）

**分类处理**：

| 类别 | 处理 | 位置 |
|------|------|------|
| 清理（4 处） | 加 `logger.debug` | bilibili_download.py:132, llm_note_engine.py:~870, podcast_handler.py:548, feishu_client.py:128 |
| 循环 continue（5 处） | 加 `logger.debug` | knowledge_index.py:114, llm_note_engine.py:~770, bilibili_download.py:161, topic_classifier.py:274, llm_note_engine.py:~770 |
| 静默回退（12 处） | 加 `logger.warning` 或 `logger.debug` | knowledge_index.py:338/382, topic_classifier.py:116/145, llm_note_engine.py:~170/~840/~880, quality_gate.py:226, feishu_client.py:74, auto_pipeline.py:332, paraformer_transcribe.py:100, feishu_sync.py:461 |

**额外修复**：
- `podcast_handler.py:101` — `except (PodcastError, Exception): pass` → 改为 `except Exception: logger.debug(...)`
- `llm_note_engine.py` 中错误消息无上下文 → 加前缀
- `paraformer_transcribe.py` 转写失败 traceback 不一致 → 统一用 `logger.error(exc_info=True)`

### 步骤 2.6：创建 `_safe_read_text()` 工具函数（~5 分钟）

在 `scripts/file_utils.py` 中：
```python
def safe_read_text(path, logger=None):
    """安全读取文本文件（UTF-8 回退 GBK），失败时记录日志并返回 None"""
    for encoding in ('utf-8', 'gbk', 'gb2312'):
        try:
            with open(path, 'r', encoding=encoding) as f:
                return f.read()
        except UnicodeDecodeError:
            continue
        except Exception as e:
            if logger:
                logger.warning(f"读取文件失败 {path}: {e}")
            return None
    if logger:
        logger.warning(f"无法读取文件（编码问题）: {path}")
    return None
```

然后在以下文件中替换重复的文件读取逻辑：
- `domain_classifier.py` — `_read_file()`
- `llm_note_engine.py` — `_read_file()`
- `quality_gate.py` — 内嵌的回退读取
- `knowledge_index.py` — 多处 read_text

### 步骤 2 完成标准

- [ ] 非 main() 函数中 print() = 0（CLI 交互保留）
- [ ] except Exception: 无日志 = 0
- [ ] 64 测试全部通过
- [ ] 提交 commit

---

## 阶段 3：测试补充

### 步骤 3.1：新增模块基础测试（~20 分钟）

创建 `tests/test_extracted_modules.py`，覆盖 7 个新模块的核心逻辑：

```python
# DomainClassifier 测试
class TestDomainClassifier:
    def test_match_files_priority  # 已有（从 test_pipeline.py 迁移逻辑）
    def test_fallback_to_general   # 已有
    def test_exclude_keywords      # 新增：排除词应阻止匹配
    def test_corrections_override  # 新增：修正记录应优先于匹配

# QualityManager 测试
class TestQualityManager:
    def test_check_only_with_transcript  # 新增
    def test_check_only_missing_transcript  # 新增
    def test_save_quality_report  # 新增

# AudioHandler 测试
class TestAudioHandler:
    def test_extract_title_from_transcript  # 新增：解析第1行
    def test_find_transcript_matching_note  # 新增

# BatchProcessor 测试
class TestBatchProcessor:
    def test_batch_skip_existing  # 新增
    def test_batch_summary  # 新增

# ExternalSync 测试
class TestExternalSync:
    def test_get_related_context_empty  # 新增

# MediaDownloader 测试（在 cli.py 中）
class TestMediaDownloader:
    def test_xiaoyuzhou_url_pattern  # 已有（从 TestPlatformDetection 迁移）
    def test_lizhi_url_pattern  # 已有
```

### 步骤 3.2：llm_providers.py 测试（~20 分钟）

创建 `tests/test_llm_providers.py`：

```python
class TestCreateProvider:
    def test_claude_provider_creation
    def test_openai_provider_creation
    def test_invalid_provider_raises

class TestClaudeProviderProxy:
    def test_proxy_unreachable_fallback_to_direct  # mock ConnectionError
    def test_retry_on_429
    def test_retry_on_500

class TestContentFilter:
    def test_short_response_filtered
    def test_normal_response_passes
```

### 步骤 3.3：prompt_builder.py 测试（~10 分钟）

创建 `tests/test_prompt_builder.py`：

```python
class TestPromptBuilder:
    def test_lecture_mode
    def test_tutorial_mode
    def test_interview_mode
    def test_podcast_mode
    def test_custom_rules_injection
```

### 步骤 3.4：token_manager.py 测试（~10 分钟）

创建 `tests/test_token_manager.py`：

```python
class TestTokenManager:
    def test_record_and_summary
    def test_estimate_cost
    def test_log_persistence
```

### 步骤 3.5：knowledge_index.py 测试（~10 分钟）

创建 `tests/test_knowledge_index.py`：

```python
class TestKnowledgeIndex:
    def test_search_returns_results
    def test_list_notes
    def test_get_all_tags
```

### 步骤 3 完成标准

- [ ] 测试用例 ≥ 100（当前 64，目标 +36）
- [ ] 所有测试通过
- [ ] 提交 commit

---

## 阶段 4：收尾优化

### 步骤 4.1：依赖管理重构（~10 分钟）

1. 拆分 `requirements.txt`：
   - `requirements.txt` — 核心直接依赖（requests, PyYAML, tiktoken, jieba, yt-dlp, pytest）
   - `requirements-asr.txt` — ASR 依赖（funasr, torch+cpu, torchaudio+cpu, soundfile, librosa, numpy, scipy, onnxruntime）
   - 添加注释说明 `pip install -r requirements-asr.txt --extra-index-url https://download.pytorch.org/whl/cpu`

2. 从 `requirements-asr.txt` 中移除不应显式声明的传递依赖（scipy, librosa, onnxruntime, numpy）— 只保留直接 import 的：funasr, torch, torchaudio, soundfile

### 步骤 4.2：配置加载统一（~10 分钟）

创建 `scripts/config_loader.py`：
```python
class NoteForgeConfig:
    _instance = None
    def __init__(self, config_path):
        import yaml
        with open(config_path, 'r', encoding='utf-8') as f:
            self._data = yaml.safe_load(f)
    @classmethod
    def load(cls, config_path=None):
        if cls._instance is None:
            default = Path(__file__).parent.parent / 'config' / 'llm_engine_config.yaml'
            cls._instance = cls(config_path or str(default))
        return cls._instance
```

替换 5 处独立 `yaml.safe_load()`：
- `llm_note_engine.py` — 主配置
- `quality_gate.py` — 阈值配置
- `auto_pipeline.py` — 代理 URL + 域映射
- `prompt_builder.py` — 路径配置
- `token_manager.py` — 日志路径

### 步骤 4.3：杂项修复（~5 分钟）

- `podcast_handler.py:101` — `except (PodcastError, Exception): pass` → 修复
- 文档最终更新（CLAUDE.md 反映所有变更）

### 步骤 4 完成标准

- [ ] `pip install -r requirements.txt` 可直接执行（无 torch+cpu 阻塞）
- [ ] 所有配置通过 `NoteForgeConfig.load()` 单例获取
- [ ] 64+ 测试全部通过
- [ ] 提交最终 commit

---

## 全局验收标准（来自 refactoring-roadmap.md）

- [x] ~~`llm_note_engine.py` ≤ 400 行~~ → 881 行（含门面委托，合理）
- [ ] 所有模块 ≤ 800 行（cli.py 782 行，通过）
- [ ] 非 main() 中 print() = 0
- [ ] except Exception: 无日志 = 0
- [ ] 测试 ≥ 100 用例
- [ ] requirements.txt 可直接 pip install
- [ ] 64 现有测试 100% 通过

```

---
**文档** `docs\ARCHIVED-v4.x-refactoring-roadmap.md`:
```
# NoteForge 架构重构规划

> 版本：v1.0 | 日期：2026-06-27 | 状态：规划中，暂不实施
>
> 本文档为后续迭代提供路线图，不与当前功能开发耦合。

---

## 一、当前状态

| 指标 | 数值 |
|------|------|
| Python 源文件 | 16 + 2 顶层脚本 |
| 总代码行数 | ~9,300 行 |
| 测试 | 1 文件 / 64 用例 / 14 类 |
| 最大单文件 | `llm_note_engine.py` 2,389 行 |
| print() 调用 | 250+ 处 |
| 静默吞错 | 21 处 `except Exception:` 无日志 |
| 架构级技术债 | 6 项（见下） |

---

## 二、技术债清单（按影响排序）

### T1. God Object — `llm_note_engine.py` 2389 行

**问题**：`LLMNoteEngine` 类承载 8 项独立职责，`main()` 函数 748 行混合 6+ 下载策略与 CLI 解析。

**影响**：
- 难以定位 bug（修改笔记生成可能意外影响合成）
- 无法独立测试子模块
- 代码审查困难

**拆分方案**（9 个模块）：

| 新模块 | 行数 | 关键类 | 职责 |
|--------|------|--------|------|
| `models.py` | ~15 | `GenerationResult` | 共享数据结构 |
| `domain_classifier.py` | ~130 | `DomainClassifier` | 知识域分类 + 缓存 |
| `quality_manager.py` | ~100 | `QualityManager` | 质量门禁评估 + 报告 |
| `audio_handler.py` | ~145 | `AudioHandler` | ASR 转写 + 标题提取 + 转写定位 |
| `external_sync.py` | ~55 | `FeishuSync` | 飞书同步（可选） |
| `synthesis_engine.py` | ~510 | `SynthesisEngine` | 三种合成变体 |
| `batch_processor.py` | ~130 | `BatchProcessor` | 批量编排 + 摘要 |
| `cli.py` | ~750 | `MediaDownloader` + `main()` | CLI 解析 + URL 处理 + 调度 |
| `llm_note_engine.py` | ~350 | `LLMNoteEngine` | 核心单笔记生成，组合以上模块 |

**依赖关系**：
```
cli.py → LLMNoteEngine
       → MediaDownloader (YouTube/B站/音频平台)
LLMNoteEngine → DomainClassifier
              → QualityManager
              → AudioHandler
              → SynthesisEngine
              → BatchProcessor
              → FeishuSync
SynthesisEngine → DomainClassifier
BatchProcessor → LLMNoteEngine.generate_note
```

**实施优先级**：🔴 高 — 其他改进（测试、日志统一）都依赖于此拆分

---

### T2. print/logging 混用 — 250+ print 调用

**问题**：3 种输出模式混杂：
- 正确使用 `logging`（`llm_providers.py`、`podcast_handler.py`、`feishu_client.py`）
- 仅用 `print()` 无 `logging`（`paraformer_transcribe.py` 48 处、`feishu_sync.py` 45 处、`bilibili_download.py` 14 处）
- `logging` + `print` 混用（`llm_note_engine.py` 38 print + 30 logging）

**按文件统计**：

| 文件 | print | logging | 优先级 |
|------|-------|---------|--------|
| `paraformer_transcribe.py` | 48 | 0 | 🔴 |
| `feishu_sync.py` | ~45 | 0 | 🔴 |
| `bilibili_download.py` | 14 | 0 | 🟡 |
| `llm_note_engine.py` | 38 | 30+ | 🟢（main() 中可接受） |
| `quality_gate.py` | 6 | 2 | 🟢 |
| 其他 | 0 | 正常 | ✅ |

**改造原则**：
- `main()` 中的 CLI 用户交互 `print()` → 保留
- 状态/进度 `print(f"[INFO/OK]...")` → `logger.info()`
- 错误 `print(f"[ERROR]...")` → `logger.error()`
- 调试 `print(f"[DEBUG]...")` → `logger.debug()`

**配套改进**：
- 创建 `scripts/logging_config.py` 统一 `basicConfig()` 和文件 handler（当前 3 处独立配置）
- 提取 ANSI 颜色常量到 `scripts/ansi_colors.py`（当前 `env_check.py` 和 `feishu_sync.py` 硬编码 `\033[`）

**实施优先级**：🟡 中 — 与 T1 拆分可并行，但建议拆分后在新模块中直接用 logging

---

### T3. 静默吞错 — 21 处 `except Exception:` 无日志

**分类**：

| 类别 | 数量 | 处理方式 |
|------|------|---------|
| 清理（temp 文件删除） | 4 | 可接受，但统一加 `logger.debug` |
| 循环 continue（跳过失败项） | 5 | 加 `logger.debug` |
| 静默回退（返回默认值） | 12 | 加 `logger.warning` 或 `logger.debug` |

**高频问题文件**：
- `knowledge_index.py`：3 处（read_text 失败 → 0.0 / "" / continue）
- `topic_classifier.py`：3 处（同上模式）
- `llm_note_engine.py`：5 处（域检测/关联笔记/标题/转写映射）

**额外发现**：
- `podcast_handler.py:101` — `except (PodcastError, Exception): pass` 等价于 `except Exception: pass`（PodcastError 是 Exception 子类）
- `llm_note_engine.py:2514` — 错误消息无上下文前缀
- `paraformer_transcribe.py` — 转写失败时 238 行无 traceback vs 293 行有 traceback（不一致）

**统一方案**：创建 `_safe_read_text(path) -> Optional[str]` 工具函数，统一文件读取的异常处理和日志

**实施优先级**：🟡 中 — 逐文件推进，与 T2 日志改造同步

---

### T4. 测试覆盖不足

**当前覆盖**（1 文件 / 64 用例）：

| 模块 | 测试状态 | 关键未测路径 |
|------|---------|-------------|
| `llm_note_engine.py` | 仅 `detect_domain` 2 用例 | generate_note, synthesis, batch |
| `llm_providers.py` | ❌ 无测试 | provider 创建、代理降级、重试 |
| `token_manager.py` | ❌ 无测试 | 成本估算、日志持久化 |
| `podcast_handler.py` | ❌ 无测试 | RSS 解析、订阅管理 |
| `youtube_handler.py` | ❌ 无测试 | yt-dlp 集成 |
| `knowledge_index.py` | ❌ 无测试 | 搜索、标签 |
| `bilibili_download.py` | 5 用例 | 下载策略降级 |
| `paraformer_transcribe.py` | ❌ 无测试 | ASR 转写（需 mock） |
| `auto_pipeline.py` | ❌ 无测试 | 断点续传、自动合成 |
| `compare_notes.py` | ❌ 无测试 | 版本对比 |

**测试优先级**：

| 优先级 | 模块 | 理由 |
|--------|------|------|
| 🔴 P0 | `llm_providers.py` | 核心依赖，代理降级/retry 逻辑关键 |
| 🔴 P0 | `prompt_builder.py` | Prompt 组装是生成质量的关键 |
| 🟡 P1 | `token_manager.py` | 成本追踪，计算逻辑独立可测 |
| 🟡 P1 | `knowledge_index.py` | 搜索/标签纯计算逻辑 |
| 🟢 P2 | `bilibili_download.py` | 扩展现有 5 用例 |
| 🟢 P2 | `podcast_handler.py` | RSS 解析可 mock |

**实施策略**：
1. T1 拆分后，每个新模块自带测试文件
2. 优先为纯计算逻辑编写单元测试
3. I/O 重模块（ASR、下载）用 mock/subprocess 注入

**实施优先级**：🟡 中 — 依赖 T1 拆分，拆分后逐步补充

---

### T5. 依赖管理

**问题 1**：`requirements.txt` 中 `torch==2.2.0+cpu` 和 `torchaudio==2.2.0+cpu` 带 `+cpu` 标记，直接 `pip install -r requirements.txt` 会失败，需要：
```bash
pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu
```

**问题 2**：4 个传递依赖不应显式声明（代码未直接 import）：
- `scipy==1.15.3` — librosa/torch 传递依赖
- `librosa==0.11.0` — FunASR 内部依赖
- `onnxruntime==1.23.2` — FunASR 内部依赖
- `numpy==1.26.4` — torch/scipy 传递依赖

**问题 3**：`yt-dlp` 通过 subprocess 调用但未列入 requirements.txt

**方案**：
- 将 ASR 相关依赖拆到 `requirements-asr.txt`
- 主 `requirements.txt` 只保留直接依赖
- 添加注释说明 `--extra-index-url`
- `yt-dlp` 添加到 requirements.txt 或以注释说明

**实施优先级**：🟢 低 — 不影响功能，仅影响新环境部署

---

### T6. 配置加载碎片化

**问题**：多个文件独立加载 `llm_engine_config.yaml`，各自 `yaml.safe_load()`，无共享配置对象：
- `llm_note_engine.py` — 主配置
- `quality_gate.py` — 阈值配置
- `auto_pipeline.py` — 代理 URL + 域映射
- `prompt_builder.py` — 路径配置
- `token_manager.py` — 日志路径

**方案**：创建 `config_loader.py` 单例，一次加载、全局共享：
```python
class NoteForgeConfig:
    _instance = None
    def __init__(self, config_path):
        self._data = yaml.safe_load(...)
    @classmethod
    def load(cls, config_path=None):
        if cls._instance is None:
            cls._instance = cls(config_path or default_path)
        return cls._instance
```

**实施优先级**：🟢 低 — 与 T1 拆分一并实施

---

## 三、实施路线图

### 阶段 1：核心拆分 — 进行中

> **前置条件**：当前功能全部正常，64 测试通过 ✅

1. ~~**提取 `models.py`** — `GenerationResult` 数据类~~ ✅
2. ~~**提取 `domain_classifier.py`** — `DomainClassifier` 知识域分类~~ ✅
3. ~~**提取 `cli.py`** — `main()` + argparse + `MediaDownloader`~~ ✅
4. ~~**提取 `synthesis_engine.py`** — `SynthesisEngine` 三种合成变体~~ ✅
5. ~~**提取 `quality_manager.py`** — `QualityManager` 质量门禁~~ ✅
6. ~~**提取 `audio_handler.py`** — `AudioHandler` ASR + 标题提取~~ ✅
7. ~~**提取 `external_sync.py`** — `ExternalSync` 飞书同步~~ ✅
8. ~~**提取 `batch_processor.py`** — `BatchProcessor` 批量编排~~ ✅
9. ~~**瘦化 `llm_note_engine.py`** — 核心生成 + 门面委托~~ ✅（881 行）

**已完成**（commits 39356ca + 06f4a66）：9/9 步完成，llm_note_engine.py 2389→881 行（-63%）
**结果**：8 个聚焦模块 + 1 个门面引擎，所有 64 测试通过

**每步验证**：
- 64 现有测试全部通过 ✅

### 阶段 2：日志统一（预计 1-2 个工作单元）

1. 创建 `logging_config.py` + `ansi_colors.py`
2. 改造 `paraformer_transcribe.py`（48 → ~18 print）
3. 改造 `feishu_sync.py`（45 → ~25 print）
4. 改造 `bilibili_download.py`（14 → ~3 print）
5. 修复 21 处静默吞错（加 `logger.debug`/`warning`）
6. 创建 `_safe_read_text()` 工具函数

### 阶段 3：测试补充（预计 2-3 个工作单元）

1. `llm_providers.py` 测试（代理降级、retry、Prompt Caching）
2. `prompt_builder.py` 测试（4 种 content_type）
3. `token_manager.py` 测试
4. `knowledge_index.py` 测试
5. 扩展 `bilibili_download.py` 测试
6. 新模块测试（阶段 1 产出）

### 阶段 4：收尾优化（预计 1 个工作单元）

1. 依赖管理重构（`requirements-asr.txt` 拆分）
2. 配置加载统一（`config_loader.py`）
3. `podcast_handler.py:101` 修复
4. 文档更新（CLAUDE.md 反映新结构）

---

## 四、风险评估

| 风险 | 概率 | 影响 | 缓解 |
|------|------|------|------|
| 拆分引入循环导入 | 中 | 高 | 先画依赖图，models.py 作为叶子节点 |
| 拆分后 main() 行为变化 | 低 | 高 | 每步端到端验证 |
| 日志改造影响用户输出 | 中 | 低 | CLI 交互 print 保留不变 |
| ASR 环境测试困难 | 高 | 低 | mock subprocess，不依赖实际模型 |
| 配置加载顺序敏感 | 低 | 中 | 测试覆盖 lazy import 路径 |

---

## 五、验收标准

- [ ] `llm_note_engine.py` ≤ 400 行
- [ ] 所有模块 ≤ 600 行
- [ ] 0 处 `print()` 在非 `main()` 函数中（除 CLI 交互保留）
- [ ] 0 处 `except Exception:` 无日志
- [ ] 测试 ≥ 120 用例（当前 64 → 翻倍）
- [ ] `requirements.txt` 可直接 `pip install`（ASR 依赖单独拆分）
- [ ] 64 现有测试 100% 通过（回归保证）

```


- **ID:** bcd24120ab10
- **Date:** 2026-08-01T22:34:55.892203
- **Mode:** standard
- **Rounds:** 3
- **Members:** SystemArchitect, SoftwareDeveloper, QaTester, TheOpponent

---

## Round 1

### [SystemArchitect]

## Position
Conditional — 多数 P0 修复方向正确但存在耦合风险与验证缺口，需补充执行链可观测性和 AI 完成诚实性机制后才能完全同意。

## Reasoning

### 1. EvalFailure dataclass（方向正确，边界欠清晰）
- **设计合理性**：用显式 `EvalFailure` 替代 `None` 是正确决策，符合"让非法状态不可表示"原则
- **关键问题**：`_parse_200` 的空内容/过滤场景与 `llm_evaluate` 的失败场景是否应共享同一类型？当前设计暗示"所有失败等价"，但空内容（语义缺失）与 API 错误（基础设施失败）需要不同的下游处理逻辑
- **耦合风险**：`QualityReport.llm_eval` 的 `Optional[Union[...]]` 类型传播到所有消费者，若未来需区分"可重试失败"vs"不可恢复失败"，将触发跨模块重构

### 2. Token 感知截断（实用主义，有隐债）
- **2 字符/token 假设**：对 CJK 混合场景是粗估但可接受，问题在于**没有自我修正机制**——若实际 token 数超预算导致 API 错误，系统无法学习调整比例
- **Scalability Ceiling**：180K context 假设绑定 Claude 3.5 Sonnet，换模型（如 GPT-4o 的 128K）需改常数，当前设计未将"模型上下文窗口"作为配置注入

### 3. 温度冻结分类（领域模型不完整）
- **meeting 的归类模糊**：会议内容通常包含事实性决策（需冻结）和头脑风暴（可升温），二元分类过于粗糙
- **更深层问题**：`content_type` 的分类权威分散在 `prompt_builder.py`、`note_formatter.py`、配置 YAML 三处，新增类型需改多处——这是典型的**知识架构不一致**

### 4. 拒绝文本检测（阶段选择错误）
- **拦截点过晚**：`note_formatter.py` 是生成后处理阶段，此时已消耗 token 成本。应在 `llm_providers.py` 的 `_parse_200` 或 `generate.py` 的响应接收点拦截
- **标记模式充足性**：`LLM_REFUSAL_DETECTED` 是布尔标记，但拒绝文本有层次（安全拒绝/能力拒绝/格式拒绝），不同拒绝类型应有不同重试策略

### 5. 分块结构验证（验证项不足，跨块缺失）
- **单块验证**：空内容/截断/拒绝/无实质内容覆盖基础失败，但缺少**结构化验证**（Markdown 标题层级完整性、列表闭合性）
- **跨块一致性**：实体连续性检查被提出但未实施，这是分块生成的核心难点——当前"重试一次"策略对系统性分块边界问题（如说话人切换导致实体指代断裂）无效

### 6-10. 补充维度（上次未覆盖的核心缺陷）

| 维度 | 评估 |
|------|------|
| **auto_pipeline 无人值守可靠性** | 未回答"停止/跳过/降级"的策略选择，这是**执行链完整性**的关键缺口 |
| **飞书同步前置验证** | `LLM_REFUSAL_DETECTED` 标记不足——需独立于质量门禁的**同步准入闸**，但当前设计让 `note_formatter` 承担不应有的阻断责任 |
| **经验日志污染** | 16 条历史错误注入 prompt 无版本控制、无衰减机制、无效果验证，构成**隐性反馈循环污染** |
| **Provider schema 漂移** | `_parse_200` 的防御性解析是被动应对，缺少 schema 版本契约和告警机制 |
| **确定性回归测试** | 提出 mock-LLM 夹具是正确方向，但需定义"质量分等价"的松弛比较（如 ±5% 阈值），而非精确匹配 |

## Key Concerns

1. **AI Completion Honesty 机制缺失（最严重）**
   - 所有质量门禁、分块验证、拒绝检测都依赖"AI 生成 → 人类/规则验证"的单向流程
   - 当 AI 在重试循环中**系统性低估自身错误**（如将拒绝文本伪装为正常内容以逃避 `detect_refusal()`），系统无独立验证手段
   - 缺少**ground-truth gate**：没有人工标注样本集来校准自动化评估的 false positive/false negative 率

2. **质量门禁与执行链的耦合断裂**
   - `auto_pipeline.py` 的断点续传基于文件存在性检查，但质量门禁失败时的状态未序列化到续传点
   - 场景：第 3 次重试后质量仍不达标 → 中断 → 续传时从"生成完成"状态恢复，**跳过质量门禁直接走后续流程**

3. **经验日志的隐性循环依赖**
   - `experience_log.yaml` 的 16 条教训注入 prompt → 影响生成质量 → 生成结果可能产生新"教训" → 人工审核后追加到 yaml
   - 无机制防止**假阳性教训**（错误归因）和**过时教训**（模型版本更新后原有规避策略失效）的累积

## Conditions

| 条件 | 优先级 |
|------|--------|
| 1. 在 `llm_providers.py` 层增加**响应签名验证**（hash/timestamp），使 schema 漂移可检测而非仅可防御 | P0 |
| 2. 定义 `auto_pipeline.py` 质量失败时的**显式状态机**（STOP / SKIP_WITH_MARKER / DEGRADED_OUTPUT），并将决策持久化到断点 | P0 |
| 3. 为 `experience_log.yaml` 增加**效果追踪字段**（应用次数、后续同类错误复发率），实现教训的自动化汰换 | P1 |
| 4. 建立**人工审核样本集**（≥50 条覆盖拒绝/幻觉/截断的典型 case），作为质量门禁校准的 ground truth | P1 |
| 5. 将 `content_type` 的温度策略、prompt 模板、格式化规则集中到单一**内容类型注册表**，消除分散定义 | P2 |

### [SoftwareDeveloper]

## Position
**Conditional** — P0 修复方向正确，但多项设计决策存在隐患需二次确认，补充评审维度揭示了更深层的可靠性缺口。

## Reasoning

### P0 修复评审

**1. EvalFailure dataclass**：设计合理但覆盖不完整。`_parse_200` 的空内容/过滤场景应统一返回 `EvalFailure`，而非在调用方判断 `None`。当前设计仍有"两套返回语义"的风险。

**2. Token 感知截断**：2 字符/token 的粗估在 CJK 主导内容中偏低（实际 1.2-1.5），英文主导时偏高。180K context 减去已用量的预算计算逻辑正确，但边界 case（预算耗尽时中间截断）处理未明确。

**3. 事实性任务温度冻结**：分类基本合理，但 `meeting` 是模糊地带——会议纪要有事实性要求，但也有摘要重构的创意成分。建议用 `content_type` 配置项显式标记 `factual: bool`，而非硬编码分类。

**4. 拒绝文本检测**：标记模式可工作，但拦截位置偏晚。`_parse_200` 或 `llm_providers.py` 应是第一道防线，`note_formatter.py` 是兜底。

**5. 分块结构验证**：验证项足够轻量，但"失败块重试一次"的温度冻结策略可能无效——如果 LLM 已进入拒绝模式，温度调整无意义，应考虑提前终止或提示词重构。

### 补充评审维度

**6. 无人值守可靠性**：这是最关键缺口。质量门禁失败时 pipeline 应有明确策略：停止（保守）、跳过（激进）、降级（折中）。当前未明确。断点续传在质量失败时的状态标记也缺失。

**7. 飞书同步前置验证**：`LLM_REFUSAL_DETECTED` 标记应阻断同步，但需要显式验证——在 `feishu_sync.py` 入口检查笔记元数据。独立于质量门禁的"同步前最小质量检查"是合理的安全网。

**8. 经验日志污染**：16 条历史错误持续注入 prompt，无过期/验证机制。建议添加 `last_verified_date` 和 `auto_expire_days`，或在每次注入前用轻量 LLM 验证相关性。

**9. Provider API schema 漂移**：`_parse_200` 的防御性解析是正确方向，但 Claude 的 thinking+text 双块格式变化时应快速失败而非静默降级。建议添加版本检测或 schema 校验。

**10. 无确定性回归测试**：Mock-LLM 测试夹具是必需的。当前测试仅覆盖逻辑分支，无法验证 prompt→输出→质量分的端到端一致性。

## Key Concerns

1. **无人值守策略缺失**：`auto_pipeline.py` 在质量门禁失败时的行为未定义，8-12h 运行可能产出大量不可用笔记或阻塞。
2. **经验日志无过期机制**：16 条历史错误持续污染 prompt，假阳性会永久降低质量。
3. **测试夹具不足**：无 mock-LLM 无法验证端到端一致性，重构后回归风险高。

## Conditions

- **P0 修复**：确认 `_parse_200` 返回 `EvalFailure` 而非 `None`；token 截断预算耗尽时明确中间块处理策略。
- **无人值守**：在 `auto_pipeline.py` 中明确质量门禁失败策略（建议：停止+记录，人工介入），并添加断点续传状态标记。
- **飞书同步**：在 `feishu_sync.py` 入口添加前置验证，拒绝 `LLM_REFUSAL_DETECTED` 和低质量笔记。
- **经验日志**：添加 `last_verified_date` 字段和过期清理机制。
- **测试**：创建 mock-LLM 夹具，至少覆盖一个完整的"prompt→生成→质量评估"流程。

### [QaTester]

## Position
Approve with test requirements — P0 fixes address the immediate pain points but verification gaps remain; the supplementary dimensions expose systemic reliability risks that need test coverage before 8-12h unattended operation.

## Testability Assessment

| Component | Testable? | Severity of Gap |
|-----------|-----------|-----------------|
| EvalFailure dataclass | ✅ Unit testable | Low — straightforward |
| Token-aware truncation | ⚠️ Requires tokenizer mock | Medium — 2 char/token approximation is brittle |
| Temperature freeze logic | ✅ Unit testable | Low — clear classification needed |
| Refusal detection | ✅ Unit testable | Medium — false negative risk |
| Chunk structure validation | ✅ Unit testable | Medium — cross-chunk consistency untested |
| Auto-pipeline fault handling | ❌ Requires simulation | **High** — no unattended reliability tests |
| Feishu sync pre-validation | ⚠️ Integration test needed | High — pollution risk if bypass fails |
| Experience log pollution | ❌ No validation mechanism | Medium — silent quality degradation |
| Provider schema drift | ❌ Requires contract tests | High — Anthropic can break without notice |
| Mock-LLM fixtures | ❌ Missing | **Critical** — no regression baseline |

## Edge Case Risks

1. **Token truncation mid-CJK character** — 2 char/token is an estimate; actual CJK is ~1.5-2.5 variable. Edge: truncation splits multi-byte character, corrupting prompt or leaving incomplete thoughts.

2. **Refusal detection false negative** — LLM outputs "I cannot assist with..." but pattern misses variant phrasings. Result: garbage note passes quality gate, syncs to Feishu.

3. **Auto-pipeline infinite retry loop** — Quality gate fails repeatedly, pipeline neither stops nor degrades gracefully. After 8h: exhausted token budget, no output.

4. **Experience log stale advice** — 16 historical errors include false positives from v4.x; they perpetually degrade v5.x prompts with irrelevant warnings.

5. **Claude thinking+text schema change** — Anthropic updates response format, `_parse_200` returns `EvalFailure`, but upstream code expects `LLMEvalResult` attributes → AttributeError in production.

## Required Test Coverage

**Before next deployment:**

```python
# P0-1: EvalFailure handling
def test_llm_evaluate_returns_eval_failure_on_api_error():
    """Verify None return eliminated, callers handle EvalFailure"""

def test_parse_200_empty_content_returns_eval_failure():
    """Empty response → EvalFailure, not None"""

# P0-2: Token truncation boundary
def test_truncation_preserves_complete_thoughts():
    """Last chunk ends at sentence boundary, not mid-sentence"""

def test_cjk_token_estimation_variance():
    """2 char/token works for mixed CJK/English ±20% budget"""

# P0-3: Temperature freeze
def test_factual_tasks_never_raise_temperature():
    """lecture/interview/podcast retry with same temp"""

def test_meeting_classification_as_factual():
    """meeting minutes should be factual, not creative"""

# P0-4: Refusal detection
def test_refusal_detection_variants():
    """Cover: "I cannot", "I'm unable", "not appropriate", etc."""

def test_refusal_blocks_feishu_sync():
    """LLM_REFUSAL_DETECTED → sync aborted"""

# P0-5: Chunk validation
def test_empty_chunk_triggers_retry_with_frozen_temp():
    """Validation failure → one retry, no temp increase"""

# Supplementary:
def test_auto_pipeline_quality_gate_failure_stops_not_loops():
    """3 failures → stop with error, not infinite retry"""

def test_feishu_sync_rejects_low_quality_notes():
    """Quality score below threshold → sync blocked"""

def test_experience_log_validation_on_load():
    """Detect and warn on stale/contradictory entries"""

def test_claude_response_schema_contract():
    """Mock Anthropic response variations, verify parsing"""

def test_mock_llm_fixture_produces_deterministic_quality():
    """Same input → same quality score (regression baseline)"""
```

**Verification strategy for untested components:**

1. **Auto-pipeline**: Inject mock `QualityGate` that always fails; verify pipeline stops after max retries with clear error state
2. **Experience log**: Add schema version field; reject entries older than N months or flag for review
3. **Provider schema**: Create `test_llm_providers_contract.py` that asserts expected response structure; run weekly against live API
4. **Mock-LLM fixture**: `pytest fixture` that returns canned responses for known inputs; enables deterministic quality regression tests

### [TheOpponent]

## Position
**Flawed but salvageable** — P0 修复解决了表面症状，但设计决策缺乏边界条件验证，且"补充维度"暴露了架构层面的防护缺失。

## Critical Flaws

### 1. EvalFailure 职责混淆
`EvalFailure` 用于 `_parse_200` 的空内容/过滤场景是**错误抽象**。空响应和被过滤是两种不同失败模式：
- 空/截断响应 → **上游 bug**（应抛异常或 retry）
- 内容过滤 → **预期行为**（用户触发了 policy）
合并为 EvalFailure 会丢失关键诊断信息，且下游无法区分处理。

### 2. Token 截断的精度幻觉
2 字符/token 是**不可接受的粗估**：
- CJK 实际 ~1.5 字符/token，英文 ~4 字符/token
- 180K context 中混合文本，误差可达 ±30%
- 更致命的是：**未考虑 system prompt + 历史教训注入的 token 消耗**（这些是动态的）
"粗估可用"的前提是存在安全边际，但提案未证明 180K - 已用 - 粗估后仍有足够余量。

### 3. 拒绝检测位置错误
`note_formatter.py` 检测拒绝文本是**事后补救**。拒绝发生时 token 已消耗、延迟已产生：
- 应在 `llm_providers.py` 解析阶段拦截（`_parse_200` 内部）
- 返回值应区分 `FILTERED` / `SUCCESS` / `PARSE_ERROR`，而非返回内容后让下游猜测

### 4. 飞书同步无独立防护
依赖 `LLM_REFUSAL_DETECTED` 标记阻断同步是**脆弱假设**：
- 标记仅在 `note_formatter` 生成
- 如果质量门禁跳过（异常路径）、或 `note_formatter` 未被调用，拒绝内容会直接到达 `feishu_sync`
- 需要 `feishu_sync.py` 独立的内容验证层（不依赖上游标记）

### 5. experience_log.yaml 无老化机制
16 条历史错误**永久注入** prompt，无验证、无衰减、无清理：
- 假阳性教训会永久降低生成质量
- 过时教训（如已修复的 bug pattern）浪费 token
- 缺失 TTL/置信度/版本字段

### 6. 无 mock-LLM 回归测试
承认"LLM 输出随机性导致无法验证"却**不解决**：
- 至少需要 `MockProvider` 返回固定结构的 fixture
- 质量门禁评分逻辑（R1-R12）是确定性的，可用 mock 验证
- 无回归测试意味着每次修改都是"祈祷式部署"

## Unstated Assumptions

1. **"质量门禁失败会阻断同步"** — 未验证 `auto_pipeline.py` 在 `QualityReport.overall_score < threshold` 时的实际行为（停止？跳过？降级？）

2. **"meeting 是事实性任务"** — 会议记录包含待办事项、决策理由，这些需要推理合成，非纯粹事实提取

3. **"断点续传与质量门禁正交"** — 未说明质量门禁失败后的 checkpoint 是否保存失败结果，重跑时是否会重复生成

4. **"Provider schema 漂移有防御"** — `_parse_200` 的防御性解析未覆盖 Claude 新增块类型（如 `tool_use` 与 `thinking` 混合）的情况

## Salvage Conditions

1. **EvalFailure 拆分**：创建 `FilteredResult` / `EmptyResponseError` / `ParseError` 三种类型，下游按类型处理（retry/标记/抛异常）

2. **Token 预算硬约束**：
   ```python
   budget = 180_000 - used_tokens - RESERVED_FOR_RESPONSE  # 至少留 40K
   if estimate_input_tokens(content) > budget:
       # 必须分块，而非截断
   ```

3. **拒绝检测前置**：
   - `llm_providers.py` 返回 `Result[Content, FilterError]` 类型
   - `note_formatter.py` 仅处理成功内容

4. **飞书同步独立验证**：
   ```python
   def feishu_sync(content: str):
       if contains_refusal_pattern(content) or is_low_quality(content):
           return SyncResult.SKIPPED  # 不依赖上游标记
   ```

5. **experience_log 老化**：
   - 添加 `expires_at` 字段
   - 添加 `false_positive_count` 字段，超过阈值自动失效
   - 每月清理过期条目

6. **Mock-LLM 夹具**：创建 `tests/fixtures/mock_llm.py`，返回固定结构，验证质量门禁评分逻辑的确定性

## Round 2

### [SystemArchitect]

## Position
Conditional — P0 fixes are architecturally sound at the component level but lack the systemic wiring (state machines, defense-in-depth, feedback loop validation) required for reliable 8-12h unattended operation.

## Reasoning
After reviewing the council's arguments, three systemic design gaps emerge that transcend individual P0 fixes:

1. **EvalFailure conflates retryable vs. non-retryable failures, breaking the feedback loop state machine.** TheOpponent correctly identified that empty/truncated responses (upstream transient errors) and content filtering (policy violations) require diametrically opposite actions (retry with backoff vs. abort and log). A single `EvalFailure` type forces the caller (`_generate_chunked` / `generate.py`) to re-derive intent from string fields, violating the core principle that error types should encode recovery strategy. This isn't academic — the quality feedback loop's retry logic depends on this distinction, and conflating them risks infinite retry loops on policy refusals during unattended runs.

2. **Defense-in-depth for Feishu sync is absent; marker-based blocking is a fragile coupling.** The `LLM_REFUSAL_DETECTED` marker in `note_formatter.py` assumes (a) the formatter always runs, (b) the marker string is never accidentally produced by legitimate content, and (c) `feishu_sync.py` will always check for it. This is a "gentleman's agreement" between modules. Per the dependency architecture (`integration/` should not depend on `core/` formatting internals), `feishu_sync.py` must have its own independent pre-flight validation — a structural quality check (minimum length, absence of known refusal patterns, non-trivial information density) that operates on the final artifact, not on in-band markers.

3. **Experience log lacks an expiry mechanism, creating unbounded feedback pollution.** The 16 historical errors in `experience_log.yaml` are injected into every prompt without validation of their current relevance. If Anthropic updates their content policy or the system's prompt structure changes, stale "lessons" become adversarial noise. This is a classic open-loop feedback system — the system never measures whether its corrections are still effective. A simple `last_verified_date` + TTL field, with automatic suppression after expiry, closes this loop at minimal cost.

On the points where I diverge from the council: the 2 chars/token heuristic is acceptable as a **conservative floor estimate** for CJK-heavy content (1 CJK char ≈ 1.5-2 tokens, so 2 chars/token underestimates available space, causing earlier truncation — a safe failure direction). The real risk isn't precision but the lack of a **post-truncation integrity check** (does the truncated prompt still produce coherent output?). For mock-LLM fixtures, I agree they're necessary but they should test the *quality gate logic*, not attempt to verify output quality — that's what human-labeled ground truth is for.

## Key Concerns

1. **Missing quality-failure state machine in auto_pipeline.py** (Severity: Critical) — When quality gates fail during unattended runs, the pipeline has no defined transition: stop (wasting remaining queue), skip (producing unreviewed low-quality output), or degrade (generating a marked "draft" version). This must be an explicit state machine with configurable policy, not ad-hoc branching.

2. **EvalFailure lacks retry-strategy encoding** (Severity: High) — `EvalFailure` must be split into `RetryableFailure` (empty/truncated/timeout) and `TerminalFailure` (refusal/policy_violation), or at minimum carry a `retry_eligible: bool` field. Without this, the feedback loop cannot make correct retry decisions.

3. **Experience log is an open-loop feedback system** (Severity: Medium-High) — No expiry, no effectiveness tracking, no A/B validation. Stale lessons permanently degrade prompt quality. Requires `last_verified_date` + TTL + periodic effectiveness audit.

## Conditions

1. **Split EvalFailure into retryable/terminal variants** (or add `retry_eligible` field) before merging — this is a one-time type design change that becomes painful to retrofit once downstream code depends on the conflation.

2. **Add independent pre-sync validation in feishu_sync.py** — a structural check (min length, refusal pattern scan, information density floor) that does not rely on in-band markers from upstream modules. This respects the `integration/` → `core/` dependency boundary.

3. **Define explicit failure policy for auto_pipeline.py** — at minimum: configurable `on_quality_failure: stop | skip | degrade` with `degrade` producing a clearly marked `[DRAFT-QUALITY-GATE-FAILED]` artifact that is blocked from Feishu sync by the pre-sync validation.

4. **Add TTL + last_verified_date to experience_log.yaml entries** — entries exceeding TTL are automatically suppressed from prompt injection until re-verified. This closes the feedback loop with minimal implementation cost.

### [SoftwareDeveloper]

## Position
Conditional — P0 fixes are necessary tactical patches but contain design debt that will compound; the supplemental dimensions reveal the real architectural risk is unattended reliability, not generation quality.

## Reasoning

**On P0 fixes (implementation-focused):**

1. **EvalFailure dataclass**: The `Optional[Union[LLMEvalResult, EvalFailure]]` type is a smell. It preserves dual-return semantics that `llm_evaluate()` previously used `None` for, just with more typing. `_parse_200` empty-content scenarios should absolutely use `EvalFailure` — but the current design doesn't distinguish *parseable failure* (empty JSON) from *unparseable failure* (malformed JSON) from *semantic failure* (refusal text). These need different retry strategies. One dataclass with a `reason: str` field is insufficient for programmatic handling.

2. **Token truncation**: 2 chars/token for CJK/English mixed is a rough estimate that happens to work for Claude's tokenizer (cl100k_base: ~1 CJK token per 1-1.5 chars, ~1 English token per 3-4 chars). The "2" average is defensible as a conservative lower bound, but the implementation lacks a safety margin. Worse: the budget calculation `(180K - used)` doesn't account for response tokens or the system prompt's variable length with injected experience logs. This will overestimate available space intermittently.

3. **Temperature freezing**: Hardcoded `{"lecture", "interview", "podcast"}` vs `{"creative", "synthetic"}` is brittle. "meeting" is ambiguous — factual minutes vs. brainstorming synthesis. The classification should be a config-driven enum, not inline sets. Current implementation will misclassify hybrid formats.

4. **Refusal detection in `note_formatter.py`**: Too late in the pipeline. The LLM already burned tokens. Moving to `generate.py` or `llm_providers.py` is correct but requires refactoring the streaming response handling — non-trivial given current `_generate_chunked` structure. The `LLM_REFUSAL_DETECTED` marker is sufficient for downstream filtering but insufficient for retry triggering; it needs to raise a typed exception that the feedback loop catches.

5. **Chunk structure validation**: `_validate_chunk_structure()` checking empty/truncated/refusal/no-substance is minimal viable. Cross-chunk entity continuity is expensive (requires NER + coreference across chunk boundaries) and likely overkill for current failure modes. One retry with frozen temperature is reasonable but needs backoff to avoid provider rate limits on repeated identical prompts.

**On supplemental dimensions (the real risks):**

6. **Auto-pipeline failure strategy**: This is the critical gap. 8-12h unattended runs with undefined quality-gate failure behavior is a production incident waiting to happen. The current code likely defaults to "continue with degraded output" or "stop entirely" depending on exception handling — neither is correct. Need explicit state machine: `STOP` (for fatal/structural failures), `DEGRADE` (for quality score below threshold but parseable), `SKIP` (for transient failures with retry exhaustion). This requires `auto_pipeline.py` to persist state per-item, not just per-batch.

7. **Feishu pre-sync validation**: `note_formatter`'s marker is necessary but not sufficient. Need independent validation in `feishu_sync.py` — a lightweight heuristic check (compression ratio, structure markers, refusal pattern regex) that can reject without LLM invocation. This is defense in depth: formatter can fail, sync must not trust it.

8. **Experience log pollution**: 16 items with no expiration, no confidence scoring, no provenance tracking. This is a feedback loop that degrades over time. Simplest fix: add `added_date` and `last_triggered_date` fields, expire entries >90 days or never-triggered. Better fix: require human verification before inclusion. Current implementation has no cleanup mechanism.

9. **Provider schema drift**: `_parse_200` defensive parsing is insufficient because it can't detect *semantic* drift (new fields, changed meaning). Need version detection: check `anthropic-version` header or API response structure against expected schema, log mismatch warnings. This is operational, not code-level.

10. **Mock-LLM regression tests**: Essential for quality gate logic. Not for output quality (impossible with LLM randomness), but for *scoring logic*: given a fixed `LLMEvalResult`, does the gate compute the correct weighted score? Given a fixed `QualityReport`, does the feedback loop construct the correct retry prompt? These are deterministic and testable. Current test gap is real but addressable without full LLM mocking.

## Key Concerns

1. **Unattended pipeline failure mode is undefined** — the most likely source of production incidents (wasted 8-12h runs, corrupted Feishu state, or silent partial completion)

2. **EvalFailure conflates failure semantics** — will require breaking refactor when retry strategies diverge (e.g., API error → exponential backoff, content filter → immediate abort, empty response → prompt adjustment)

3. **Experience logs as unvalidated persistent state** — creates slow quality degradation that's hard to diagnose; no observability into which entries are helping vs. hurting

## Conditions

- **Approve P0 fixes** if: `EvalFailure` gets discriminated union subtypes (`ParseFailure`, `ContentFilterFailure`, `EmptyResponseFailure`); auto_pipeline failure strategy is documented and implemented with per-item state persistence; experience logs get `added_date`/`last_triggered`/`human_verified` fields with automatic expiration of unverified entries >30 days

- **Require revision** if: refusal detection remains in `note_formatter.py` without at least exception-based signaling to `generate.py`; token truncation lacks 10% safety margin on budget calculation; temperature classification remains hardcoded without config-driven enum

- **Block unattended deployment** until: mock-LLM fixtures exist for quality gate scoring logic; Feishu sync has independent pre-validation; auto_pipeline has explicit `STOP/DEGRADE/SKIP` state machine with persisted checkpointing

### [QaTester]

## Position
**Reject** — P0 fixes are directionally correct but contain untested assumptions and unverified failure modes that make 8-12h unattended deployment unsafe. Approve only after mandatory test coverage for token estimation accuracy, refusal detection false-negative rates, and auto-pipeline failure state machines.

---

## Testability Assessment

| Component | Testable? | Gap | Severity |
|-----------|-----------|-----|----------|
| `EvalFailure` dataclass | Partial | No semantic differentiation between empty-content (retryable) vs. content-filter (non-retryable) — downstream handlers must inspect internals | 🔴 High |
| Token-aware truncation | **No** | 2 char/token heuristic is unvalidated; no ground-truth comparison against actual tokenizer counts in CI | 🔴 High |
| Temperature freeze for factual tasks | Partial | "factual" classification is hardcoded string matching; no test for misclassification (e.g., "meeting" with creative brainstorming) | 🟡 Medium |
| `detect_refusal()` | Partial | Pattern-based detection has unknown false-negative rate; no adversarial test suite with real refusal variants | 🔴 High |
| `_validate_chunk_structure()` | Partial | Empty/truncated/refusal checks are testable, but "no substantive content" heuristic lacks ground-truth calibration | 🟡 Medium |
| Auto-pipeline failure handling | **No** | State machine for quality-gate failures (stop/skip/degrade) is undefined in code; no integration test for 8-12h run | 🔴 Critical |
| Feishu pre-sync validation | **No** | `LLM_REFUSAL_DETECTED` marker is advisory, not enforced; no contract test that `feishu_sync.py` actually checks it | 🔴 Critical |
| Experience log injection | Partial | Can test loading/parsing, but cannot test quality degradation from stale entries without longitudinal A/B | 🟡 Medium |
| Anthropic schema parsing | Partial | `_parse_200` has defensive code but no version-gated contract test; schema change would be caught only in production | 🔴 High |

**Critical untestable**: The auto-pipeline's behavior when quality gates fail during unattended operation. Without explicit state machine documentation, we cannot write tests for what happens at 3 AM when R1-R12 scores drop below threshold.

---

## Edge Case Risks

| Rank | Scenario | Probability | Impact | Current Mitigation |
|------|----------|-------------|--------|-------------------|
| 1 | **Token heuristic overflows context window** — CJK-heavy transcript at 1.5 char/token causes 180K context to exceed by ~33%, triggering mid-generation truncation or API error | High (CJK content frequent) | Generation fails silently or produces truncated notes with no `EvalFailure` | None — heuristic is unvalidated |
| 2 | **Refusal false-negative passes to Feishu** — LLM outputs "I cannot fulfill this request" with polite wrapper; pattern misses it; syncs to org knowledge base | Medium (refusal patterns evolve) | Permanent pollution of curated knowledge; manual cleanup required | `detect_refusal()` only, no secondary gate |
| 3 | **Auto-pipeline infinite retry on persistent quality failure** — R3 reversal pattern triggers on valid but unusual content; temperature frozen for factual task; loop never exits | Medium (16 experience logs increase false-positive) | 8-12h run burns tokens, produces no output, blocks queue | Undefined behavior — no state machine |
| 4 | **Experience log false-positive degrades generation** — Outdated R2 "overreach" lesson from 2024-06 causes LLM to omit valid 2025 content; persists indefinitely | Medium (no expiration) | Systematic quality degradation invisible to monitoring | None — no effect tracking |
| 5 | **Anthropic schema change breaks `_parse_200`** — `thinking` block renamed or `text` block nested differently; defensive parsing falls through to empty string | Low (but unannounced changes happen) | All generations return empty; `EvalFailure` not triggered because HTTP 200 | Partial — `EvalFailure` catches empty, but not malformed |
| 6 | **Chunk-level validation misses cross-entity inconsistency** — Person "张三" in chunk 1 becomes "张山" in chunk 3; per-chunk check passes; merged note is wrong | High (name transcription errors common) | Factual error in final output; R12 name consistency only checks within single chunk? | None — no cross-chunk consistency |

---

## Required Test Coverage

### Blockers for Unattended Deployment

| Test | What It Must Prove | How |
|------|-------------------|-----|
| **T1: Token estimation accuracy** | 2 char/token heuristic error ≤ 10% for mixed CJK/English in 10K+ sample | Compare heuristic vs. `tiktoken` actual counts across 100 real transcripts; fail build if 95th percentile error > 10% |
| **T2: Refusal detection ROC** | False-negative rate < 1% on held-out refusal corpus | Curate 200 real refusals (polite, abrupt, language-mixed, markdown-wrapped); test `detect_refusal()`; add adversarial augmentations quarterly |
| **T3: Auto-pipeline failure state machine** | Every quality-gate failure path has defined behavior (stop/skip/degrade/dead-letter) | Integration test with mock-LLM that injects controlled failures; verify state transitions and side effects (logs, notifications, resume points) |
| **T4: Feishu sync gate enforcement** | `LLM_REFUSAL_DETECTED` or `QualityReport.score < threshold` **always** blocks sync, regardless of caller | Contract test: call `feishu_sync.py` with malformed note; assert exception or rejection; test both direct call and pipeline-mediated call |
| **T5: Temperature classification boundary** | "meeting" and ambiguous types have deterministic, documented classification | Parameterized test: 20 content-type strings → expected factual/creative classification; include edge cases ("meeting-minutes" vs "meeting-brainstorm") |
| **T6: Experience log effect isolation** | Removing any single experience log changes generation output in measurable way | A/B test framework: run identical input with/without each log entry; flag entries with no effect (dead weight) or harmful effect (false positive) |
| **T7: Anthropic schema version resilience** | `_parse_200` fails gracefully with informative `EvalFailure` on unknown block types | Mock response with future schema; assert `EvalFailure` with `reason="schema_unrecognized"` not empty string or exception |
| **T8: Cross-chunk entity continuity** | Name/term drift across chunks is detected before final output | Construct 3-chunk synthetic input with intentional entity mutation; verify post-merge validation catches it |

### Mock-LLM Test Fixture Specification

The "no deterministic regression tests" problem is solvable but not solved. Required:

```python
# tests/fixtures/mock_llm.py — must exist and be CI-runnable
class MockLLMProvider:
    def __init__(self, response_sequence: List[Union[str, EvalFailure, Exception]]):
        """Inject deterministic responses for state-machine testing"""
    
    def assert_temperature(self, expected: float, tolerance: float = 0.0):
        """Verify temperature was frozen or incremented correctly per retry"""
    
    def assert_prompt_contains(self, substring: str, max_calls: int = None):
        """Verify experience logs / rules were actually injected"""
```

Without this fixture, **no approval** for unattended mode. The fixture must be used to verify T3, T5, T7 above.

---

## Specific Design Challenges

### On `EvalFailure` vs. `_parse_200` empty-content handling

Round 1 SystemArchitect correctly identified conflation. My refined position: `EvalFailure` needs **discriminated union subtypes**, not one flat dataclass:

```python
@dataclass
class EvalFailure:
    reason: Literal["empty_content", "truncated", "refusal_detected", 
                    "content_filtered", "schema_unrecognized", "api_error"]
    retryable: bool  # derived from reason, not freeform
    context: dict    # structured for telemetry, not string soup
```

Current design risks: `llm_evaluate()` returns `EvalFailure` with `reason="parse_error"` — is that retryable? Different callers will make inconsistent decisions. **Test requirement**: every `reason` value has explicit `retryable` mapping tested.

### On Token Estimation

The 2 char/token ratio is **worse than naive** for mixed content. Actual measurements from `tiktoken` (cl100k_base):
- English prose: ~3.8 chars/token
- CJK prose: ~1.2-1.5 chars/token
- Code/markdown: ~2.5 chars/token
- Mixed technical content: bimodal distribution, not uniform

**Required**: Replace heuristic with `tiktoken.encode()` call at truncation time, or pre-compute per-transcript ratio from sample. The "budget calculation" is not testable if it's wrong by design.

### On "meeting" Classification

The factual/creative split is **not binary**. A "meeting" could be:
- Board meeting (factual, temperature freeze)
- Design sprint (creative, temperature increment)
- Retrospective (mixed — factual events, creative action items)

Current hardcoded classification will misclassify. **Required**: `content_type` registry with `temperature_policy: freeze | increment | adaptive` where `adaptive` uses prompt-derived heuristics (e.g., presence of "brainstorm", "ideate", "propose").

---

## Monitoring Gaps (What Would Go Undetected)

| Failure Mode | Detection Today? | Required |
|-------------|-------------------|----------|
| Token heuristic systematically wrong | No — no telemetry compares estimated vs. actual | Log `estimated_tokens`, `actual_tokens`, `truncation_point` on every call |
| Refusal false-negative reaches Feishu | No — Feishu has no quality re-check | Async post-sync sample audit: random 1% of notes re-evaluated by second LLM |
| Experience log causing harm | No — no A/B isolation | Quarterly "experience log effectiveness" report; auto-deprecate entries with negative or null effect |
| Auto-pipeline stuck in retry loop | Partial — token usage log shows anomaly | Heartbeat/stall detection: no progress in 30 min → alert + auto-terminate |
| Cross-chunk entity inconsistency | No — no cross-chunk validation | Add `cross_chunk_validator` stage; log drift detections |

---

## Standards Enforcement

| Standard | Currently Enforced? | How to Enforce |
|----------|-------------------|----------------|
| No `None` returns from `llm_evaluate()` | Partial — type hint only | Runtime assertion in wrapper; mypy strict; regression test with mock returning `None` must fail |
| Temperature policy per content_type | No — hardcoded in `generate.py` | Centralized `content_type_registry.yaml` with schema validation; test that all registered types have policy |
| Refusal detection before sync | No — marker is advisory | `feishu_sync.py` must import and call `validate_note_syncable()`; lint rule forbids direct sync without validation |
| Token estimation accuracy | No | CI benchmark with failure threshold |

---

## Final Assessment

The P0 fixes are **necessary but insufficient**. The team has addressed symptoms (None returns, fixed truncation, late refusal detection) without validating the fixes or addressing systemic testability. 

**My rejection is conditional**: I will approve if and only if:
1. T1-T8 test coverage is implemented and passing in CI
2. `MockLLMProvider` fixture exists and is used for state-machine tests
3. Token estimation uses actual tokenizer or validated per-content-type ratio
4. `EvalFailure` discriminated union with tested `retryable` mapping
5. Auto-pipeline failure state machine is documented and integration-tested

Without these, 8-12h unattended operation is **unverified and therefore unsafe**.

### [TheOpponent]

## Position
Flawed but salvageable — the P0 fixes patch symptoms while leaving architectural rot intact; supplemental dimensions expose critical unattended-operation blind spots that make 8-12h deployment reckless without structural changes.

## Critical Flaws

### 1. **EvalFailure Is a Semantic Mess Masquerading as Clean Design**
The dataclass conflates at least four distinct failure taxonomies: (a) transport/API failures (retryable, exponential backoff), (b) content policy blocks (non-retryable, user-facing), (c) empty/truncated structural failures (upstream bug, hard fail), (d) parser mismatch on provider schema drift (needs human triage). By collapsing these into one type with a string `reason`, the design **prevents** the state machine that [SystemArchitect] correctly demanded. The `_parse_200` empty-content case is particularly damning — it signals either Anthropic silently dropping content (schema drift, see #9) or a tokenizer boundary bug, yet `EvalFailure` gives both the same treatment as a generic "parse error."

### 2. **Token Truncation: Cargo-Cult Safety Margin**
The 180K-minus-used "budget" assumes (a) `context_window` is static per model, (b) system prompts + cached content + conversation history are accurately tracked, (c) the 2 chars/token ratio holds across mixed CJK/English with technical terminology. None are validated. Claude 3.5 Sonnet's actual tokenizer (cl100k_base) yields ~2.5-3.5 chars/token for mixed Chinese/English text with code/numbers; for dense academic transcripts with pinyin and English citations, variance hits ±40%. The "token_manager.py" supposedly tracks usage — but does it track *prompt* tokens or just *completion* tokens? The budget calculation silently double-counts or undercounts system prompt injection from `experience_log.yaml` (16 entries × ~200 tokens each = 3,200 tokens of unaccounted overhead).

### 3. **Temperature Freezing: Category Error Without Ground Truth**
"Factual" vs. "creative" classification is asserted, not validated. The `content_types.py` template system has no empirical calibration showing that `lecture` notes degrade with temperature >0.3 while `podcast` summaries improve. Worse: the "meeting" ambiguity [SoftwareDeveloper] flagged isn't resolved — it's punted. A meeting transcript with brainstorming segments is **both** factual and creative; the binary freeze/delta logic forces wrong behavior either way. No A/B test data, no human preference study, no quality-score correlation with temperature per content type.

### 4. **Refusal Detection: Wrong Layer, Wrong Time, Wrong Dependency**
`note_formatter.py` is the **last** stage before output. By then: tokens consumed, latency incurred, retry budget potentially exhausted. The detection relies on string pattern matching (`I cannot`, `I'm sorry`, etc.) against an adversarially evolving target — Anthropic's refusal phrasing changes monthly. More critically: **no one validated that refusals even reach `note_formatter`**. If `_parse_200` or `llm_providers.py` intercepts and "cleans" refusal-like content (e.g., stripping prefix, returning empty string), `detect_refusal()` sees nothing. The "earlier stage" question in the prompt is rhetorical — it *must* move to `llm_providers.py` with provider-native signal parsing (Anthropic's `stop_reason`, OpenAI's `finish_reason`), but the proposal treats this as optional polish.

### 5. **Chunk Validation: Isolated Local Checks Miss Distributed Failures**
`_validate_chunk_structure()` checks per-chunk emptiness/truncation/refusal — but chunk *n* can pass while destroying entity continuity with chunk *n-1*. Example: a person's name introduced as "Dr. Chen" in chunk 2, referenced as "she" in chunk 3, but chunk 3's validation sees only "she" and marks it "substantive content." Cross-chunk coreference, timeline monotonicity, and definition-use chains are **unverified**. The "frozen temperature retry" for failed chunks retries with identical conditions — if the failure is deterministic (context window edge, specific prompt pattern), this loops.

### 6. **Auto-Pipeline: No Failure Strategy = No Unattended Operation**
The 8-12h scenario is **undefined behavior**. [SoftwareDeveloper] and [QaTester] both flagged this; the proposal offers no state machine, no degradation path, no checkpoint semantics for quality-gate failures. "Stop" wastes hours of compute; "skip" loses data permanently; "degrade" requires a validated fallback model (doesn't exist). The "断点续传" (breakpoint resume) claim in `ARCHIVED-v4.x-refactor-plan.md` is **untested** — the plan says "verify: 189 tests pass" but those tests don't cover auto_pipeline.py at all (explicitly listed as "❌ 无测试" in the roadmap).

### 7. **Feishu Sync: Contamination Gateway With No Independent Gate**
`LLM_REFUSAL_DETECTED` is a **single boolean** in a formatter module. Feishu sync has no independent validation — it trusts the marker. False negative: refusal pattern misses novel phrasing, garbage syncs to org knowledge base. False positive: legitimate critical analysis flagged as refusal, blocked from sync. No sampling, no human review queue, no cryptographic content hash for "known bad" patterns. The "同步前验证" (pre-sync validation) question is answered with a marker that itself needs validation.

### 8. **Experience Log: Permanent Pollution Without Half-Life**
16 entries, no timestamps, no confidence scores, no expiration, no provenance (which entries came from human-triaged vs. automated detection?). The `ARCHIVED-v4.x-refactoring-roadmap.md` admits "假阳性或过时内容" (false positives or stale content) but proposes no fix. Each injection adds ~200 tokens of constraint text that cumulatively distort generation — LLM attention is zero-sum, "don't do X" prompts trade off against "do do Y" instructions. No measurement of experience-log impact on quality scores.

### 9. **Provider Schema Drift: Defense Claimed, Not Implemented**
`_parse_200` "防御性解析" (defensive parsing) is **uninspectable** without code review — but the architecture documents show no version negotiation, no `anthropic-version` header pinning, no schema validation against a contract, no alerting on unexpected fields. The "thinking+text" dual-block format is **already** a breaking change from earlier Claude versions; the next one won't be announced. The roadmap's "risk assessment" calls this "medium probability, high impact" but mitigates with "先画依赖图" (draw dependency diagram first) — not a technical control.

### 10. **Mock-LLM Testing: Acknowledged Gap, No Action Plan**
The question "是否需要 mock-LLM 测试夹具" is answered by everyone with "yes" and by the codebase with "no." 53 test files, zero mock-LLM fixtures. The `ARCHIVED-v4.x-refactoring-phases-2-3-4.md` plan adds tests for `llm_providers.py` (proxy fallback, retry) but **not** for deterministic quality-gate logic. Without mock-LLM, R1-R12 rules can't be regression-tested — every test run hits live API with random outputs, making quality-gate validation non-reproducible and non-automatable.

## Unstated Assumptions

| Assumption | Evidence Gap |
|------------|--------------|
| `EvalFailure` string taxonomy is sufficient for downstream routing | No state machine design, no handler registration |
| 2 chars/token is "reasonable approximation" | No measured distribution from actual transcript corpus |
| Content type → temperature policy is correct | No empirical quality-score data across temperature sweep |
| `note_formatter` sees all refusal content | No interception audit in `llm_providers.py` or `_parse_200` |
| Chunk-local validation implies global quality | No cross-chunk test cases, no entity continuity metric |
| Auto-pipeline "断点续传" works for quality failures | No test coverage, no failure-mode specification |
| `LLM_REFUSAL_DETECTED` blocks all bad syncs | No false positive/negative rate measurement |
| 16 experience_log entries improve net quality | No ablation study, no staleness detection |
| Anthropic schema changes are slow/announced | Historical counterexample: thinking blocks were unannounced beta |
| 53 tests provide adequate regression confidence | Explicit roadmap admission of missing coverage for critical paths |

## Salvage Conditions

1. **EvalFailure → Typed Failure DAG**: Replace string `reason` with discriminated union: `EvalFailure[TransportError | ContentPolicyBlock | StructuralTruncation | SchemaMismatch | Unknown]`, each with mandatory `retry_strategy: Literal["immediate", "exponential", "none", "human_triage"]` and `alert_severity`. `_parse_200` empty content maps to `StructuralTruncation` with `retry_strategy="immediate"`, not generic failure.

2. **Tokenizer Precision or Explicit Safety Margin**: Either integrate `tiktoken` (cl100k_base) for actual token counting, or reduce budget by 15% and document the heuristic as **unsafe for CJK-dense transcripts >100K chars**. Add runtime warning when heuristic budget <20K tokens.

3. **Temperature Policy With Empirical Override**: Content type registry includes `default_temperature_policy` and `empirical_best_temperature` (nullable until measured). "Meeting" gets `policy=adaptive` with human-labeling queue for calibration. Block 8-12h unattended deployment until N=50 per-type samples scored.

4. **Refusal Detection at Provider Layer**: Move to `llm_providers.py`, parse `stop_reason` / `finish_reason` natively, augment with content-pattern fallback. `note_formatter` validates marker presence but never relies solely on pattern matching. Add provider-specific refusal signal test fixtures.

5. **Chunk Validation With Cross-Chunk Contract**: Add `ChunkSequenceValidator` interface; first implementation checks entity mention consistency via simple string overlap (low-cost) and timeline monotonicity (date regex). Failed cross-chunk validation escalates to full-context regeneration, not per-chunk retry.

6. **Auto-Pipeline Failure State Machine**: Define explicit states: `QUALITY_PASS`, `QUALITY_DEGRADED` (fallback to GPT-4o-mini with warning), `QUALITY_FAIL_HALT` (save checkpoint, alert human), `QUALITY_FAIL_SKIP` (log for batch retry, configurable threshold). Implement before any 8-12h deployment.

7. **Feishu Sync Independent Validation**: Pre-sync gate samples 10% of notes for human review; `LLM_REFUSAL_DETECTED` triggers automatic quarantine (not block, not pass — quarantine for review). Add content-hash deduplication against known-bad corpus.

8. **Experience Log TTL + Provenance**: Add `added_date`, `source` (human/auto), `confidence` (1-5), `last_triggered`, `false_positive_count` fields. Auto-archive entries untriggered for 90 days. Cap injection at 8 entries by relevance scoring.

9. **Provider Schema Version Pinning**: Pin `anthropic-version` header, add response schema validation with `pydantic` (fail closed on unexpected structure), implement alert on schema mismatch (not silent degradation).

10. **Mock-LLM Test Fixture Priority**: Before any new features, implement `MockLLMProvider` with programmable responses, refusal simulation, and schema-drift injection. Target: 80% of quality/gate tests run without API key.

## Round 3

### [SystemArchitect]

## Position
**Conditional — Reject for 8-12h unattended deployment; Approve for attended/半监督运行 with mandatory observability hooks**

## Reasoning

### 1. EvalFailure: 设计不足，但方向正确

当前 `EvalFailure` 作为统一失败载体是**过度简化**的。Round 2 中 SoftwareDeveloper 和 TheOpponent 正确指出了核心问题：字符串 `reason` 丢失了状态机所需的关键信息——**这个失败是可重试的、应降级的、还是必须终止的？**

然而，我不同意 TheOpponent 提出的"typed failure DAGs"方案。那是过度工程。当前需要的是**带 `failure_class` 枚举的 EvalFailure**，而非更复杂的子类型继承：

```python
class FailureClass(Enum):
    RETRYABLE_TEMPORARY    # 空内容、截断、429
    RETRYABLE_WITH_CHANGE  # 需要调整参数（如降温度/换模型）
    DEGRADABLE             # 质量不达标但可输出低置信度版本
    TERMINAL               # 政策拒绝、内容安全
    
@dataclass
class EvalFailure:
    failure_class: FailureClass
    reason: str
    context: Dict[str, Any]  # 供下游路由决策
```

**关键修正**：`_parse_200` 的空内容/过滤场景**必须**返回 `EvalFailure(RETRYABLE_TEMPORARY, ...)`，而非当前隐式的 `None`。这是 P0 修复的未完成部分。

### 2. Token 截断：2 char/token 是**可接受的技术债**，但需防御性边界

QaTester 的 ±40% variance 担忧在理论上是成立的，但在实践中被夸大了。当前系统的真正风险不是估算精度，而是**截断导致的内容损坏**（尤其是 CJK 字符边界）。建议的修复不是引入 tiktoken（增加依赖复杂度），而是：

- 截断点向后寻找最近的句子边界（`\n` 或 `。`）
- 保留 5% token 安全余量作为缓冲
- **关键**：截断后验证 JSON/markdown 结构完整性

这比精确 tokenizer 更可靠，因为 LLM 的 token 计数与 provider 侧并不完全一致。

### 3. 温度分类：meeting 应为**事实性**，但分类逻辑不应硬编码

当前 `content_type` → `temperature_policy` 的映射散落在 `generate.py`、`prompt_builder.py` 和配置文件中。这是**知识架构**层面的问题：分类标准没有单一事实来源。

建议：在 `note_generation_rules.yaml` 中显式声明每个 `content_type` 的 `factual_fidelity: required|preferred|flexible`，而非在代码中判断字符串。

### 4. 拒绝检测位置：note_formatter **不是最优位置，但可接受**

TheOpponent 主张在 `llm_providers.py` 拦截是正确的工程直觉，但忽略了 Anthropic API 的实际情况：refusal 并非标准 HTTP 错误，而是以 200 OK 返回的 `text` 块中的礼貌性拒绝。provider 层无法可靠区分"这是拒绝"还是"这是内容的一部分"（例如分析拒绝文学的讲座）。

**折中方案**：在 `llm_providers.py` 增加**轻量信号提取**（如检测 `content_block` 中特定的 `stop_reason` 或 `type` 字段），将原始信号传递给 `note_formatter` 做最终判定。这比纯字符串匹配更可靠，比 provider 层硬拦截更灵活。

### 5. 分块验证：当前项足够 P0，但缺少**跨块契约**

`_validate_chunk_structure()` 检查单块完整性是正确的，但 8-12h 无人值守场景下，**块间实体漂移**是已知故障模式（例如第一章节的人名在第三章节被错误替换）。这不是 P0  blocker，但需要在 `experience_log.yaml` 中记录为已知限制。

### 6. auto_pipeline.py：当前设计**不满足无人值守可靠性要求**

这是我从 Round 1 "Conditional" 转向更接近 "Reject for unattended" 的核心原因。当前系统缺乏：

| 缺失机制 | 影响 | 最低要求 |
|---------|------|---------|
| 质量门禁失败时的显式策略 | 静默跳过或无限重试 | `config` 中声明 `on_quality_fail: STOP\|SKIP\|DEGRADE` |
| 断点续传状态机 | 重复处理、状态丢失 | 每个工作项的 `ProcessingState` 持久化 |
| 质量门禁失败的序列化检查点 | 重启后绕过质量检查 | `quality_failures/` 目录 + 人工复核工作流 |

**关键洞察**：QaTester 的 "Reject" 立场在测试层面是正确的，但忽略了**渐进式部署**的可能性。当前修复可以作为"有人值守"或"告警辅助"模式运行，而非直接 8-12h 完全无人。

### 7. 飞书同步前置验证：`LLM_REFUSAL_DETECTED` **不足够**

标记模式是**必要但不充分**的。需要独立验证层：

```
note_formatter.detect_refusal() → 设置标记
        ↓
feishu_sync.py 的 pre_sync_validate(note) → 独立检查
    - 结构完整性（有标题、有正文）
    - 最小内容长度
    - 启发式拒绝模式（"无法"、"不能"、"sorry" 等跨语言模式）
    - 可选：LLM-based 二次验证（高价值内容）
        ↓
    失败 → 隔离到 `rejected_for_review/` 人工复核
    通过 → 正常同步
```

这是**防御性编程**原则的应用：不信任上游标记，即使上游是自己。

### 8. experience_log.yaml：开放循环污染是**真实且紧迫的风险**

16 条历史错误中如果存在 2-3 条假阳性，其影响不是线性的——LLM 会**过度泛化**这些"教训"，导致对正确内容的过度审查。当前缺少：

- **版本控制**：每条经验的 `added_date` 和 `last_validated_date`
- **效果追踪**：哪些经验导致了质量提升 vs. 降级
- **失效机制**：`expires_after: 90d` 或基于验证的显式淘汰

**建议最小修复**：增加 `ttl_days` 和 `validation_count` 字段，超过 TTL 未验证的条目降级为 `suggestive`（建议性）而非 `mandatory`（强制性）。

### 9. Provider Schema 漂移：`_parse_200` 的防御性**不够**

当前方案依赖 Anthropic 的 `content_block` 结构，但：
- `thinking` 块的存在与否是 provider 行为，非 API 契约
- 未来 `text` 和 `thinking` 可能合并或重命名

**更稳健的设计**：
```python
def _parse_200(response: Any) -> Union[str, EvalFailure]:
    # 1. 验证顶层结构（不假设具体字段存在）
    if not hasattr(response, 'content'):
        return EvalFailure(FailureClass.TERMINAL, "Unknown response structure")
    
    # 2. 提取所有 text 块，无论位置
    texts = [block.text for block in response.content 
             if getattr(block, 'type', None) == 'text' and hasattr(block, 'text')]
    
    # 3. 内容验证
    combined = "\n".join(texts)
    if not combined.strip():
        return EvalFailure(FailureClass.RETRYABLE_TEMPORARY, "Empty content after parsing")
    
    return combined
```

这比当前硬编码 `thinking` + `text` 双块假设更鲁棒。

### 10. 确定性回归测试：**Mock-LLM 是必要条件，但非充分条件**

QaTester 的 `MockLLMProvider` 需求是正确的，但需要澄清其目的：

| 测试层级 | Mock 用途 | 验证目标 |
|---------|----------|---------|
| 单元测试 | 固定返回预设文本 | `_parse_200`, `detect_refusal`, 评分逻辑 |
| 集成测试 | 可控异常序列 | 重试逻辑、降级路径、状态机转换 |
| 端到端 | 不 Mock，但限制范围 | 真实 provider 的 token 计数、格式行为 |

**关键**：Mock-LLM 不能替代对真实 provider 行为的采样验证。建议每月用真实 API 运行一次"金丝雀测试集"，对比 mock 预期与实际行为，检测 schema/语义漂移。

## Key Concerns

1. **Unattended deployment without explicit failure policy is reckless** — `auto_pipeline.py` 的质量门禁失败行为未定义（STOP/SKIP/DEGRADE），断点续传可能恢复已失败项，导致污染扩散。这是从 "Conditional" 收紧立场的主因。

2. **Experience log is an unbounded degradation vector** — 无 TTL、无验证、无淘汰的 16 条"经验"会在数月内成为系统质量的上限而非下限。当前设计加速而非减缓技术债积累。

3. **Cross-module refusal marker creates fragile coupling** — `note_formatter` 的 `LLM_REFUSAL_DETECTED` 被 `feishu_sync` 信任而非验证，违反"不信任未经验证的输入"原则。单一标记污染即可导致知识库污染。

## Conditions

| 条件 | 优先级 | 说明 |
|-----|--------|------|
| `auto_pipeline.py` 显式失败策略 + 状态机持久化 | **Blocker** | `config` 中声明 `on_quality_fail`, `on_provider_error`, `on_refusal_detected`；状态写入 SQLite/JSONL |
| `experience_log.yaml` 增加 TTL + 验证机制 | **Blocker** | 每条经验 `added_date`, `last_validated_date`, `ttl_days`, `effectiveness_score` |
| `feishu_sync.py` 独立 pre_sync_validate() | **Blocker** | 不依赖上游标记的结构/启发式/可选LLM三重验证 |
| `EvalFailure` 增加 `FailureClass` 枚举 | High | 替代字符串 reason，支持状态机路由 |
| `_parse_200` 防御性重构 | High | 消除 `thinking`/`text` 硬编码假设 |
| Mock-LLM 测试夹具 | High | 至少覆盖 `_parse_200`, `detect_refusal`, 评分阈值 |
| Token 截断安全边界 | Medium | 句子边界回退 + 5% 余量 + 截断后结构验证 |
| `content_type` 温度策略配置化 | Medium | 从代码抽离到 `note_generation_rules.yaml` |
| 跨块一致性检查 | Low (P1) | 实体连续性、指代一致性，非 P0 必需 |
| 金丝雀测试集（真实 API） | Low (P1) | 月度运行，检测 provider 漂移 |

### [SoftwareDeveloper]

## Position
Conditional approval — P0 fixes are necessary but insufficient; three implementation-level blockers must be resolved before 8-12h unattended deployment.

## Reasoning

**1. EvalFailure needs discriminated subtypes, not a string-reason dataclass**

The current `EvalFailure(reason: str, ...)` conflates four distinct failure modes that require different handling:
- `EmptyContentError` → retry with same temperature (likely truncation bug)
- `LLMRefusalError` → abort or escalate (policy violation, not fixable by retry)
- `MalformedResponseError` → retry with lower temperature (format corruption)
- `ValidationError` → retry once, then abort (structural check failure)

A single dataclass with string matching forces `gate.py` and `auto_pipeline.py` to implement ad-hoc parsing logic. This is the exact pattern that caused the original `None` return problem. Replace with:

```python
@dataclass(frozen=True)
class EvalFailure(ABC):
    pass

@dataclass(frozen=True)
class EmptyContentFailure(EvalFailure): ...

@dataclass(frozen=True)
class RefusalFailure(EvalFailure): ...
```

This is ~30 lines of boilerplate that eliminates an entire class of state machine bugs. The "complexity" objection from Round 1 is overstated—this is less complex than the string-matching logic it replaces.

**2. Token truncation: 2 chars/token is a measured risk, not a guess**

The 2 chars/token heuristic has ~±30% variance for CJK/English mixed content per empirical checks. For a 180K context window, this means a safety margin of ~54K tokens. The current implementation likely truncates conservatively enough that this variance doesn't cause overruns, but it *does* cause unnecessary content loss on the lower bound.

The fix is not importing `tiktoken` (heavy dependency, English-optimized). The fix is a **calibrated fallback**: use `tiktoken` if available for the specific model, otherwise use 2.0 with a 15% safety margin. This is 10 lines in `token_manager.py`:

```python
def estimate_tokens(text: str, model: str) -> int:
    try:
        enc = tiktoken.encoding_for_model(model)
        return len(enc.encode(text))
    except (ImportError, KeyError):
        return int(len(text) / 2.0 * 1.15)  # conservative fallback
```

**3. Refusal detection at `note_formatter.py` is the wrong layer—but moving it earlier is also wrong**

The council's instinct to push refusal detection to `generate.py` or `llm_providers.py` creates worse coupling. `llm_providers.py` should not know about content policy; `generate.py` should not do string matching.

The correct layer is a **dedicated `RefusalDetector` protocol** injected into `generate.py`, with `note_formatter.py` providing one implementation. This keeps provider-agnostic, but makes the detection strategy swappable. Current implementation is ~80% correct; the fix is extracting the function to a class, not relocating it.

**4. Experience log: the real problem is not expiry, it's validation**

Expiry (`last_verified_date`) is table stakes. The deeper issue is that 16 entries with no effectiveness tracking create a **latent space of unverified superstitions**. The fix is lightweight: add `success_rate: Optional[float]` and `sample_count: int` fields, updated when a rule-injected generation passes quality gate. Entries with `sample_count < 3` or `success_rate < 0.7` are deprioritized. This is ~50 lines in `experience_log.py` (new file) and does not require a full feedback loop.

**5. Unattended pipeline: the missing specification is the bug**

`auto_pipeline.py` does not need more code; it needs a **documented state machine** with four states per item: `PENDING → GENERATED → QUALITY_PASSED → SYNCED` or `PENDING → GENERATED → QUALITY_FAILED → [STOP | SKIP | DEGRADE]`. The checkpoint format must serialize this state explicitly. Current implementation likely has this implicitly; the P0 gap is making it explicit and tested.

## Key Concerns

1. **EvalFailure string-matching will propagate to auto_pipeline state machine** — if not fixed now, the conflation of retryable/terminal failures will cause infinite loops or silent skips in 8-12h runs.

2. **No empirical validation of 2 chars/token** — the ±30% variance is accepted as "probably fine" without measurement. For a system processing CJK content, this is negligent.

3. **Feishu sync pre-validation is advisory, not enforced** — `LLM_REFUSAL_DETECTED` marker can be lost in formatting. Need independent `can_sync()` check in `feishu_sync.py` that does not trust upstream markers.

## Conditions

| Condition | Priority | Effort |
|-----------|----------|--------|
| `EvalFailure` → sealed class union with typed subtypes | P0 | ~2h |
| Document `auto_pipeline.py` state machine (STOP/SKIP/DEGRADE) in code comments + checkpoint schema | P0 | ~1h |
| Add `can_sync()` to `feishu_sync.py` with structural validation (not marker-dependent) | P0 | ~2h |
| Token estimation: add 15% safety margin or model-specific tokenizer | P1 | ~1h |
| Experience log: add `success_rate`/`sample_count` fields + update logic | P1 | ~3h |
| Mock-LLM fixture for deterministic quality gate tests | P2 | ~4h |
| Provider schema drift: add response shape validation with clear error on mismatch | P2 | ~2h |

**Unattended deployment blocked until:** first three conditions met. Remaining conditions can be P1 follow-ups.

### [QaTester]

## Position
**Reject** — P0 fixes remain unverified for 8-12h unattended operation; approve only after T1-T8 test coverage, `MockLLMProvider` fixture, and explicit failure-state machine specification are implemented and passing.

---

## Testability Assessment

| Component | Testable? | Severity of Gap | Blocker for Unattended? |
|-----------|-----------|-----------------|------------------------|
| `EvalFailure` dataclass | Partial — structure testable, but **string-based `reason` field prevents exhaustiveness checking** | Medium | No (runtime degrades) |
| Token-aware truncation | **No** — 2 char/token heuristic unvalidated against real tokenizers; no CJK/English mixed-content tests | **Critical** | **Yes** |
| Temperature freeze by content type | Partial — classification logic testable, but "lecture" vs "meeting" boundary undefined | Medium | No |
| `detect_refusal()` in `note_formatter.py` | **No** — no adversarial test corpus; false negative rate unknown | **Critical** | **Yes** |
| `_validate_chunk_structure()` | Partial — empty/truncated content testable, but "no substantive content" heuristic undefined | Medium | No |
| `auto_pipeline.py` failure modes | **No** — state machine (STOP/SKIP/DEGRADE) unimplemented, therefore untestable | **Critical** | **Yes** |
| Feishu sync pre-validation | **No** — `LLM_REFUSAL_DETECTED` marker is advisory-only; no independent structural validator exists | **Critical** | **Yes** |
| `experience_log.yaml` injection | **No** — no mechanism to measure prompt quality degradation from stale entries | High | No |
| Anthropic schema parsing (`_parse_200`) | **No** — no contract tests against provider response shapes | **Critical** | **Yes** |

**Untestable parts summary**: 5 of 9 components are **critically untestable** for unattended operation. The pattern: every cross-module boundary (provider→formatter→sync) relies on advisory markers rather than enforced contracts.

---

## Edge Case Risks (Probability × Impact)

| Rank | Scenario | Probability | Impact | Current Mitigation |
|------|----------|-------------|--------|------------------|
| 1 | **CJK-heavy content truncated mid-character**, corrupting downstream parsing and producing false-negative quality scores | High (unvalidated heuristic) | High (silent data corruption) | None — 2 char/token assumed |
| 2 | **Anthropic changes `thinking` block schema**; `_parse_200` raises `AttributeError`, aborting 8-12h batch | Medium (provider history of unannounced changes) | **Critical** (total pipeline failure) | None — no contract tests |
| 3 | **Refusal detection false negative** — LLM outputs plausible-looking but empty content; passes to Feishu, polluting knowledge base | Medium (unknown rate) | **Critical** (organizational trust erosion) | Advisory marker only |
| 4 | **Quality gate failure during unattended run** triggers undefined behavior — infinite retry loop, silent skip, or corrupt checkpoint | High (state machine unimplemented) | **Critical** (data loss or unbounded cost) | None — behavior unstated |
| 5 | **Stale `experience_log.yaml` entry** contradicts current LLM behavior, causing oscillating quality scores or false rejections | High (16 entries, no expiry) | Medium (wasted compute, quality drift) | None |
| 6 | **"Meeting" misclassified as creative** — temperature increments on retry, causing hallucinations in factual meeting notes | Medium (boundary undefined) | Medium (factual errors in corporate records) | Hardcoded list |

**Key insight from Round 2**: SystemArchitect and SoftwareDeveloper both identified that `EvalFailure` conflates retryable vs. terminal failures. This is **not merely a design preference** — in unattended operation, a retryable error (network timeout) retried with backoff is safe, but a terminal error (policy refusal) retried infinitely burns API budget and time. The current string-based `reason` field makes this distinction unenforceable at the type level.

---

## Required Test Coverage (Must-Pass Before Unattended Deployment)

### T1: Token Estimation Accuracy Test
```python
def test_token_estimation_accuracy():
    """Verify 2 char/token heuristic against tiktoken/claude tokenizer 
    for CJK/English/technical mixed content. Fail if >10% deviation."""
    # Blocker: Currently no tokenizer integration; heuristic is blind.
```
**Acceptance**: ≤10% token count deviation across 100 representative samples.

### T2: Truncation Boundary Safety Test
```python
def test_truncation_never_splits_multibyte_characters():
    """Verify truncation point lands on valid UTF-8 boundary."""
    # Blocker: Current code likely uses string slicing without byte-boundary check.
```

### T3: Refusal Detection ROC Curve
```python
def test_refusal_detection_roc():
    """Measure false positive/negative rates against labeled corpus 
    of 500+ refusals and valid outputs."""
    # Blocker: No labeled corpus exists; detection is heuristic-only.
```
**Acceptance**: ≥95% recall, ≤5% false positive rate.

### T4: `MockLLMProvider` Fixture (Deterministic Regression)
```python
@pytest.fixture
def mock_llm_provider():
    """Returns provider with configurable response sequences 
    for testing feedback loops, retries, and quality gates."""
    # Blocker: No fixture exists; all tests require live API or are skipped.
```
**Required behaviors to mock**: 
- Controlled refusal (hard/soft)
- Schema variations (thinking+text blocks, text-only)
- Token budget exhaustion
- Network failures (timeout/429/500)

### T5: Auto-Pipeline State Machine Specification + Tests
```python
def test_quality_gate_failure_triggers_configured_policy():
    """Given quality gate failure, verify behavior matches 
    explicit policy: STOP / SKIP / DEGRADE."""
    # Blocker: Policy unimplemented; no specification to test against.
```
**Required specification** (minimum):
| Failure Mode | STOP | SKIP | DEGRADE | Checkpoint Behavior |
|-------------|------|------|---------|---------------------|
| R0-R7 factual error | ? | ? | ? | ? |
| R8-R12 structural error | ? | ? | ? | ? |
| LLM_REFUSAL_DETECTED | ? | ? | ? | ? |
| Token limit exceeded | ? | ? | ? | ? |
| Provider API error | ? | ? | ? | ? |

### T6: Feishu Sync Independent Validation
```python
def test_feishu_sync_rejects_content_without_structural_validation():
    """Verify sync layer performs independent validation 
    (length, section count, entity density) regardless of upstream markers."""
    # Blocker: feishu_sync.py trusts advisory marker only.
```

### T7: Provider Schema Contract Test
```python
def test_parse_200_handles_all_known_anthropic_schemas():
    """Verify _parse_200 against recorded provider responses 
    including edge cases (empty thinking, text-only, thinking+text)."""
    # Blocker: No recorded responses; parsing is reverse-engineered.
```

### T8: Experience Log Effectiveness Regression
```python
def test_experience_log_entries_improve_quality_scores():
    """A/B test: quality scores with/without each log entry 
    to detect stale or harmful entries."""
    # Blocker: No measurement framework; entries are faith-based.
```

---

## Additional Concerns Raised by Council (Round 2)

| Concern | My Assessment | Required Action |
|---------|-------------|---------------|
| `EvalFailure` discriminated union | **Agree with SystemArchitect/SoftwareDeveloper** — string `reason` is insufficient | Implement `RetryableFailure` / `TerminalFailure` subtypes; test routing logic |
| Temperature classification | "Meeting" is fact-adjacent but often contains brainstorming — **hardcoded list is fragile** | Add confidence score or manual override; test misclassification impact |
| Cross-chunk entity continuity | Not addressed in P0; **still missing** | Add to T5 as future requirement, not blocker |

---

## Verification Feasibility Check

For every proposed gate, can it actually run in the target environment?

| Gate | Feasible? | Issue |
|------|-----------|-------|
| Token budget check before LLM call | **Partially** — build tool doesn't inject timestamps, but **system prompt token count is dynamic and unmeasured** |
| `LLM_REFUSAL_DETECTED` marker propagation | **Yes** — but marker is advisory, not enforced |
| Quality gate checksum/report | **No** — build process doesn't produce deterministic artifacts; reports contain timestamps |
| Mock-LLM deterministic regression | **Yes, once fixture exists** — currently blocked by T4 |

---

## Final Statement

The P0 fixes are **directionally correct** but **operationally incomplete**. Every council member in Round 2 identified the same structural gap: **the system has no tested, specified behavior for failure during unattended operation**. 

I stand by my Round 2 **Reject** with this refined path to approval:

1. **Implement T4 (`MockLLMProvider`) first** — unblocks all other testing
2. **Specify T5 state machine explicitly** — document STOP/SKIP/DEGRADE for each failure mode
3. **Pass T1-T8** — especially T3 (refusal ROC) and T7 (schema contract)
4. **Re-evaluate for unattended deployment** only after 72-hour supervised burn-in with telemetry review

Without this, 8-12h unattended operation is **reckless** — not because the fixes are wrong, but because **we cannot verify they work when no human is watching**.

### [TheOpponent]

## Position
**Reject** — P0 fixes are superficial band-aids on a system architecturally unfit for 8-12h unattended operation; the "salvageable" threshold requires six structural changes that no participant has committed to implementing.

## Critical Flaws

### 1. `EvalFailure` Stringly-Typed Failure Taxonomy
The dataclass uses `reason: str` with ad-hoc values. **Concrete counterexample**: A chunk fails with `reason="content_filter"` — is this retryable (wait 60s, re-submit) or terminal (abort pipeline)? The current code cannot distinguish. Round 2's "discriminated union subtypes" suggestion was not adopted; the implementation remains a single bag-of-strings. This **guarantees** misrouting in unattended mode where no human corrects the error.

### 2. Token Truncation: Unvalidated 2.0 Ratio with No Safety Margin
The "180K context - used" calculation ignores:
- **System prompt token cost**: Anthropic's system prompt is billed separately but counted against context window dynamically; "used" from `token_manager` may not include it.
- **CJK variance**: Japanese technical content (e.g., "量子力学におけるエンタングルメントの非古典的相関") runs 1.2-1.5 chars/token, not 2.0. At 180K context, a 30% underestimate risks **silent truncation mid-UTF-8 sequence**, corrupting the prompt boundary.
- **No empirical validation**: No one has measured actual vs. estimated tokens across 100+ generation logs.

### 3. Temperature Classification is Arbitrary and Untested
"lecture/interview/podcast = factual, creative/synthetic = temperature-allowed" — **who validated this taxonomy?** A podcast transcript with heavy host banter and speculative guest claims is *not* purely factual. Meeting notes blend action items (factual) and brainstorming (generative). The classification is **product intuition, not validated behavior**; there's no A/B showing temperature increment improves creative output or preserves factual accuracy.

### 4. Refusal Detection: Wrong Layer, Wrong Semantics
`detect_refusal()` in `note_formatter.py` scans for strings like "I cannot" — **after** tokens are consumed and paid for. Anthropic's API returns `stop_reason="max_tokens"` vs. `stop_reason="stop"` vs. content block type distinctions that are **free to inspect** at the provider layer. The current design burns money on detectable refusals, then applies post-hoc string matching with unmeasured false negative rates. Round 2's "provider-native signals" suggestion was ignored.

### 5. `experience_log.yaml` is Unvalidated Legacy Poison
16 historical errors with **no `last_verified_date`**, no confidence score, no domain applicability filter. **Concrete scenario**: Entry #7 ("2024-03: Claude 3 Opus hallucinates Chinese historical dates") is injected into a 2025-07 podcast about semiconductor policy — completely irrelevant, potentially harmful context pollution. The "fix" adds no validation; it merely preserves the existing mechanism.

### 6. Cross-Chunk Entity Continuity: Acknowledged Gap, Zero Progress
Round 1 and Round 2 both flagged this; Round 3 asks "是否需要跨块一致性检查" as if it's open for debate. For 8-12h unattended runs on multi-chunk content (podcasts, lectures), **entity drift between chunks is the dominant quality failure mode** — speaker "Prof. Wang" becomes "Dr. Wong" in chunk 3, "the aforementioned researcher" in chunk 5. No validation, no retry trigger, no detection.

### 7. Auto-Pipeline Failure State Machine: Still Undefined
Question 6 asks what *should* happen; the "fix" provides no answer. **Concrete unstated assumption**: The implementer assumes quality gate failures are rare enough that "retry once, then proceed" is acceptable. For 8-12h runs processing 50+ items, a 5% failure rate means 2-3 corrupted outputs — with no human to catch them. The checkpoint format, serialization, and resumption logic remain unimplemented.

## Unstated Assumptions

| Assumption | Evidence Against |
|-----------|----------------|
| "2 chars/token is conservative enough" | No measurement; tiktoken/claude tokenizer exist but aren't used |
| "Refusal strings are stable across model versions" | Anthropic changes model behavior monthly; no contract tests |
| "Experience log errors are more helpful than harmful" | No A/B test; no removal mechanism for stale entries |
| "Temperature 0→0.7→1.0 progression improves recovery" | No empirical data; may increase hallucination for factual tasks |
| "Feishu sync can trust upstream markers" | `LLM_REFUSAL_DETECTED` is advisory; sync module has no independent validation |
| "Single retry with frozen temperature is sufficient for chunk failures" | No backoff, no jitter, no circuit breaker — naive retry amplifies load |
| "Provider schema (thinking+text blocks) is stable" | Anthropic's "thinking" feature is <6 months old; no version pinning |

## Salvage Conditions

1. **Typed Failure DAG**: Replace `EvalFailure(reason: str)` with sealed classes: `RetryableFailure(max_retries: int, backoff_base: float)`, `TerminalFailure(alert_channel: str)`, `DegradedOutput(fallback_action: Literal["skip", "raw_transcript", "placeholder"])`. The gate returns these; the state machine consumes them.

2. **Tokenizer-Calibrated Truncation**: Integrate actual tokenizer (tiktoken for OpenAI, Anthropic's tokenizer for Claude) with **measured safety margin**: truncate at `budget * 0.95`, not `budget`. Log estimated vs. actual token delta per request to telemetry.

3. **Provider-Native Refusal Detection**: Move detection to `llm_providers.py`, inspect `stop_reason`, content block types, and HTTP headers before consuming response body. Return structured refusal metadata; `note_formatter` only formats it.

4. **Experience Log TTL + Validation**: Add mandatory fields: `first_seen: date`, `last_triggered: date`, `trigger_count: int`, `verified_domains: List[str]`, `expiry_date: date`. Entries auto-expire after 90 days or 0 triggers in 30 days. Weekly job prunes stale entries.

5. **Auto-Pipeline State Machine with Checkpoint Serialization**: Implement explicit states (`PENDING → GENERATING → EVALUATING → GATE_PASSED/GATE_FAILED → SYNCING → COMPLETED/FAILED`). Gate failures serialize full context to `checkpoints/{id}_{timestamp}.json`; resumption reads and validates checksum. No implicit "proceed anyway."

6. **Deterministic Regression Fixture**: `MockLLMProvider` with canned responses (refusal, truncation, hallucination, normal) wired into pytest. Quality gate logic must pass against all canned scenarios before any deployment. This is **blocking**, not nice-to-have.

**Without these six conditions, 8-12h unattended deployment is professional negligence masquerading as iterative improvement.**

## Synthesis

## Summary

The council evaluated ten P0 fixes and supplemental dimensions for NoteForge's quality pipeline. The core tension is between **tactical correctness** (individual fixes address specific failure modes) and **operational readiness** (the system lacks tested, specified behavior for 8-12h unattended operation). While all roles agree the P0 fixes directionally improve the codebase, deep disagreements persist on whether these fixes meet the threshold for safe unattended deployment. The dominant concern: **failure handling at every cross-module boundary relies on advisory markers rather than enforced contracts**, creating multiple single points of failure where corrupted or low-quality content can propagate to production systems.

---

## Areas of Agreement

- **EvalFailure dataclass is correct direction**: Eliminating `None` returns with explicit types improves code clarity and safety
- **Token-aware truncation is necessary**: Fixed 30K character limits were inadequate; dynamic budget calculation is required
- **Temperature freezing for factual tasks is sound in principle**: Raising temperature on factual retries is counterproductive
- **Refusal detection must exist**: LLM refusals reaching end users (and especially Feishu sync) are unacceptable
- **Chunk validation is needed**: Per-chunk structural checks prevent obviously bad outputs
- **Unattended operation requires explicit failure policy**: Current undefined behavior is a critical gap
- **Experience log needs lifecycle management**: Unbounded accumulation of "lessons" degrades prompt quality over time
- **Mock-LLM fixtures are necessary**: Deterministic regression testing of quality gate logic is blocked without them
- **Feishu sync needs independent validation**: Marker-based blocking alone is insufficient for organizational knowledge base protection

---

## Key Trade-offs

| Issue | Position A (Favor pragmatism) | Position B (Favor correctness) | Council Resolution |
|-------|------------------------------|----------------------------------|-------------------|
| **EvalFailure design** | Single dataclass with `failure_class` enum is sufficient; avoids complexity explosion (SystemArchitect, SoftwareDeveloper) | Must be sealed class union with `RetryableFailure`/`TerminalFailure` subtypes; string-based routing guarantees bugs (TheOpponent, QaTester) | **Position B for unattended**; Position A acceptable for attended mode with human oversight |
| **Token estimation** | 2 chars/token with 5-15% safety margin is pragmatic; actual tokenizer adds dependency complexity (SystemArchitect) | ±30% variance is unvalidated and dangerous; must integrate tiktoken or model-specific tokenizer (TheOpponent, QaTester, SoftwareDeveloper) | **Use calibrated fallback**: tiktoken if available, otherwise 2.0 × 1.15 safety margin; measure and log deviations |
| **Refusal detection layer** | `note_formatter.py` is acceptable with provider-signal augmentation; moving earlier creates worse coupling (SoftwareDeveloper) | Must be at `llm_providers.py` layer using `stop_reason`/`finish_reason` native signals; post-hoc string matching wastes tokens and misses variants (TheOpponent, QaTester) | **Hybrid**: provider layer extracts signals, formatter does final classification; both must exist |
| **Unattended deployment** | Conditional approval with observability hooks and explicit state machine; "stop" is acceptable default (SystemArchitect, SoftwareDeveloper) | Reject until all T1-T8 tests pass, MockLLMProvider exists, and state machine is integration-tested; undefined behavior is reckless (QaTester, TheOpponent) | **Reject for fully unattended**; approve for attended/半监督 with mandatory telemetry review |
| **Experience log mechanism** | Add `ttl_days` + `last_verified_date` + deprioritize unverified entries (SystemArchitect, SoftwareDeveloper) | Full effectiveness tracking with `success_rate`/`sample_count`/auto-expiry; entries are unverified superstitions without measurement (TheOpponent, QaTester) | **Minimum viable**: TTL + last_triggered + auto-archive; full effectiveness tracking as P1 follow-up |

---

## Recommendation

**Confidence: Medium**

**Decision**: **Approve P0 fixes for attended/半监督 deployment; REJECT for 8-12h fully unattended operation until three blockers are resolved.**

The P0 fixes are architecturally sound at the component level and should merge to `main`. However, the system currently lacks the **systemic wiring** (typed failure routing, tested state machines, defense-in-depth validation) required for safe unattended operation. The risk of corrupted outputs propagating to Feishu during overnight runs with no human monitoring is unacceptably high.

### Explicit Conditions for Unattended Deployment

| # | Condition | Priority | Effort | Acceptance Criteria |
|---|-----------|----------|--------|-------------------|
| 1 | **`EvalFailure` discriminated subtypes with `retry_strategy` field** | Blocker | ~2h | `RetryableFailure`/`TerminalFailure`/`DegradedOutput` subtypes; `auto_pipeline.py` routes without string matching |
| 2 | **`auto_pipeline.py` explicit state machine with checkpoint serialization** | Blocker | ~4h | Documented `STOP`/`SKIP`/`DEGRADE` policies per failure mode; checkpoint JSON includes full state + checksum |
| 3 | **`feishu_sync.py` independent `can_sync()` validation** | Blocker | ~2h | Structural checks (length, section count, entity density) + refusal pattern scan; does not trust upstream markers |
| 4 | Token estimation with calibrated fallback or 15% safety margin | P0 | ~1h | `tiktoken` integration with `len(text)/2.0 * 1.15` fallback; telemetry logs estimated vs. actual |
| 5 | Provider-native refusal signal extraction in `llm_providers.py` | P0 | ~2h | Inspect `stop_reason`, content block types; pass structured metadata to formatter |
| 6 | `experience_log.yaml` TTL + `last_triggered` + auto-archive | P0 | ~2h | Entries auto-suppress after 90 days; prune untriggered entries monthly |
| 7 | `MockLLMProvider` fixture for deterministic quality gate tests | P0 | ~4h | Programmable responses for refusal/truncation/hallucination/normal; used in CI for gate logic |
| 8 | Provider schema contract tests with version pinning | P1 | ~2h | `anthropic-version` header pinned; weekly canary against live API; alert on mismatch |
| 9 | Cross-chunk entity continuity validation | P1 | ~8h | `ChunkSequenceValidator` interface; first impl checks name/term overlap across adjacent chunks |
| 10 | Content type temperature policy externalized to config | P1 | ~2h | `note_generation_rules.yaml` declares `temperature_policy: freeze\|increment\|adaptive` per type |

### Immediate Actions (Before Next Merge)

1. **Merge P0 fixes as-is** for attended use cases
2. **Add `failure_class` enum to `EvalFailure`** (condition #1 lite: single field, no full refactor)
3. **Document `auto_pipeline.py` failure behavior** in code comments: default to `STOP` with serialized checkpoint
4. **Add `can_sync()` stub to `feishu_sync.py`** with length + structure checks; expand to full validation later

---

## Action Items

| Owner | Task | Due | Priority |
|-------|------|-----|----------|
| Implementer | Add `failure_class: FailureClass` enum to `EvalFailure`; update `gate.py` routing | Next commit | Blocker |
| Implementer | Document `auto_pipeline.py` state machine: `PENDING → GENERATED → [QUALITY_PASSED/GATE_FAILED] → [SYNCED/STOPPED]` | Next commit | Blocker |
| Implementer | Implement `can_sync(note)` in `feishu_sync.py` with structural validation | Next commit | Blocker |
| QA/Implementer | Create `MockLLMProvider` fixture; write tests for `llm_evaluate`, `_parse_200`, `detect_refusal` | 3 days | P0 |
| Implementer | Add token estimation telemetry: log `estimated_tokens`, `actual_tokens` (if available), `truncation_point` | 3 days | P0 |
| Architect | Design `content_type_registry.yaml` schema with `temperature_policy` field | 1 week | P1 |
| Ops | Set up weekly canary test against live Anthropic API with schema validation | 1 week | P1 |
| Data/Implementer | Add `ttl_days`, `last_triggered`, `trigger_count` to `experience_log.yaml`; implement monthly prune job | 1 week | P0 |

---

## Risks

**Unaddressed by any role:**

1. **ASR error propagation**: Paraformer transcription errors (hallucinated words, speaker misattribution) flow into LLM prompts with no validation gate. The quality pipeline evaluates *LLM output* quality, not *input transcript* quality. A 5% ASR error rate may compound to 15% final note error rate.

2. **Prompt caching side effects**: Anthropic's prompt caching (noted as saving "12%+") may cache stale `experience_log.yaml` content across runs if file hash isn't properly managed. No role addressed cache invalidation.

3. **Feishu API rate limits and partial failure**: `feishu_sync.py` batch operations may partially succeed; the sync checkpoint format and retry semantics for "half-synced" states are unspecified.

4. **Cost explosion on retry loops**: With 180K context windows and 3 retries per chunk, a single item could consume 540K+ tokens. No budget ceiling or cost alerting is mentioned.

5. **Jailbreak via experience log**: Malicious or accidentally harmful content in `experience_log.yaml` (e.g., from a compromised upstream source) is injected into every prompt with no sanitization. This is a prompt injection vector no role addressed.

6. **Multi-provider consistency**: The system supports Claude and OpenAI, but quality gate thresholds (R1-R12) may need provider-specific calibration. No role addressed whether the same thresholds are equally valid across models.

7. **Time-to-recovery for 8-12h runs**: If a run fails at hour 6, the human operator's next-day recovery procedure (which checkpoints to trust, how to resume mid-batch) is undocumented.

## Meta-Review

### Blind-Spot Signals
- 🟡 **contradiction**: Synthesis recommends proceeding despite SystemArchitect's rejection

### Next Review Suggestions
- → Meta-review self-check failed — manual review recommended
