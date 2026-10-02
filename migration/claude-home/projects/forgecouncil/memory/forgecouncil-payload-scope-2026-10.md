---
name: forgecouncil-payload-scope-2026-10
description: 载荷已在本机按新范围重打(2026-10-02)；映射存在的唯一理由是 Claude Code 用绝对路径 slug 存 memory
metadata:
  node_type: memory
  type: project
  originSessionId: 843a23e5-5ad8-45a6-b716-806eebbe0730
  modified: 2026-10-02T12:51:03.514Z
---

2026-10-02 新机（`D:\Projects`）部署时，`restore-migration.ps1` 把 13 个项目目录
（12 个是别的项目）+ 8 个哈希命名的 council 技能副本（`Cu4Oo2k3` 等）带回了新机，
而这些记忆用户此前特意删过。已修（`771f15c` + `d0fdef9`），并且**载荷已在现役机器上重打**
（`a632486`）：12 个别家 memory 目录与 8 个技能副本随重打消失，
`verify-deployment.ps1` 从 2 条 FAIL 变成 ALL CHECKS PASSED。老机器 `SURFACEPRO`
（`D:\ProgramData\...`）不再参与，路径不再需要与它一致。

重打时逐文件比对确认无损失：`projects/forge-council/reports/` 少了 197 个文件，全都是
`Topic: Should we adopt Kubernetes?` 的冒烟产物、没有一个对得上现存 session（与 9 月清掉的
427 个 pytest 泄漏会话同源）；留下的 5 个正好对应 5 个真实 session。旧载荷仍在 git 历史里
（`3e42263` / `771f15c` / `d0fdef9`）。

**映射存在的唯一理由**：Claude Code 把持久记忆按**绝对 cwd 的 slug** 存
（`~/.claude/projects/d--Projects-forge-council/memory/`），所以载荷里那份记忆落在打包机的
slug 名下、换个路径就没人读——这才需要"按项目名认出它 + 改写到本机 slug"。**路径一变，
映射就重新变成歧义来源**，用户已就此提问，方向待定：
（A）记忆权威副本进项目、Claude 目录用 Junction 投影（有被真目录顶掉的风险，Quant 的
工具已记录过同类失效）；（B）载荷改用**项目名**作键、去掉猜后缀，只保留一次确定性改写；
（C）维持现状。三个脚本共用 `scripts/lib/payload-common.ps1` 里的判定，动哪个都从那里改。

**两个反直觉的点**（代码注释里有，但容易再次踩）：
1. 光收窄范围不够：不把落点改写到本机 slug，文件在盘上而助手照样空白。本机残留
   `~/.claude/projects_orphan_backup_20261002/`（11 个旧名目录）就是那次手工修的产物。
2. `pack-migration.ps1` 的 `-RepoRoot` 若带尾部分隔符（PowerShell 补全会自动加），
   推出的 slug 匹配不到任何目录，而那条"没找到本项目记忆"的警告本身是畸形写法
   （`Write-Warning (expr) + "text"`），在 `ErrorActionPreference Stop` 下抛
   ParameterBindingException 直接中断打包，警告永远不打印。

**Why:** 「载荷即快照」——还原会把载荷里有的东西全部落回，所以删过的东西会复活；
范围判定与落点判定是两件事，只做前者等于没修好。

**How to apply:** 验证载荷范围直接跑 `verify-deployment.ps1` 的 `payload scope` 段；
重打必须在持有权威数据的那台机器上跑（现在就是本机）。
相关：[[forgecouncil-migration-payload-2026-09]]、[[forgecouncil-machine-deployment-2026-09]]。
