---
name: arkts-builder-byvalue-freeze
description: "@Builder 按值传参冻结 UI 刷新（1.0.39 R1 实锤）——对象字面量按引用才能刷新，与 ForEach 键值冻结同属\"状态不达 UI\"家族"
metadata: 
  node_type: memory
  type: project
  originSessionId: 74052338-965a-4fa4-b078-64602b361ccf
  modified: 2026-09-15T08:14:09.630Z
---

@Builder 函数**按值传递**参数时，官方文档明载「状态变量的改变不会引起 @Builder 方法内的 UI 刷新」——调用处的 @State 变了，Builder 内的 UI 冻结在首帧。

**Why:** 1.0.39 R1 用户真机实锤：设置页提醒时间胶囊（`timePill(part: string)`）改时间后永远显示 07:30，但点开选择器读点击期状态又"记得"新值，发布链路正常——纯显示层冻结。与 [[arkts-foreach-key-freeze]] 同家族：状态源健康、UI 消费端断链。

**How to apply:** @Builder 传参一律用**对象字面量形式**（`this.timePill({ part: this.hourPart(), isHour: true })`），Builder 签名收接口类型（`timePill($$: TimePillParam)`），字段访问用 `$$.field`。对象字面量按引用传递时，字段依赖的 @State 变化会重求值刷新。诊断特征：UI 冻结 + 弹窗/交互读值正常 + 服务层日志正常 = 显示层断链，优先查 @Builder 传参方式（第二大嫌疑是 ForEach 键值）。
