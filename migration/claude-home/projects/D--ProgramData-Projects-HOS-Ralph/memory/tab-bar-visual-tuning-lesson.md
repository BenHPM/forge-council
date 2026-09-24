---
name: tab-bar-visual-tuning-lesson
description: Tab 栏透视问题8次迭代根因 + barFloatingStyle参数速查 + 调参纪律
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 883b70bf-8ab0-4466-94cf-c87b11ec21c9
  modified: 2026-07-19T12:06:19.293Z
---

## 教训：Tab 栏透视问题 8 次迭代才做对

**问题**：HdsTabs 的 Tab 栏底层内容透视上来，反复调参调不好。

**根因链**：
1. **C13 规则错误** — 要求 expandSafeArea TOP，反而让内容侵入状态栏
2. **知识库有碎片无合成** — materialLevel/barOpacity/barBackgroundColor 的配合关系分散在不同代码样本中，没有文档说"只设 barOpacity 不够，必须同时设 barBackgroundColor"
3. **没有先查后改纪律** — 凭猜测调参数（EXQUISITE→ADAPTIVE, 0.95→1.0），不去知识库查官方示例

**正确解法**（来自 GeneralHomepage 官方示例）：
- `materialLevel: ADAPTIVE`（不是 EXQUISITE）— 模糊更强，不透视
- `barOpacity: 1.0`（不是 0.95）— 整体不透明
- `barBackgroundColor: 半透明色`（如 `#E6F5F0E8` 90%不透明）— 配合 barOpacity 控制毛玻璃透出程度
- 三者必须配合使用，只设其中一两个不够

**Why**: 知识库有所有信息但没有因果链，我遇到问题时不会搜索"Tab栏透视"（没有这个关键词），只会凭猜测调参

**How to apply**:
- 遇到视觉效果问题 → 先查 [[troubleshooting-ui-layout]] 中的参数速查表
- 调参前先查知识库官方示例 → C17 已强化
- troubleshooting 已新增症状1.5（透视排查路径）+ barFloatingStyle 参数速查表 + 关键因果链

**迭代次数对比**：如果第2次迭代时就查了官方示例 → 2次就够；凭猜测调参 → 8次
