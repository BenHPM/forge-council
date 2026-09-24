---
name: emulator-textreader-stub
description: AVD 模拟器 TextReader（小艺朗读）是空壳服务——init/start 正常 resolve 但零音频管线零面板；须用 showPanel/stateChange 事件确认真播放，否则静默无声
metadata: 
  node_type: memory
  type: project
  originSessionId: 74052338-965a-4fa4-b078-64602b361ccf
  modified: 2026-09-17T15:14:52.952Z
---

**HarmonyOS 模拟器（Mate 80 RS / MatePad 11 S 镜像）的 TextReader 是空壳服务**（2026-09-15 双端实证）：

- `TextReader.init()` 正常 resolve（约 5s，`init: ready`）——kit/hsp 在位；
- `TextReader.start()` 也正常 resolve（≤8s），**但零 AudioRenderer/AVSession/player 日志、零面板窗口、无任何 stateChange/showPanel 事件** —— Promise 层面"成功"、物理层面无操作。
- 陷阱形态：不是挂起（首诊假设 stop/start hang 是错的，超时护栏不会触发），而是**静默假成功**，最像"功能正常"。

**Why**: 模拟器镜像无小艺实时服务栈；init 只注册参数所以能成功。真机有完整服务栈，面板+AI 人声正常。

**2026-09-17 新增证据（DevEco 26 编译器警告带出来的，尚未定性）**：SDK 26 的 device-define 元数据
（`sdk/default/hms/ets/api/device-define/api-version/SpeechKit.json`）里
**`TextReader.WindowManager.setWindowStage` 的 `deviceTypes` 只有 `2in1`**（`TextReader.init` 则是
phone/tablet/2in1 都有）。编译器因此对 SpeechService.ets:178 报两条
「This API is unavailable to phone, tablet」。而 V6 的调用序列是
`setWindowStage(...)` → `TextReader.init(...)`，两步都在同一个 try 里，setWindowStage 一抛就整段落进
catch → `trFailed=true` → 永久降级离线引擎。**待验假设**：手机/平板（含 AVD）上"init resolve 但零管线"
可能与"面板锚点 API 在非 2in1 设备上不可用"有关（官方文档说缺 setWindowStage 会导致 **init 失败**，
与模拟器"init 成功但空转"不完全吻合，所以这只是假设，不是结论）。验证方式：真机/2in1 上打日志看
setWindowStage 是否抛错、以及去掉该调用后 init 行为是否变化。

**How to apply**:
- 集成 TextReader 必须做**播放确认探针**：start 前注册 `on('showPanel')` + `on('stateChange')`（`ReadStateCode.PLAYING|COMPLETED` 才算真播放，ReadStateCode 是模块级导出、从 `@kit.SpeechKit` 具名导入，不在 TextReader 命名空间内），start resolve 后 6s 内无事件即判空壳/静默失败 → 置 trFailed 降级离线引擎（已落 SpeechService.ets，commit f65062e）。
- init/stop/start 各加超时护栏防真挂起；start 超时降级、业务错误提示重试，要分流。
- 离线兜底引擎 `createEngine` 可能超时（1002300005 "try again later"，平板 AVD 实证）——失败不缓存、下次 speak 重试即自愈。
- 关联：[[idiom-v6-1-0-38-batch]]、[[regression-tour-instrument-gaps]]（本次 dump 误判桌面=锁屏，见坑 #16）。
