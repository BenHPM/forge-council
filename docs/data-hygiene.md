# 数据卫生守则（评审会话与经验数据）

本文档记录 ForgeCouncil 评审数据的分层结构、历次污染事件与清理规则。
所有"删除/审计评审数据"的操作都应遵守这些规则。

## 数据分层

| 层 | 位置 | 内容 | 特点 |
|----|------|------|------|
| 会话层 | `~/.forge-council/projects/<项目>/forge_council.db` | discussions / discussion_rounds / meta_reviews + sessions/ reports/ Markdown 产物 | 按项目隔离 |
| 成长层 | `~/.forge-council/growth/experiences.db` | L1 专家经验（含 project_name 标签） | 跨项目共享，L2/L3 聚合的唯一数据源 |

两层通过 `experiences.session_id = discussions.id` 关联。**删除会话必须同步删除对应经验**，否则产生孤儿经验，污染 `count_sessions` 与 L2/L3 聚合。

## 污染事件实录（2026-09-09 清理）

| 类型 | 规模 | 根因 |
|------|------|------|
| pytest 泄漏 | forge-council 库 374 条 test 假会话 | 测试构造 store/engine 未传显式路径，落到默认数据根；`tests/conftest.py` 现有 autouse 隔离（commit 00a5fba） |
| 调试残留 | quant 库 15 条 rounds=0 空壳 + 4 条连通性测试（2026-08-13 CLI regression 调试日） | 重试崩溃每次都落库，空壳与真实会话不可区分 |
| 渲染测试 | hos-ralph 库"测试话题 │ box-drawing"等 3 条 | GBK 修复期的验证运行，话题以"测试"开头 |
| L1 错标 | 3 条经验标 `documents` 实属 hos-ralph | CWD autodetect 与显式 --data-dir 分叉（已修，engine 级 project_name 贯通） |

## 污染事件实录（2026-10-25：思考块泄漏进报告与 L1）

| 类型 | 规模 | 根因 |
|------|------|------|
| L1 position 是计划前言 | 115 条中 74 条（64%），其中 58 条已校准 | `extract_response_text` 把 `thinking` 块和正文块拼在一起；`_record_experiences` 直接取首行，于是 "The user wants…/Let me draft…" 成了专家立场 |
| 报告/综合含思考前言 | 2026-10-24 两次调用分别 48 / 32 处 | 同上：轮次上下文、synthesis、落盘报告都拿到了拼接文本 |
| 项目归属错位 | cc-connect 的部署对齐评审落在 `forge-council` 库 | 调用方为了执行 CLI 而 `cd` 进本仓库；数据身份只看 CWD 的 git origin |

处理：`extract_response_text` 改为优先正文块、仅无正文时回退思考块；新增
`data_quality.py`（前言检测 + 旧数据标记法修复）；`forge-council audit --repair`
修复 60 条可从会话响应重建的 L1 文本，并**重置这 60 条的 L2 校准**（旧 outcome
是对着前言判的，必须重判）。14 条响应里找不到判据标记、无法重建，用
`audit --delete-unrepairable` 删除并从基线 prune（其中 13 条带着基于噪声的校准）。

## 规则

### R1：测试永不触碰真实数据根

`tests/conftest.py` 的 `_isolate_data_roots` autouse 夹具将 `DEFAULT_DATA_ROOT` /
`GROWTH_DATA_ROOT` 重定向到 tmp_path。两个常量都在调用时读取，monkeypatch 模块属性即可。
**新增绕过默认数据根的代码路径时，必须先确认夹具覆盖它。**

### R2：测试会话判定必须中英双语

只匹配英文（`test`/`save test`/`test topic`）会漏掉中文测试话题。
判定词表至少包含：`test`、`测试`、`冒烟`、`smoke`、`marker-check`、`save test`。
注意控制台是 GBK：涉及中文话题的审计脚本必须写入 UTF-8 文件再读，不要直接 print。

### R3：rounds=0 空壳不算数据

0 轮会话没有任何讨论内容，也不产生经验，只占会话计数。审计与去重时直接删除；
若反复出现 rounds=0，说明引擎在轮次开始前崩溃——先修崩溃路径，而不是留壳。

### R4：重复话题保留最完整记录

同一话题多次重跑（重试、断点续跑）产生的重复，按分保留一条：
`has_synthesis*2 + rounds + meta_reviews*2 + has_experiences`，同分取最早
（首轮成功即权威）。落选会话连同其经验与 Markdown 产物一并删除。

### R5：删除前备份，两层同步删，删后校验孤儿

1. 备份 DB 到 `%TEMP%/<name>-db-backup-<date>.db`；
2. 会话层删 discussions/discussion_rounds/meta_reviews 三表 + sessions/、reports/ 内以该 id 结尾的 .md；
3. 成长层删 `experiences where session_id in (deleted)`；
4. 校验：`select distinct session_id from experiences` 减去所有库的 discussions id 集合应为空。

### R6：门槛基于真实底册

`calibrate/evolve --min-sessions` 的数据门槛只在真实底册上有意义。审计底册时
以本档"基线快照"为对照，异常增长（如一夜多出数百会话）先查测试泄漏。

### 自动检查（2026-10-02 起）

R3 与 R5 不再只靠人记得：`scripts/verify-deployment.ps1` 的 `data hygiene` 段直接读库。

| 检查 | 判据 | 结果 |
|------|------|------|
| 空壳（R3） | 任一项目库 `discussions.rounds_count = 0` | **WARN** + 打印 id（provider 故障后出现属正常，清掉即可） |
| 孤儿经验（R5） | 成长层 `experiences.session_id` 不在任何库的 discussions 里 | **FAIL**（说明删会话时没同步删经验，直接污染 L2/L3 底册） |
| L2 队列（R6） | 成长层 `experiences.calibrated_at is null` 的条数 | **WARN** + 条数（待校准是工作量不是缺陷；但**迁移前应先校准**，否则会话一旦被 `-Prune` 掉，证据就没了） |
| 已删内容残留（R7） | 各库 `freelist_count x page_size` | **WARN** + MB（>512 KB 才报） |

### R7：删除要真的消失（VACUUM）

`auto_vacuum=0`（本仓库默认）下，删除行只在逻辑上消失：页面留在文件里、**内容也还在**，
并会随载荷迁到新机器。实测 2026-10-02：7.2 MB 的库里有 **2.0 MB** 是已删会话的残留
（quant 库 44%）。三条纪律：

1. **pack 对载荷里的库副本做 `VACUUM`**——顺带把 WAL checkpoint 进主文件，否则未
   checkpoint 的已提交页面根本不在 .db 里，拷过去就丢；
2. 本机库按需 `VACUUM`（先备份；只重写文件，不改变可见数据）；
3. 删除会话时同步删经验（R5），并把所在库回收掉——否则刚删的内容又留在文件里。

R4（重复话题保留最完整一条）仍是人工判断，没有自动化——它需要语义判断，规则化会误伤。

### R8：L1 文本必须是立场，不是模型的提纲

`position` 若以 "The user wants / Let me / We need…" 开头，说明捕获到的是思考块或
计划前言。L2 会把它当立场评分，L3 会据此进化角色——噪声会被放大成"经验"。
新数据由提取层保证；旧数据用 `forge-council audit` 自查，`--repair` 修复并重置校准。
修复后必须重跑 `forge-council calibrate --all`，否则成长层会缺一段 L2。

## 基线快照（2026-09-09 清理后）

| 项目 | 会话 | 备注 |
|------|------|------|
| quant | 11 | 含 D1–D5 维度评审、regime 加速、交易方式勘探 |
| hos-ralph | 6 | 架构评审、AI 执行协议、Idiom-V6 工具链评估 v1–v3 |
| forge-council | 5 | SQLite vs PostgreSQL、自架构评审、3 次冒烟验证 |
| noteforge | 3 | 执行可靠性、质量系统、P0 修复验证 |
| balloonstamp | 2 | 整体设计、推进合理性 |
| cc-connect | 1 | AI 执行链路可靠性 |

成长层：83 条经验全部 calibrated（quant 34 / hos-ralph 15 / noteforge 12 /
forge-council 10 / balloonstamp 8 / cc-connect 4），0 孤儿。
