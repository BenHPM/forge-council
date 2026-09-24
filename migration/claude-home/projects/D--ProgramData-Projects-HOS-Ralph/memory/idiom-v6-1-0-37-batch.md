---
name: idiom-v6-1-0-37-batch
description: 1.0.37 打磨批次收口记录（commit 243d67e）——R3/R4/震动默认开/提醒授权门禁；TTS 方向已裁定 B（见 1.0.38 批次）；AGC 凭据仍阻塞
metadata: 
  node_type: memory
  type: project
  originSessionId: 74052338-965a-4fa4-b078-64602b361ccf
  modified: 2026-09-15T04:33:37.339Z
---

**早背成语 1.0.37 批次（2026-09-15 收口，Idiom-V6 commit 243d67e，HOS-Ralph commit 99beb73）**：

- **R3**：NavBar rightText 触区 constraintSize 48vp min + maxLines 1（70px 两行溢出 → 35px 单行，bounds+视觉双验证）。
- **R4（方案 B，用户裁定）**：口径=当天有学习行为（学每日成语/练习≥1题/游戏≥1场/看详情）记 1 天，月历/累计/连续/首页同源；区域2 加口径 caption。**真 bug 是 ForEach 键值冻结**（见 [[arkts-foreach-key-freeze]]），双端三元组实证通过。
- **震动反馈默认开**：用户裁定翻转（HapticService/SettingsService/SettingsPage/PRD §6.8）；仅影响全新安装，已存偏好保持用户值。
- **学习提醒修复**：根因=通知开关关闭时 publishReminder 抛 "Notification is not enabled" 被 catch 静默吞掉；加 ensureNotificationAuthorized（isNotificationEnabled 快路径 + requestEnableNotification 授权弹窗）。授权弹窗仅首次安装出现；代理提醒由系统持久化，**App 被杀仍会触发**（已向用户澄清心智模型）。AVD 特有噪音：1700002 提醒数超上限（模拟器系统应用占配额，真机无碍，代码有孤儿清扫防御）。
- **branch-guard**：`tools/branch-guard.js` 接入双仓 CLAUDE.md 发布回归第 0 步（防 1.0.36 未合并分支复发）。
- **门禁**：check-engine 0 ERROR + BUILD SUCCESSFUL + 双端 tours 17/17+24/24+61/61（最终构建重跑）。
- **TTS 调研结论（无代码改动，待用户裁定方向）**：现用 CoreSpeechKit 离线引擎（聆小珊等 3 音色，声音偏硬）。方案 A=低成本调参（listVoices 探测可用音色 + speed/pitch 调节）；方案 B=**Speech Kit TextReader（小艺朗读）**，5.0.0(12)+，教育/阅读类场景官方 AI 人声，但需 INTERNET 权限决策（App 承诺纯离线 PRD D8）+ Minibar/播放面板 UI 形态评估；播放通道本来就是小艺语音助手。
- **待用户**：~~TTS 方向 A/B 裁定~~（已裁定 B 并落地，见 [[idiom-v6-1-0-38-batch]]）；P2-1 AGC API Client 凭据（client_id+client_key，拒绝账号密码，最小权限可吊销，仓外保存）；~~AGENTS.md 未跟踪文件处置~~（已指针化，4cead90）。
- BACKLOG 存量：B1、D2、A 复核门机械化、ForEach 键值检查规则下沉。
