---
name: idiom-v6-1-0-38-batch
description: 1.0.38 批次收口（f65062e+4cead90）——TTS 方案 B TextReader 落地+播放确认探针；AGENTS.md 指针化；待真机验证小艺面板、AGC 凭据
metadata: 
  node_type: memory
  type: project
  originSessionId: 74052338-965a-4fa4-b078-64602b361ccf
  modified: 2026-09-15T04:32:41.213Z
---

**早背成语 1.0.38 批次（2026-09-15 收口，Idiom-V6 commit f65062e，HOS-Ralph commit 4cead90）**：

- **TTS 方案 B（用户裁定，体验优先）**：主引擎 Speech Kit TextReader（小艺朗读 AI 人声），兜底 CoreSpeechKit 离线合成。EntryAbility.onWindowStageCreate 注入 windowStage（面板挂靠前置）。详见 [[emulator-textreader-stub]]（空壳服务+播放确认探针——本批最核心发现）。
- **权限新增**：KEEP_BACKGROUND_RUNNING（TextReader init 前置）+ INTERNET + GET_NETWORK_INFO（音色资源更新）。PRD §1.1 "纯离线"修订为"核心离线"（核心朗读=系统服务离线，音色更新联网）。
- **AboutPage 简介**：'一款鸿蒙原生成语学习应用，离线收录 31,240 条成语。\n每日一学，积少成多，朗读由小艺 AI 人声演绎。'；versionCode 1000038 / 1.0.38。
- **AGENTS.md 指针化（用户裁定）**：HOS-Ralph AGENTS.md 原是 CLAUDE.md 手工同步副本（从未入 git，双源漂移实锤），改指针指向 CLAUDE.md，此后无需同步。
- **门禁**：check-engine 0 ERROR + BUILD SUCCESSFUL；双端降级链实测（init ready → 6s 无播放事件 → 离线引擎出声 → 二次点击直通）；tours 不涉 🔊/About 文案断言（grep 验证）未重跑。
- **待办**：①用户真机验证 🔊 → 拉起小艺朗读面板 + AI 人声；②P2-1 AGC API Client 凭据（client_id+client_key，拒密码，用户承诺"小问题处理完配合提供"——现已具备条件）；③BACKLOG 存量：B1、D2、A 复核门机械化、ForEach 键值规则下沉。

接续 [[idiom-v6-1-0-37-batch]]。
