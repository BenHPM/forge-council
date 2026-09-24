---
name: smoke-app-drill-findings-2026-08
description: Ralph-Smoke-App 50轮演练复盘：3个空转缺口已修（expert UNKNOWN阈值/exit-code isStuck/上限off-by-one），构建验证通过
metadata: 
  node_type: memory
  type: project
  originSessionId: 81b3b751-ccff-4841-be8f-47616040c08f
  modified: 2026-08-25T04:12:25.074Z
---

Ralph-Smoke-App 演练（2026-08-24~25）核心发现与状态：

- 骨架阶段跑满 50 轮：47/47 任务完成、hvigorw BUILD SUCCESSFUL（20s）、check-engine Files:12 PASS——**框架能真实产出可构建 App**
- 但卡在专家门禁：API 网关（127.0.0.1:15721）502 连续 10+ 轮 UNKNOWN，环境故障被当代码失败无限重试，烧掉 ~4.5h
- 三个空转缺口已修并提交 HOS-Ralph `98b76f8`：① expert UNKNOWN ≥3 轮→BLOCKED；② exit-code 类崩溃纳入统一 isStuck(3) 检查（原只查 timeout/process-error，28 次同类崩溃未触发）；③ 阶段上限判定 `>` → `>=`（跑满时 while 先退出，BLOCKED 永不写入）
- Smoke-App `.ralph/phase_state.json` 已人工写 blocked（API 已恢复，清除后可继续 skeleton-review）
- Windows 构建调用陷阱（复现 3 次）：bash 里 spawn cmd + 引号路径会被吃掉反斜杠；bat 必须 CRLF+ASCII、内部自行 `cd /d` 到项目目录再 call 绝对路径 hvigorw.bat（Node 直接 spawn .bat 报 EINVAL；在 hvigor 安装目录运行会 EPERM 写 .hvigor）

相关：[[hos-ralph-toolchain]] [[hvigorw-bash-bug]]
