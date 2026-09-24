---
name: forgecouncil-machine-deployment-2026-09
description: 本机ForgeCouncil运行面实测：仓库路径固定D:\ProgramData\...、~/.claude用Junction挂载、make/forge/cmd均不可用、PS5.1读ps1为GBK、cc-switch与~/.forge-council为不可再生状态
metadata: 
  node_type: memory
  type: project
  originSessionId: 01c29169-ddfb-42cf-b6b7-5232353408f8
  modified: 2026-09-23T04:09:40.910Z
---

2026-09-23 为"新电脑迁移不反复部署"实测记录。完整文档：仓库 `docs/deployment.md`（私有仓库故不脱敏，含真实路径）。

**本机运行面（全部实测，不是推测）**：
- 仓库固定 `D:\ProgramData\Projects\ForgeCouncil`（私有，`BenHPM/forge-council`）；路径不能变，因为挂载是绝对路径。
- `~/.claude/agents` + 7 个 council 技能 = **Windows 目录 Junction**（`Get-Item ... .LinkType` = Junction）。**Junction 才可行**：git-bash `ln -sfn` 报 `Not a directory`；`New-Item -ItemType SymbolicLink` 无开发者模式失败；MSYS 的 `cmd` 本身已损坏（`/c/msys64/usr/bin/cmd: line 8: : command not found`）→ `mklink` 用不了。工具：`scripts/link-skills.ps1`。
- **`make` 与 `forge` CLI 都没装** → `make install`/`make validate` 跑不了；校验改用 `bash .githooks/pre-commit` + `pytest`。
- **上游生态** = [N4M3Z](https://github.com/N4M3Z)（Martin Zeman）：`N4M3Z/forge-cli`（Rust，assemble/validate/deploy markdown → 各 AI provider，**未发布 crates.io**，用 releases 里的预编译包）、`N4M3Z/forge-core`（Python，模块构建技能如 ResearchTopic）、`N4M3Z/forge-council`（本仓库的上游原件）。本项目是**生态里的一个模块**，早期用 git 子模块 `lib/`(forge-lib) 承载工具链，commit 4de5121（2026-05-24）改为依赖外部 forge-cli 二进制并删除子模块——所以仓库里找不到它们不是缺失。本机没装 forge CLI 不影响使用，只影响 `make install` 多 provider 分发。
- **Windows PowerShell 5.1 按 GBK 读 `.ps1`** → 脚本里写中文会解析崩；`scripts/*.ps1` 必须保持纯 ASCII。
- **Windows 应用商店的 `python3` 是执行别名存根**（`AppData\Local\Microsoft\WindowsApps\python3`）：`command -v python3` 命中它，但它非交互下静默非零退出。上游 `validate.sh` 的 YAML 检查因此对 module.yaml/defaults.yaml 各记一次错误 → 只打印 `2 errors found`、无任何明细（幽灵错误）。真解释器是 `python`（3.13.5，PyYAML 可用）。处置：关掉「应用执行别名 → python3.exe」。
- **本条与钩子叠加 = 陷阱**：本机 `git config core.hooksPath` 为空（GitHub 的 .githooks 一直休眠），所以没人发现；一旦执行 `git config core.hooksPath .githooks` 启用钩子，上述幽灵错误会让**每次提交都被拒绝且看不到原因**。
- **与上游互不可见**：`BenHPM/forge-council` 是**独立私有仓库、不是 GitHub fork**（API `fork:false`、`parent:null`）→ 不出现在上游 fork 列表，上游收不到通知也看不到内容。共享 17 个提交（共同根 `9c1a78d`），本仓库独有 53，上游独有 2（`d4effa8 feat: add HarnessCouncil skill`）。上游 `N4M3Z/forge-council` 公开、**EUPL-1.2**，本仓库保留同一份 LICENSE（copyleft：私有使用无义务，公开分发才触发）。
- **版本号四处必须一致**：`pyproject.toml` / `module.yaml` / `forge_council/__init__.py` / `.claude-plugin/plugin.json`（2026-09-23 才把 plugin.json 从 0.4.0 补到 0.5.0）。已加测试 `test_version_consistent_across_manifests` 守住。
- Python 3.13 系统级（`D:\Program Files (x86)\Python\Python313`），`pip install -e .`，无 venv。
- 模型来源 = cc-switch 本地代理 `127.0.0.1:15721`；状态在 `~/.cc-switch`（`cc-switch.db` 44MB，23 个 provider 及其密钥）→ 迁移时整目录复制。
- 不可再生状态：`~/.forge-council`（projects 6 项目 28 会话语料 + growth 的 experiences.db 与 L3 进化产物 role_overrides.yaml）。工具：`scripts/backup-data.ps1`（顺带备份 `~/.claude/projects/*/memory/`）。

**Why**: 这些是路径/权限/编码层面的环境事实，代码库和 git 历史都看不出来；漏一个就要在新机器上重新踩一遍。

**How to apply**: 新机器按 `docs/deployment.md` 六步走（克隆→pip install -e .→复制 ~/.cc-switch→跑 link-skills.ps1→复制 ~/.forge-council→跑验证清单）。相关：[[forgecouncil-data-cleanup-2026-09]]、[[forgecouncil-growth-loop-2026-09]]。
