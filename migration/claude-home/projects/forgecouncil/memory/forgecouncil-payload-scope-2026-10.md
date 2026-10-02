---
name: forgecouncil-payload-scope-2026-10
description: 载荷记忆改用项目名作键(与路径无关)、落点仍改写到本机slug；越界载荷与坏还原残留已清、载荷已在本机重打
metadata:
  node_type: memory
  type: project
  originSessionId: 843a23e5-5ad8-45a6-b716-806eebbe0730
  modified: 2026-10-02T13:00:55.822Z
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

**映射这件事的结论**（2026-10-02 用户拍板）：Claude Code 把持久记忆按**绝对 cwd 的 slug** 存
（`~/.claude/projects/d--Projects-forge-council/memory/`），那是它唯一会读的位置，所以
"落点改写到本机 slug" 这一步省不掉；但"认出哪个目录是本项目"不必靠猜。载荷现在把本项目
记忆固定存成 `claude-home/projects/<项目名>/memory`（本项目即 `projects/forgecouncil/memory`），
与路径无关、精确相等即认，后缀猜测已删（`4e2f980`）。**记：仓库路径一变 slug 就变，凡是拿
slug 当标识的地方都会重新变成歧义来源。**

同理已清掉的残留：`~/.claude/projects_orphan_backup_20261002/`（224 文件 1.5MB，坏还原的产物；
Quant/NoteForge 两份先逐文件比对确认是本机副本的重复，其余只剩 git 历史）与
`~/.forge-council/projects/.trae`（Trae 编辑器目录被注册成项目，下次在里面跑还会再生）。

**后续（commit `b37cdf5`）**：载荷现在也带 `config.yaml`（gitignored ⇒ 载荷是它唯一通道），
密钥模式表扩到 10 条并逐条正样本自测，迁移脚本有了进仓库的端到端测试台
（`scripts/test-migration.ps1`，含故意破坏必须 FAIL 的用例）。

**两个反直觉的点**（代码注释里有，但容易再次踩）：
1. 光收窄范围不够：不把落点改写到本机 slug，文件在盘上而助手照样空白——2026-10-02 那次就是
   手工修的这一步。
2. `pack-migration.ps1` 的 `-RepoRoot` 若带尾部分隔符（PowerShell 补全会自动加），
   推出的 slug 匹配不到任何目录，而那条"没找到本项目记忆"的警告本身是畸形写法
   （`Write-Warning (expr) + "text"`），在 `ErrorActionPreference Stop` 下抛
   ParameterBindingException 直接中断打包，警告永远不打印。

**Why:** 「载荷即快照」——还原会把载荷里有的东西全部落回，所以删过的东西会复活；
范围判定与落点判定是两件事，只做前者等于没修好。

**How to apply:** 验证载荷范围直接跑 `verify-deployment.ps1` 的 `payload scope` 段；
重打必须在持有权威数据的那台机器上跑（现在就是本机）。
相关：[[forgecouncil-migration-payload-2026-09]]、[[forgecouncil-machine-deployment-2026-09]]。
