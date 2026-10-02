---
name: forgecouncil-payload-scope-2026-10
description: 载荷范围默认只带本项目+还原时记忆改写到本机slug；现有载荷仍是旧范围，待 SURFACEPRO 重新打包
metadata:
  node_type: memory
  type: project
  originSessionId: 843a23e5-5ad8-45a6-b716-806eebbe0730
  modified: 2026-10-02T09:38:19.857Z
---

2026-10-02 新机（`D:\Projects`）部署时，`restore-migration.ps1` 把 13 个项目目录
（12 个是别的项目）+ 8 个哈希命名的 council 技能副本（`Cu4Oo2k3` 等）带回了新机，
而这些记忆用户此前特意删过。已修（commit `771f15c` + `d0fdef9`，两个都在 `main` 上）。

**唯一仍未完成的事**：仓库里 `migration/` 载荷**仍是旧范围**（打包于 2026-09-28 10:12，
主机 SURFACEPRO）。收窄只能由持有数据的机器执行：

```
老机: git pull -> powershell -File scripts\pack-migration.ps1 -> git add migration && commit && push
新机: git pull
```

不要手工删载荷里的目录（下一次打包会整棵清空 `claude-home/` 重建，手工删会让
`MANIFEST.txt` 计数与内容对不上）。在此之前 `verify-deployment.ps1` 的
`payload scope` 两条会 FAIL——那是如实报告。

**两个反直觉的点**（代码注释里有，但容易再次踩）：
1. 载荷目录名由**打包机**的绝对路径推出（`D--ProgramData-Projects-ForgeCouncil`），
   Claude Code 只读 `~/.claude/projects/<本机 slug>/memory/`（`d--Projects-forge-council`）。
   所以「只收窄范围」还不够：不把落点改写到本机 slug，文件在盘上而助手照样空白。
   本机残留 `~/.claude/projects_orphan_backup_20261002/`（11 个旧名目录）就是那次手工修的产物。
2. `pack-migration.ps1` 的 `-RepoRoot` 若带尾部分隔符（PowerShell 补全会自动加），
   原来推出的 slug 匹配不到任何目录，而那条"没找到本项目记忆"的警告本身是畸形写法
   （`Write-Warning (expr) + "text"`），在 `ErrorActionPreference Stop` 下抛
   ParameterBindingException 直接中断打包，警告永远不打印。

**Why:** 「载荷即快照」——还原会把载荷里有的东西全部落回，所以删过的东西会复活；
范围判定与落点判定是两件事，只做前者等于没修好。

**How to apply:** 改这三个脚本时记住判定只有一份（`scripts/lib/payload-common.ps1`），
不要各自复制；验证载荷范围直接跑 `verify-deployment.ps1` 的 `payload scope` 段。
相关：[[forgecouncil-migration-payload-2026-09]]、[[forgecouncil-machine-deployment-2026-09]]。
