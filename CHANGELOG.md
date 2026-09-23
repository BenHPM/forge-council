# 更新日志

本文件记录本项目所有值得关注的变更。

该格式基于 [Keep a Changelog](https://keepachangelog.com/)。

## [0.5.0] - 2026-07-09

### 变更

- 所有文档翻译为中文（README、CHANGELOG、INSTALL、CONTRIBUTING、SECURITY、AGENTS、GEMINI）
- 脱敏：GitHub 用户名、个人邮箱等敏感信息已替换为占位符

## [未发布]

### 新增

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

### 移除

- `lib/` git 子模块和 `.gitmodules` — 由 `forge-cli` 外部二进制工具替代。
- `AgentTeams.md`（仓库根目录）— 由 `rules/AgentTeams.md` 替代，作为规则而非 `@` 包含方式部署。
- `VERIFY.md` — 验证步骤已嵌入 `INSTALL.md`，遵循 Mintlify 标准。
- `install-teams-config`、`install-agents`、`install-skills`、`verify-skills`、`verify-agents`、`lint`、`check`、`init`、`test` 等 Makefile 目标 — `forge install` 和 `forge validate` 覆盖了相同的功能范围。
- `agents.*.scope` 和 `defaults.yaml` 中的顶层 `teams:` 字段 — forge-cli 不使用它们。

### 修复

- **自我迭代闭环静默失效**：cc-switch 代理忽略 `thinking={"type":"disabled"}` 并对 sonnet 强制 extended thinking；过小的 `max_tokens`（1024/2048/8192）让思考 block 饿死 JSON text block，所有 JSON 提取路径（校准/进化/元评审/综合裁决）静默 collapse 为 `Expecting value at char 0`，L2/L3 看起来"死了"却不报错。统一改为 `max_tokens=16384`（仅上限，按实际用量计费）。约定见 `docs/model-call-conventions.md`。
- **解析失败保留原始输出**：校准/进化/元评审的 JSON 解析失败不再静默 fallback（校准静默归 `unknown` 是闭环断裂元凶），改为保留 `CALIBRATION_ERROR:` / `EVOLUTION_ERROR:` / `META_REVIEW_ERROR:` 前缀 + 原始模型输出预览，CLI 据此显式警告。
- **校准 outcome 证据改用头尾窗口**：`_build_outcome_summary` 只取 synthesis 头部会漏掉末尾的最终推荐（低质量 session 开头是模型元评论"Need produce the Council Lead synthesis..."），迫使评估器答 `unknown`（false unknown）。改为超 4000 字符时取头 2000 + 尾 2000。`calibrate_all_uncalibrated` 复用同一逻辑。
- **校准 prompt 示例 notes 不可回显**：模板中 `"notes": "brief, evidence-based explanation"` 被模型逐字回显（19 条 unknown 中 9 条 notes 就是这句），改为尖括号占位 + "Never repeat the placeholder" 指示。
- **进化产出跨项目落地**：`evolve --apply` 默认写入全局 `~/.forge-council/growth/role_overrides.yaml`（`--scope project` 回退到项目级）；`roles.py` 三层加载新增全局层（built-in -> 包内 roles_data.yaml -> 全局 role_overrides.yaml -> 项目 role_overrides.yaml）。修复 `EvolutionWriter` 对全新 override 文件覆写 `{perspective}` 占位符的 bug（新增 `_load_baseline()` 基线播种）。
- **闭环在真实生产数据上激活**：清理 24 条孤儿 L1 经验（F4 persist 失败遗留，会毒化 `count_sessions`）；批量校准 70 条真实经验 0 失败（confirmed 23 / partial 25 / superseded 3 / unknown 19）；进化 5 个角色并产出首份 role_overrides.yaml。
- **相对 `--data-dir` 弃用警告**：`resolve_data_dir()` 遇到相对路径的 `--data-dir`（如 `--data-dir .forge-council`）时，会在消费项目的 CWD 下创建独立文件夹（HOS-Ralph 实测产生 `D:\...\HOS-Ralph\.forge-council`），破坏集中式 `~/.forge-council/projects/<name>/` 布局。现在保留向后兼容但仍正常工作，同时打印弃用警告并引导改用 `FORGE_COUNCIL_PROJECT=<name>` 或绝对路径。CLI `main()` 配置 logging 使警告对用户可见。
- **数据被误隔离到 `<name>-<hash>`（BalloonStamp）**：项目指纹原基于本地文件路径，同一项目更换目录/大小写/斜杠即产生不同指纹，被误判为"同名不同项目"而重定向到 `balloonstamp-ca7734f9/`，与 `balloonstamp/` 历史数据分裂。现在指纹改为基于 git remote origin URL（稳定：跨目录移动/克隆/worktree/Windows 大小写不变），无 remote 时回退规范化路径；`.project-marker` 新增 `origin=` 记录真值。碰撞判定以 origin 为准：origin 不同才是真碰撞；仅指纹不同（legacy 路径式 marker）时原地重打指纹而非重定向，防止 scheme 切换把存量项目全部碎片化。历史已分裂数据已手工合并（`517f74e70f4e` 迁入 `balloonstamp/`，孤儿目录删除）。
- **元评审自检散文输出**：cc-switch 对 sonnet 强制 extended thinking，元评审偶尔返回散文而非 JSON，导致自检结果丢失。现在 prompt 增加显式 "Output Rules"（整个响应必须是一个 JSON 对象，禁止 prose/代码围栏）；首次非 JSON 时把模型自己的回复回灌 + 纠正提示重试一次（repair-retry），仍失败才走诊断 fallback 保留原始输出。

### 移除

- **遗留手动脚本 `tests/test_e2e.py`**：无 pytest 测试收集（0 collected），写入已废弃的 `output/discussions/` 目录，功能被 `test_smoke_cli.py` 覆盖。
- **弃用的 `get_model()` 公开 API**：2-tier（fast/strong）遗留包装器，生产代码零引用、仅测试使用；4-tier 解析与 legacy 名映射已由 `get_tier_models()` / `resolve_model_id()` 完整覆盖。`tests/test_core.py`、`tests/test_comprehensive.py` 中相关 5 个测试同步移除。
- **`.githooks/jj-push`**：Jujutsu（jj）推送钩子，仓库为 git 工作流，无 jj 使用；`pre-commit`/`pre-push` 保留。
- **死配置键 `report_dir`**：`get_defaults()` 返回的 `report_dir`（默认 `output/discussions`）没有任何消费方，CLI 已改用 `<data_dir>/reports/`。
- **未使用的依赖 `aiofiles`**：代码中无引用，仅存在于 `requirements.txt`；`pyproject.toml` 为依赖权威来源。
- **本地残留 `output/`**：1057 个 2026-07 旧测试产物（3.3MB），gitignored + 未跟踪，由已废弃的 `report_dir` 默认值遗留。
- **空目录 `integrations/`、`templates/`**：未跟踪、无内容。
- **`.gitignore` 重复项**：`config.yaml` 出现两次；遗留的 `discussions/`、`MagicMock/` 条目已清理。

## [0.4.0]

### 新增

- 招聘 council 专家（TalentAcquisition、HiringManager、CompensationAnalyst、ExecutiveAdvisor、CzechLawAdvisor、IndustryExpert）及 HiringCouncil skill。
- `rules/LearningCapture.md` — 清理后的 post-teardown agent，将 council 结论提炼为可复用规则。
- `defaults.yaml` 中按 agent 提供 skill 建议。

### 变更

- Council skill 描述收紧，增加了明确的 USE WHEN 触发条件。

[未发布]: https://github.com/BenHPM/forge-council/compare/v0.4.0...HEAD
[0.4.0]: https://github.com/BenHPM/forge-council/releases/tag/v0.4.0
