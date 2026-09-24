---
name: causal-chain-improvement-plan
description: 工具链因果链补全计划 — P0止血3项+P1因果链3项+P2智能化3项
metadata:
  type: project
  originSessionId: current
  modified: 2026-08-01T16:43:58.868Z
---

# 工具链因果链补全计划

基于 TabBar 底部 472px 空白 bug 的根因分析：4 个工具都就位但都没起作用，核心是工具之间没有因果链。

## 因果链断裂清单（10 项）

| # | 断裂点 | 影响 | 严重度 |
|---|--------|------|--------|
| F1 | check-engine 规则与正确实践矛盾（STRUCT-007/005/009） | V2 正确实现反而被报错 | P0 |
| F2 | troubleshooting 缺少"TabBar底部空白"症状 | 诊断手册覆盖不全 | P0 |
| F3 | uitest-dump LAYOUT 阈值未用真实数据校准 | 规则写了但检不到实际问题 | P0 |
| F4 | 无组件树祖先分析（HdsTabs 不应被 Navigation 包裹） | 结构性错误检测不到 | P1 |
| F5 | uitest-dump 无法溯源到源文件 | 检测到症状但找不到根因文件 | P1 |
| F6 | concern-registry 只有去重没有因果合成 | 多规则同时触发时不合成诊断 | P1 |
| F7 | 无跨项目结构对比机制 | 有成熟代码但只抄值不抄结构 | P1 |
| F8 | 知识库 recipe 无反模式警告 | 只教正确做法，不警告错误组合 | P2 |
| F9 | 无卡住检测 + 策略升级 | 同一问题迭代 N 次不切换诊断策略 | P2 |
| F10 | prompt-assembler 去重不合成 | STRUCT-001+LAYOUT-002 同时触发时不合成诊断叙事 | P2 |

## P0：止血（1-2天）

### P0-1 修复 check-engine 规则矛盾
- STRUCT-007："Index.ets 必须使用 Stack 布局"→ 改为"HdsTabs 应直接作为根组件"
- STRUCT-005："Tab 切换禁止使用 router.pushUrl"→ 改为"Tab 切换应使用 @StorageLink + HdsTabsController"
- STRUCT-009："Navigation 内用 router 报错"→ 增加条件：HdsTabs 直接作根组件时 router 是正确的
- 新增 STRUCT-013："HdsTabs 不应被 Navigation 包裹"— 检测 Index.ets 中 Navigation(HdsTabs) 的嵌套模式

### P0-2 补全 troubleshooting 文档
- 新增症状4："TabBar 底部与屏幕底之间有大面积空白"
  - 排查路径：Step1 检查 HdsTabs 是否被 Navigation 包裹 → Step2 检查 barBottomMargin → Step3 检查沉浸式双重避让
- 修正 barBottomMargin 推荐值矛盾
- 补充"架构反模式"章节

### P0-3 校准 uitest-dump LAYOUT 规则
- LAYOUT-002/014 已修复（阈值从 30%→8%）
- 用 V2（正确）和 V5 修复前（错误）的 dumpLayout 数据校准其他规则
- LAYOUT-009/010/011 的阈值同样需要校准

## P1：补因果链（3-5天）

### P1-1 结构对比 CLI：ralph structure-diff
```
ralph structure-diff --current <project> --reference <ref-project>
```
- 解析 Index.ets 的组件树结构（根组件类型、嵌套层级、关键属性）
- 与参照项目 diff，输出结构差异
- 集成到 check-engine 作为新规则类型（STRUCT-CROSS-001）

### P1-2 诊断升级 CLI：ralph diagnose
```
ralph diagnose <symptom-or-report>
ralph diagnose "TabBar 底部空白"
ralph diagnose --from-uitest uitest-dump.json
```
- 基于 troubleshooting 文档的结构化版本
- 分级诊断路径：先查结构，再查参数，再查运行时
- 输出可执行的检查步骤 + 推荐修复方案

### P1-3 视觉审查 ↔ uitest-dump 联动
- 视觉审查发现布局问题时，自动触发 uitest-dump 获取精确 bounds
- uitest-dump 报告附带"推荐诊断路径"链接
- concern-registry 增加因果合成：STRUCT-013 + LAYOUT-002 同时触发 → "根因：HdsTabs 被 Navigation 包裹"

## P2：智能化（3-5天）

### P2-1 卡住检测 + 策略升级
- 追踪同一 rule ID 在 N 次非连续迭代中出现
- 超过 3 次自动从"调参"切换到"查结构"策略
- 输出："LAYOUT-002 已出现 3 次未修复，建议运行 ralph diagnose"

### P2-2 反模式知识库
- knowledge-base/anti-patterns/ 目录
- YAML 格式：症状、错误代码、正确代码、根因、参照项目
- check-engine 和 uitest-dump 可引用反模式 ID

### P2-3 校准数据集
- 收集正确/错误项目的 dumpLayout 数据
- 为每条 LAYOUT 规则建立 正确值/错误值/阈值 三元组
- uitest-dump 启动时动态加载校准数据

## 依赖关系

P0 → P1（止血后才能正确建因果链）
P1-1 + P1-2 → P2-1（结构对比和诊断 CLI 是卡住检测的基础）
P1-3 → P2-3（联动机制是校准数据集的前置）

**Why**: 基于 TabBar 472px 空白 bug 的根因分析，工具链有数据无因果链是核心问题
**How to apply**: P0 立刻动手，P1 需要设计 API，P2 依赖 P1 基础设施。参见 [[tabbar-bottom-gap-fix-2026-08]]
