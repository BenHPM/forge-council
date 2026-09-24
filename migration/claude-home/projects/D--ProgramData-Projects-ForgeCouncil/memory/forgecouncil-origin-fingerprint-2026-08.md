---
name: forgecouncil-origin-fingerprint-2026-08
description: 项目指纹从路径改为git remote origin；旧路径式marker原地重打而非重定向，防止数据碎片化；BalloonStamp数据误隔离已合并
metadata: 
  node_type: memory
  type: project
  originSessionId: 1c16171a-35cf-4336-82cc-02cf216088a8
  modified: 2026-08-12T10:17:45.496Z
---

ForgeCouncil 的项目隔离 fingerprint 原本基于**本地文件路径**，同一项目换目录/克隆/大小写/斜杠都会产生不同指纹 → 被误判为"同名不同项目"→ 重定向到 `<name>-<hash>` 目录，专家校准数据被拆成两份。

**实证（2026-08-12）**：BalloonStamp 评审写入 `balloonstamp-ca7734f9/`，历史数据在 `balloonstamp/`（git remote 相同，指纹因历史原因不同）。拆分后 `calibrate_all_uncalibrated` 用 `resolve_data_dir(project_name='balloonstamp')` 只在 `balloonstamp/` 找 store，`517f74e70f4e` 的 5 条未校准经验被**静默跳过**。

**修复（commit 4ccac88）**：
- `_canonical_origin()` 指纹改基于 `git remote get-url origin`（稳定），无 remote 时回退 `normcase(路径)`；`.project-marker` 新增 `origin=` 行记录真值。
- 碰撞判定**以 origin 为准**：origin 不同才是真碰撞 → hash 目录；仅指纹不同（legacy 路径式 marker，无 origin 行）→ `_write_marker` 原地重打 fingerprint + 补写 origin，**不重定向**。这是关键：scheme 切换若按指纹差重定向，会把所有存量项目全部碎片化。
- 陷阱：origin 判断要先于 fingerprint 判断（`stored_origin is not None and str(stored_origin) != str(origin)`）；`_write_marker` 的 re-key 条件是「fingerprint 存在但值不同」即替换（不要求 origin 缺失），否则先补 origin 后留旧指纹，下一轮又误判碰撞。
- 已手工合并 `517f74e70f4e` → `balloonstamp/`（store load+save round-trip 幂等），重打 marker 为 remote 指纹 `9a16fe51`，删除孤儿 `balloonstamp-ca7734f9/`、空 `forge-council-54d94578/` 和 test 污染目录。
- CLI `forge-council project` docstring 同步更新（origin = git remote，非路径）。

**注意**：tests 用真实 `~/.forge-council/projects/` 的（如 `test_default_db_path`）会持续产生 `test-proj/` 等污染目录，每次清理后重跑会再生——无害但别误当真实项目。相关：[[forgecouncil-relative-data-dir-2026-08]] [[forgecouncil-context-isolation-2026-07]]
