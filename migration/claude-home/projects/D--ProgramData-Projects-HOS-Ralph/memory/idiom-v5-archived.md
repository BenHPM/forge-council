---
name: idiom-v5-archived
description: Idiom-V5 已封存不迭代（用户 2026-09-17 裁定）：留着只因磁盘够、作为当年开发失败的案例存档——不要再排查/修复该项目，技能副本分叉也不推
metadata: 
  node_type: memory
  type: project
  originSessionId: 6621f257-f6cd-44e6-9d14-aaf569a241e9
  modified: 2026-09-17T13:23:33.592Z
---

**用户 2026-09-17 裁定**：Idiom-V5 **不打算迭代**，留在 `D:\ProgramData\Projects\Idiom-V5` 是因为电脑容量够，
并且它是当年开发失败的一个案例（存档价值）。追问原话："为什么还会排查该项目内不足的地方？"

**Why**：我曾把 `push.js --scan` 扫出的「V5 有 3 处技能副本分叉」列成待用户裁定项。那**不是**对 V5 的审查，
是目录扫描的副产物——`--scan <父目录>` 只下一层、认 `.hos-ralph-framework` 标记即收，V5 恰好在
`D:\ProgramData\Projects` 下且有标记。V5 既然封存，这 3 处分叉**不构成任何待决事项**（也因为它被 git 跟踪，
推等于改另一个仓库的受版本控制文件）；此项**已关闭**。

**How to apply**：对 V5 不主动跑任何体检/修复/推送；`push.js --scan` 的输出要从「存档项目」角度过滤
（工具目前无 `--exclude`，V5 会反复以噪声形式出现）。判「要不要动一个项目」先看它是否还在迭代。

相关：[[framework-positioning-incremental-iteration]] [[toolchain-evaluation-idiom-v6]]
