---
name: safe-area-anti-pattern-lesson
description: expandSafeArea + setWindowLayoutFullScreen 矛盾组合的教训和工具链改进
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 883b70bf-8ab0-4466-94cf-c87b11ec21c9
---

## 教训：expandSafeArea 语义误用 + 跨文件因果链断裂

**问题**：V5 多次迭代无法修复"内容跑到状态栏下"，照着 V2 学一次就改好。

**根因**：
1. `expandSafeArea` 语义是"主动侵入安全区"，不是"处理安全区"——凭字面理解用反了
2. `setWindowLayoutFullScreen(true)` 在 EntryAbility.ets 里，和 UI 文件不在一处——跨文件因果链断裂
3. C13 规则本身是错的——要求 expandSafeArea TOP 反而让内容侵入状态栏
4. 知识库有碎片无合成——7+ 样本提到 setWindowLayoutFullScreen，9+ 提到 expandSafeArea，但无文档说明两者交互

**正确做法**（V2 验证）：
- 不调 `setWindowLayoutFullScreen(true)` → 系统自动避让状态栏
- 用 `HdsTabs` + `barFloatingStyle` → 系统级毛玻璃 + gradientMask
- `barOverlap(true)` + 底部 padding 100vp → 内容延伸到 Tab 栏后但不被遮挡

**Why**: AI 的认知短板——不查证就用 API、不质疑自己写的规则、跨文件因果链断裂、知识库是"菜谱"不是"手册"

**How to apply**:
- 遇到 UI 布局异常 → 先查 [[troubleshooting-ui-layout]] 诊断路径
- check-engine STRUCT-G001/G002 自动检测跨文件矛盾
- C13 已修正：非全屏模式不加 expandSafeArea TOP
- C16/C17 新增：barOverlap 需底部 padding + 异常先查 troubleshooting

**工具链改进**（已实施）：
1. `knowledge-base/harmonyos/troubleshooting/ui-layout.md` — 诊断路径文档
2. `checkSafeAreaConflicts()` — 跨文件全局检查（STRUCT-G001/G002）
3. C13 规则修正 + C16/C17 新增
4. STRUCT-010 fixHint 更新
5. uitest-dump 新增3条运行时布局合规检测：
   - LAYOUT-009: 内容侵入状态栏（bounds 坐标检测）
   - LAYOUT-010: Tab 栏缺少悬浮效果（内容区底部 vs TabBar 顶部）
   - LAYOUT-011: Tab 页面内容被 Tab 栏遮挡（最后内容项 vs TabBar 区域）
6. concern-registry 新增3个关注点映射（safe-area-content-overlap, tabbar-float-effect, tabbar-content-occlusion）

**核心思路**：把布局合规检测从"视觉模型看图猜"转向"uitest-dump 结构化分析"——bounds 坐标是精确的，视觉模型是不可靠的
