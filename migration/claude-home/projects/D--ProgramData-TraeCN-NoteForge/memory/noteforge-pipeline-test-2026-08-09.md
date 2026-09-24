---
name: noteforge-pipeline-test-2026-08-09
description: 2026-08-09 廖恒访谈全流程测试发现的 4 个效率/质量问题 + P0-P3 修复结论
metadata: 
  node_type: memory
  type: project
  originSessionId: b72c3f62-7ac3-4d62-bcb7-2b172e3701df
  modified: 2026-08-09T13:24:17.204Z
---

2026-08-09 用 B站 5h 访谈（BV1nB3u6tERu，廖恒/昇腾芯片）实测 NoteForge 全流程，发现 4 个问题，现已全部修复（P0-P3）：

1. **ASR 变慢（P1，已修复）**：CPU-only 4h37m 音频 ~115 分钟（RTF 0.35）vs 历史 20 分钟（RTF 0.09）。根因：`paraformer-zh` 短名解析到更大的 `speech_seaco_paraformer_large`。asr.py 现 pin 到标准 `iic/speech_paraformer-large_asr_nat-zh-cn-16k-common-vocab8404-pytorch`，并新增 ffmpeg 分段 + `.progress.json` 断点续传。

2. **末块截断无重试（P0，已修复）**：72k 字分 2 块，块 2 触顶 8192 被截断，LLM 元思考泄漏进笔记尾部。generate.py 去掉末块不重试条件，新增 `_was_truncated()`（stop_reason=max_tokens）检测，截断时用 max_tokens=16384 重试。

3. **R11 缺同义词感知（P2，已修复）**：笔记"妻子" vs 原文"夫人太太"被判张冠李戴。names.py 新增 `SYNONYM_GROUPS`（妻子=夫人=太太=老婆=爱人 等 7 组）+ `synonym_match_name()`，同义改写降为 medium、非张冠李戴；真名缺失仍判 major。

4. **Prompt Caching 未生效（P3，根因+修复）**：根因已确认 —— **cc-switch 代理把 `claude-sonnet-4-20250514` 请求实际路由到 `deepseek-v4-flash`（opencode.ai）**，该后端不识别 Anthropic 的 `cache_control: ephemeral` 指令，只做自动前缀缓存（LRU，且与共享代理的所有流量竞争）。真实运行 3 次调用全 miss（114s 间隔 + LRU 驱逐）。`cached_tokens=0` 是诚实结果。附带发现：token_manager 按 claude-sonnet 价（$3/$15 per M）计费，实际是 deepseek（约 $0.27/$0.80），成本被高估 ~10 倍。
   **修复**：llm_providers 检测实际服务模型（`_served_model`）+ 缓存有效性（≥2 轮无 cache 字段发警告）；token_manager 按 `served_model` 定价（新增 deepseek 族条目）；TokenUsage 增加 `served_model` 字段持久化；CLAUDE.md 修正缓存声明。

**Why**: 真实长视频测试暴露了短测试覆盖不到的边界（长音频 ASR 退化、分块末块截断、同义词误报、代理模型替换）。
**How to apply**: 
- 如需真正启用 Anthropic Prompt Caching，需让 cc-switch 直连 Anthropic 或用真实 `ANTHROPIC_API_KEY`（当前未设置，无直连降级可能）。
- 成本报告现在按实际服务模型计价，$0.43 的实际成本约 $0.05。
- 飞书同步问题待查（任务 #5/#6）。见 [[noteforge-feishu-sync-fix]] [[noteforge-project]]。
