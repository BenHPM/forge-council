# 更新日志

本文件记录本项目所有值得关注的变更。

该格式基于 [Keep a Changelog](https://keepachangelog.com/)。

## [0.5.0] - 2026-07-09

### 变更

- 所有文档翻译为中文（README、CHANGELOG、INSTALL、CONTRIBUTING、SECURITY、AGENTS、GEMINI）
- 脱敏：GitHub 用户名、个人邮箱等敏感信息已替换为占位符

## [未发布]

### 新增

- **`--include` 显式上下文**：`discuss --project <dir> --include '<glob>'`（可重复/逗号分隔）把指定文件优先放进评审上下文，不占用 20 文件自动 gather 预算，但仍受 100KB 总字节上限与 8KB 单文件截断；敏感文件与被剪枝目录仍然跳过，模式无匹配时只告警不失败。用于默认 gatherer 覆盖不到的关键文件（如 `tools/visual-review/review.js`、`verification/integration-verify.ps1`）。
- **tier-alias 模型模式**：通过 cc-switch 代理时自动发送裸 tier 名（`haiku`/`fable`/`sonnet`/`opus`），由 cc-switch 按用户订阅映射到实际模型。修复硬编码 `claude-fable-5` 在火山 CodingPlan 上 404/401 的问题（`claude-fable-5` 不是真实 Anthropic 模型名，cc-switch 不认识它属于 fable tier，直接透传给 provider 被拒）。`config.use_tier_aliases()` 自动检测 cc-switch 代理（`127.0.0.1:15721`），可用 `config.yaml: model_alias_mode: tier|full_id` 或 `forge-council config --alias-mode` 显式覆盖。直连 Anthropic API 时自动用 full_id 模式。约定见 `docs/model-call-conventions.md` R5/R6。
- **`forge-council config --model`/`--alias-mode`**：CLI 配置每 tier 模型 ID 和命名模式，写入 config.yaml。`config` 无参数时显示当前模型映射表。
- **跨项目角色经验共享**：RoleMemory 默认使用 `~/.forge-council/growth/experiences.db`（跨项目），而非项目级隔离。L2/L3 阈值可跨项目聚合。
- **persist-only L1 经验记录**：`--persist-only` + `--member-responses` 允许 skill 路径将经验写入共享 growth DB。
- **4-tier 模型分配系统**：haiku/fable/sonnet/opus 四级模型体系，取代旧 fast/strong 二级。`model_allocation.py` 实现角色→tier 默认映射 + 轮次升级策略。
- **`DiscussionSession.model_allocation`**：正式 Pydantic 字段，取代 `_model_allocation` 猴子补丁。
- **`data_dir.resolve_growth_db_path()`**：集中式跨项目 growth 数据库路径解析。
- **`data_dir.detect_project_name()`**：项目名称自动检测（环境变量 > git remote > CWD）。
- **Ownership marker**：`resolve_data_dir()` 首次创建时写入 `.project-marker` 标记项目名、时间戳和主机名。
- `rules/AgentTeams.md` — 记录了 `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS` 门控、强制清理协议以及已知的上游 agent-team 问题（#49671、#53160、#55824、#59717）。
- 每个 council skill（DebateCouncil、DeveloperCouncil、ProductCouncil、KnowledgeCouncil、HiringCouncil）中均内嵌了步骤 0 门控检查 — 取代了之前的 `@AgentTeams.md` 注入方式。
- `.githooks/pre-commit`，包含 `prek` / `forge validate` 级联和经过哈希验证的 `validate.sh` 回退方案（规范来源：forge-cli `templates/init/.githooks/pre-commit`）。
- `.pre-commit-config.yaml`，驱动 shellcheck、gitleaks 和 `forge validate`。
- `.gitleaks.toml`，用于密钥扫描配置。
- `.gitattributes`，强制使用 LF 换行符。
- `.github/workflows/quality.yaml` CI 流水线，运行 `prek-action`。
- `CHANGELOG.md`、`CONTRIBUTING.md`、`SECURITY.md`、`CODEOWNERS` — GitHub 社区健康文件。
- **专家成长闭环三层落地（L1 经验 / L2 校准 / L3 进化）**：`memory.py`（L1，写入跨项目 `~/.forge-council/growth/experiences.db`）、`calibration.py`（L2，用 synthesis 校准每条经验）、`evolution.py`（L3，只追加：给角色视角加句、把提示框架插在 `{perspective}` 前）。CLI 暴露 `calibrate --session-id/--all` 与 `evolve --role/--all/--auto`。
- **元评审框架（三层自检）**：`MetaReview` 模型 + `meta_reviews` 表 + 12 条 `REVIEW_DIMENSIONS` 维度注册表；讨论结束后由 sonnet 复审"覆盖/跳过/盲区"并落库，`dimensions` / `--history` / `--signals` 可查。
- **执行可靠性维度 + HOS 盲区升级**：Quant 反馈新增 `execution_reliability` 维度与 `execution_gap` 信号；HOS 暴露的盲区升级为 `ai_completion_honesty` / `review_boundedness` / `verification_feasibility` 三维度 + `premature_completion` / `unvalidated_verification` 两信号。
- **共享可靠性接缝 `_call_with_reliability`**：超时、重试、退避、限流、熔断对**所有**模型调用（成员/综合/元评审/摘要）统一生效，没有旁路；配套 `check_health()` 在讨论前用一次 haiku 探针快速失败，区分"代理不可达"与"代理答了但上游拒绝"。
- **评审有界性**：架构性输出上限 + first-class `partial`（任一成员失败即 `completion=partial` 并写入 `partial_reasons`），skill 触发的讨论默认有界。
- **项目身份加固**：`.project-marker` 记录 git remote origin，启动时做项目碰撞检测。
- **维度活性统计 `dimensions --activity`**：标记长期未被命中 / 常被跳过的维度，供人工裁决去留。
- **L2/L3 数据门槛 `--min-sessions`**：真实讨论数不足时拒绝校准/进化，避免在小样本上拟合噪声；`discuss --auto-*` 与 `evolve --auto` 走同一门槛。
- **集中式数据隔离**：所有项目数据落到 `~/.forge-council/projects/<项目名>/`，项目名自动检测（`FORGE_COUNCIL_PROJECT` > git remote > CWD）。
- **上下文隔离与收集**：`--project` 自动收集项目上下文（目录树 + 关键文件内容），支持 `--exclude` 与子模块排除。
- **输出上限可配 + 截断上到会话层**：`output_max_tokens`（config.yaml / 环境变量）+ 任何一次打满上限都会聚合为 `partial_reasons`，让"这次讨论打了折"成为会话事实而不是某段文字尾部的标记。
- **迁移载荷全套**：`scripts/pack-migration.ps1` / `restore-migration.ps1` / `verify-deployment.ps1` + 端到端测试台 `scripts/test-migration.ps1`；按 id 并集合并会话（`scripts/lib/merge_sessions.py`），`restore -DryRun` 把写原语换成记录器、物理上不可写。
- **成长基线文本通道**：仓库 `growth/role_overrides.yaml` + `growth/experiences.jsonl`，`growth-export` / `growth-import` 均为并集——`git pull` 是**升级**而不是恢复出厂视角。
- **新机部署手册** `docs/deployment.md`、数据守则 `docs/data-hygiene.md`、脚本 `scripts/backup-data.ps1` 与 `scripts/link-skills.ps1`。
- **额外代理请求头** `proxy_headers`：兼容 OpenAI 形状的 provider（如 OpenCode Go 需要 `x-opencode-session` 头，否则 400）。
- **`forge-council report --id <id>`**：从库里重渲染某场讨论的 markdown（载荷因此不再带 `reports/*.md` 这类派生品）。

### 变更

- **撤销 v0.5.0 的脱敏**：仓库为私有，占位符 `[替换为你的 GitHub 用户名]` 全部还原为真实值——
  本仓库归属与 CODEOWNERS 用 `BenHPM`，`.githooks` 中的上游来源用 `N4M3Z/forge-cli`
  （forge 生态上游作者 Martin Zeman）。详见 `docs/deployment.md`。
- **版本号对齐**：`.claude-plugin/plugin.json` 从 `0.4.0` 补到 `0.5.0`，与
  `module.yaml`、`pyproject.toml`、`forge_council/__init__.py` 一致（此前插件清单落后一个版本）。
  新增测试 `test_version_consistent_across_manifests` 断言四处版本号一致，取代原先硬编码
  `assert __version__ == "0.5.0"` 的断言——后者每次发版都会假失败。
- **`docs/deployment.md` 补第 8 节**：forge-cli / forge-core 与上游 `N4M3Z/forge-council` 的关系、
  是否需要删除（结论：无可删之物，仅存文本引用，建议保留）、与上游互不可见的实测依据，
  以及"上游领先 2 个提交（HarnessCouncil）"的查法与 cherry-pick 方式。
- **`docs/deployment.md` 第 7 节新增环境坑**：Windows 应用商店的 `python3` 执行别名存根会让
  上游 `validate.sh` 静默误报 `2 errors found`；若启用 git hooks，该幽灵错误会拒绝每次提交。
- **RoleMemory 默认路径改为共享 growth DB**：`RoleMemory()` 不再使用 `resolve_db_path()`（项目级），改为 `resolve_growth_db_path()`（跨项目）。
- **TheOpponent 提升至 FABLE tier**：从 HAIKU 升级，避免过度压制异议者。
- **Calibration prompt 中性化**：从自我评估改为独立第三方评估框架，减少慈善偏差。
- **L1 position/reasoning 分离**：`_record_experiences()` 将 position（首行）和 reasoning（其余行压缩）分开记录。
- **Evolution 写入 per-project override**：`EvolutionWriter` 写入 `~/.forge-council/projects/<name>/role_overrides.yaml`，而非全局 `roles_data.yaml`。
- **roles.py 三层加载**：hardcoded fallback → package roles_data.yaml → project role_overrides.yaml。
- **Topic 边界标记**：prompt 模板使用 `<user-topic>` 标记用户输入边界，防止注入。
- **ModelConfig 序列化排除 api_key**：`model_dump()` 不再泄漏 API key。
- **`get_model()` 弃用**：映射 fast→sonnet, strong→opus，内部委托给 `get_tier_models()`。
- **`DEFAULT_MODELS` 移除**：仅保留 `DEFAULT_TIER_MODELS`（4-tier）。
- **`defaults.yaml` 升级为 4-tier**：agents 和 providers 均使用 haiku/fable/sonnet/opus。
- **`store.py` rounds 表去重**：INSERT 前先 DELETE，防止重复行累积。
- **Markdown 输出统一**：中文"失败"标签改为英文 *(failed)*，避免混合语言。
- 从 `forge-lib` git 子模块迁移到外部 `forge-cli` 二进制工具。
- `Makefile` 精简为 `install` / `validate` / `clean` 三个目标，委托给 `forge` 和 `.githooks/pre-commit`。
- `defaults.yaml` 的 providers 部分使用 forge-cli 期望的 `models.{fast,strong}: [<id>]` 架构（之前为扁平列表）。
- Council skill 名单从 `defaults.yaml` 中移除 — 每个 `skills/*/SKILL.md` 是其名单的权威来源。
- **技能与 `~/.claude` 归机器级（2026-10-04 收尾）**：判据 = 有没有第二个消费者。机器级仓库 `BenHPM/workstation` 自此持有全局指令 `CLAUDE.md`、提示音钩子（`play-sound.ps1` + 两个 mp3）、`settings.json` 的非 `env` 参考件与全部技能（`vision` / `rag-skill` / `verify` 的源 + 登记表），由它的 `setup.ps1` 部署；本仓库只留**承载方**角色，且载荷里 `~/.claude` 的内容**只剩本项目记忆**一项。`restore-migration.ps1` 去掉 `-Skill` / `-AllSkills`；`verify-deployment.ps1` 的四条技能断言并为一条 `no skills in payload`；`payload-common.ps1` 删除技能判定（council 技能表、可重装表解析器、`$essentialSkills`）。
- **载荷载体定在仓库里**（2026-10-02）：`.gitattributes` 给 `migration/**` 标 `linguist-vendored` 与 `-text`（保字节精确）；约定**交接时才重打载荷**，并集语义让陈旧载荷无害。
- **载荷范围收窄**：默认只打包**本项目**的记忆与数据（越界的载荷会"复活"已删的记忆与技能副本）；记忆以项目名为键、还原时改写到本机 slug。
- **模型调用约定** `docs/model-call-conventions.md`：不传 `thinking` 参数（部分 provider 会 400）、校准失败必须 `raise` 而不是假装 `unknown`。
- **技能单一来源**：`skills/` 是唯一来源，不再往 `.agents/` 复制；Codex 经 `forge install` 读取。
- **插件版本对齐**：`.claude-plugin/plugin.json` 同步到 `0.5.0`，并加测试断言四处版本号一致。
- **文档对齐实际 CLI**：清掉仍指向旧 2-tier 与已删目录的示例——`CLAUDE.md`、`skills/council/SKILL.md`
  的参数提示与示例里的 `-t fast|strong` 改为 `-t haiku|fable|sonnet|opus`（默认是 smart allocation，
  不是 fast），保存报告示例不再写已废弃的 `output/discussions/` 路径，`README.md` 的 agent 覆盖示例
  从 `model: strong` 改回 `model: opus`；`config.yaml.example` 移除死键 `report_dir`，改述真实的
  `<data-dir>/reports/` 落点并补上现行 `output_max_tokens` 键。

### 移除

- `migration/claude-home/` 里的机器级文件（`CLAUDE.md`、`play-sound.ps1`、两个 mp3、`settings.json`、`skills/`）——移交 `workstation` 仓库；载荷里 `~/.claude` 只剩本项目记忆。
- `restore-migration.ps1` 的 `-Skill` / `-AllSkills` 参数，以及如今已无输入源的 `settings.json` 合并链路（`Merge-Settings` / `Merge-Missing` / `ConvertTo-HashtableDeep`）。
- `lib/` git 子模块和 `.gitmodules` — 由 `forge-cli` 外部二进制工具替代。
- `AgentTeams.md`（仓库根目录）— 由 `rules/AgentTeams.md` 替代，作为规则而非 `@` 包含方式部署。
- `VERIFY.md` — 验证步骤已嵌入 `INSTALL.md`，遵循 Mintlify 标准。
- `install-teams-config`、`install-agents`、`install-skills`、`verify-skills`、`verify-agents`、`lint`、`check`、`init`、`test` 等 Makefile 目标 — `forge install` 和 `forge validate` 覆盖了相同的功能范围。
- `agents.*.scope` 和 `defaults.yaml` 中的顶层 `teams:` 字段 — forge-cli 不使用它们。
- **遗留手动脚本 `tests/test_e2e.py`**：无 pytest 测试收集（0 collected），写入已废弃的 `output/discussions/` 目录，功能被 `test_smoke_cli.py` 覆盖。
- **弃用的 `get_model()` 公开 API**：2-tier（fast/strong）遗留包装器，生产代码零引用、仅测试使用；4-tier 解析与 legacy 名映射已由 `get_tier_models()` / `resolve_model_id()` 完整覆盖。`tests/test_core.py`、`tests/test_comprehensive.py` 中相关 5 个测试同步移除。
- **`.githooks/jj-push`**：Jujutsu（jj）推送钩子，仓库为 git 工作流，无 jj 使用；`pre-commit`/`pre-push` 保留。
- **死配置键 `report_dir`**：`get_defaults()` 返回的 `report_dir`（默认 `output/discussions`）没有任何消费方，CLI 已改用 `<data_dir>/reports/`。
- **未使用的依赖 `aiofiles`**：代码中无引用，仅存在于 `requirements.txt`；`pyproject.toml` 为依赖权威来源。
- **本地残留 `output/`**：1057 个 2026-07 旧测试产物（3.3MB），gitignored + 未跟踪，由已废弃的 `report_dir` 默认值遗留。
- **空目录 `integrations/`、`templates/`**：未跟踪、无内容。
- **`.gitignore` 重复项**：`config.yaml` 出现两次（后续又清掉一组 `build/`/`dist/` 重复）；遗留的 `discussions/`、`MagicMock/` 条目已清理。
- **`.forgeignore`**：会让 ForgeCouncil 在**调用方项目里**种配置文件，改为只认 CLI 的 `--exclude` 与内置排除规则。

### 修复

- **大仓库 `--project` 扫描退化为无界遍历**：旧实现对每个 gatherer pattern 各做一次 `root.glob("**/...")`，排除规则只在文件匹配后才生效，6.5GB 的 HOS-Ralph 被重复走 ~20 遍、始终不结束（2026-11-18 四次调用全部卡在 Collecting context 后被调用方杀掉）。现在改为一次 `os.walk`，在下降前原地剪枝（隐藏目录、`vendor/`、`_archive/`、子模块、嵌套项目、`--exclude`），并设 20k 目录 / 15s 硬预算，超限打印 warning 而不是挂死。HOS-Ralph 实测 0.5s 完成，收集 53KB（token 上限不变：20 文件 / 100KB）。顺带修复 `{ts,js}` 花括号模式此前永远匹配不到的问题。
- **非 TTY 讨论全程静默**：stdout 被管道接管时 Rich Live spinner 不渲染，`Collecting context...` 之后到结果出来前没有任何输出，长讨论看起来像挂死。现在非 TTY 下向 stderr 打印 `round 1/2`、`... responding (a model call can take ~100s)`、`synthesizing` 等进度行；stdout 仍只输出结果。
- **单次模型调用超时贴着实测延迟**：cc-switch 当前 provider 单次调用实测 97–113s，旧的 120s 默认值把正常慢调用记成超时（2026-11-17 quant 的 TheOpponent 两轮全超时）。默认改为 180s（`config.yaml: timeout_seconds`），新增 `--model-timeout` 单次覆盖；健康检查仍 15s fail-fast。
- **L2 积压无提示**：讨论结束后若未校准经验 ≥5 条，CLI 打印一行提示（`forge-council calibrate --all`），避免成长回路再次静默停摆。

- **思考块混进正文**：cc-switch 对 sonnet/fable 强制返回 `thinking` 块，`extract_response_text` 原先把 thinking 和 text 拼在一起，于是 "The user wants…/Let me draft…" 进入轮次上下文、综合、落盘报告和 L1 经验（2026-10-24 两次外部调用分别 48/32 处；115 条经验中 74 条 position 是计划前言）。现在优先取正文块，仅当没有正文时才回退 thinking。
- **L1 经验文本取首行不可靠**：新增 `data_quality.py`（前言检测 + 裸标签跳过 + 旧数据标记法修复）；`_record_experiences` 改用 `derive_experience_text`。
- **新增 `forge-council audit`**：跨项目审计 L1 文本质量、未校准积压、退化会话；`--repair` 从存储的轮次响应重建旧经验的 position/reasoning，并重置这些行的 L2 校准（旧 outcome 是对着前言判的）；`--delete-unrepairable` 删除响应里找不到判据、无法重建的行。本次修复 60 条、删除 14 条。
- **项目归属不可见**：`discuss` 现在打印 `Project: <name> · data: <dir>`；新增 `--project-name`（等价 `FORGE_COUNCIL_PROJECT`）；当 `--project` 指向的项目与 CWD 项目不一致时显式警告。修复 2026-10-24 调用方 `cd` 进本仓库导致 cc-connect 评审落进 `forge-council` 库的错位。
- **`--json` 缺少降级信息**：输出新增 `completion` / `partial_reasons` / `project`，调度器不必再只凭 `success` 把 partial 当成功。

- **自我迭代闭环静默失效**：cc-switch 代理忽略 `thinking={"type":"disabled"}` 并对 sonnet 强制 extended thinking；过小的 `max_tokens`（1024/2048/8192）让思考 block 饿死 JSON text block，所有 JSON 提取路径（校准/进化/元评审/综合裁决）静默 collapse 为 `Expecting value at char 0`，L2/L3 看起来"死了"却不报错。统一改为 `max_tokens=16384`（仅上限，按实际用量计费）。约定见 `docs/model-call-conventions.md`。
- **解析失败保留原始输出**：校准/进化/元评审的 JSON 解析失败不再静默 fallback（校准静默归 `unknown` 是闭环断裂元凶），改为保留 `CALIBRATION_ERROR:` / `EVOLUTION_ERROR:` / `META_REVIEW_ERROR:` 前缀 + 原始模型输出预览，CLI 据此显式警告。
- **校准 outcome 证据改用头尾窗口**：`_build_outcome_summary` 只取 synthesis 头部会漏掉末尾的最终推荐（低质量 session 开头是模型元评论"Need produce the Council Lead synthesis..."），迫使评估器答 `unknown`（false unknown）。改为超 4000 字符时取头 2000 + 尾 2000。`calibrate_all_uncalibrated` 复用同一逻辑。
- **校准 prompt 示例 notes 不可回显**：模板中 `"notes": "brief, evidence-based explanation"` 被模型逐字回显（19 条 unknown 中 9 条 notes 就是这句），改为尖括号占位 + "Never repeat the placeholder" 指示。
- **进化产出跨项目落地**：`evolve --apply` 默认写入全局 `~/.forge-council/growth/role_overrides.yaml`（`--scope project` 回退到项目级）；`roles.py` 三层加载新增全局层（built-in -> 包内 roles_data.yaml -> 全局 role_overrides.yaml -> 项目 role_overrides.yaml）。修复 `EvolutionWriter` 对全新 override 文件覆写 `{perspective}` 占位符的 bug（新增 `_load_baseline()` 基线播种）。
- **闭环在真实生产数据上激活**：清理 24 条孤儿 L1 经验（F4 persist 失败遗留，会毒化 `count_sessions`）；批量校准 70 条真实经验 0 失败（confirmed 23 / partial 25 / superseded 3 / unknown 19）；进化 5 个角色并产出首份 role_overrides.yaml。
- **相对 `--data-dir` 弃用警告**：`resolve_data_dir()` 遇到相对路径的 `--data-dir`（如 `--data-dir .forge-council`）时，会在消费项目的 CWD 下创建独立文件夹（HOS-Ralph 实测产生 `D:\...\HOS-Ralph\.forge-council`），破坏集中式 `~/.forge-council/projects/<name>/` 布局。现在保留向后兼容但仍正常工作，同时打印弃用警告并引导改用 `FORGE_COUNCIL_PROJECT=<name>` 或绝对路径。CLI `main()` 配置 logging 使警告对用户可见。
- **数据被误隔离到 `<name>-<hash>`（BalloonStamp）**：项目指纹原基于本地文件路径，同一项目更换目录/大小写/斜杠即产生不同指纹，被误判为"同名不同项目"而重定向到 `balloonstamp-ca7734f9/`，与 `balloonstamp/` 历史数据分裂。现在指纹改为基于 git remote origin URL（稳定：跨目录移动/克隆/worktree/Windows 大小写不变），无 remote 时回退规范化路径；`.project-marker` 新增 `origin=` 记录真值。碰撞判定以 origin 为准：origin 不同才是真碰撞；仅指纹不同（legacy 路径式 marker）时原地重打指纹而非重定向，防止 scheme 切换把存量项目全部碎片化。历史已分裂数据已手工合并（`517f74e70f4e` 迁入 `balloonstamp/`，孤儿目录删除）。
- **元评审自检散文输出**：cc-switch 对 sonnet 强制 extended thinking，元评审偶尔返回散文而非 JSON，导致自检结果丢失。现在 prompt 增加显式 "Output Rules"（整个响应必须是一个 JSON 对象，禁止 prose/代码围栏）；首次非 JSON 时把模型自己的回复回灌 + 纠正提示重试一次（repair-retry），仍失败才走诊断 fallback 保留原始输出。
- **进度显示让每次交互式讨论必崩**：Rich 14.3.3 不再调用 callable 渲染器，`Live` 刷新抛异常（`NUL` 上 `isatty=True` 可复现）。
- **校准 400 毒化成长库**：provider 返回 400 时旧代码把经验标成 `calibrated('unknown')`（47 条被毒化且无法重试）；改为 `raise`，未校准的经验留到下一轮重试。
- **持久化失败撒谎（F4）**：保存/落库失败不再报告"已持久化"；L1 记录失败显式降级为 `partial`，而不是装作完整成功。
- **环境 L1 误标**：经验记录未带 store 项目名时发显式告警，并加端到端 store-tag 不变式测试。
- **测试污染真实数据树**：pytest 不再写入真实的 `~/.forge-council`。
- **载荷越界**：打包/还原默认只带本项目，避免把已删除的记忆与技能副本"复活"。
- **载荷混入 SQLite 边车**：只读打开 WAL 库会重建 `-wal`/`-shm`；打包路径已排除并在 verify 里断言。
- **pack 跟随 junction**：Quant 的 4 个技能是 junction，robocopy 会把副本实体化带进载荷，新机器还原后技能静默脱离源仓库——现在跳过并告警。
- **pack 会把技能裁剪撤销**：pack 原本带"所有非 junction、非 council"的技能，在装着公开源技能的机器上重打一次就把"只带不可重装项"的裁剪撤销了；现在 pack 也读同一张可回收表。
- **迁移测试台崩溃时泄漏夹具**：崩溃路径到不了底部清理且不吭声，`%TEMP%` 里积累 12 个隐形夹具；现在 `trap` 打印完整错误并报出保留的夹具路径，启动时清扫 >24h 的兄弟夹具。
- **管道上下文编码**：`--context -` 用控制台编码读 stdin（中文 Windows = GBK），UTF-8 上下文进来就变乱码；改读 `sys.stdin.buffer` 并按 UTF-8 解码。
- **`--context -` 与 `--project` 同用会静默丢上下文**：Step 0 在判断哨兵之前就把项目上下文拼到了字面量 `-` 上；现在先解哨兵再拼。
- **空回包冒充发言**：上游返回既无 text 也无 thinking 的响应时，SDK 视为干净的 `end_turn`（无异常），旧代码把它存成占位符 `[empty response]` 当作成员位置（`was_partial=0`、无 error）；现在抛 `EmptyResponseError` 重试，持续为空则记为成员 error。
- **输出上限默认值过低**：`member` 4096 / `summary` 256 对上下文较重的评审是**会咬人的默认值**（两场真实评审各截断 21 / 17 条响应），上调为 8192 / 2048。

### 修复（2026-11-04：成长回路一次夯实）

- **L1 把 Markdown 标题当立场**：`_position_and_reasoning` 只跳过裸 `## Position`，`## Scope Guard` / `## 核心决策问题与范围界定` / `## 1. Substantive Position（…）` 等 15/121 条被当成专家立场存进 L1，L2 拿标题评分。现在跳过任意标题，只保留带判词内容的一行（`## Verdict: Reject`）；position/reasoning 存储上限从 200/300 提高到 400/600，并按句界裁剪避免半句。
- **`audit` 升级为失败类自检**：新增标题立场、思考泄漏、旧 200/300 截断、元评审空返回、测试话题、校准无区分度、超过 7 天未校准七类检查；`--repair` 从会话响应重建文本——错误文本重置 L2，纯截断扩展保留 L2（旧文本是新文本前缀）。
- **元评审空对象冒充成功**：模型在 thinking 里打转、`extract_json` 只找到 `{}` 时，旧解析器返回"成功但全空"的元评审。现在六组字段全空 = 解析失败 → 修复重试 → `META_REVIEW_ERROR` 诊断降级。
- **L2 校准自指**：outcome 一直取本次 synthesis，101 条校准里 0 条 `rejected`。新增 `forge-council outcome --session-id <id> --result "..."` 回填真实结果；校准优先用它，缺省时把 synthesis 明确标注为"非独立真值"；rubric 收紧（核心建议不一致即 `rejected`，不能用 `partial` 兜底）。回填同时**重置该会话的 L2**，否则周任务先按 synthesis 校准过的行会永远读不到真值。
- **盲区 `contradiction` 噪声**：旧关键词扫描把 "I do not accept the framing" / "Blocking on one point only" 当成否决。改为对立场行分类，只有显式 Reject/Block 才触发；`dimensions --signals` 同时聚合 `unintentional_gaps`，被反复漏掉的维度不再只是报告里的一行。
- **L3 只增不减**：进化 prompt 只给前 500 字，模型看不到后半段所以重复追加；去重只做子串，改写型重复拦不住。现在给完整 perspective + framework、token Jaccard（≥0.7）近重复检测；超过 2000/3000 字时**确定性**去重并以头尾预算截断（保留基础 output contract、`{perspective}` 与最新规则，中间省略条数显式标注），不再依赖模型改写——实测 cc-switch 对 4k 文本返回 17k–29k 字的"重写"，接受它只会更糟。
- **输出上限仍是绑定约束**：10-04 上调到 8192/2048 后，最近两次 noteforge/quant 评审仍各截断 5/2 条，hos-ralph、zmedia 也在上限——10-04 以来每次 partial 都是它。`member`/`summary` 再上调到 16384/4096。
- **回归测试**：新增 `tests/test_growth_hardening.py`（33 条），覆盖上述每个失败类；`audit --json` 长话题可解析、`outcome` 命令、`actual_outcome` 表迁移、L3 全量视角/去重/合并均有断言。测试总数 510 → 543。


## [0.4.0]

### 新增

- 招聘 council 专家（TalentAcquisition、HiringManager、CompensationAnalyst、ExecutiveAdvisor、CzechLawAdvisor、IndustryExpert）及 HiringCouncil skill。
- `rules/LearningCapture.md` — 清理后的 post-teardown agent，将 council 结论提炼为可复用规则。
- `defaults.yaml` 中按 agent 提供 skill 建议。

### 变更

- Council skill 描述收紧，增加了明确的 USE WHEN 触发条件。

[未发布]: https://github.com/BenHPM/forge-council/compare/v0.4.0...HEAD
[0.4.0]: https://github.com/BenHPM/forge-council/releases/tag/v0.4.0
