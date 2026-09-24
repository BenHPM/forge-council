---
name: deveco-cli-integration-eval-2026-09
description: "官方 deveco-cli 评估：docs.zip 全文档随包（KB 爬取层可削减）、deveco-mcp=ArkTS LSP、check compat/signature 可补短板；KB 沉浸光感疏漏复盘（实弹#33 已补，评分截断仍是机制性风险）"
metadata: 
  node_type: memory
  type: project
  originSessionId: 74052338-965a-4fa4-b078-64602b361ccf
  modified: 2026-09-14T15:15:59.962Z
---

2026-09-14 用户两问的结论：①沉浸光感仓库是否提前整合进 KB；②官方 deveco-cli（gitcode.com/openharmony-sig/deveco-cli）能否与 HOS-Ralph 有机结合。

## 一、KB 沉浸光感疏漏复盘（第一问答案）

- **没有提前整合**。提供沉浸光感官方配方的仓 = HarmonyOS_Samples/Spatialization，2026-06-18 同步时评分第 16（48 分）仍被 `--sync` top-50 截断漏掉；09-12 用户指出 Tab 栏光感未达官方案例才发现（实弹 #33）。
- **现状（09-14 同步后已两层覆盖）**：raw=`code-samples/Spatialization/`（官方样例全文）+ distilled=`version-notes/immersive-light-hds-material.md`（结论/API 契约/官方模板逐字摘录）+ 防线=`anti-patterns/AP-001/AP-002`。
- **残余机制性风险已闭环**（2026-09-14，commit 03fa270）：repo-sync 新增 selectRecent 增量口径——近 60 天有更新的 ArkTS 仓无条件并入 --sync（cap 40，--recent-days 可调），新发布低 star 仓不再依赖评分滞后先验；白名单保留为已知重点仓的事后点名。三层口径 = 评分 top-N + 白名单 + 近期增量，test 8/8。
- **KB 官方文档抓取层实测很弱**：09-14 重跑 Playwright sync.js，guides/best-practices 大量"content too short or empty"（SPA 渲染失败），30 页只成功 10 页。这一层从来就没健壮过。

## 二、deveco-cli 评估（第二问答案）

- 官方一等公民项目（华为版权头，repo 当天还在合并；npm @deveco/deveco-cli latest 1.3.2 于 2026-09-04 发布）。本机原装 1.0.0 严重落后，09-14 升级 1.3.2。
- **docs.zip 随 npm 包发行**（SQLite FTS 索引）：guides/API 参考/best-practices/**FAQ**/版本说明/**roadmap 变更预告** 六目录全文。时效=npm 发版节奏（天级），`devecocli update` 一条命令。实测 1.0.0 的包就含完整沉浸光感文档（最佳实践 bpta-spatiality-immersive + 开发指南 ui-design-hds-component-material + HdsTabs API + 6.1.0 API diff）——**KB 漏掉的内容 CLI docs 全有**。
- **结论：文档检索层应转向 CLI docs**，KB 的 Playwright 官网爬取可降级/退役大部分章节；KB 保留 CLI 没有的：code-samples 样例仓代码、蒸馏层（recipes/anti-patterns）、索引。
- **deveco-mcp**（`devecocli init --mcp --agent claude-code`，原生支持 claude-code 格式）= ArkTS LSP 工具：hover/definition/references/diagnostics/check/restart——循环内快诊断，免全量 hvigor 编译。
- **其他可结合点**：`check compat`（两 SDK 版本 API diff 扫描——喂给 ARCH-DECISIONS 失效条件复核正合适）；`signature generate`（调试签名自动化，init 缺失环节）；`check lint`（codelinter 官方 linter，与 check-engine 互补）；`ui layout/click/swipe`（与 ui-tour hdc.js 重叠，不必重写，可作备选执行器）。
- **SKILL.md 随包**：官方为 AI agent 写的命令手册（Sandbox Rule 标注），可做 prompt-builder 注入素材。

## 三、发现并已修/待修的框架缺口

1. ~~sync-all.js 编排器 repo-sync 阶段 no-op~~ **已修**（2026-09-14，框架 commit 1d7ac61）：argsList 多轮调用（--sync 补缺 → --update 拉新），repo-sync 超时 5→20 分钟。
2. ~~repo-sync update 失败无取证~~ **已修**（同 commit）：error 字段落 manifest，超时 30s→120s。
3. manifest 机制（#33 建）09-14 首跑落账成功，机制已验证。

## 四、结合落地（2026-09-14 用户批准，已全部完成）

- **爬虫降级**（用户裁定：最低效环节放低优先级）：sync-all.js 的 Playwright sync 阶段默认关闭，`--with-docs-crawl` 按需开启；官方文档正文以 devecocli docs 为主源（框架 commit fd93ae1，doc-sync README 重写含裁定表）。
- **fallback chain 重排**（模板 + Idiom-V6 CLAUDE.md）：SDK 索引 → devecocli docs → 知识库搜索 → d.ts grep。
- **deveco-mcp 项目级接入**：HOS-Ralph + Idiom-V6 各落 `.mcp.json`（`devecocli serve mcp` stdio）；冒烟验证 initialize OK + 工具面 `check`（ArkTS 诊断）+ `restart`。真实 LSP 诊断待会话内实弹。
- **SDK 升级流程（强制）**写入两份 CLAUDE.md：check compat 扫 API diff → 对照 ARCH-DECISIONS 失效条件复核 → 回归三件套。**环境前置**：check compat 需 Command Line Tools ≥26.0.0.810（本机 Studio 6.1.1.300 不含，用到时先装 CLT）。
- devecocli 已升 1.3.2（1.3.3 未发版，`check arkts` 在 HEAD 未上 npm）。

**Why**: 用户明确要评估"CLI 文档无延迟的话 KB 更新负担能否减少"——答案是能，且 KB 爬取层本就弱。
**How to apply**: 后续会话查官方文档优先 `devecocli docs search`；KB 全量同步跑 `node sync-all.js`（不再默认爬官网）。相关：[[hos-ralph-toolchain]]、[[knowledge-base-sync-all-orchestrator]]、[[regression-tour-instrument-gaps]]。
