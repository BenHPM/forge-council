---
name: forge-council-data-dir-mechanism
description: ForgeCouncil 数据集中存 ~/.forge-council/projects/<项目名>/，勿用 --data-dir 相对路径（legacy 反模式会生成在消费项目 CWD）
metadata:
  node_type: memory
  type: reference
  originSessionId: 27f776c4-3ce5-4573-8d69-68a37c42e772
  modified: 2026-08-11T09:14:50.778Z
---

ForgeCouncil（`D:\ProgramData\Projects\ForgeCouncil\forge_council\`）数据布局是**集中式**的：所有项目数据存 `~/.forge-council/projects/<项目名>/forge_council.db`，共享角色经验存 `~/.forge-council/growth/`。`data_dir.py` 是唯一事实源。

**项目名解析顺序**：`FORGE_COUNCIL_PROJECT` env → git remote origin 名 → CWD 名（自动检测，sanitize 小写）。

**--data-dir 是 legacy 反模式**：相对路径（如 `--data-dir .forge-council`）会在消费项目的 CWD 里生成 `.forge-council` 文件夹（HOS-Ralph 2026-08 两次调用都中招，各消费项目冒出独立文件夹），违背集中式布局。data_dir.py 自己都会 WARN 提示改 `FORGE_COUNCIL_PROJECT=<name>`。

**正确调用**（2026-08-11 起 HOS-Ralph 文档已统一）：
```bash
FORGE_COUNCIL_PROJECT=hos-ralph forge-council discuss "评审话题" --project . -r auto
```
绝对 `--data-dir` 仍是 legacy 模式，只是指到别处——不是正确解法。

**排查方法**：遇到消费项目冒出 `.forge-council/`，先看它是不是用了 `--data-dir`（读消费方文档/命令），改成 env 前缀即可，不用在消费项目里删数据（数据本就不该在那）。相关：[[ccswitch-proxy-auth-lesson]]、[[claude-p-autonomous-side-effect]]
