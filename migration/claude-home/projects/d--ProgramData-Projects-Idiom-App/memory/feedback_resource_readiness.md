---
name: feedback_resource_readiness
description: "设计素材和数据文件必须从docs同步到应用目录，凭\"文件已存在\"就跳过是最常见的错误"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 5fac2e02-97cc-4815-a3c2-6bc3de57c0c7
---

`docs/assets/` 和 `docs/data/` 是唯一真相源，`resources/base/media/` 和 `rawfile/` 中的文件必须与之一致。

**Why:** 三个独立事故证明同一模式：
- SVG 图标在 `docs/assets/` 准备好了，但 FloatingTabBar 用了 emoji
- rawfile 中的 `categories.json` 是 2.5K 的简化版，设计文档中的完整数据（5.2K，含 count 和正确分类名）未被同步
- `morning_idiom.db` 从未同步，应用使用空数据库运行，练习无题目、分类显示异常

**How to apply:**
1. `docs/assets/` 是设计素材的唯一真相源 → 同步到 `AppScope/resources/base/media/`
2. `docs/data/` 是数据文件的唯一真相源 → 同步到 `entry/src/main/resources/rawfile/`
3. 同名文件必须 MD5 校验内容，不能凭"文件已存在"就跳过替换
4. `string.json` 中的占位符值（"label"、"description"、"IdiomApp"）必须更新为真实产品名
5. 验收标准：目标目录文件数 = 源目录文件数，且内容 MD5 一致
