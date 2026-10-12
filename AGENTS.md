# ForgeCouncil

**本文件不再维护。** 项目唯一权威文档：[CLAUDE.md](CLAUDE.md)（唯一更新入口）。

CLAUDE.md 已包含：定位（运行时引擎 / Markdown 编排资产两层）、全部 `forge-council` 命令、
构建与安装（`make install` / `make link` / `make validate`）、项目结构、技术栈、API 代理与模型映射、
跨项目集成、Skill 触发机制、**技能单一来源原则**、智能体与技能文件写法、命名约定、YAML 配置、
Markdown 风格、修改工作流、Git 约定、数据隔离。

本文件仅作为兼容 Codex / OpenCode 的转发指向存在，勿在此更新任何内容，避免文档不一致。
详见 CLAUDE.md「技能单一来源」一节：副本会漂移，`skills/*/SKILL.md` 与 `CLAUDE.md` 都只保留唯一源。

> 历史：本文件曾是与 CLAUDE.md 平行的贡献者文档（163 行，含构建/写法约定）。
> 因双源漂移（如"无需编译代码——仅包含 Markdown"已与本仓库的 `forge_council/` Python 包、
> `pyproject.toml`、`Makefile`、`tests/` 不符）于 2026-10-12 整合进 CLAUDE.md 并改为指针。
