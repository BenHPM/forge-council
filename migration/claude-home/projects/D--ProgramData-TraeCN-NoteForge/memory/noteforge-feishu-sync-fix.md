---
name: noteforge-feishu-sync-fix
description: 飞书同步兼容性修复 - quote/list/code block 转为普通文本
metadata:
  type: project
---

## 问题背景
飞书文档 API 对某些 block_type 支持不完善，导致同步失败。

## 发现的问题 block types

### 1. Quote Container (block_type: 14)
- **问题**：是容器类型，不能直接包含文本
- **错误码**：1770001 invalid param
- **修复**：转换为普通文本，前缀 `> `

### 2. Bullet List (block_type: 13)
- **问题**：API 不支持直接创建
- **错误码**：1770001 invalid param
- **修复**：转换为普通文本，前缀 `• `

### 3. Ordered List (block_type: 12)
- **问题**：API 不支持直接创建
- **错误码**：1770001 invalid param
- **修复**：转换为普通文本，保留原始编号

### 4. Code Block (block_type: 23)
- **问题**：API 不支持直接创建
- **错误码**：1770001 invalid param
- **修复**：转换为普通文本，用 ` ``` ` 包裹

## 修复方案
在 `feishu_client.py` 的 `md_to_blocks()` 函数中，将这 4 种 block type 全部转换为普通文本 (block_type: 2)。

## 修复时间
2026-06-16

## 同步结果
- **修复前**：17/22 成功 (77%)
- **修复后**：22/22 成功 (100%)
- **失败文件**：Rick Astley、知识体系、第06/07/15集（全部已修复）

## 相关文件
- `video-to-text/scripts/feishu_client.py` - 主要修复文件
- `scripts/feishu_sync.py` - 同步脚本（未修改）

**Why:** 飞书文档 API 兼容性限制，需要降级处理复杂 block types
**How to apply:** 如果未来飞书 API 更新支持这些 block types，可以恢复原始实现
