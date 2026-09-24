---
name: framework-hardening-p2-5-2026-08
description: 框架加固 P2 完成（commit 39dd726），check-engine 覆盖 97/97，含 5 处死代码修复
metadata: 
  node_type: memory
  type: project
  originSessionId: 9627e9da-3158-4851-9534-cb3645377d7d
  modified: 2026-08-04T08:32:26.806Z
---

# 框架加固 P2 完成（2026-08-04）

docs/plans/framework-hardening-2026-08.md 全部 P2 项落地，commit `39dd726`。check-engine 测试覆盖 20/94 → 97/97 全量（test.js 91/91、test-advanced 14/14、test-diagnose 9/9、registry-validate 通过）。

P2-5 补测过程暴露 5 处既有死代码/误检（全部已修），这些**故障模式是通用的，未来补覆盖/审规则时优先排查**：

1. **规则已注册但未进 defaults.json** → `engine.js` 按 `config.rules[rule.id]` 门控，不在 defaults 的规则永不生效。这次是 STRUCT-013/014/015（Index 反模式规则）实现了却从未注册。排查法：`loadRules()` 与 `defaults.json` 求差。
2. **正则缺 `/m` 标志** → INTERACT-006 `^\s*List\s*\(` 无 /m 时 `\s*` 吞掉文件开头换行/注释，List 永非整文件首 token，规则从未触发。排查法：凡 `^` + `\s*` 全文件测试的，检查是否需要 /m 或改成按行检测。
3. **跨文件规则缺数据通道** → DATA-011（读 main_pages.json）曾因 scanFiles 只收 .ets/.ts + 相对路径解析到 CWD 而必不触发。修复：config.mainPagesPath 注入扫描列表 + `config._projectPath` 优先。STRUCT-015 的 `_hasSetWindowLayoutFullScreen` 被引用但从未赋值 → engine 预扫描补上。
4. **fixture 注释污染断言** → 正样本注释里写"缺 @Entry"/"无 onScrollIndex"会命中规则自身的 `includes()` 检查，导致反触发。正样本注释禁止含规则触发关键词。
5. **concern-registry 运行时规则重复映射** → LAYOUT-002/014 各被两个 concern 引用，registry-validate 报错。运行时症状规则（LAYOUT-00x）必须唯一归属，或按诊断路径语义重映射。

**Why**: 覆盖率数字会掩盖"规则从未生效"的事实；规则存在 ≠ 规则运行。
**How to apply**: 补测试先跑 `--coverage`，用 `loadRules()↔defaults.json` 求差查死规则；审规则正则注意 `/m` 与 `^`+`\s*` 组合。参见 [[check-engine-94rules-2026-07]] [[causal-chain-improvement-plan]]
