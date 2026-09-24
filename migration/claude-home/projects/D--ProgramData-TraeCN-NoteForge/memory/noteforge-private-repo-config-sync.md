---
name: noteforge-private-repo-config-sync
description: NoteForge 仓库已转 private，.env 与全部配置随仓库同步，新机器 clone 即用
metadata: 
  node_type: memory
  type: project
  originSessionId: b72c3f62-7ac3-4d62-bcb7-2b172e3701df
  modified: 2026-09-22T09:46:17.848Z
---

2026-09-22：NoteForge 仓库转为 private 后，`.env`（FEISHU_APP_ID/APP_SECRET/SPACE_ID/ROOT_NODE_TOKEN）纳入版本控制，配置全量随仓库同步——新机器 clone 即用，无需重新配置。只有内容（音频/转写/笔记）不入库，因已同步到飞书。其余配置文件（config/*.yaml，含 space_id、知识域、分类、R1-R12 规则、experience_log）本就在版本控制中。

**Why:** 用户要在新电脑上直接拉取使用，避免重新配置；私有仓库使得凭证入库可接受。

**How to apply:** 新增配置项直接提交入库，不要加进 `.gitignore`。⚠️ 若仓库转 public 或新增协作者，必须先轮换 FEISHU_APP_SECRET 并恢复 `.gitignore` 的 `.env` 忽略规则。无法随 git 传递的运行时配置：lark-cli OAuth token（`~/.lark-cli/hermes`，refresh ~7 天过期）、cc-switch 代理配置（仓库外）、`envs/` 虚拟环境（GB 级，靠 requirements 重建）——恢复步骤见 `video-to-text/docs/RUNBOOK-new-machine-setup.md`。相关：[[git-workflow-lesson]]
