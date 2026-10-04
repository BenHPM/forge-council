---
name: forgecouncil-migration-review-2026-10
description: 7 专家迁移评审的结论与核实结果；P0/P1 全部落地，技能裁剪到 2 个；仅剩需人判断的待办
metadata:
  node_type: memory
  type: project
  originSessionId: 843a23e5-5ad8-45a6-b716-806eebbe0730
  modified: 2026-10-04T12:59:25.449Z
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

**载荷技能裁剪 + 政策感知检查（2026-10-03，commits `f486887` / `1283871`）**：并行会话把载荷从
52 个技能砍到 **2 个**（`rag-skill`/`verify`＝唯二没有公开出处的），其余改为按需从公开源装
（`npx -y skills add <repo> -y -g`）。**可回收清单的权威版本在 `workstation/skills.md`**（那张
"装回来"表），forge-council **读它、不复制它**。我做的两件事：
- **verify 政策感知**：原来"本机有、载荷没有"就 WARN，裁剪后那 7 个（docx/pdf/pptx/xlsx/
  feature-dev/frontend-design/skill-creator）是**设计结果**不是漂移。现在只对「既不在载荷、
  **又不可回收**」报警；表读不到时明说读不到（不猜）。lib 里加了 `Get-InfraSkillsDoc`
  （同目录兄弟仓库，无硬编码）+ `Get-RecoverableSkills`（容忍分组行：`lark-*`、`Anthropic … 6
  (docx/xlsx/…)`；"没找到权威源"的行跳过；表头行按"个数列以数字开头"排除）+ `Test-RecoverableSkill`。
- **pack 的另一半（我发现的真缺陷）**：pack 原本带"所有非 junction、非 council"的技能 ⇒ 在**装着
  那些公开源技能的机器上重打一次，就把裁剪撤销了**（载荷自述"只带没有公开源的"当场变假话）。
  现在 pack 也读同一张表，把可回收的留下并逐条报告，MANIFEST 记数。**表读不到时两者方向相反**：
  verify 不敢断言可回收（只 WARN）、pack 不敢丢数据（全带 + 告警）——各自安全方向。
  顺序有讲究：**junction 检查必须在可回收检查之前**，否则挂来的 `lark-*` 会被说成"公开源可装"
  （结论对、理由错，MANIFEST 分类跟着错）。
- 两个坑：.ps1 必须纯 ASCII（中文锚点用**码点**构造，`-join [char[]](0x88C5,...)`）；PowerShell
  双引号串里 `` `a `` 是 **BEL**，夹具写 markdown 反引号要用 `[char]0x60` 拼。
- 判据达成：verify **退出码 0** 且那 7 个不再报警（`local skills not in the payload 7 - 7
  reinstallable from public sources, 0 other`）；harness **114/114**；pytest **478**。

**夹具泄漏修复 + 临时残留清理（2026-10-04，commit `ceef741`）**：`%TEMP%` 里发现 12 个
`fc-migration-test-*`（10-02~10-03 调试期崩溃泄漏，4.1 MB）——崩溃时脚本底部清理到不了
（`ErrorActionPreference=Stop`）且**不吭声**，所以积累成隐形垃圾。修法三件：脚本级 `trap`
打印完整错误记录（trap 会吞掉 PowerShell 自带错误显示，必须 `Out-String` 才有位置）并报出
保留的夹具路径；启动时清扫**超过 24 小时**的兄弟夹具（并发运行的夹具只有几分钟大，不会误删）；
`-KeepFixtures` 现在会报路径。同时清掉 forge-council 在 `%TEMP%` 的全部残留（13 MB：夹具 +
更早的手写祖辈 `fc-scope-test-*`/`fc-*.ps1`、pre-vacuum 备份——内容已对照活库和 git 历史核实
冗余、评审包——`forge-council report --id` 可重生成）。三关：harness 114/114（清扫用植入的
3 天旧夹具验证过：删旧留新；崩溃路径用注入失败的副本验证：exit 1 + 位置 + 夹具保留）、
pytest 478、verify ALL CHECKS PASSED。注：`%TEMP%` 另有约 2600 个 `tmp*` 目录属**别的项目**
的测试泄漏（Quant 的 factor/ohlc、某 lecture 管道的 ep01.json 等），本仓库 0 命中，未动。

**评审落地后修的两个真缺陷（2026-10-04，commit `37faa4e`）**：用户跑完真实评审后发现两处——
① **`--context -` 用控制台编码读 stdin**（中文 Windows = GBK），管道进来的 UTF-8 上下文变乱码
（评审时踩到的坑）；`_read_stdin_utf8` 改读 `sys.stdin.buffer` 解 UTF-8，解不开才退回控制台编码并
在 stderr 告警。**GBK 坑是"一族"不是一条**：stdout/stderr 早已 reconfigure，stdin 当时漏了
（见 [[forgecouncil-gbk-encoding-bug]]）。② **`--context - --project .` 静默丢上下文**：Step 0 在判
`== '-'` 之前就把项目上下文拼到了字面量 `-` 上，导致管道文本被丢弃、话题里残留一个 `-`（在
hos-ralph 某会话的 md 里实证）；抽 `_build_context` 先解哨兵再拼项目上下文。另修 `store.save`
的 `except Exception` → `BaseException`（Ctrl+C 是 KeyboardInterrupt，窄子句放过它 → 0 字节
`*.md.tmp` 残留），并加 `_sweep_stale_tmp`（>1h 的 `.md.tmp` 清掉——硬杀时根本没有清理代码
运行）。三关：pytest 484、harness 114/114、verify ALL CHECKS PASSED。
**顺带发现的配置项**：那几场评审多个成员 `completion=partial` 是**输出上限打满**不是 bug
（`output_max_tokens`，当时的默认 member 4096/summary 256；**已在下一批上调，见文末**）。**我自己造的脏数据**：E2E 探针本意
用死端口快速失败，但 CLI 仍走了活的 cc-switch 代理，在**活数据目录**建了 2 场垃圾会话
（`870f41ce02a7`/`6d4181b8d23c`），已按 R4/R5 连带 6 轮 + 2 条 meta_review + 6 条经验 + 3 个 md
清掉并验零孤儿。**教训：E2E 探针必须用临时 `--data-dir`，别赌"会失败"。**

**待办（只剩这些，且都需要人判断）**：
- 52 个按需技能里哪些**实际在用**（用得上就加进 `$essentialSkills`）；`vision` 与 HOS 的视觉能力
  可能重复，待 HOS 落地裁决；`lark-*`(4.6 MB)+`doc`(3.3 MB) 占 90%，若确认没被本地改过且有公开来源
  可改为来源重装，否则载荷仍是唯一忠实副本。
- 第 4 项（`growth/` 来源签名）按"暂不做"处理——单写者私有仓库下 `git log` 已提供 provenance。
- 评审的 7 条 P0 / 7 条 P1 已全部落地或被显式否决（详见上面各批），无遗留。
- 决策项：会话层到底迁不迁（见上）、`growth/` 是否要来源签名（SecurityArchitect vs SoftwareDeveloper 分歧）。

**评审后跑 L2/L3（2026-10-04，commit `154d7da`）**：`calibrate --all` 把 7 条待校准清到 0
（98 条经验 / 29 场会话；Growth 队列现在空）。校准暴露出第三个真缺陷并已修：**空回包被当成
正常位置**——上游返回无 text 无 thinking 的响应，SDK 看来是干净的 `end_turn`（无异常），
`extract_response_text` 于是回吐 16 字符占位符 `[empty response]`，round 把它当成员发言存下，
`was_partial=0`、无 error（cc-connect `ec117ca2e858` 就这样丢了 SoftwareDeveloper 的整段
Round 1，直到 L2 说 "largely empty in Round 1" 才暴露）。修法：`is_empty_response` 在调用接缝
识别空包 → 抛 `EmptyResponseError` → 重试循环当瞬态重试（**不喂熔断器**，代理答得好好的只是没
答内容）→ 重试尽仍空则记为成员 error。**这类"看着成功其实空"的静默失败是本仓库反复出现的一族**
（对比评审模板回显、截断不标记）。

**用户拍板后的三件（2026-10-04，commits `c64d261` / `14ca3a8`）**：
① **输出上限上调** `member 4096→8192`、`summary 256→2048`（json 不变）——用户认可"会咬人的默认值
不是有界是静默征税"；顺带删掉接缝里那个漂移的 `max_tokens=4096` 默认值（未指定就吃 member 预算，
config.py 成为唯一定义处）。② **L3 `evolve --all --apply`** 6 角色（SystemArchitect/SoftwareDeveloper/
TheOpponent/DevOpsEngineer/QaTester/DataAnalyst）已发布到 `growth/role_overrides.yaml`（+11.5 KB，
只追加；但**加性设计会重复**——DataAnalyst 视角里 "Substantive Position First" 出现两次，是提示词
膨胀的代价，未去重）。③ **哨兵残留修复**：`--context -` 的 bug（见上）在**更早的会话**也留了痕——
扫描全部项目发现**共 3 场**（forge-council `390bebf29602` 10-02、hos-ralph `b9fa50a4569b` 08-21、
`6ea178baed0b` 10-04）的话题里各有一个孤立 `-` 行；在**源头**修掉（各项目 db 的 `discussions.topic`、
`growth/experiences.db`、渲染出的 `sessions/*.md`，并把 md 文件名里的 `注入-` 改回 `注入`），
`growth-export` 后确认**全库零残留**。→ 回答用户问："不用去 HOS 项目发消息"——那不是 HOS 仓库里的
东西，是 ForgeCouncil 自己的数据（`~/.forge-council/projects/hos-ralph/`），在这边直接改才对；
去 HOS 发消息只会触发一场**新**讨论，改不了已存的记录。备份在 `%TEMP%/fc-hos-fix-20261004/`。

相关：[[forgecouncil-payload-scope-2026-10]]、[[forgecouncil-migration-payload-2026-09]]。
