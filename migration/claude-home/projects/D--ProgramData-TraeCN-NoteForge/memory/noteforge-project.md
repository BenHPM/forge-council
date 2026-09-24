---
name: noteforge-project
description: NoteForge v5.1.0 — 架构全景 + 关键约定 + 模块地图
metadata: 
  node_type: memory
  type: project
  originSessionId: f587377f-c375-4d4a-9d18-49ba28943861
---

## NoteForge v5.1.0 项目现状

位置: `D:\ProgramData\TraeCN\NoteForge\`
远程: `https://github.com/BenHPM/NoteForge.git` (branch: main)

### 一句话
视频/音频/播客 → ASR → LLM 笔记 → R0-R12 质量门禁 → 知识合成（域隔离）→ 飞书同步

### 架构核心
- 代码全在 `noteforge/` 包内，入口 `python -m noteforge`
- 11 子包：infra / core / sources / quality / intelligence / integration / engine / batch / cli
- 依赖方向：cli → engine → intelligence/quality/sources → core → infra → models
- Pipeline 6 阶段：preprocess → generate → format → save → evaluate → postprocess
- Quality 拆为：gate + rules + rules_factual + rules_coverage + models + heuristics + manager + report + batch
- scripts/ 已废弃（仅剩 README.md），所有功能已迁入 noteforge 包

### 关键约定
- **文件 IO**: `from noteforge.infra.file_io import read_file, write_file`，禁止模块内定义 `_read_file`/`_write_file`
- **LLM 调用**: 通过 `noteforge.core.llm_providers` 抽象层，禁止直接调 requests
- **包架构**: 新代码必须 `from noteforge.xxx import yyy`，禁止反向依赖（如 core 不得 import engine）
- **Python 版本**: 隔离环境 3.10（FunASR），顶层脚本兼容 3.10+
- **API key**: 环境变量 ANTHROPIC_API_KEY（cc-switch 统一管理），YAML 中留空

### 统一入口
```bash
PY=envs/paraformer/python.exe
$PY -m noteforge --input ep01                          # 单集生成
$PY -m noteforge --batch --skip-existing                # 批量生成
$PY -m noteforge --mode synthesis-2stage                # 两阶段合成
$PY -m noteforge --check-only output/notes/xxx.md       # 质量检查
$PY -m noteforge.cli.compare src.txt n1.md n2.md        # 版本对比
$PY -m noteforge.integration.feishu_sync --dry-run       # 飞书同步
$PY -m noteforge.sources.asr ep01                       # ASR 转写
```

### 模块行数 Top 10（2026-07-09）
| 模块 | 行数 | 说明 |
|------|------|------|
| engine/note_engine.py | 665 | 核心引擎，Pipeline 编排 |
| cli/commands.py | 610 | CLI 模式执行逻辑 |
| core/prompt_builder.py | 581 | Prompt 组装 |
| integration/feishu.py | 498 | 飞书 Wiki API |
| batch/auto_pipeline.py | 486 | 无人值守流水线 |
| sources/asr.py | 461 | FunASR ASR |
| intelligence/synthesis.py | 408 | 知识合成 |
| sources/podcast.py | 393 | Podcast RSS |
| engine/stages/generate.py | 359 | 质量反馈循环 |
| sources/rss_parser.py | 350 | RSS 解析 |

### 健康状态
- **测试**: 425/425 passed ✅（18 个测试文件）
- **编译**: compileall 0 error
- **零残留**: sys.path.insert=0, _read_file=0, _write_file=0, from scripts.=0
- **版本**: v5.1.0

**Why:** 新会话启动时的项目基线参考
**How to apply:** 每次大改动后更新行数表和版本号；架构约定不可违反

[[noteforge-v5.1-cleanup-2026-07-09]] [[noteforge-roadmap]]
