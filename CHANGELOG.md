# 更新日志

本文件记录本项目所有值得关注的变更。

该格式基于 [Keep a Changelog](https://keepachangelog.com/)。

## [0.5.0] - 2026-07-09

### 变更

- 所有文档翻译为中文（README、CHANGELOG、INSTALL、CONTRIBUTING、SECURITY、AGENTS、GEMINI）
- 脱敏：GitHub 用户名、个人邮箱等敏感信息已替换为占位符

## [未发布]

### 新增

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

## [0.4.0]

### 新增

- 招聘 council 专家（TalentAcquisition、HiringManager、CompensationAnalyst、ExecutiveAdvisor、CzechLawAdvisor、IndustryExpert）及 HiringCouncil skill。
- `rules/LearningCapture.md` — 清理后的 post-teardown agent，将 council 结论提炼为可复用规则。
- `defaults.yaml` 中按 agent 提供 skill 建议。

### 变更

- Council skill 描述收紧，增加了明确的 USE WHEN 触发条件。

[未发布]: https://github.com/你的用户名/forge-council/compare/v0.4.0...HEAD
[0.4.0]: https://github.com/你的用户名/forge-council/releases/tag/v0.4.0
