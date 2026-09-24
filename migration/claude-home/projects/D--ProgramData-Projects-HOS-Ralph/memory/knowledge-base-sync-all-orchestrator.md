---
name: knowledge-base-sync-all-orchestrator
description: tools/doc-sync/sync-all.js 编排器：串联 requirement-sync → sync → repo-sync → build-index → build-recipes
metadata: 
  node_type: memory
  type: project
  originSessionId: 4d542075-20ea-40f0-ae11-068d3efa585d
  modified: 2026-09-14T14:48:09.751Z
---

# 知识库同步编排器

`tools/doc-sync/sync-all.js` 是全量同步的单一入口，串联各独立同步脚本。

## 执行顺序
1. requirement-sync.js — 检测 docs/ 需求变更（可选）
2. sync.js — Playwright 抓取官方文档（**默认关闭，--with-docs-crawl 才启用**；2026-09-14 裁定官方文档正文以 devecocli docs.zip 为主源，见 [[deveco-cli-integration-eval-2026-09]]）
3. repo-sync.js — GitCode code-samples 同步（可选，--quick 跳过；**--sync 补缺 + --update 拉新两轮**，2026-09-14 修掉此前无参 no-op）
4. build-index.js — 构建搜索索引（必选）
5. build-recipes.js — 生成组件配方（可选，--skip-recipes 跳过）

## 用法
```bash
node tools/doc-sync/sync-all.js              # 全量同步（不含官网爬取）
node tools/doc-sync/sync-all.js --with-docs-crawl  # 附带 Playwright 官网爬取
node tools/doc-sync/sync-all.js --quick      # 跳过 repo-sync + build-recipes
node tools/doc-sync/sync-all.js --dry-run    # 仅列出阶段
```

## 与 [[loop-engineering-framework]] 的关系
知识库是循环工程框架的"知识注入"层。
