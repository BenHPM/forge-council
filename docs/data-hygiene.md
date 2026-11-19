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

### 自动检查（2026-10-02 起；2026-11-04 扩展）

R3 与 R5 不再只靠人记得：`scripts/verify-deployment.ps1` 的 `data hygiene` 段直接读库。

| 检查 | 判据 | 结果 |
|------|------|------|
| 空壳（R3） | 任一项目库 `discussions.rounds_count = 0` | **WARN** + 打印 id（provider 故障后出现属正常，清掉即可） |
| 孤儿经验（R5） | 成长层 `experiences.session_id` 不在任何库的 discussions 里 | **FAIL**（说明删会话时没同步删经验，直接污染 L2/L3 底册） |
| L2 队列（R6） | 成长层 `experiences.calibrated_at is null` 的条数 | **WARN** + 条数（待校准是工作量不是缺陷；但**迁移前应先校准**，否则会话一旦被 `-Prune` 掉，证据就没了） |
| 已删内容残留（R7） | 各库 `freelist_count x page_size` | **WARN** + MB（>512 KB 才报） |

`forge-council audit` 覆盖的失败类（全部有回归测试）：

| 检查 | 判据 | 处理 |
|------|------|------|
| 计划前言（R8） | position 以 "The user…/Let me…" 开头 | `--repair` 重建并重置 L2 |
| 标题当立场（R9） | position 以 `#` 开头 | `--repair` 重建并重置 L2 |
| 思考泄漏（R9） | reasoning 以 "Then…/Let me…/We need…" 开头 | `--repair` 重建并重置 L2 |
| 截断（R9） | position/reasoning 正好 200/300 字 | 重建并**保留** L2（旧文本是新文本的前缀） |
| 元评审空返回（R12） | 六组字段全空且无 `META_REVIEW_ERROR` | WARN + 会话 id |
| 测试话题（R2） | 短话题（≤200 字）命中 test/smoke/测试/冒烟 | WARN + 条数（不自动删） |
| 校准无区分度（R10） | 角色 ≥10 次校准且 0 次 rejected | WARN + 角色名 |
| 长期未校准 | 未校准且创建超过 7 天 | WARN + 条数 |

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

### R9：标题不是立场

`## Scope Guard`、`## 核心决策问题与范围界定`、`## 1. Substantive Position（…）`
这类 Markdown 标题只是结构，不是专家立场。`position` 以 `#` 开头说明提取层把
标题当成了答案；L2 会拿标题去评分，L3 会学到"专家只写标题"。

- 新数据：`_position_and_reasoning` 跳过任意标题，只保留带判词内容的一行
  （如 `## Verdict: Reject`）。
- 旧数据：`forge-council audit --repair` 从会话响应重建，列为"Heading positions"。
- 同类：`reasoning_summary` 以 "Then table…/Let me…/We need…" 开头也是思考泄漏，
  audit 的 "Leaked-thinking reasoning" 会列出。

### R10：L2 必须有真实结果，否则只是"与综合意见的一致度"

校准的 outcome 证据默认取本次 synthesis。这不是事实真值：评审团集体错时，
坚持异议的专家反而会被判 `rejected`；而只要立场不与综合硬顶，就总能拿到
confirmed/partial。2026-11-04 审计：101 条校准里 **0 条 `rejected`**，说明信号
没有区分度。

- 推荐：讨论结果落地后用 `forge-council outcome --session-id <id> --result "..."`
  回填真实结果，再校准；L2 会把它当 ground truth。
- **回填会重置该会话的 L2**：如果周任务已经按 synthesis 校准过，`outcome` 会把
  该会话的经验清回未校准，下一次 `calibrate` 用真值重判——否则真值永远读不到
  （`calibrate --all` 只处理 `outcome IS NULL` 的行）。
- 自查：`forge-council audit` 的 "Calibration without discrimination" 会列出
  ≥10 次校准仍 0 次 `rejected` 的角色。看到就要检查是不是又退回了 synthesis 兜底。

### R11：L3 只增不减会稀释提示词

`evolve` 默认追加建议。追加本身是安全的（不会丢已有指导），但没有上限时，
同一句话会以不同措辞重复出现：2026-11-04 六个角色已到 1.6k–2.8k 字，
SystemArchitect 的 feedback loops / data contracts / operational readiness 各重复 2–3 次。

- 进化 prompt 现在给模型看**完整** perspective 与 framework（旧版只给前 500 字，
  模型看不到后半段，自然重复）。
- 去重从"句子子串"升级为 token Jaccard（阈值 0.7），能拦住改写型重复。
- 超过 `MAX_PERSPECTIVE_CHARS=2000` / `MAX_PROMPT_CHARS=3000` 时做**确定性**收缩：
  先去重，再保留头 40%（角色定义 / output contract）与尾 60%（最新规则），
  中间被省略的条数显式标注；`{perspective}` 永远保留在末尾。**不再让模型改写**——
  实测 cc-switch 对 4k 文本返回 17k–29k 字的自我分析，接受它只会让提示词更大。

### R12：元评审的空对象不是成功

模型在 thinking 里打转、`extract_json` 只找到 `{}` 时，旧解析器会返回一个
"全空但成功"的 MetaReview，`raw_response` 存着推理文本，covered/signals/gaps
全空。2026-10-24 quant 出现过一次。现在全空对象按解析失败处理：触发一次修复重试，
仍失败则写入 `META_REVIEW_ERROR` 并由 audit 列为 "Empty meta-reviews"。

## 污染事件实录（2026-11-04：成长回路加固）

| 类型 | 规模 | 根因 |
|------|------|------|
| L1 position 是标题 | 15/121 | 提取层只跳过裸 `## Position`，不跳过其他标题 |
| L1 reasoning 是思考 | 4/121 | `derive_experience_text` 只看首行，reasoning 取后续 4 行 |
| 旧 200/300 字截断 | 89/121 | 存储上限把多从句判词切在半句 |
| 元评审全空 | 1 条 | 全空对象被当作成功解析 |
| 校准无区分度 | 3 个角色 | outcome 永远取 synthesis，101 条 0 rejected |
| L3 提示词膨胀 | 6 个角色 | 进化只看前 500 字 + 子串去重 + 只追加 |
| 输出截断 | 最近 4 次评审中 2 次 partial | member 8192 / summary 2048 仍是绑定上限 |

处理：提取层标题感知 + 400/600 字上限；`audit` 新增 6 类检查与两类修复
（错误文本重置校准、纯截断扩展保留校准）；元评审空对象判失败；新增
`forge-council outcome` 回填真实结果；L3 全量视角 + 相似度去重 + 2000 字合并；
member/summary 上限抬到 16384/4096。全部有回归测试（`tests/test_growth_hardening.py`）。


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

### 基线快照（2026-11-19 清理后）

成长层：145 条经验全部 calibrated（confirmed 86 / partial 56 / rejected 2 /
superseded 1），0 未校准、0 孤儿、0 标题立场、0 思考泄漏、0 测试话题。
2026-11-19 按 R5 删除了 3 个冒烟会话（`Smoke test` / `smoke2` / `marker-check`）
及其 3 条经验、6 个报告文件，并用 `growth-export --prune` 从基线移除；同日
重建了 1 条空元评审（2026-10-24 quant `d0690a5b4215`），空元评审归零。
L3 覆盖 7 个角色。`audit` 仍提示 3 个角色（SoftwareDeveloper / DevOpsEngineer /
TheOpponent）≥10 次校准且 0 次 `rejected`——这是合成意见兜底的语义限制，
不是数据缺陷；用 `forge-council outcome` 回填真实结果后再校准即可改善。
