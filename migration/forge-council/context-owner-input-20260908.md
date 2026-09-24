# ForgeCouncil 复审上下文 — v3 定稿后用户补充信息核验（2026-09-08）

## 本轮定位

- 下方报告已经过两轮 ForgeCouncil 评审：首轮（20260907_b33f7cbf5c4e，3专家×3轮，条件性批准+6项条件）与定稿轮（toolchain-eval-v2-council-verdict-2026-09-07，3专家×2轮+元评审，B1-B5 阻断项+7建议），条件与阻断项已全部落实为当前 **v3 定稿**（见报告 §〇/§九）。
- 本轮任务：**项目所有者（用户）补充三点迭代期内幕信息**，请对照报告全文逐条核验其与 v3 归因的一致性、有无遗漏或冲突，并做最终裁决。

## 项目所有者补充说明（2026-09-08，原文）

> 在这个迭代过程中有些需要说明的地方：
> 1. 首先是在迭代之前框架进行了有效的重构，那么知识库也同步过，按理来说开发应该是有大量官方文档和SDK可参考的，但你提到执行效果较差。
> 2. 另外由于评审时提到需要大量上下文，靠当前的 glm 5.3 flash 不够用，支撑不了才换 glm5.3，但这个确实是很消耗 api 的额度，导致经常触发 5 小时上限，所以走走停停。
> 3. 另外就是视觉模型，当时在配置当前 api 用的是 doubao-seed-2.0-lite，当然现在已经改成了 glm 5.3 flash，也就是在迭代的时候，其实是支持视觉能力的，不知道是因为模型能力实战太差，还是未真实调用，亦或者是额度不够导致没办法很好的使用。

## v3 报告全文

（下方为 `docs/reviews/toolchain-evaluation-idiom-v6-2026-09-07.md` 全文）
# HOS-Ralph 工具链评估报告 — 基于 Idiom-V6 真实运行实证（v3 定稿）

> 日期：2026-09-07（v2 → ForgeCouncil 定稿评审 [B1-B5+7 建议项] → v3 定稿，见 §九）
> 证据来源：Idiom-V6 运行时痕迹（`.ralph/` 全量：main-log 311 行、expert-reviews.jsonl 51 条、failure-events.jsonl 33 条、12 个 loop-stdout 文件（当前+11 备份）、约 100 个 tmp-* 临时脚本、57 条 lessons-learned）+ HOS-Ralph 框架 git 历史（30 个修复提交）+ cc-switch 网关数据库（27190 条请求日志）+ 知识库全库盘点 + ForgeCouncil 评审两轮（20260907_b33f7cbf5c4e、20260907 定稿轮 toolchain-eval-v2-council-verdict）
> 背景：Idiom-V6（com.morning.idiom）2026-08-27 启动、09-05 最后一次 BLOCKED、09-06 Option A 人工收尾（55 任务全完成、四道门禁全过、收尾 29ba420、verified tag 至 v1.0.18）

---

## 〇、v2/v3 修订说明

v1 版三位争议点的归因已由专项取证裁决（原 v1 的 P0-2/P1-1/P2 表述有误或有缺口），ForgeCouncil 评审（3 专家 3 轮）提出 6 项修订条件，v2 全部落实；v3 落实定稿评审 B1-B5 阻断项与 7 项建议（对应 §九）：

| ForgeCouncil 条件（首轮） | 落实位置 |
|---|---|
| 1. P0-2 改"先诊断后建设" | 诊断已完成（§三），P0-3 重写为"API 查证确定性管道" |
| 2. P1-1 从健康分级改"经济性治理" | P1-1 重写（§七） |
| 3. 视觉门禁完整性升 P0 插桩 | P0-1 新增（§七），历史归因裁决见 §四 |
| 4. 新增安全工作流 | §七 P4 行（安全工作流条目） |
| 5. 新增度量基线 | §八 |
| 6. 报告原文归档评审记录 | §九 |

| 定稿评审阻断项（v3 落实） | 落实位置 |
|---|---|
| B1 §〇 映射表三处错引 + §四.3 悬空锚点 | 本节两表已修正 |
| B2 §六 BLOCKED 表 17 vs 20 调和 | §六表已按 main-log 实数重列（8+5+2+2=17，人工 /stop 移出注脚） |
| B3 §3.4 "抽查 5 API" 与 §3.2 表不一致 | §3.4 已改为 8 |
| B4 "空转迭代 ~40%" 缺操作性定义 | §六补定义与推导，§一/§八同步 |
| B5 P0-2 桩忠实性规格 + 跨层列名契约校验 | §七 P0-2 已增补 |

---

## 一、执行摘要

**确定性验证链（编译守卫 + check-engine）守住了底线；但 App 质量的上限由"行为有没有被验证"决定，而这恰恰是工具链的空白区。**

四个核心事实：

1. **全程最严重的缺陷全部逃过了四道门禁**——预置库列名契约断裂使 T019→T038 近 20 个任务期间真机上所有成语查询静默返回空；LIKE 口径错配命中 0；统计口径三服务分裂差一年数据。全部发生在"行为验证空白区"，靠 agent 手写临时脚本排查发现。
2. **专家评审门禁实质上没有运转**——51 条评审记录中 UNKNOWN 占 62.7%（32 条），FAIL 仅 1 条，全程只产出 1 条 CRITICAL；design-review 09-01 后被降级退出每轮。**主循环模型额度是空转主因：迭代期内 opus 槽 429 ×939 次、402 ×67、503 ×125（cc-switch 网关日志实数）——这是经济性问题，不是健康问题。**
3. **循环稳定性被外部模型成本与供给支配**——17 次 BLOCKED 中 10 次由评审门禁 UNKNOWN / API 探针失败触发（引擎归类"API/网关故障"，子因混合见 §六）；08-29 后 26 轮迭代中 10 轮未产出（38.5%，口径与推导见 §六）。
4. **25+ 个 tmp-sdk 手搓脚本的根因不是"缺工具"，而是"知识库从未接入工作流 + 知识库本身无 API 签名层"**（§三裁决）；**视觉链路的"不可用"前半程是路由假象（403×73，请求从未到达模型），后半程实战跑通**（§四裁决）。

结构性结论：**循环的完成判定链 = 编译过 + 静态门禁过 + 结构 dump 过 + 专家评审（63% UNKNOWN）+ 视觉审查（前半程失明）——没有任何环节真正回答"这个功能在真机上行为正确吗"。这就是 App 质量未达预期的工具侧根源。** 三个事件共享同一根因模式（ForgeCouncil 定性）：**门禁放行基于自我声明而非证据（fail-open）**。

---

## 二、质量问题实证清单

### 2.1 工具链抓住的（确定性层有效）

| 问题类别 | 抓住它的工具 | 证据 |
|---|---|---|
| 硬编码 fontSize 未走 token（TYPO-001）、DB insert 缺 try-catch（DATA-001） | check-engine | failure-events.jsonl 行 1-23 |
| 凭记忆写 SDK API（FontWeight.SemiBold、Row.gap()、SafeAreaType 大小写、IDataSource 方法名等 8+ 模式 50 条错误） | 编译守卫 | .ralph/errors.txt；lessons L75-105 |
| 废弃 API（promptAction.showToast、componentSnapshot、TextPickerDialog） | 编译守卫 | lessons L37/39/88 |
| vibrator 必填字段缺失（零引用服务被增量编译掩盖） | 全量构建（T050 才爆） | lessons L105 |
| QuoteService 实参/形参不匹配（未构建工作区提交前拦截） | 专家 arch-review（全程唯一 FAIL） | expert-reviews.jsonl 行 35 |
| AI 重复输出垃圾、声称完成但无源文件变更、假通过 | loop 引擎 quality-gate / ground-truth 校验 | main-log 行 19-22；failure-baseline.json falsePassCount=2 |

### 2.2 工具链抓不到、靠 agent 手工排查发现的（重灾区）

| # | 缺陷 | 为何四道门禁全漏 |
|---|---|---|
| 1 | 预置库 camelCase vs 服务层 SQL snake_case → T019-T038 真机查询全空 | node 等价模拟不涉及列名；schema 校验只验表不验列；querySql 报错被静默 catch |
| 2 | fallback DDL 与查询层列名不同源（跨层契约缺口，T054 才闭合） | 同上 + 编译期无跨层契约检查 |
| 3 | T054 误诊事故：4096B 空库头判为 fs.write 截断，真因是 getRdbStore 在另一路径新建空库 | 无设备侧文件取证工具，靠手写 tmp-db-diag 三文件对拍 |
| 4 | LIKE '%作谓语%' 对无前缀数据命中 0 | 数据语义问题，静态检查不覆盖 |
| 5 | 统计口径 month=0 三服务分裂（差一年数据） | 口径语义，编译/模拟都验不出 |
| 6 | 拼字消除算法 28/100 局 25 字不足、97/100 局缺档 | 算法正确性，靠 node 模拟 100 局抽样 |
| 7 | 暗色对比度手算 4.8:1 达标，脚本精算 4.24:1 不达标 | 无对比度检查工具 |
| 8 | 缓存先查后 ensurePool 冷启动必 miss；pushPathByName 数组包裹致 as number 静默失效；负 id 不还原错题本断源 | 运行时语义，等价模拟覆盖不全 |
| 9 | emoji_quiz.json 含声调字符、mapping 键数异常；idioms 5 条空拼音渲染空白行 | 无数据资产质量扫描器 |
| 10 | 骨架临时阈值（错 3 次红）与原型（错 2 次红）不符 | 工具无原型比对能力 |

### 2.3 最终可能未修/未闭合的

- check-engine 终态仍 WARN 30 + INFO 59（DEVICE-003 ×59 全部接受噪声）
- 视觉审查 home 页 UNKNOWN 按 FAIL 处理——视觉链路到循环结束都没在自动环内恢复
- quotes.json 书名出处缺失（PRD §3.6 无数据支撑），登记遗留
- dark/element/float.json 不存在（integration-summary WARN）
- T046 每日循环闭环集成始终带 [!] 标记；主日志终态 52 done/2 pending（收尾提交声称 55/55，靠 Option A 人工补完）

---

## 三、裁决一：知识库与 SDK 查证（P0-2 归因修正）

**v1 表述"缺 SDK 查证工具"不准确。工具与资源一直存在（本地知识库、devecocli docs search、SDK d.ts 三层），缺的是把它们接进循环的确定性管道，且知识库内容本身缺失 API 签名层。**

### 3.1 知识库现状（位置：框架仓 `knowledge-base/harmonyos/`）

- 规模：21,357 个官方示例 .ets（code-samples，GitCode 同步）+ 76 组件配方 + 27 版本说明 + 23 指南 + 3 anti-patterns；最后同步 2026-06-26（全量）/ 07-25（增量），早于迭代启动——**"迭代前已同步"成立**。
- 关键限制：code-index.json 是**路由索引**（每文件只存路径/import/≤20 属性名/≤10 行预览），不是签名库。README 自认 `api-reference/`（API 参考）与 `faq/` 为"计划中"从未同步。

### 3.2 API 覆盖抽查（对 Idiom-V6 实际踩坑 API）

| 抽查 API | 知识库能否回答 |
|---|---|
| FontWeight 枚举成员（SemiBold 不存在） | 查不到（无成员清单层） |
| Row.gap 存在性 | 查不到 |
| promptAction.showToast 废弃 | 查不到（version-notes 27 文档无此记录；SDK d.ts 有 @deprecated since 18） |
| showAssetsCreationDialog | 全库 0 命中 |
| getRdbStore | 仅路由级（可定位示例，无签名/废弃标记） |
| SafeAreaType 大小写 | **能查到**（AP-003 anti-pattern，08-02 生成）——但 agent 没消费到（见 3.3） |
| HMS kit 目录布局（hms/ets/kits vs openharmony/ets） | 查不到（lessons L73 是 agent 自己摸索的） |
| @useinstead 废弃标记体系 | 查不到（SDK 有 158 个文件含此标记） |

### 3.3 接入情况：设计上 4 个接入点，实际全部失效

1. **引擎注入（主路径）失效**：`engine/prompt-builder.js` `_injectKnowledgeBase`（L253-257）解析**项目内** `tools/doc-sync/knowledge-search.js`，不存在则**静默 return ''**——而 `init.ps1` 不分发 tools/doc-sync 与 knowledge-base 到项目。每次注入第一行短路，无 WARN。
2. **死配置**：`engine/config.js` L169 `knowledgeBase` 指向项目内不存在路径，且无任何消费者。
3. **PowerShell 装配器**：`harness/lib/prompt-assembler.ps1` `Get-KnowledgeBaseContext` 同样解析到项目内不存在路径（且本循环实际 prompt 来源是 Node 引擎）。
4. **提示词空指令**：PROMPT-feature.md C85/C86"先查 knowledge-base/"——相对路径在项目内不存在，仅 9 个阶段提示词中的 1 个有此条。

**运行证据（agent 从未收到过一次 KB 内容）**：`.ralph/kb-cache.json` 不存在（注入成功即写缓存）；全部 12 个 loop-stdout 文件（当前日志 + 11 个备份）+ 约 100 个 tmp 脚本 + lessons-learned 对 knowledge/doc-sync **0 引用**（grep 全量核验）。devecocli（CHILD_ALLOWED_TOOLS 一直放行，knowledge-search.js 有其 docs search 兜底）全程 0 使用。

**实际生效的指令是反方向**：`templates/new-app/CLAUDE.md.template` L121（原样进入 Idiom-V6/CLAUDE.md）："遇到官方文档/API 不确定：先 grep SDK `.d.ts` 查签名，不猜 API"——每轮置顶注入。**两条矛盾指令并存时 agent 选具体可执行的那条是理性行为，不是 agent 之过。**

唯一运转的知识通道：version-notes → check-engine compat-rules.js 蒸馏（COMPAT-001~006 共 6 条）——蒸馏管线可用但覆盖极窄，不含本轮任何踩坑 API。

### 3.4 根因排序与 P0-3 修正

1. **知识库未接入工作流（架构缺陷，首要）**——init 不分发 + 注入静默短路 + 空指令
2. **知识库内容缺口（内容缺陷，次要）**——无签名/枚举/废弃标记层，抽查 8 API 仅 1 个可答
3. **agent 选择了更可操作的指令（非 agent 之过）**
4. **SDK d.ts 直接检索本身合理（是正确实践，不是根因）**——SDK 规模：openharmony/ets 全部 .d.ts（递归）2082 个；hms/ets 递归 .d.ts+.d.ets 224 个。**口径注释**：P0-3 索引目标 809 = api 目录递归 .d.ts 637（含 @internal 子目录；顶层仅 443）+ component 121 + hms kits 51——三者是公开 API/组件声明面，2082 另含 @internal/@system 等非公开面文件；api 目录另有 .d.ets 63 个，索引生成时一并纳入。真实摩擦在"定位到哪个文件"，正是一份 d.ts 索引可消除的

---

## 四、裁决二：视觉链路四段式时间线（P2-3 归因修正）

**v1 与用户三选一预设（模型能力差/未真实调用/额度不够）均不成立，真实为四段式：**

| 时段 | 事件 | 证据 |
|---|---|---|
| ≤08-25 | **视觉链路从未到达模型**：vision-client 默认 openai 格式打 /v1/chat/completions → 网关按端点分流到 Codex 池 → **403 SUBSCRIPTION_NOT_FOUND ×73** | cc-switch.db proxy_request_logs，app_type 全为 codex |
| 08-26 晚~08-27 | `41506ad` 修复（格式 openai→anthropic + 探测图 8×8→64×64）；doubao-seed-2.0-lite 验证通过（探测答"红色"、真机截图精读） | 41506ad 追记 + db 当日 107 次全 200 |
| 08-28~09-04 | 链路闲置（T054 未轮到）；**项目被主循环模型拖垮：opus 429 ×939、402 ×67、503 ×125**；doubao 此期间 **0 失败** | db 统计 + main-log |
| 09-05~09-06 | T054 实战：09-05 doubao 42 次调用**全 200**（含探测），能精读题号/模式/进度条；09-06 槽位切换后 doubao **零调用**（视觉走 glm/OpenRouter 路径）+ OpenRouter 逃生门（50/天）耗尽 → 09-06 复审假 FAIL；home 3 轮输出不可解析、catdim-3 规则盲区误报（不知"子页隐藏 TabBar"规格，非幻觉）；终局 9/9 无 P0 | lessons L55 假 FAIL 自认 + .ralph-tmp 实战样本 + 网关按日计数（42/0） |

**三选一裁决**：模型能力差=弱证据（doubao 全程 310 次调用**全 200**；构成：V6 迭代窗口 08-27~09-06 共 100 次 + 08-26 修复验证日 107 次 + 其余为 V5 期与后续使用，窗口内仅 2 个可解释反例）；未真实调用=**过去时成立**（前半程 403 假象，08-27 后实战跑通）；额度不够=**张冠李戴**（假 FAIL 锅在 OpenRouter 逃生门，主循环空转锅在 opus 槽 429×939）。"77% 误判率"是 V5 时期校准前旧账（07-04/07-16 两轮校准，commit b3f77a7，校准数据表存档于 memory `visual-review-model-bias`：V5 实测 30 ERROR→0），不能记到 V6 头上。

**review.js 现存五处链路配置缺陷**（修复清单，全部小改动）：
1. UNKNOWN 时 `result.raw` 不落盘（review.js L533-537 拿到 raw 但 makeReport 只写 issues）——4 个 UNKNOWN 页至今无法归因
2. 报告无 backend/model 身份字段——换槽后视觉后端静默漂移无法事后审计
3. 带图审查无 input_tokens 指纹下限校验（doubao 双图指纹 ≈4345）——图未真正携带时不能立即报"链路降级"
4. 逃生门无配额水位检查——免费档当日耗尽被误判 FAIL
5. sonnet 槽映射变更无强制全链回归

---

## 五、tmp-* 化石层：13 类工具缺口

约 100 个临时脚本 = agent 反复手搓的每类能力，对应框架应提供但没有的能力：

| 聚类（数量） | 缺口 | 框架应提供 |
|---|---|---|
| tmp-sdk-*（16）+ tmp-extract-api*（8）+ tmp-find-sdk | **API 查证无确定性管道**（§三裁决）：agent 只能按 CLAUDE.md 指令硬 grep SDK d.ts，摩擦在"定位到哪个文件" | 一次性 SDK d.ts 索引（签名/枚举成员/@deprecated/@useinstead/since）+ KB 接入管道（见 P0-3） |
| tmp-verify-t0XX（22） | **行为验证**：RDB/Preferences 宿主机跑不了，每任务手写等价模拟（占 tmp 1/4） | ArkTS 服务层可测性（内存 RDB 桩/依赖注入）+ 行为断言任务契约 |
| tmp-layout*/tmp-crawl*/tmp-dump*（~25） | **真机 UI 驱动**：框架爬虫 findElementCenter 点到全宽父容器、back 链退到 launcher、dump 时间戳文件、swipe 死区 | 修好元素定位（deepest-node）、导航失败恢复、dump 文件管理 |
| tmp-db-*/tmp-capture-db | 设备侧文件取证：无 hdc 沙箱 DB 拉取/比对，手写 200ms 轮询与 fallback 删库赛跑 | 设备 DB 取证工具（拉取/MD5/PRAGMA 断言） |
| tmp-design-*/tmp-res-check | 资源完整性：$r 未定义编译期不报错运行时空白；暗色缺 token；对比度 | 资源三向核对规则 + WCAG 对比度规则（进 check-engine） |
| tmp-build-* | 构建编排：沙箱拦截 java daemon 挂起 20min+，agent 自建非沙箱跑法 19s 出结果 | 沙箱友好构建执行器 + 项目 wrapper 生成 |
| tmp-warn-*（5） | 机器可读构建诊断：ANSI JSON 字符串正则抠块；errors.txt 旧快照造成无效修改 | 结构化编译输出 + 快照新鲜度保障 + WARN 基线 diff |
| tmp-check-* + tmp-snapdiff | check-engine CLI：输出混 BOM/非 JSON 前缀、无过滤、无基线对拍 | JSON-only 输出 + filter + baseline diff 子命令 |
| tmp-expert-verify-* / tmp-probe | 外部依赖健康检查：探针区分不了网关死/配额尽/spawn 故障；视觉后端无配额管理 | 错误分类探针 + 配额水位（见 P1-1） |
| tmp-scan-* / tmp-sync-check | 数据资产核验：docs→rawfile MD5 同步、字段空值率统计 | 数据资产质量扫描器 |
| tmp-hap-check/tmp-hap-version | 产物校验：VERSION 自增后无回读验证 | HAP 元数据回读校验 |
| tmp-rule-g001 | 规则可查性：manifest 不可 grep；prompt C7/C8 引用已废弃架构 | 规则清单 CLI + 模板与架构同步机制 |
| tmp-replace-margin2 / tmp-clean-shots | 杂项：截图与构建版本无血缘 | 产物血缘元数据 |

---

## 六、BLOCKED 全景与循环引擎问题

17 次 BLOCKED 根因分布（main-log 全量 17 条 BLOCKED 行实测，8+5+2+2=17）：

| 根因 | 次数 | 说明 |
|---|---|---|
| 专家评审连续 3 轮 UNKNOWN | 8 | 引擎归类"API/网关故障"；32 条 UNKNOWN 评审共 48 个未决专家运行，子因：timeout 1200s×18、max-turns×16、402×7、400×4、429×2、503×1——配额/API 错 14 例、超时/轮次上限 34 例 |
| claude 进程 exit-code 连击 ×3 | 5 | 全程 claudeCrashes=26、toolCrashes=0；与专家链路同源 |
| API 探针连续 3 轮失败 | 2 | 探针自身 spawn ETIMEDOUT，区分不了网关死/本地故障 |
| [!!] 永久阻塞任务 | 2 | retryable [!] 无自动复活机制 |

注：另有 2 次人工 `/stop` 终止，**不计入 BLOCKED**（detached 循环当时够不到 stop 信号，后加 user-stopped 标记修复）。

**空转率（操作性定义，B4）**：空转轮 = main-log 中 `Iteration N` 结果行满足以下之一的迭代——①`expert gate UNKNOWN`（评审门禁未能运行，任务未获验证）；②`compile guard failed, task reverted`（任务已回滚，无产出留存）——即该轮未产生任何 "verified and tagged" 产出。按此口径：**08-29 起 26 轮迭代中 10 轮空转（8 UNKNOWN + 2 回滚），占 38.5%**；全程 39 轮中 19 轮未产出（48.7%，含 08-28 的 3 次编译回滚）。§八基线取 38.5%。

**经济性视角（cc-switch 网关日志实数）**：迭代期内 opus 槽 429 AccountQuotaExceeded **939 次**、402 ×67、503 ×125；haiku 槽 429/402 ×200+。5 小时窗口是确定性预算事件——引擎按"轮"计数而非按墙钟/配额窗口，必然空转 3 轮才停。用户侧事实：专家评审需大上下文，glm-5.3-flash 撑不住才换 glm-5.3[1M]，大模型烧额度 → 走走停停。**flash 撑不住是"上下文溢出"还是"推理质量不足"未定性——若可经上下文瘦身解决，路由设计前提会变（评审团风险项）。**

循环引擎设计问题：

1. **BLOCKED 被 resume 穿透**（engine/loop.js:194 自认"P0-2 未强制"）
2. **UNKNOWN 3 轮阈值按"轮"不按"墙钟/配额窗口"计**；空转轮照烧 iteration 号、照发心跳过期告警
3. **恢复态三不一致**——auto-commit 迭代号错位、"已落盘≠已验证≠已标记"
4. **恢复后未先全量构建就评审**（T052：评审抓 1 处、全量构建才拦住第二处）
5. **崩溃迭代仍发版本打 verified tag**（bak-blocked-0829：crash #16 后照样 VERSION+tag）
6. **五类 UNKNOWN 混用一个阈值**——429 自带精确 reset 时间戳未利用；402 不会自愈却照样烧轮

**专家链路有效性数据**：51 条 = PASS 18（35.3%）/ FAIL 1（2.0%）/ UNKNOWN 32（62.7%）；18 条 PASS 的 issues 明细被聚合丢弃（不可审计）。**08-29 之后 38.5% 的迭代为空转轮**（口径见上文操作性定义）。

---

## 七、改进路线 v2

### P0 — 门禁可信度与质量空白区

| # | 改进 | 具体内容 | 工作量 |
|---|---|---|---|
| P0-1 | **视觉门禁完整性插桩**（评审团条件 3） | ① 调用证据契约：报告写入 backend/model/request 身份 + 响应哈希 + token 数；② canary 阳性对照：植入缺陷的图必须被抓到，否则门禁判失明；③ NOT RUN ≠ PASS 语义（门禁结论 fail-closed，循环调度 fail-visible）；④ §四的 review.js 五处链路配置修复；⑤ 换槽后强制全链回归 | 小时级~1-2 天 |
| P0-2 | **行为验证层** | ① 模板内置 ArkTS 服务层测试基建（内存 RDB 桩 + Preferences 桩 + 单测 runner），服务层任务契约强制行为断言。**桩忠实性规格（B5）**：桩的种子数据与列名必须由真实 SQL × 真实 DDL × 单一 schema 源生成，禁止手写；桩行为在真机 fixture 上对照 ② 的设备取证校准，防"桩上通过、真机失败"新盲区；② 设备侧 DB 取证工具（hdc 拉取/MD5/PRAGMA 断言，固化 tmp-db-diag）；③ 数据资产质量扫描器（rawfile JSON 字段完整性/编码归一/引用可查率，固化 tmp-scan）；④ **跨层列名静态契约校验（B5）**：SQL 字符串中的列名 vs 预置库 DDL 列名一致性检查进 check-engine——直接消灭 §2.2 #1/#2 最严重缺陷类 | 2-4 天 |
| P0-3 | **API 查证确定性管道**（评审团条件 1，诊断已完成） | 三层修复：**交付侧**——init.ps1 分发（或 junction）knowledge-base + tools/doc-sync 到项目；prompt-builder/prompt-assembler 的 KB 路径改从 `.hos-ralph-framework` marker 读框架根绝对路径（marker 已存在，init.ps1 L419-430）；注入失败输出 WARN 而非静默 return。**内容侧**——一次性扫描 SDK 809 个 d.ts（api 637 + component 121 + kits 51，口径见 §3.4）生成签名/枚举成员/@deprecated/@useinstead/since 离线索引（这正是 25 个脚本实际在回答的问题类型）。**指令侧**——把 C85 与 CLAUDE.md L121 统一为一条 fallback 链：KB 索引 → devecocli docs → SDK d.ts grep，消除矛盾指令。**安全侧（建议⑷）**——注入时执行 KB 不可信输入约束：KB 内容以带来源标注的引用块进入 prompt、不与系统指令混排——P0-3 激活注入面，其防护不能等到 P4 | 索引生成 1 天 + 接线半天 |
| P0-4 | **资源完整性 + 对比度规则** | 资源引用三向核对（引用集 vs base vs dark vs 死资源）+ WCAG 对比度检查（4.5:1/3:1）进 check-engine | 1 天 |

### P1 — 循环经济性与稳定性

| # | 改进 | 具体内容 | 工作量 |
|---|---|---|---|
| P1-0 | **立即项**（定稿评审建议⑵⑶提取，与 P0 并行执行）✅ 全三项收官（ad9723a，2026-09-07） | ① 崩溃迭代禁打 verified tag（loop.js 守卫，防记录腐坏）；② 恢复协议硬顺序 = 先全量构建再评审；③ P4 安全项拆分出的 gitignore 补齐 + tmp/.ralph 密钥扫描（分钟级） | 小时级 |
| P1-1 | **经济性治理**（评审团条件 2，升级自 v1"健康分级"）②③④ ✅ 收官（cf06d09，2026-09-07）：quota-guard（429 reset 唤醒不烧轮/402 BLOCKED/503 走崩溃阈值）+ 评审缓存断点续跑（diff 指纹失效）+ 上下文瘦身（白名单永全量+lessons 截头+build_plan 切片+untracked diff 注入）；① ✅ 前提实验收官（2026-09-07，tools/experiments/p11-review-routing-exp.js）：**真实缺陷复原对照**——Idiom-V6 iter 28 架构评审抓到的 CRITICAL（QuoteService writeCacheEntry 实参形参不匹配）在瘦身 prompt（38.6KB，全仓时代数百 KB）+ glm-5.3-flash 下精确复现（同文件同行业因同级 CRITICAL），另独立发现 2 条增量缺陷（死写入孤儿键/单飞竞态），严重度分级合理零幻觉。**§六 未定性裁决：flash 撑不住 = 上下文溢出，非推理不足**。路由结论：瘦身修复后 flash 全链路（编码+评审）可用，无需强制分级路由；phases.json per-phase `model` 字段为既有路由点，未来接入大模型槽位时按需配置 | ① 任务→模型**静态分级路由**（配置映射，不做路由框架——YAGNI）：机械步骤 flash、专家评审才用大模型；上下文瘦身若能让 flash 承担部分评审则进一步省额度。**前提实验**：先做一轮"瘦身上下文 + flash"评审对照实验（瘦身机制已就绪），再定路由配置（flash 撑不住是溢出还是推理不足未定性，见 §六）；② **窗口级 token 预算计数** + 配额窗口感知（429 自带 reset 时间戳 → 定时唤醒而非烧轮；402 → 停烧等人工）；③ **步骤粒度断点续跑**（配额中断后不重做已完成步骤）；④ **上下文瘦身**：评审喂 diff+spec 切片而非全仓，带**保护白名单**（spec、ArkTS 严格模式约束、Windows 本机陷阱永不裁剪）；⑤ 健康分级（402/429/503/max-turns/timeout 五类分流 + 探针可区分网关死/配额尽/spawn 故障）降为子项 | 2-3 天 |
| P1-2 | loop.js 状态机形式化 ✅ 收官（f761712，2026-09-07）：engine/iteration-outcome.js 21 结局效应表（burnsIteration/counters/terminal/sleepMs 单一事实源）+ IterationTracker 托管 5 计数器（fail/probe/unknown/rollback/crashed，阈值 3/3/3/2 与原常量一致）；loop.js 21 处结局收口、8 类空转轮归还迭代号；test/iteration-outcome.test.js 28 用例（表完备性/预算不变量/阈值链全迁移/接线锚）；KNOWN_FIXES 登记 P1-2-OUTCOME-STATE-MACHINE（36 项全有效） | 1705 行单文件 13 次修复、4+ 计数器互不知晓 → 抽显式状态迁移表 + 全迁移单测；空转轮不烧 iteration 号；BLOCKED resume 穿透修复（崩溃禁 tag 与恢复顺序已提前至 P1-0） | 3-5 天 |
| P1-3 | 修复沉淀纪律 ✅ 收官（008d463，2026-09-07）：① Idiom-V6 89 条 lessons 中 31 条框架级条目入库（库 3→34 条，SDK 坑带 pattern 8 条可静态检测），--from-lessons 管道全链零跳过；② verify-fix-discipline.js 门禁（fix/feat 触碰可测模块必须有测试锚/[no-test] 豁免，阳性突变测试已验证）；③ KNOWN_FIXES 登记 4 条新修复（35 项全有效） | 框架 fix 必须带回归测试（verify-all 拦截无测试修复）；KNOWN_FIXES 随 fix 增长；Idiom-V6 57 条 lessons 走 lessons-to-rules 入库（现管道仅 3 条旧教训） | 1 天 |

### P2 — 视觉链路深化

- **爬虫重写**：agent tmp-crawl 改进固化回框架（deepest-node 定位、导航失败恢复、dump 时间戳管理、swipe 死区参数）
- **LAYOUT 规则 fixture 化**：归档 dump 回放 + 合成树阳性对照（f6581e0 已示范未入库）；2066 行视觉链路代码补回归护栏
- **结构断言闭环**："顺序类"差异用 dumpLayout 结构断言验证（T054 学段先例），减少对视觉模型判断的依赖

### P3 — 可用性/一致性

- check-engine CLI：JSON-only 输出、filter、baseline diff 子命令
- 模板/提示词与架构同步：C7/C8 死架构引用清理；构建 wrapper 生成
- 结构化编译输出 + errors.txt 新鲜度保障 + WARN 基线 diff
- 产物血缘元数据（截图↔构建版本↔HAP versionCode 回读）
- **KB 时效性**（评审团风险项）：doc-sync 接线到 KB 刷新机制——HarmonyOS API 演进快，一次性同步会衰减

### P4 — 安全工作流（评审团条件 4，新增；定稿评审建议⑶拆分）

- **已提前至 P1-0 立即项执行**：gitignore 补齐 + tmp/.ralph 密钥扫描（tmp-expert-verify-volcano.log 等文件曾接触 API 凭据；已暴露 key 已轮换；~~残余风险：上述文件是否已入 git 历史未评估，若已提交需历史清洗评估~~ **✅ 已查证关闭（2026-09-07）**：①框架仓库全历史（`git log --all --name-only`）无任何 tmp/log 文件曾入库，tmp-expert-verify-volcano.log 从未入 git 历史——无需历史清洗；②全历史补丁流密钥模式扫描（sk-/ANTHROPIC/OPENAI/apiKey 赋值/Bearer/火山 ARN）仅命中 1 处测试 fixture 占位符 `apiKey = 'abc123abc123abc123'`，零真实凭据；③gitignore 审计：.ralph/、*.log、verification-reports/ 均已覆盖，无需补齐）
- `.ralph/` 状态完整性：append-only/哈希——agent 可写状态文件 = 门禁可伪造
- KB 视为不可信输入（prompt 注入向量；注入侧约束已随 P0-3 先行落地，见 §七）
- MaaS 数据出境政策（专有代码送第三方模型的边界）。**评审团风险登记：专有代码已实际流经第三方模型（glm/doubao/OpenRouter），该风险可能已现实化而非前瞻项——范围定义（哪些数据可出境、密钥与用户数据边界）待与用户确认**

---

## 八、度量基线（评审团条件 5，新增）

Idiom-V6 已提供基线，修复效果以此为对照：

| 指标 | Idiom-V6 基线 | 目标 |
|---|---|---|
| 每全程 tmp-sdk/extract-api 手搓脚本数 | 25-26 | ≈0（d.ts 索引+管道接通后） |
| 专家评审 UNKNOWN 率 | 62.7% | <10% |
| 空转迭代占比（08-29 后，口径见 §六操作性定义） | 38.5%（10/26） | <5% |
| 主循环 429 次数 | 939 | <100 |
| 带回归测试入库的框架修复占比 | 1/15（运行期） | 100% |
| 视觉门禁证据完备率（backend/model/raw 落盘） | 0%（字段不存在） | 100% |
| KB 注入成功率（kb-cache 生成） | 0% | 100% |
| **四门禁逃逸缺陷类数（§2.2 口径，定稿评审建议⑸新增）** | 10 类 | 每类缺陷有对应门禁覆盖（行为验证/数据扫描/对比度/跨层契约校验）——报告核心命题"行为验证空白区"自身的度量 |

> 第 8 项说明：§2.2 的 10 类缺陷是在缺陷**逃逸后被人工发现**时归因计数的（追溯口径）；目标态下新缺陷应在当轮被门禁捕获，逃逸数趋零。

---

## 九、评审记录

- **ForgeCouncil 首轮**：2026-09-07，报告 `C:\Users\BenH\.forge-council\projects\hos-ralph\reports\20260907_b33f7cbf5c4e.md`。3 专家（SecurityArchitect/SystemArchitect/TheOpponent）×3 轮。**程序缺陷：报告正文未进评审上下文**（收集器只注入 CLAUDE.md+模板），三位专家均指出，结论为条件性"批准但附条件"。6 项条件已落实（对应关系见 §〇）。评审独立发现：CLAUDE.md 无 KB 接线证据（与 §三取证吻合）、统一根因模式"fail-open"、证据账本最小统一修复、安全盲区、度量缺失。
- **ForgeCouncil 定稿轮（报告正文经 stdin 注入上下文，程序缺陷已修复）**：2026-09-07，报告 `docs/reviews/toolchain-eval-v2-council-verdict-2026-09-07.md`（即本节所指 v2 评审全文）。3 专家（SystemArchitect/SoftwareDeveloper/TheOpponent）×2 轮 + 元评审。裁决：**结构性结论（三大归因裁决、P0-P4 框架、度量基线选型）全部批准；报告自身存在可客观验证的数值不一致与交叉引用失效（B1-B5），限定为编辑级修订后定稿，无需第三轮全会，机械核验（章节引用解析 + 计数表求和 + 指标可推导性）通过即宣告定稿**。B1-B5 与 7 项建议已全部落实为本 v3（对应关系见 §〇）。评审同步登记风险：网关数字单源依赖（cc-switch.db 无第二来源）、kb-cache 写入假设未在代码层确认、fail-closed 与按轮计数引擎的活锁交互（P0-1 验收需含"fail-closed 触发路径可观察退出"）。
- **取证**：知识库盘点 + cc-switch 网关日志 27190 条 + 视觉链路全程回溯，见 §三/§四。
- ~~**待定**：v2 是否再补一轮"报告正文在上下文中"的正式评审定稿~~ **已关闭**：定稿轮即该项所指评审，用户已批准执行，裁决如上。

## 十、待用户输入

"App 质量未达预期"的具体维度（视觉还原度 / 功能正确性 / 功能深度 / 性能流畅度）仍待确认，用于 P0 内部微调：

- 主诉**功能正确性/深度** → 默认排序（P0-2 行为验证层加重）
- 主诉**视觉还原度** → P2 提权进 P0
- 主诉**性能** → 新增性能基准工具线（tmp-verify-t052-bench 有雏形）
