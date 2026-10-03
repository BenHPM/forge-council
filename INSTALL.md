# forge-council 部署

> 本文件遵循 [install.md](https://github.com/mintlify/install.md) 标准 —— **写给 AI 代理执行**。
> 人类读者请看 [README.md](README.md)；环境快照、已知坑与迁移清单见 [docs/deployment.md](docs/deployment.md)。

你正在一台**新机器**上部署 ForgeCouncil。请按阶段顺序执行，**每个阶段收尾确认后再进入下一阶段**。
阶段 A 里有你做不到的事（需要人的账号、密钥或提权）—— 到了那里就停下来，把清单交给用户，等回复。

---

## 1. 目标与完成标准

把引擎、技能、评审数据、成长数据、模型链路全部就位，使命令行 `forge-council` 与会话内 `/council` 都可用。

全部完成时，下列命令全绿：

```sh
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\verify-deployment.ps1
```

完成标准：

- [ ] `scripts/verify-deployment.ps1` 无 FAIL（`payload scope` 两条若 FAIL，说明手上这份
      `migration/` 载荷是重打之前的旧版本，处置见 B5）
- [ ] `forge-council history` 能看到 6 个项目的会话（不是空的）
- [ ] `~/.forge-council/growth/` 下 `experiences.db` 与 `role_overrides.yaml` 都在
- [ ] `forge-council growth-status` 的 `pull would add` 为 0（仓库基线已吸收）
- [ ] 会话内 `/council` 冒烟一次成功

---

## 2. 阶段 A — 人工授权（停下来问人）

这三件事**你必须先问用户**，不要自己想办法绕过。做完 A 才能进阶段 B。

| # | 事项 | 为什么不能由你完成 | 你要做什么 |
|---|------|------------------|-----------|
| **A1** | Claude Code 已装好并能连上模型 | 你就是它。你跑不起来，后面所有步骤都没人执行 | 若用户正在 Claude Code 会话里读这段，A1 已完成，直接过 |
| **A2** | cc-switch 的 provider 密钥 | `~/.cc-switch/cc-switch.db` 有 40+ MB，内含 20 多个 provider 的 token。**这类文件永远不能进 git** | 让用户二选一：① 从旧机**整体复制** `~/.cc-switch` 目录过来；② 在新机装好 cc-switch 后手工录入 provider。复制完必须确认 cc-switch 设置里 `enableLocalProxy` 为开 |
| **A3** | 任何需要 UAC 提权的安装 | 提权对话框只有人能点 | 优先装到用户目录（不需要提权）。确实需要提权时，把命令原样给用户，让他执行 |

A2 的判据（你可以自己查）：

```sh
ls ~/.cc-switch/cc-switch.db          # 存在且体积几十 MB = 密钥已就位
```

---

## 3. 阶段 B — 自动执行

以下步骤**全部由你完成**，不需要再问用户。每步都是幂等的，失败可以重跑。

### B1. 确认仓库位置

```sh
git -C <repo> status
```

仓库可以在**任意路径**（`scripts/*.ps1` 都用自身位置推导仓库根，不硬编码盘符）。
但 `~/.claude/agents` 与 7 个技能是**绝对路径 junction**，换路径后必须重跑 B4 重建。

### B2. Python 3.10+

```sh
python --version
```

低于 3.10 或没有 `python` 时，**你可以自行安装**：

```sh
winget install -e --id Python.Python.3.13
```

装完需要新开 shell 才会进 PATH。

> ⚠️ 坑：Windows 应用商店的 `python3.exe` 别名是个存根，在非交互 shell 里**不输出任何内容、直接非零退出**。
> 一律用 `python`，不要用 `python3`。若某脚本报"找不到 python3"，先 `command -v python3` 看是不是命中了
> `WindowsApps\python3` 存根。

### B3. 安装引擎

```sh
pip install -e .
pip show forge-council          # Editable project location 应指向本仓库
forge-council --help
```

没有用 venv 是刻意的：这个引擎要能被任意目录下的项目直接调用。
若用户想用 venv，需保证激活后 `forge-council` 仍在 PATH 中。

### B4. 挂载技能与智能体

```sh
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\link-skills.ps1
```

建立 8 个 Windows **目录 Junction**（`agents` + 7 个 council 技能），指向本仓库。
Junction 既不需要管理员权限也不需要开发者模式，改仓库源码立即生效。

> 目标位置若已是**真实目录**，脚本会整体中止且不做任何改动 —— 这是防止覆盖用户已有技能。
> 遇到就报告用户，由他决定删哪个。
>
> ⚠️ 不要用 git-bash 的 `ln -sfn`（MSYS 建不了目录链接），也不要用 PowerShell 的
> `New-Item -ItemType SymbolicLink`（无开发者模式会失败）。**只有 Junction 可用。**

### B5. 恢复评审数据与成长数据

```sh
# 先干跑：打印计划、一个字节都不写；确认后再执行
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\restore-migration.ps1 -DryRun
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\restore-migration.ps1
```

这个脚本做五件事：

1. 先按 `migration/MANIFEST.txt` 里的 SHA256 校验载荷完整性（**复制之前**校验，坏了就不动手）
2. 恢复 `~/.forge-council`（会话层 + L1/L2/L3 成长层）
3. 恢复 `~/.claude` 的非仓库部分（`CLAUDE.md`、提示音 hooks、`skills/`、`projects/*/memory/`）
4. 合并 `settings.json`（只补本地缺的键，并把旧机的 `C:\Users\<旧用户名>` 改成新机的）
5. 吸收仓库里的**成长基线** `growth/`（`forge-council growth-import`，纯并集，不会删本地东西）

**默认范围是收窄的，不要放宽**：载荷是快照，越界的载荷会把已删的记忆带回新机器。

- 持久记忆**只还原本项目**，落点改写到**本机**的 slug（载荷里以项目名为键，与路径无关；
  Claude Code 只读 `<本机 slug>` 那个目录，照键名写回等于没还原）。其他项目的目录会被跳过并
  打印条数，除非显式传 `-AllProjectMemory`。
- council 系列技能**一律不从载荷还原**（含 `Cu4Oo2k3` 这类哈希命名副本）——它们由仓库经
  B4 的 `link-skills.ps1` 提供。
- 脚本若打印 `packed before the scope fix`，说明载荷是重打之前的旧版本，报告用户：在**持有
  权威数据的那台机器**上重跑 `scripts\pack-migration.ps1` 并 push，不要在新机器上手工删载荷目录。
  之后 `scripts\verify-deployment.ps1` 的 `payload scope` 两条会因此记 FAIL，属如实报告。
- 若打印 `nothing in the payload belongs to this project`，说明载荷把本项目的目录名还写成
  「打包机绝对路径的 slug」这种旧格式（2026-10-02 之前都是），同样按上面方式重打一次。

**合并策略是不覆盖用户的东西**，读它的输出：

- `~/.forge-council` 的会话**按 id 合并**（默认并集：只加不减、跑两次不重复）；`-Prune`
  让载荷成为权威（删掉本机有、载荷没有的会话与其经验，R5）；`-Force` 用载荷整棵树替换
  （先备份成 `.bak-<时间戳>`）。载荷里没有对应项目的本机项目一律保留并报告
- `reports/*.md` 不进载荷（派生品）：`forge-council report --id <session-id>` 随时重渲染
- 载荷里的 `config.yaml` 会被放到仓库根（本地已有则不动，载荷版本落成 `config.yaml.incoming`）；
  它是 provider 要额外请求头时的落点，见 B6
- 技能**只装必需的**：判据是"被指令文件引用"，目前只有 `vision`（`~/.claude/CLAUDE.md` 的识图路径）。
  其余几十个第三方技能随载荷带着（不丢）但**不默认装**——需要时 `-Skill lark-doc,docx`，
  或 `-AllSkills` 全装。清单与策略登记在机器级仓库 `workstation`（`D:/Projects/workstation/skills.md`）。别默认全装：这台机器的取向是"有用才安装"
- 本地文件与载荷不同 → 载荷版本落成 `<名字>.incoming`，本地文件保留
- `skills/<名字>` 本地已有真实目录 → 跳过并报告

数据是**唯一不可再生**的部分（历史会话 + 模型看了历史后进化出的角色视角）。
恢复后必须核对：

```sh
forge-council history
```

第 5 步需要 `forge-council` 已在 PATH 上（即 B3 已完成）。它把仓库 `growth/` 里的
L1 经验与 L3 角色进化并进本机——**这一步让 `git pull` 等于产品升级**：载荷只带一台机器的
状态，`growth/` 带的是所有发布过的机器的累积。详细机制见 `docs/growth-baseline.md`。

### B6. cc-switch 与模型链路

ForgeCouncil **不持有任何 API 密钥**，它调用本机代理 `http://127.0.0.1:15721`（cc-switch），
由 cc-switch 按当前选中的 provider 转发。

```sh
# 代理是否活着（1.5 秒超时）
powershell -NoProfile -Command "Test-NetConnection 127.0.0.1 -Port 15721 -InformationLevel Quiet"
```

不通时按顺序排查：

1. cc-switch **没装** → 停下来问用户（这是阶段 A2 的一部分）。**不要凭记忆猜下载地址**：
   让用户给出官方发布页，或由用户自行下载安装。本机识别特征：产品名 `CC Switch`，
   发布者 `ccswitch`，默认装在 `D:\Program Files (x86)\CC Switch\cc-switch.exe`
2. cc-switch 装了但没跑 → 启动它（旧机设置为开机自启 + 最小化到托盘）
3. 在跑但代理没开 → 设置里打开 `enableLocalProxy`
4. **在跑、端口也通，但评审全专家失败** → 大概率是**当前选中的 provider 不接受引擎这种
   调用**。先看引擎打印的健康检查原因（它现在会区分"连不上"和"上游拒绝"）：

   ```sh
   # 当前 provider 是谁
   curl -s http://127.0.0.1:15721/status
   # 真实调用一次（1 专家 1 轮，最便宜）
   forge-council discuss "连通性验证：一句话说明你是什么模型" -r SystemArchitect -n 1 -q
   ```

   若报 HTTP 400 之类，说明 provider 需要额外的请求头。写进**本机的 `config.yaml`**：

   ```yaml
   proxy_headers:
     x-opencode-session: "{uuid}"     # OpenCode Go 需要这个头，缺了就是 400 MissingSessionID
   ```

   `config.yaml` 是 gitignored、**不随迁移载荷走**（见 docs/deployment.md 第 5 节），
   换机器时要么手抄，要么让用户确认这台机器该用哪个 provider。形状转换由 cc-switch 负责，
   引擎不需要也不应该加协议层——只补请求头。

链路真实可用性由 B8 的冒烟调用验证，不要只看端口通不通。

### B7. git hooks（可选，默认不启用）

```sh
git config core.hooksPath .githooks
```

> ⚠️ **本机不建议启用**。见 B2 的 `python3` 存根坑：`.githooks` 里的 YAML 校验会因此
> 每次提交都失败，且**不打印原因**。要启用就先关掉应用执行别名（Windows 设置 →
> 应用 → 高级应用设置 → 应用执行别名 → 关闭 `python3.exe`）。
> 不启用也能正常开发和提交。

### B8. 自检

```sh
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\verify-deployment.ps1 -WithTests
```

它会检查：仓库、Python、editable 安装、8 个 junction、`settings.json` 关键键、
数据根与成长文件、**每个项目的会话数与载荷基线是否吻合**、**载荷范围**（`payload scope`）、
**数据卫生**（空壳会话 WARN / 孤儿经验 FAIL，守则见 docs/data-hygiene.md）、
代理端口、git hooks，并跑一遍 pytest。

`payload scope` 两条断言的是 `migration/` 载荷本身（只应带本项目的 memory、不应含
council 技能副本），不看本机状态：载荷是旧范围时它们会 FAIL，处置见 B5。

最后再做一次**真实模型调用**（这一步才会暴露 provider/密钥问题）：

```sh
forge-council discuss "连通性验证：一句话说明当前模型" -r SystemArchitect -n 1
```

---

## 4. 出错了怎么办

| 症状 | 根因 | 处置 |
|------|------|------|
| `forge-council` 命令找不到 | editable 安装没做，或 PATH 没有 Scripts | 重跑 `pip install -e .`；确认 pip 的 Scripts 目录在 PATH |
| `forge-council history` 是空的 | 数据没恢复，或恢复到了别的用户名下 | 检查 `~/.forge-council/projects/` 是否有 6 个项目目录；重跑 B5 |
| 历史里项目名带 `-<8位哈希>` 后缀 | `.project-marker` 的 `origin=` 指向了别的路径，引擎判定为另一个项目 | 载荷打包时已剥掉 `origin=`；若仍出现，删掉该 marker 里的 `origin=` 行再重跑 |
| 模型调用全部失败 | cc-switch 没跑 / 代理没开 / provider 没选 | 回到 B6 |
| 每次提交都被拒绝且无输出 | `python3` 存根让 hooks 误报 | 关掉应用执行别名，或 `git config --unset core.hooksPath` |
| junction 建立失败 | 目标位置已是真实目录 | 脚本会中止；让用户决定删哪个，不要自己删 |

---

## 附录 A — 上游 forge-cli 路径（本机不用）

本仓库属于 **forge 生态**（上游 [N4M3Z](https://github.com/N4M3Z)），`Makefile` 的
`make install` 走的是上游 [N4M3Z/forge-cli](https://github.com/N4M3Z/forge-cli)（Rust）
把内容部署到 Claude Code / Codex / Gemini / OpenCode 多条链路。

**本机不走这条路**，原因：

- `forge` CLI 未发布到 crates.io（`cargo install forge-cli` 不成立），且本机没装
- `make` 本机也没有
- 本机用 Junction 挂载（B4）替代，Python 引擎自足

只有当用户明确要**部署到 Codex/Gemini/OpenCode** 时才需要 forge CLI：
从它的 [releases](https://github.com/N4M3Z/forge-cli/releases) 取预编译包
（如 `forge-cli-windows-x86_64.zip`），或源码 `cargo build --release`。

`module.yaml` 是模块契约声明，保留即可，零运行时成本。
