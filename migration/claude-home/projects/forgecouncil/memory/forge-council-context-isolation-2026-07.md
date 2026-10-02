---
name: forge-council-context-isolation-2026-07
description: "--project glob穿透问题修复：自动排除机制（无.forgeignore），嵌套项目检测"
metadata: 
  node_type: memory
  type: project
  originSessionId: ff376b74-1a26-4dc7-9716-f11f0bbe0919
  modified: 2026-07-29T10:32:18.962Z
---

## 问题

Quant 项目使用 `--project .` 时，`**` 递归 glob 穿透了 FinRL/、qlib/、vendor/tdx-api/ 等子目录，
将 33MB 文档注入上下文，导致 DataAnalyst 偏离 + 超时。Topic 长达 20KB。

**根因**：`_CONTEXT_EXCLUDE_DIRS` 仅排除 node_modules/__pycache__/.git 等，缺少 vendor/_archive/third_party。
`**/docs/**/*.md` 等 glob 模式不受目录边界限制，会扫描整个项目树。

## 设计原则

**ForgeCouncil 作为服务方，自己解决自己的问题，不转嫁成本给调用方。**

初始方案是 `.forgeignore`（类似 .gitignore），但被否决：
- `.gitignore` 是 git 自身的配置，git 就是项目的一部分
- `.forgeignore` 是外部工具的配置，强行在项目里植入自己的文件
- 这和之前批评的"数据按项目隔离但经验应该跨项目"是同类设计错误

## 修复（4层自动排除，无需用户配置）

1. **扩展默认排除**：vendor/, _archive/, third_party/, deprecated/, legacy/, output/ 等 30+ 目录名
2. **--exclude CLI**：逗号分隔目录名，如 `--exclude FinRL,vendor/_archive`（高级逃生通道）
3. **Git 子模块**：自动解析 .gitmodules（项目已有文件，不是我们植入的）
4. **嵌套项目检测**：子目录含 `.git/` 或 `pyproject.toml` → 独立项目 → 排除

**目录结构标注**：vendor/ [vendor]、_archive/ [archived]、submodule [submodule] — 专家可见但内容不注入

**错误反馈**：讨论失败时输出可操作指引（上下文过大→建议 --exclude，API 问题→检查代理），
引导用户回到调用方项目迭代，而非在 ForgeCouncil 内讨论确认。

**Why:** 之前用户在 Quant 项目调用 ForgeCouncil 出错后，需要在 Quant 项目侧分析问题再反馈，
没有从服务端直接引导回项目的机制。[[forge-council-design-review-2026-07]]

**关键教训**：外部工具不应在调用方项目中植入自己的配置文件。工具应通过智能检测
解决自身问题，而非要求调用方适配。
