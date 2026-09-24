---
name: idiom-v6-1-0-45-tier2-watch-batch
description: Idiom-V6 1.0.45 批次——手表第 2 梯队（每日练习/成语猜谜）落地 + 圆屏结果态几何修复 + 无马达设备隐藏触感开关；平板验证卡在锁屏
metadata: 
  node_type: memory
  type: project
  originSessionId: 6621f257-f6cd-44e6-9d14-aaf569a241e9
  modified: 2026-09-19T13:36:48.734Z
---

2026-09-19 完成 Idiom-V6 **手表第 2 梯队**（本地 commit `570eb67`，仓库无 remote 未推；versionCode 1000043 → 1000045）；
同日续修「手表整页不渲染」真根因（本地 commit `5d9f623`，未推）。

**用户裁定**：第 2 梯队只做「每日练习 + 成语猜谜」两项（同族 4 选 1，差异只在内容）；
用户确认平板**系统设置层面没有震动选项** ⇒ 硬件不支持时该设置项直接隐藏（不是灰化）。

**落地**（5 个新文件，`entry/src/main/ets/components/watch/` 3 个组件 + 2 个页面）
- `WatchHome` 升级为 Navigation 根 + 两个 NavDestination（`pushPathByName`，不用 API 18 已废弃的 router）；
  动作行重排「换一个/练习/猜谜」，收藏搬进顶部日期行（零高度成本）
- `WatchDailyQuizPage` 与手机**同一份当日进度快照**（同 Preferences 键 `daily_progress_YYYYMMDD`）；
  `WatchGuessPage` 沿用 challenge 档 30s，`difficulty='challenge'` 与手机同口径可合并统计

**圆屏几何实测（dumpLayout -i + round-safety.js，改前 → 改后）**
| 界面 | 改前 | 改后 |
|---|---|---|
| 每日练习·答题 | 2 节点出圆 2.6px（内容 344px） | 27 节点，四角全在圆内 |
| 每日练习·结果 | 同构隐患（未单独测） | 18 节点，四角全在圆内 |
| 猜谜·答题 | 8 节点 223.5px（本就合规） | 19 节点，四角全在圆内 |
| 猜谜·结果（超时） | 5 节点出圆，最远 **270.2px（超 37.2px）** | 19 节点全在圆内（最远 229.8px） |
| 手表首页 | 11 节点最紧 225.6px（旧注释值） | 11 节点最紧 **227.0px**（注释已订正） |

根因与修法见 [[arkts-layoutweight-definite-parent]]：内容列改**定高 164vp**（不是 maxHeight）、选项行 28→26vp。

**同日发现的真根因：首页从来就没渲染过**（commit `5d9f623`）。用户看到的「模拟器黑屏」不是模拟器问题——
`WatchHome` 根 `Navigation` 上的 `.hideNavBar(true)` 把首页（NavBar 本体）整体隐藏，整页没画。
删掉这一行后**五态全部正常渲染**，手表模拟器也第一次能直接截到应用窗口（截图/点击/dump 三条通道全通）。
详见 [[arkts-navigation-hide-navbar-swallows-root]]、[[wearable-emulator-verification]]；
真截图拼图与生成脚本在 `.ralph/artifacts/watch-shots.js` → `watch-shots.png`（6 态圆屏裁切）。

**选项截断：订正为「不存在」**（2026-09-19，commit `cbf4747`）。本文件此前记的「文本宽 120vp ⇒
10fp 每行 12 字 ⇒ 24 字容量，220 项里 >24 字的 8 个（3.6%）出省略号，最长 28 字」**是错的**：
那是按「1em = 字号 = 20px」推算的，实测汉字步进 **18px**（⇒ 每行 13 字、**26 字容量**）；且
那 8 项数的是带 "A. " 前缀的原始串，装载层（`QuizService.ensurePool`）会剥前缀 ⇒ 真实是
**1 项 25 字**。两项错误叠加 ⇒ **根本没有截断**：25 字那题行 1 占 13 格、行 2 占 12 格，
末格墨迹 5px 单墨团 =「。」（省略号会是 3 团约 14px），与同屏 14/18 字对照项字距同为 18px。
真正的几何结论只对 27 字以上成立（每行 14 字 ⇒ 内容 173vp ⇒ 容许高 312.2px < 实测 328px）。
代码侧只留 `.minFontSize(9)` 自适应作题库变更兜底（当前零触发）。错误来龙去脉见框架
`tools/check-engine/lessons/LESSON-091.json`；这个错值当时同时写进了源码注释、本记忆、用户说明三处。

**触感反馈隐藏**：`HapticService.isSupported()` = `getVibratorInfoSync()` 空列表 ⇒ 无马达 ⇒ 设置页整行不渲染；
异常回退 true（查不出来 ≠ 没有）；**不用** `canIUse('…MiscDevice')`（大杂烩 syscap，无马达设备也上报 = 假阳性）。
旁证：平板 `hidumper -ls` 的 82 项系统能力里**没有 VibratorService**（不需应用启动即可复核）。

**平板实测已完成（2026-09-19 18:01，用户解锁后）**：MatePad 11.5"S（45DUN24C12G00222）装上 1.0.45 包，
设置页运行时日志 `haptic probe: 0 vibrator(s) -> supported=false`，`dumpLayout` 里 `📱 触感反馈`
**整行不存在**：可见行 语音朗读/学习提醒/每日成语推送/夜间模式/跟随系统，**行距一律 148px、
每日成语推送与夜间模式之间也是 148px ⇒ 不渲染即不占位**（截图 `settings-v45.jpeg` 视觉复核一致）。
⚠️ 操作提醒：平板几分钟无操作就**自动锁屏**，`aa start` 报 `10106102 … screen is locked`，
`power-shell wakeup` 只点亮屏幕、解不了锁（需用户手动解锁）；手机模拟器可用
`uitest uiInput swipe 660 2600 660 900` 滑动解锁。需要长时间驱动设备时，把工作挪到能自助解锁的模拟器上。

相关：[[wearable-emulator-verification]]、[[summary-specificity-requirement]]、[[idiom-v6-1-0-43-2in1-batch]]
