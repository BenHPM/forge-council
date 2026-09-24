---
name: form-increment-table-mechanism
description: 形态增量表（手机版为基线，其他形态只记差异）+ 用户 2026-09-21 多端导航裁定：只 2in1 切侧栏、平板恒底栏、门槛保持 xl
metadata: 
  node_type: memory
  type: project
  originSessionId: 6c8fb2e0-7225-4c96-814a-da75f9398ce1
  modified: 2026-09-21T08:43:04.330Z
---

**用户裁定（2026-09-21，原话口径）**：「① 只按 2in1 判，切侧栏更合理……而平板不管是横屏还是竖屏，tab 栏依然放在底部吧」+「② XL 档……就不变算了」。

⇒ 三条结论，**别再重复讨论**：
1. 左侧竖栏 = **2in1 最大化（XL）专属**；判据 = `窗口 ≥XL` **且** `deviceInfo.deviceType === '2in1'`（见 [[form-criterion-vs-size-lesson]]）。
2. 平板**横竖屏一律底部浮动栏**（横屏 1120vp 落 lg、竖屏 736vp 落 md）——不做平板侧边栏（V6 的 L006 由此结案）。
3. 门槛**保持 xl，不向官方样例的 lg 下调**：官方样例自 lg 起就转竖直栏/侧边栏，本项目**有意不跟随**；官方**无「必须」条款**（措辞均为描述性/样例级），故不构成违规。

**「形态增量表」机制（把上面的裁定变成判据）**：手机版是**基线**（人工确认后冻结），其他形态只写「基线 + 增量」到项目 `SPECS/ui.md` 的「## 形态增量」表——一行一形态，**零增量也显式写一行（写「无」）**，「判据 / 证据」列点名规则 id 或 ui-tour spec 名。反面做法（每个终端各做一套完整原型/文档）是两份几乎相同、还必须人工同步的双源，正是框架一直在消灭的东西。

- **判据 = check-engine FORM-004**（WARN）：声明了 ≥2 个具体形态（`default` 不算）⇒ 该表必须存在且每形态占一行；**只判"有没有这一行"**，内容成立与否归 ui-tour。
- **对账（只读）**：`node <框架根>/tools/check-engine/scan-form-coverage.js --project <项目> [--strict]`——同一判据的只读版，`--strict` 把「无该表 / 缺行」也算缺口。
- **本面与其余各面刻意不同**：`module.json5`/`build-profile.json5` 读不到一律不报（外部声明，可能是工具看不见）；`SPECS/ui.md` 是本项目自己的文档（init 模板保证存在），多形态项目连它都没有 = 「根本没人记录」，故报 `missingSection`。
- 解析纪律：只认「## 形态增量」章节内**第一个连续表格块**的首列 —— V6 实测过：章节后紧跟一个**丢了 `##` 标题**的表格（组件规格表）会让"读到下一章为止"的实现把组件名当形态读进来（15 个"形态"里只有 4 个是真的）。
- 事实源：`templates/new-app/SPECS/ui.md.template`（init 按 module.json5 的 deviceTypes 生成行）、`tools/check-engine/rules/form-rules.js`（FORM-004 + `readIncrementTable`）、`skills/device-verification/skill.md`。
- **「手机版是基线」不能只是一句话**：`phone` 行的判据列必须点名基线凭证（判据 **FORM-005**，占位 `—` 算缺口）；凭证由 `tour.js --freeze` 落锁产生——整套冻结/比对机制见 [[phone-baseline-freeze-mechanism]]。
