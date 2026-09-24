---
name: check-engine-94-2026-07
description: check-engine 扩展至94条规则18类维度，含dynamicSeverity模式+跨文件规则
metadata: 
  node_type: memory
  type: project
  originSessionId: 4d542075-20ea-40f0-ae11-068d3efa585d
  modified: 2026-07-26T00:27:32.695Z
---

# Check Engine 94 规则体系 (2026-07)

check-engine 从 27 规则扩展到 94 条规则，覆盖 18 类质量维度。

## 关键改进

1. **dynamicSeverity 模式**：规则可设置 `dynamicSeverity: true` 标志，在运行时使用自己的 severity 覆盖 defaults.json。用于 STRUCT-007（严重程度取决于页内是否有多列布局）、STRUCT-G001（严重程度取决于安全区冲突类型）、SEC-001（严重程度取决于权限敏感级别）。
2. **跨文件安全区矛盾检测**：STRUCT-G001（expandSafeArea TOP 与 setWindowLayoutFullScreen 矛盾）和 STRUCT-G002（Tab 页面缺少底部 padding）作为全局检查运行，跨越 entryability + 所有页面文件。
3. **规则去重**：ARCH-010 移除（被 SEC-005 覆盖），DESIGN-001 和 SPACING-001 保留但文档化合并策略。
4. **新增规则**：COMPAT-009（Tabs barOverlap 配置）、STRUCT-011/012（Scroll 组件骨架检查）、STRUCT-G003（barOverlap 与 padding 矛盾）。
5. **规则加载**：STRUCT-G001/G002 不在 `loadRules()` 中注册（它们是全局检查），所以 `loadRules()` 返回 92 条。加上 2 条全局检查 = 94。

## 与 [[ralph-framework-gaps-verification-2026-07]] 的关系
本次改进源于框架审计发现的 8 项修复验证。

## 与 [[对齐任务清单]] 的关系
check-engine 规则完善是对齐任务清单中"工具链完整性"部分的核心交付。
