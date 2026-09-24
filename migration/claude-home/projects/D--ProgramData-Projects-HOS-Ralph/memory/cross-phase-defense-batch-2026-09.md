---
name: cross-phase-defense-batch-2026-09
description: 1.0.36 跨阶段合谋防线批次：B 交互清单资产化 / C 门禁化 / D ARCH-DECISIONS 档案已完成，A phase 复核门机械化记入 docs/BACKLOG.md 等实弹
metadata: 
  node_type: memory
  type: project
  originSessionId: 74052338-965a-4fa4-b078-64602b361ccf
  modified: 2026-09-14T10:13:53.754Z
---

2026-09-14 完成用户裁定的"现阶段能做的"结构加固批次（1.0.36 点击穿透的跨阶段合谋归因后续）：

- **B 交互清单资产化**：`tools/ui-tour/manifest-to-spec.js` 把 manifest（页面/交互语义声明）展开成 tour spec。expect 三态：`{match}` 正断言 / `{none:true}` 负断言（自动前置 hilogMark）/ `{expectText}` dump 断言；`entry.close: N` 必须显式声明 open 造成的栈深（不写会连锁失败）。清单即规格：预期写错以 FAIL 暴露——"小学"卡负断言 FAIL 实为 CategoryListPage 真实设计跳转，用户原报告是 1.0.35 穿透的显形。Idiom 清单 7 条目双形态 61/61×2。
- **C 门禁化**：Idiom-V6 CLAUDE.md 加"发布回归必跑"节（ui-tour 三件套命令）；框架模板 CLAUDE.md.template 加交互回归节。
- **D 简版 ARCH-DECISIONS**：框架根 ARCH-DECISIONS.md（AD-1~AD-4 三件套：结论+前提+失效条件+证据）+ `templates/new-app/ARCH-DECISIONS.template.md` + init.ps1 复制块。
- **A（phase 转换复核门机械化）= 未做，记入 HOS-Ralph `docs/BACKLOG.md` B1**：主链 loop.js 改动等 Idiom-V6 下一轮打磨实弹验证后再做；人工复核替代已落地（三件套格式）。同档案还有 D2（新 App 时 init 交互清单脚手架 + ARCH-DECISIONS 复制验证）。
- 模板 stale 规则修正：框架模板与 Idiom-V6 CLAUDE.md 各两处"常驻 HitTestMode.Transparent"→ 动态门控措辞（防止教新 App 复刻 bug）。

**Why**: 用户明确"要等到打磨迭代验证的也记一下，不然到时候忘了"——BACKLOG.md 就是这个防忘机制的落点，后续会话应先查它。
**How to apply**: Idiom-V6 下一轮打磨开始 / 新 App init 时，先读 D:\ProgramData\Projects\HOS-Ralph\docs\BACKLOG.md 执行 B1/D2。相关：[[regression-tour-instrument-gaps]]、[[hos-ralph-toolchain]]、[[framework-positioning-incremental-iteration]]。
