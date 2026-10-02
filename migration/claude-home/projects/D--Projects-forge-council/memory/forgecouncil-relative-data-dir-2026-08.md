---
name: forgecouncil-relative-data-dir-2026-08
description: 消费项目（如HOS-Ralph）传相对--data-dir会在项目根生成.forge-council文件夹，破坏集中式布局；已加弃用警告
metadata: 
  node_type: memory
  type: project
  originSessionId: 1c16171a-35cf-4336-82cc-02cf216088a8
  modified: 2026-08-11T09:28:09.349Z
---

ForgeCouncil 的 `resolve_data_dir()` 对**相对** `--data-dir`（如 `--data-dir .forge-council`）解析为 `Path.cwd() / data_dir` 并创建目录——这是 legacy 反模式，会在消费项目根生成独立 `.forge-council/` 文件夹，破坏集中式 `~/.forge-council/projects/<name>/` 布局。

**实证**：HOS-Ralph 的 `CLAUDE.md:31` 和 7 个 archive 文档传 `--data-dir`（相对 `.forge-council` 或绝对旧布局路径），实测产生 `D:\...\HOS-Ralph\.forge-council`（用户手动清除）。另外那条绝对路径会指向 `D:\...\ForgeCouncil\forge_council\.forge-council`（旧布局，ForgeCouncil 曾自托管数据于包内），跑起来会污染仓库源码目录。

**修复（2026-08-11，commit f13c85e）**：`resolve_data_dir()` 对相对 `--data-dir` / `FORGE_COUNCIL_DATA_DIR` 打印弃用警告（logger.warning），引导改用 `FORGE_COUNCIL_PROJECT=<name>` 或绝对路径；`cli.main()` 加 `logging.basicConfig` 使警告对用户可见。向后兼容仍照常工作。`skills/council/SKILL.md` 不再推广 `--data-dir`。

**注意**：`--project` 在 CLI 里是"收集代码上下文"（discuss 专属），**不是**数据目录项目名——数据目录项目名靠 `FORGE_COUNCIL_PROJECT` 环境变量或自动检测。给消费方写文档时别混用。

**同名清理（同 commit）**：删除 `get_model()` 弃用 2-tier 包装器（`config.py`，仅测试引用，`resolve_model_id()`/`get_tier_models()` 已覆盖 legacy 名）、`tests/test_e2e.py`（0 collected）、`.githooks/jj-push`（Jujutsu，git 工作流）、死配置键 `report_dir`、`requirements.txt` 未用的 `aiofiles`、`.gitignore` 重复项、本地 `output/`（1057 个旧产物）。`test_sprint_features.py` 的 `TestDataDir`/`TestCircuitBreaker` 曾误判为重叠——实际是 CLI 层/熔断状态机的**唯一**覆盖，保留。382 测试全绿。相关：[[forgecouncil-context-isolation-2026-07]] [[forgecouncil-tier-alias-mode-2026-08]]
