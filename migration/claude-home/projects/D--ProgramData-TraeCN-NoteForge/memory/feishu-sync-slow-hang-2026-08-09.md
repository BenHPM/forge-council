---
name: feishu-sync-slow-hang-2026-08-09
description: "飞书同步\"卡住\"真因+已修复：清理阶段递归 list ~880 次 API + 主循环每篇 find；已用 has_child 字段+预建索引降至 ~16 次，并加预检+token 有效期提醒"
metadata: 
  node_type: memory
  type: project
  originSessionId: b72c3f62-7ac3-4d62-bcb7-2b172e3701df
  modified: 2026-08-10T00:58:51.827Z
---

2026-08-09 排查"飞书同步不能成功"。结论：**同步其实没坏，是慢 + 输出缓冲导致看似挂起**。已全部修复。

## 实测（修复前）
- token **未过期**：access 到 22:37，refresh 到 08-16，auto-refresh 正常
- `lark-cli api --as user` 经 Python subprocess 调用返回 `ok:true`（注意：bash 里用 `timeout` 包装会触发假 not_configured，是测试假象）
- `--new-only` 全量同步 192 篇：`同步:1 | 跳过:191 | 错误:0`，约 13 分钟完成

## 慢的根因（两处，已修复）
1. **主循环** `find_node_by_title`（feishu.py）每篇笔记调一次 `list_child_nodes` -> 192 次 API 调用
2. **清理阶段** `_collect_all_titles`（feishu_sync.py）递归遍历，对每个节点再调 `list_child_nodes` 判断是否文件夹 -> ~880 次 API 调用（8 分类 × ~110 次）。lark-cli subprocess 每次 ~1.3s + api_interval 0.5s -> 清理阶段 ~5-7 分钟无输出

## 已实现的硬化（P0/P1/P2，19 新测试，1683 全通过）
- **P0.1** `_collect_all_titles` 改用 `has_child` 字段：~880 -> ~16 次 API（~55x）
- **P0.2** `_build_child_index` + `_find_existing_in_index` 预建索引 + 内存多策略匹配：~192 -> ~16 次 API（~10x）。4 策略：精确 title / display_title(带序号) / base(去序号) / clean_title
- **P0.3** stdout 行缓冲 + 清理阶段进度日志（消除"看似挂起"）
- **P1.4** `_preflight`：同步前 `list_child_nodes(root)` 探活，失败按错误类型打印明确指令（`config init` / `auth login` / `doctor`）并退出
- **P1.5** `__main__` 改用 `infra.logging_setup.setup_logging`（写 noteforge.log）
- **P1.6** `_check_token_expiry`：解析 `lark-cli auth status` 的 `refreshExpiresAt`，<2 天提前警告
- **P2.7** `FeishuClient.__init__` 自建 HERMES_HOME 目录（防 doctor 误报）
- **P2.8** `_api` 无 stdin 时 `subprocess.DEVNULL`（防管道阻塞）

## 关键认识
授权"每隔一段时间又失败"是 OAuth 设计（refresh token ~7 天过期），非 bug。
现在系统**提前 2 天提醒**而非等到失败。预期同步时间 13min -> 1-2min。

## 真实验证（2026-08-10，修复后 --new-only 实测）
- `同步:0 | 跳过:192 | 错误:0`（192 篇全部正确命中已存在，无重复创建）
- **清理阶段**（收集 184 个已分类标题，7 分类）：**~17 秒**（修复前 5-7 分钟，~25x）
- `noteforge.log` 正常写入（P1.5 ✅）；预检通过
- 一个 WARNING：`PATCH 重命名失败`（节点需手动处理）——飞书 API 已知限制，非本次修复范围

关联 [[noteforge-pipeline-test-2026-08-09]]、[[feishu-list-pagination-fix-2026-08]]、[[feishu-category-fix-2026-08]]
