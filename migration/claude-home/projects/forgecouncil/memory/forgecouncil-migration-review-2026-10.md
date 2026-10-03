---
name: forgecouncil-migration-review-2026-10
description: 7 专家迁移评审的结论与核实结果；P0 三件已落地(b37cdf5)，引擎侧三件与迁移大改待办
metadata:
  node_type: memory
  type: project
  originSessionId: 843a23e5-5ad8-45a6-b716-806eebbe0730
  modified: 2026-10-02T14:23:48.654Z
---

2026-10-02 用本机（MATEBOOK-X-PRO，provider = cc-switch 的 OpenCode Go）跑了 7 专家 × 3 轮评审，
话题「通过在线仓库迁移这套系统还缺什么」，会话 id `390bebf29602`，报告在
`%TEMP%/forge-council-review/report.md`（388 KB，含简报与证据包）。评审产出 7 条 P0 / 7 条 P1 / 5 条 P2。

**它的结论**：仓库只对「不可变文本」是正确的载体（引擎/skill/`growth/` 文本基线 = 批准）；
密钥与可变实例状态不该走这条路；会话/数据载荷在 P0 闸门落地前暂停迁移。唯一产品级分歧：
WebResearcher 主张把会话库降级为「可丢弃缓存」只迁 `growth/`——会动摇 L2/L3 的"真实底册"承诺，
**这个决定没人拍板，是待办里的第一决策项**。

**我核实后的修正**（模型输出不能当事实）："密钥已入库"不成立（cc-switch 从未被追踪，
载荷里 settings.json 是 `PROXY_MANAGED` 占位符，全历史无真 key）；"载荷无 manifest/hash" 半对
（只有 growth 两个文件有）；"需 tombstone" 半对（pack 已整棵重建，但 restore 仍是只增不删）；
"迁移脚本零测试" 成立（已修）; "project_id 不稳定致 L1 错标" 是旧账（8 月已改 origin 指纹）。

**已落地（batch 1，commit `b37cdf5`，65 条脚本测试 + 445 条 pytest 全绿）**：
① 密钥模式扩到 10 条并**逐条正样本自测**（原来 `oc_sk_`/`ccs-` 两类真前缀全漏），
pack 扫描前先证网、verify 新增 `no credentials in payload`；
② `config.yaml` 入载荷（gitignored 导致它是唯一通道；pack 抄、restore 本地没有才放、verify 缺则 FAIL）；
③ `scripts/test-migration.ps1` 端到端测试台进仓库（含"故意破坏必须 FAIL"用例）；
④ 顺带修：restore 校验不等即中止（原来只警告然后照拷）、pack 在非 git 仓库不再中断。

**已落地（batch 2 + 3）**：
- 输出上限可配（`output_max_tokens`，默认 4096/256/16384）+ **截断聚合到会话层**
  （`partial_reasons` + `completion=partial`）——实测那套上游 7/7 成员与 7/7 摘要全员打满；
- 元评审**模板回显防护**（`is_template_echo`：全 `...` 或 attribution 全是 `RoleN` → 视作解析失败走修复重试）；
- `growth/` 导出改 LF（消除 Windows 上每次导出都整文件 CRLF diff）；
- verify 新增 `data hygiene` 段（R3 空壳 WARN + id / R5 孤儿 FAIL）；
- restore 新增 `-DryRun`：**写原语被替换成记录器**所以物理上写不了（不是逐处判标志位），
  校验仍在前、坏载荷不给计划；已知边界写进文档：**restore 只增不删**（墓碑/-Prune 待决策）。
- 提交：`6069c62`（引擎三件）、`b042d8e`（干跑）。三关全绿：pytest 461、脚本测试 76、verify ALL CHECKS PASSED。

**已落地（batch 4 + 5，commit `501fdf3` / `2f519f3`）——"会话层迁不迁"这一项的答案**：
保留会话层（它是 L2 的输入：`calibration.py` 用 `store.load(session_id)` 读 synthesis；降级为缓存
会让未校准经验永远无法校准），但**传输改成按 id 合并**（`scripts/lib/merge_sessions.py`）：
默认并集（只加不减、幂等）/ `-Prune` 载荷权威（删本机多出的会话+逐字稿+经验，R5；空归档拒绝执行）
/ `-Force` 整树替换（先备份）；载荷里没有归档的本机项目一律保留并报告。顺带：
- 载荷不再带 `reports/*.md`（派生品，1.24 MB）→ 新增 `forge-council report --id <id>` 重渲染；
- pack 对载荷里的库副本 `VACUUM`（WAL checkpoint + 自由页回收；实测活库 7.2→5.2 MB，
  且"已删内容"不再随载荷走）；活库已 VACUUM（备份在 `%TEMP%\pre-vacuum-*.db`）；
- verify 新增：L2 待校准队列、可回收空间、**载荷里不得有 SQLite 边车**（只读打开 WAL 库会重建，
  我自己就踩过一次）；
- 本机回路跑通：`calibrate --all` 把队列从 9 清到 0（92 条经验），`evolve --all --apply` 发布 6 个角色到 `growth/`。
三关：pytest 478、脚本测试 88、verify ALL CHECKS PASSED；载荷 21.8 MB → 19.3 MB，
**31/31 场会话可按 id 完整还原**（用空目录端到端验过）。

**最后一批（commit `babba70`）**：载荷载体定为**留在仓库里**（实测 `.git` 19.76 MiB ≈ 载荷本身，
而载荷的 56% 是 10.9 MB 第三方技能——cc-switch 的 skills 表是空的，它们别处恢复不了），
改成把三条边界补齐：`.gitattributes` 标 `linguist-vendored`；文档写明**交接时才重打载荷**
（并集语义让陈旧载荷无害，而每次重打都把载荷写进历史）；新增 §9「公开前清理清单」。
另按 R4/R5/R7 清掉重复的连通性会话（保留最早那场），并踩到一条纪律：
**删除后要让文本基线对齐必须 `growth-export --prune`，且前提是 `only_local = 0`**，
否则 import 会把它带回来 / 会把别机器未吸收的条目镜像掉——已写进 docs/growth-baseline.md。

**收尾补齐（commit `f85a413`）**：那 10.9 MB 第三方技能（载荷 56%，且别处恢复不了——本仓库只有
7 个 council 技能、cc-switch 的 skills 表为空）我原先只当"产品取舍"推回，漏了不需要决策的一半：
**可审计性**。现在 verify 报两张单——"payload skill inventory"（57 个 / 8.9 MB 内容）与
"local skills captured by payload"（WARN：本机有、载荷没带的技能 = 搬机器会静默丢掉它）。
另：跨会话记忆随项目走是**设计如此**（另一个会话为提醒其他项目写的那份 provider 兼容记忆，
与其他项目的同族修复都已在各自项目完成），不需要改行为。

**技能策略（2026-10-03，commit `f2fd47b`）**：用户定调"新机**有用才安装**，不再追求多而大"。
于是：**必需技能**（判据＝被指令文件引用，目前只有 `vision`——全局 CLAUDE.md 的识图路径）
默认安装；其余 52 个第三方技能（8.9 MB）随载荷带但**不默认装**，用 `-Skill a,b` / `-AllSkills` 按需装。
登记表 `docs/skills-inventory.md`（工具 `scripts/skill-inventory.py` 可重生成；注意判 junction 要用
`os.lstat`，`stat` 会跟随链接）。清点时发现并修掉一个真隐患：4 个 Quant 技能是 **junction**
（`D:\Projects\Quant\.claude\skills\*`），载荷原本把 robocopy 跟随链接拷进去的**副本**带上，
新机器会还原成真目录 → 之后 Quant 再也挂不上链接、技能静默脱离源仓库。

**归属划分（2026-10-03，commits `d76f0f7`(workstation) / `a8c0f8a`）**：本机**已有**机器级仓库
`D:\Projects\workstation`（`BenHPM/workstation`：`inventory.json` 机器级清单 + setup/verify/carry-check +
`carry.md`/`gotchas.md`/`projects.md`，三层模型＝项目级/机器级/不可自动化）。按它自己的判据
（"已有或极可能有第二个消费者" → 基础设施），**技能清单与策略搬去了它那里**（`skills.md` +
`skill-inventory.py`），forge-council 只留**承载方**角色（pack 带、restore 按 `$essentialSkills` 装、
verify 报四行）。载荷 `MANIFEST.txt` 现在自述 `Owner:` / `Infra docs:` 两行——新机据此判断手里的东西是什么。
另：workstation 的 `carry.md` 早就写明"skills/agents 是 junction、别拷、robocopy 会实体化并脱钩"，
比 forge-council 的打包脚本早对了一天（已修）。**未做**：让 workstation 的 `inventory.json` 真正"执行"
技能策略（目前是文档级约定，不是安装器强制）。

**做进机器级机制（2026-10-03，commits `8a6f0e7` / `c988c4c`）**：用户原则——"发现属于基础设施的就
**及时**放进去，不然后续用到再整理更费时间和精力"。于是技能策略不再是文档约定：
- `workstation/inventory.json` 新增 `claude-skill-essential`（required，探
  `~/.claude/skills/vision/SKILL.md`，install.hint 指向承载方的 restore）→ `setup.ps1 -Check`
  直接报 `[OK] claude-skill-essential`，`verify.ps1` 随之内建；新机缺它会在机器级验收就不过。
- `carry.md` 补引擎本机配置行；`gotchas.md` C4 补上当年缺的那半（调用方补头、四种调用判别、
  别把 4xx 说成代理不可达）。
- **顺手修掉一个真缺陷**：workstation 自己的模型探针原本就 FAIL 在同一个坑上（探针不带
  `x-opencode-session`）＝机器级验收在本机根本过不去。改为把探针契约声明在
  `inventory.json` 的 `cc-switch.probe`（裸 tier 名 + 所需请求头），探针读它；现在
  `[OK] model call HTTP 200 model=sonnet -> deepseek-v4.1-flash`，机器层 0 FAIL（剩 2 条 FAIL 是
  cc-connect 的 Phase A 守卫＝设计如此）。
- 机制：并行会话当时在改 `gotchas.md`（他们随后自己提交了 390a63d/3918397），我用
  `git update-index --cacheinfo` 只把我的那处对齐到 HEAD 提交，没把他们未完成的东西卷进来。

**待办（只剩这些，且都需要人判断）**：
- 52 个按需技能里哪些**实际在用**（用得上就加进 `$essentialSkills`）；`vision` 与 HOS 的视觉能力
  可能重复，待 HOS 落地裁决；`lark-*`(4.6 MB)+`doc`(3.3 MB) 占 90%，若确认没被本地改过且有公开来源
  可改为来源重装，否则载荷仍是唯一忠实副本。
- 第 4 项（`growth/` 来源签名）按"暂不做"处理——单写者私有仓库下 `git log` 已提供 provenance。
- 评审的 7 条 P0 / 7 条 P1 已全部落地或被显式否决（详见上面各批），无遗留。
- 决策项：会话层到底迁不迁（见上）、`growth/` 是否要来源签名（SecurityArchitect vs SoftwareDeveloper 分歧）。

相关：[[forgecouncil-payload-scope-2026-10]]、[[forgecouncil-migration-payload-2026-09]]。
