---
name: feishu-category-fix-2026-08
description: 飞书分类跨域截胡修复 — exclude 模式 + YAML 重排 + 3 新测试
metadata: 
  node_type: memory
  type: project
  originSessionId: 1808d03a-c69a-4fd6-b319-f711751fe1f6
  modified: 2026-08-02T11:24:45.349Z
---

# 飞书分类跨域截胡修复（2026-08-02）

## 问题
- 量化投资分类的跨集提炼错误包含 `地缘经济-知识体系.md`
- 政经启翟/翟东升文件被 `*经济*`/`*美国*`/`*中国*` 等通用词截胡到错误分类
- 约 98 个文件因 YAML match 模式重叠被误路由

## 根因
`scan_notes()` 使用 fnmatch first-match-wins 策略，YAML 分类中 `*经济*`/`*美国*`/`*中国*` 等通用词放在前面，截胡了更具体的分类。**这是 YAML 配置问题，不是 API/CLI 封装问题。**

## 修复（分两轮提交）

### 第一轮：分类截胡修复
1. **YAML categories 重排**：地缘政治（最具体）→ 短视频 → 地缘经济 → 量化投资 → 国际分析 → 中国政经 → 其他
2. **收窄通用词**：移除 `*经济*`/`*投资*`/`*美国*`/`*冲突*`/`*战争*` 等跨域词
3. **新增 exclude 模式**：每个分类可排除被截胡的文件（如地缘政治 exclude `*导演*`，短视频 exclude `*翟东升*`）
4. **scan_notes() _match_leaf 支持 exclude**：命中 exclude 任一模式时跳过当前分类，留给后续更合适的分类
5. **3 个新测试**：跨域截胡防护、知识体系文件正确归类、通用词被具体标识排除

### 第二轮：同步健壮性修复
1. **逐集笔记创建时带序号**：`_sync_node()` 直接创建 `1. xxx`、`2. xxx` 标题，避免依赖飞书 PATCH 重命名（该 API 对该租户/lark-cli 版本 100% 失败）
2. **查找兼容**：同时匹配无序号、带序号、旧数据标题；序号不匹配时删除旧文档重建
3. **block 写入重试**：`append_blocks()` 对 `resource deleted` / `not found` 增加 3 次指数退避重试
4. **父节点容错**：`find_node_by_title()` 父节点不存在时返回 None 而非抛异常
5. **编码修复**：移除总结中的 ⚠️ emoji，避免 Windows GBK 编码崩溃

## 关键文件
- `config/llm_engine_config.yaml` — categories 段（v2 注释 + exclude 字段）
- `noteforge/integration/feishu_sync.py` — `_match_leaf()` exclude 检查、创建时带序号、UnicodeEncodeError 修复
- `noteforge/integration/feishu.py` — `append_blocks()` 重试、`find_node_by_title()` 容错
- `tests/test_feishu_sync.py` — 3 个跨域截胡测试 + 带序号标题测试

## 执行结果
- 2026-08-02 完成 `--clean --clean-confirm` 全量重建
- 同步 192 篇成功，0 跳过，2 错误（2 篇因 `can_sync()` 内容验证规则跳过：量化投资-知识体系、中国政经某篇）
- 全量测试 1587 passed

## 后续注意
- 量化投资-知识体系和中国政经某篇未通过同步验证（缺少二级标题），需要检查并修正 Markdown 结构后下次同步会自动补上
- 新增领域时，在 categories 中设置 match + exclude 对，确保通用词不截胡更具体的分类；同步前用 dry-run 验证分类结果

## Why: 通用关键词跨域截胡 + PATCH 重命名不可靠是飞书同步的两大核心隐患
## How to apply: 新增领域时配 match+exclude；遇到 resource deleted 类飞书内部延迟时依赖自动重试；序列号现在由创建逻辑保证，不再依赖 PATCH
