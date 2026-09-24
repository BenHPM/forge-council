---
name: external-doc-workflow
description: 遇到官方文档/外部资料时，直接让用户贴内容，不要自己尝试抓取或猜测
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 5356554b-f557-43ab-b1dd-aae3aa9e504a
---

遇到需要参考外部官方文档（如华为开发者文档）时，直接要求用户复制粘贴文档内容，不要尝试 WebFetch 抓取或通过 Skill 搜索间接获取。

**Why:** WebFetch 经常被域名限制拦截（如 developer.huawei.com），Skill 数据库也不一定覆盖特定组件的设计规范。绕路尝试会浪费大量时间，最终实现效果还是不准确。

**How to apply:**
1. 用户提到某个官方文档链接 → 第一反应是"请把文档内容贴给我"
2. 如果用户贴了截图 → 直接读取图片内容
3. 如果用户贴了文字 → 直接基于文字实现
4. 不要先尝试 WebFetch → 再尝试 Skill 搜索 → 再猜着写
