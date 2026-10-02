---
name: forgecouncil-migration-payload-2026-09
description: migration/ 载荷已推入私有仓库；427 个 pytest 泄漏会话与 .md.tmp 残留已于 2026-09-28 清掉
metadata: 
  node_type: memory
  type: project
  originSessionId: 9d1d3dce-85ca-4191-be17-8301631bf6b7
  modified: 2026-10-02T09:38:40.326Z
---

2026-09-24 把 `~/.forge-council/` + `~/.claude` 非仓库部分打包进本仓库 `migration/` 并推送（commit `3e42263`，
cf1d500→3e42263，1742 文件 / 23.7MB）。`scripts/pack-migration.ps1` 负责打包，`migration/README.md` 是还原说明。

**当时随载荷推入过的污染（2026-09-28 重新打包后已核实清掉）**：
- `forge-council` 项目 `sessions/` 有 **427 个 pytest 泄漏会话**（`*_test_*.md`，集中在 2026-07-10/13/14/15/29），
  真实评审会话仅 5 场。这与 [[forgecouncil-data-cleanup-2026-09]] 记录的"374 pytest 泄漏已删"矛盾——
  当时清的是仓库和 quant，`forge-council` 自己的实时数据目录没清。
- `quant` 4 个、`hos-ralph` 2 个 `.md.tmp` 原子写残留文件（store 写 `.md.tmp` 后 rename 的中间产物），
  导致 MANIFEST 的 "sessions/ N md" 比真实 `.md` 数虚高。

**已清理的部分**（2026-09-28 重新打包后核对）：`forge-council` 的 427 个 pytest 泄漏会话与
`quant`/`hos-ralph` 的 `.md.tmp` 残留**都已清掉**——现在源目录与载荷两侧一致，`MANIFEST.txt`
基线是 `forge-council 5 md / quant 11 md / 其余 1-6 md`，`.md.tmp` 为 0（已用 `find` 复核）。
所以这条污染不用再清，看到旧记录不要重复动手。载荷**未清理、待重打**的是"范围"问题，
见 [[forgecouncil-payload-scope-2026-10]]。

**Why:** 这是唯一不可再生数据（83 条已校准 L1 经验 + L3 `role_overrides.yaml`）的迁移副本，
载荷里混着噪声会误导新机上的"会话底册"判断。

**How to apply:** 清理时同时清 `~/.forge-council` 源和 `migration/` 载荷两侧，并复核
`docs/data-hygiene.md` 是否要补一条"实时数据目录也要清 pytest 泄漏"。相关：[[migration-secret-handling-policy]]
