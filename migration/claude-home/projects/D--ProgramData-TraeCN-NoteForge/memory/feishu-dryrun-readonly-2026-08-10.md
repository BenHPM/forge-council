---
name: feishu-dryrun-readonly-2026-08-10
description: 2026-08-10 飞书 --dry-run 预览失真修复——dry-run 全部 mock 的预览不可信，readonly 模式（GET 真实放行+写 mock）才准确
metadata: 
  node_type: memory
  type: feedback
  originSessionId: b72c3f62-7ac3-4d62-bcb7-2b172e3701df
  modified: 2026-08-10T10:13:43.870Z
---

2026-08-10 实测：飞书 `--dry-run` 预览笼统报"新增 186"，真实同步仅缺 4 篇（AI 域 4-7 号笔记），完全失真。

**Why**: dry-run 设计成"零 API 调用"（`_api` 全 mock + 强制 `existing=None` + 不构建 child index）→ 每篇笔记都判定"新增"。预览的意义是让人信任"同步会做什么"，mock 一切等于没预览，还可能误导用户以为 wiki 结构有问题。

**How to apply**:
- 预览类命令（`--dry-run`）应拆成两个开关：`dry_run`（禁止副作用）+ `readonly`（只读操作真实放行）。
  - readonly=True：GET 真实执行（只读安全），POST/PATCH/DELETE 仍 mock → 预览准确反映差异且零副作用。
  - 纯 `dry_run=True, readonly=False`：全 mock（单测契约）。
- FeishuClient 构造 `dry_run=dry_run, readonly=dry_run`；同步流程**恒构建 child index + 恒查 existing**（移除 `if not dry_run else None` 门）。
- 伪 token（readonly 下分类不存在时 `dry-run-new-xxx`）会 list 失败 → `_build_child_index` 必须 try/except 降级空索引（该分类显示"将新增"，符合真实行为）。
- 修复后验证闭环：预览 4 新增/189 跳过 == 真实同步 4 同步/189 跳过/0 错误，wiki 补齐 AI 域 8 篇。
- 相关：[[feishu-sync-slow-hang-2026-08-09]] [[feishu-list-pagination-fix-2026-08]] [[feishu-category-fix-2026-08]] [[noteforge-feishu-sync-fix]]
