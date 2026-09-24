---
name: geometry-transition-cover-pitfalls
description: geometryTransition+bindContentCover 一镜到底四个坑——follow 杀点击/id 须窗口期/@Builder 直呼/详情被 cover 盖住（官方 SearchComponent 配方）
metadata: 
  node_type: memory
  type: project
  originSessionId: 74052338-965a-4fa4-b078-64602b361ccf
  modified: 2026-09-15T08:14:35.660Z
---

geometryTransition + bindContentCover 一镜到底（官方样例：KB `code-samples/animation-collection/entry/src/main/ets/feature/searchComponent/view/SearchComponent.ets`）落地四坑，1.0.39 R2 平板逐一定位：

1. **follow:true 杀本节点点击**：Tab 侧假框带 `{ follow: true }` 时整节点点击失联（"看得见点不着"，无 JS 错误、dump 正常、其余控件正常）。主控侧（常驻可见侧）**去掉 follow**，浮层侧保留。定位手段：onClick 内插桩 hilog，区分「点击未送达」vs「浮层未挂载」。
2. **共享 id 必须动画窗口期才置位**：`@State id: string = ''` 空闲态两侧皆空；点击时置 id → animateTo → `onFinish` 复位 ''。常驻 id + 双侧 follow 会让浮层入树时两节点抢几何。
3. **@Builder 必须直呼传参**：`bindContentCover(isShow, this.searchPageBuilder(), {...})`；箭头函数包裹（`() => { this.searchPageBuilder() }`）编译通过但**浮层静默不挂载**（无 onAppear、无报错）。
4. **NavDestination 在 cover 之下**：结果行点击若只 push 不收浮层，详情页被全局 modal 盖住"点了没反应"。官方 onItemClicked 同款双动作：push + 收起浮层（带 morph）。

**Why:** 四坑全部构建通过、无报错，唯有真机交互核验能暴露；一次核验轮全数触发。

**How to apply:** 写一镜到底直接照官方 SearchComponent 逐字配方（含 id 窗口期管理）；核验按「点击送达 → 浮层挂载 → 视觉变形 → 关闭路径」四点插桩推进。相关：[[regression-tour-instrument-gaps]]（vision 坐标漂移须 dump 修正）、[[arkts-builder-byvalue-freeze]]。
