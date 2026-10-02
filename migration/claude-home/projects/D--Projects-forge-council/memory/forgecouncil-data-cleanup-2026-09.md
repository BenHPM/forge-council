---
name: forgecouncil-data-cleanup-2026-09
description: 2026-09-09全量数据清理：374 pytest泄漏+调试残留+渲染测试删除；真实数据底册6项目37会话103经验；测试话题过滤器需中英双语
metadata: 
  node_type: memory
  type: project
  originSessionId: 01c29169-ddfb-42cf-b6b7-5232353408f8
  modified: 2026-09-09T11:28:48.737Z
---

2026-09-09 数据清理（接 [[forgecouncil-growth-loop-2026-09]]，conftest 隔离修复之后）。

**清理前**：forge-council 库 380 会话（374 为 pytest 泄漏的 test 假数据）+ 5 个垃圾项目目录（documents/explicit-name/test-proj/test-project/test-store）。清理中又发现两类被英式过滤器（`topic in ('test','save test','test topic') or like 'test%'`）漏掉的测试数据：
1. 中文测试话题（'测试话题'、'测试话题 │ box-drawing'）— forge-council 1 条 0 轮空壳 + hos-ralph 3 条 GBK 修复期渲染测试；
2. quant 2026-08-13 CLI regression 调试日残留 19 条：15 个 rounds=0 崩溃空壳（同一'交易方式勘探'话题反复重试）+ 4 个连通性测试（'请用一句话说明你是哪个模型'）。

**清理后真实底册**（`~/.forge-council/projects/`，去重后）：balloonstamp 2 会话 / cc-connect 1 / forge-council 5 / hos-ralph 6 / noteforge 3 / quant 11（D5×2、AI产业趋势×4、勘探×6 已按"综合>轮数>元评审>经验"评分去重，quant 20→11）。growth DB **83 经验全 calibrated，0 孤儿**（by project: quant 34 / hos-ralph 15 / noteforge 12 / forge-council 10 / balloonstamp 8 / cc-connect 4）。守则与底册已沉淀至仓库 `docs/data-hygiene.md`（commit 6c57302），本会话全部 7 commits 已推送 GitHub（4ccac88..6c57302）。

**Why**: min-sessions 门槛、L2/L3 聚合、usage 审计的可信度都取决于底册真实；测试话题过滤必须中英双语（`测试/冒烟/smoke/marker-check`），且 rounds=0 空壳不算数据。

**How to apply**: 备份在 `%TEMP%/{forge-council,hos-ralph,quant,forge-council-db-backup2,quant-db-backup3}-*-20260909.db`，确认无误后可删。下次审计直接对照 `docs/data-hygiene.md` 的基线快照与 R1–R6 守则；growth DB 若再出现 test 会话 id 的经验即说明又有人绕过 conftest 隔离。
