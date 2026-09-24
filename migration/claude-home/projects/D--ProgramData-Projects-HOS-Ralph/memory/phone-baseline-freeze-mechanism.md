---
name: phone-baseline-freeze-mechanism
description: 用户 2026-09-21 裁定「先人工确认手机版」必须升级成机制 —— 冻结落锁（观测≠判据）+ 之后每轮自动比对「手机版不该变」；含实弹修正与版本门刻意的边界
metadata: 
  node_type: memory
  type: project
  originSessionId: 6c8fb2e0-7225-4c96-814a-da75f9398ce1
  modified: 2026-09-21T08:42:42.101Z
---

**用户裁定（2026-09-21，原话口径）**：「3.『先人工确认手机版』应当升级成机制，而不是纪律。手机版冻结 ⇒ 后续所有终端轮的判据统一变成『手机版不该变』……也就是说人工确认手机版 = 确立回归基线，多终端工作全部变成『基线 + 增量』，而不是重新设计。」另：「有迭代安装到模拟器或打包肯定要升级APP的版本」。

**落了什么**（框架 `tools/ui-tour/baseline.js` + `tour.js` 接线，commit 7358ebd/a29567e）：
- `--spec <基线 spec> --freeze` ⇒ **0 败才准冻**，落锁 `<spec>.baseline.json`（冻结时间/设备/形态/**应用版本**/每步状态 + **机械观测**）；之后每轮跑同一 spec 自动比对，漂移 exit 1；锁存在却读不动 ⇒ 报错退出（不静默当"没基线"）。
- **观测 ≠ 判据**（机制的全部要害）：锁里存"冻结那次**实测**到了什么"（assertAnchor 的 frac/px/window、assertRound 的 paintedCount/maxOver、assertText 的命中），不存"参数写的是多少"；判据（阈值/前提门/断言文本/坐标）改过由 sha256 **指纹**单独报（指纹去掉 label/visionPrompt/_comment 这些散文）。判据与被测共用只能证明自洽，见 [[form-criterion-vs-size-lesson]]。
- 只有**宣称了位置**的步记坐标（assertAnchor）——`assertText` 的宣称是"页面到这一步了"，给它塞坐标等于加了一条它没宣称过的判据。
- 项目侧接口 = `SPECS/ui.md` 形态增量表的 `phone` 行点名基线 spec（check-engine **FORM-005**，WARN；与 [[form-increment-table-mechanism]] 共用 `incrementGaps`/`baselineEvidence` 同源对账 `scan-form-coverage --strict`）。

**边界（刻意留的口子，别当缺口"修"）**：应用版本只**记录并陈述**，不判漂移——同版本重装（调试期很常见）是合法动作；版本真伪由观测差暴露。收紧需用户点头。

**实弹两处修正**（首次在真机跑通时逮到，回归锚 `test/baseline-lock.test.js` ⑪/⑫）：
1. `bm dump -n` 输出里内层 hap 的占位 `"versionCode": 0` **先于**真值出现 ⇒ 取首个匹配会把锁的凭证记成 `0`（打印还被 `|| '?'` 掩成"读不到"，两个毛病叠一起看不见）。修法：versionCode 取全部匹配的**最大值**、versionName 取首个**非空**、打印用 `??`（0 是合法值）。
2. 设备掉线时 `shot` 的 `snapshot_display` 写盘失败曾被报成「手机版变了」⇒ `NO_APP_CLAIM`（目前只有 `shot`）的状态变化只**陈述**（该步仍是本轮 FAIL）；判据是"这一步**宣称**了什么"。**只收有实弹证据的类型**——没证据就放宽 = 把真漂移一起放过。

**截至 2026-09-21**：V6 手机版基线锁已落盘并进版控（`tools/ui-tour/examples/idiom-smoke-phone.baseline.json`）；四跑证据链（冻结 18/18 → 稳态「基线一致」→ 扰动观测 ⇒ 漂移 exit 1 → 还原）与数值都在两个 commit 的信息里。
