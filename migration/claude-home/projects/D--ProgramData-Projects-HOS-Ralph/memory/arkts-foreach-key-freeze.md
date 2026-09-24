---
name: arkts-foreach-key-freeze
description: ArkUI ForEach 键值只用常量 label 时异步更新被吞（1.0.37 R4 实锤）；常量源 ForEach 不建立依赖永不重 diff；检查规则待下沉 check-engine
metadata: 
  node_type: memory
  type: project
  originSessionId: 74052338-965a-4fa4-b078-64602b361ccf
  modified: 2026-09-15T03:16:44.732Z
---

**ArkUI ForEach 键值冻结陷阱（2026-09-15 早背成语 1.0.37 R4 实锤）**：

- **症状**：学习记录页区域2「累计学习天数/最长连续」永远显示首帧 0，服务层 `getCheckinScopeStats` 插桩证实返回 `total=2 maxStreak=2`——数据正确、UI 冻结，且柱状图同页显示正常。
- **根因一（键值复用）**：`StatGrid` 的 ForEach 键值生成器只用 `item.label`（常量）。@Prop items 更新 → 子组件 build 重跑 → ForEach 按 key diff → **key 相同 = 复用旧组件、itemGenerator 不重跑** → `Text(item.value)` 停在首帧对象。官方语义：key 不变则不重渲染，key 必须含内容。
- **根因二（常量源无依赖）**：`ForEach(MODULE_ROWS, ...)` 源是模块级常量数组，源表达式不读任何 @State → **不建立依赖 → 永不重 diff**，仅改键值生成器无效；必须把值预折叠进动态源（`this.moduleRows()` 方法内读 @State）。
- **为何多年未暴露**：首页/互动页 StatGrid 首帧 `items=[]`（空数组无 key，数据到达时全部"新建"）侥幸正常；学习记录页首帧有非空默认值（0）才冻结。同页会话内二次更新仍会冻结（隐性）。
- **修法（commit 243d67e）**：StatGrid 键值 → `item.label + '_' + item.value`；区域3/4 → `moduleRows()/gameRows()` 预折叠动态源 + 键值含内容；区域5 键值 → `row[0]+row[1]`。
- **方法论**：静态推演"同源不可能矛盾"错了（1.0.34 评审者是对的）——**服务层插桩 + 屏幕实值对拍**一次定位；UI 冻结类问题必须在真机抓 dump 实值，不能靠读码排除。

**Why:** 这类缺陷表现为"数据对不上"而非崩溃，静态分析全绿、tours 若只断言元素存在也不会红；1.0.34 用户报告"月历 1 天 vs 累计 0"被当口径误读，实为机械 bug。

**How to apply:** 任何 ForEach 数据源含异步更新：键值生成器必须包含内容（label+value）；源若是常量数组且子项取值读 @State，改为 @State 驱动的方法源。待办：下沉为 check-engine 规则（ForEach keyGen 常量 + 子树读 state → WARN），记 [[hos-ralph-toolchain]]。
