---
name: hallucinated-api-judgment-lesson
description: 2026-07-05 臆断 API 不支持的严重教训 — 不查证就下结论导致错误技术方向
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 3acf6b74-9e1f-470a-8958-0ccc6f3cfb6e
  modified: 2026-09-17T03:52:33.503Z
---

# 臆断 API 不支持的严重教训

**日期**: 2026-07-05
**场景**: 审查 TabBar 毛玻璃效果时，声称「API 23 模拟器不支持 barBackgroundBlurStyle，静默回退为纯色」
**实际**: 完全没有依据。知识库中 PureTabsExt 官方示例明确展示了该 API 的正确用法，API 23 完全支持

## 错误模式：不查证就编造"合理"解释

当不确定一个 API 是否支持时，我倾向于：
1. 凭模糊印象编造一个"合理"的解释
2. 把猜测当成事实输出
3. 基于错误前提给出"降级方案"建议
4. 导致用户做出错误的技术决策

## 为什么严重

| 维度 | 影响 |
|------|------|
| 技术方向 | 写一堆不必要的降级代码，增加维护负担 |
| 信任链 | 错误判断 → 错误决策 → 错误实现 |
| 不可逆性 | 降级代码一旦写进去，后续很难判断是"必要兼容"还是"基于错误判断的冗余" |
| 延误 | 把问题归因到"模拟器不支持"，就不再查真正原因，问题永远修不好 |

## 根因

这不是偶发错误，而是系统性模式——与 [[visual-review-model-bias]] 中的 77% 误判率同源：**自信地给出错误判断，而非承认不确定并查证**。

## How to apply

### 硬性规则：涉及 API 能力/版本判断时

1. **必须查证** — 先查 knowledge-base/，再查官方文档，禁止凭印象下结论
2. **标注置信度** — 如果查不到明确文档，必须说"我不确定"，给出置信度，而非假装确定
3. **禁止编造降级方案** — 在确认 API 确实不支持之前，不允许建议"兼容性降级"
4. **知识库优先** — 项目 knowledge-base/harmonyos/ 包含官方 code-samples 和 recipes，这是第一信息源

### 涉及 HarmonyOS API 的判断流程

```
需要判断 API 是否支持？
  → ① SDK 离线索引（首选，最快）：node "<框架根>/tools/sdk-api-index/query.js" <符号>
  → ② devecocli docs：devecocli docs search "关键词" / docs read <documentId>
  → ③ 知识库语义搜索：node "<框架根>/tools/doc-sync/knowledge-search.js" --query "..."
  → ④ SDK d.ts grep（最后手段）：直接 grep <SDK>/openharmony/ets/ 声明文件
  → 四层都没命中 → 明确说"我无法确认"，给出可能的信息源，让用户决定
  → 绝对不编造结论
```

⚠️ **不要自行 WebFetch 抓官网**（本文原写「搜官方文档 (WebFetch developer.huawei.com)」，
与项目 CLAUDE.md 的「需要外部资料：让用户贴内容，不自行 WebFetch 抓取」冲突）。
上面 ①~④ 是当前生效的 fallback 链，写在框架 `templates/new-app/CLAUDE.md.template` 的
「外部参考处理」节——以那份为准。

## 相关记忆

- [[visual-review-model-bias]] — 同源的"自信误判"模式
- [[execution-discipline-visual-model]] — 发现能力不匹配时暂停，不盲目重试
- [[tab-navigation-visual-model-lesson]] — TabBar 相关的经验教训
