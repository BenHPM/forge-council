---
name: feishu-list-pagination-fix-2026-08
description: 飞书同步 list_child_nodes 无翻页导致的重复创建与误报缺失，2026-08-03 修复
metadata: 
  node_type: memory
  type: project
  originSessionId: 59493280-17ed-4cd4-8f6f-1033252698eb
  modified: 2026-08-03T05:25:55.145Z
---

2026-08-03 修复飞书同步分页 bug：`list_child_nodes` 用 `page_size: 50` 且无 page_token 翻页。

**根因**：飞书 wiki API 每页最多 50 个子节点。超 50 篇的分类（如地缘政治 107 篇）：
- `find_node_by_title` 只看到第 1 页 → 51-107 被判"不存在" → 每次同步重复创建
- 验证/全库搜索同样被卡 → 误报"57 篇缺失"（实为在第 2 页）
- `_renumber_category` 只看到第 1 页 → 重复节点清不掉

**次要 bug**：`_renumber_category` 忽略 `_delete_wiki_node` 返回值（86 次删除 27 次静默失败）；且失败节点反而被从重编号序列移除。

**修复**（`noteforge/integration/feishu.py` + `feishu_sync.py`）：
1. `list_child_nodes` 加 page_token 翻页循环（覆盖所有调用者）
2. `_renumber_category` 删除带 3 次重试 + 1s 间隔；只移除确认删除的节点
3. `_sync_node` 查找已有节点加 clean-title 匹配回退（飞书节点可能带错位前缀序号，如 junk 笔记占位导致整体错位）→ 走"删旧建新"路径修正序号
4. **关键顺序**（2026-08-03 二次修复）：`_sync_node` 中 `needs_recreate`（编号不匹配）判断必须在 hash-skip 之前。若 hash 跳过先执行，错号节点内容没变就永远不被修正，编号错位永不收敛。重排后同步自动"删旧建新"逐号修正。

**2026-08-03 最终验证**：全库 191 叶子文档，0 重复 0 缺口 0 junk。量化投资 1-13（此前 slot4 缺口）、中国政经 1-19（此前 33 含重复）、地缘政治 1-107 稳定、AI与大模型跨集提炼恰好 1 篇。每分类跨集提炼=1 篇正确形态。

**关联**：junk 笔记（如 `*上线啦*`）被本地排除但残留在飞书，会造成编号错位 → 每次同步重复创建循环。需显式删除飞书上的 junk 残留节点。见 [[noteforge-feishu-sync-fix]]。
