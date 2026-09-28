---
name: new-machine-deployment-ai-led-2026-09
description: "用户 2026-09-24 裁定——项目按\"可部署产品\"看待，部署由 AI 主导、人工只做 AI 做不到的（09-25 起 6 件）；模拟器 4 台为最优（9 台冗余）；拷贝/迁移类文档一律以本次为基准清理"
metadata: 
  node_type: memory
  type: project
  originSessionId: 872de35e-d394-441d-9fae-ca05b8961cd5
  modified: 2026-09-25T10:02:11.280Z
---

用户 2026-09-24 裁定：把 HOS-Ralph 当成**一个可部署的产品**看待，换机流程固定为
「clone 仓库 → 人工只做 AI 做不到的 6 件 → AI 接管跑完其余全部 → AI 一条命令自检收口」，
**消除"两边反复核对"**。同时裁定：**模拟器 4 台为最优**（旧机 9 台冗余——12 个 spec 只引用 4 台），
**凡基于拷贝路线或其他讨论方式的迁移/部署文档一律清掉，以本次为基准**。

**2026-09-25 补**（用户问"新机 clone 完让 AI 逐步落地，有没有隐患"）：查出来**有**——原先 `plan`/`accept`
**没有一项查仓库外的资产**，于是视觉审查后端 `~/.claude/skills/vision/`（含 `.env` 凭据）
可以让新机"accept 全绿"而 `tools/preflight/index.js` 的 VISION 段照样 FAIL。已收口为：
人工段第 6 件（AI 在新机取不到**旧机磁盘**上的文件，只能人搬）+ `accept` ⑥ 段判据（缺了 FAIL）+
`docs/new-machine-deployment.md` §1.1；`env-preflight` 同项只报 WARN——**诊断口径 vs 验收口径故意分开**。
同日另修 3 处写死旧用户名的出厂代码路径（`doc-sync/sync.js`/`prototype-export.js`/`ui-tour/tour.js`，
全在**有序候选表**里 ⇒ 失效不报错、只静默少一支候选），改为从 `%LOCALAPPDATA%`/`os.homedir()` 推，
守卫在 `test/env-preflight.test.js`（只扫出厂代码，`test/` 是夹具、`docs/`+`skills/` 是取证，均不在范围）。

**Why**：旧文档有三份互相矛盾的口径（手写 9 台清单 / 9 台注册表 JSON / 工具派生的 4 台），
且一半篇幅是拷贝路线的分账与 LTSC 辩论——这些不属于"AI 主导部署"这条路；
拷贝路线还逼出"盘符必须 D:、用户名必须 BenH"两条硬前提，改走重装后本就消失了。

**How to apply**：新机部署看 `docs/new-machine-deployment.md`，入口
`node tools/bootstrap/index.js plan|accept`（accept exit 0 = 部署到位）；
模拟器要下哪几种由 `tools/shared/emulator-manifest.js` **从 spec 派生**，产物随 git 进仓；
拷贝路线留痕在 `docs/archive/new-machine-migration-and-verification-2026-09-21.md`（**别再按它执行**）。
人工段"为什么 AI 做不到"是判据本体（账号/协议、管理员+重启、AGC 签发、系统级驱动）——
把能自动做的混进人工段就是多一次人工往返，`test/bootstrap.test.js` 锁这条。
关联 [[host-machine-surface-pro8-constraints]]（换机机型裁定）、[[harmonyos-toolchain-paths]]。
