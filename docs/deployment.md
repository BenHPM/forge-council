# 新机器部署与迁移手册

本文件是**旧机实测环境快照**（记录于 2026-09-23），仓库为私有，故不做脱敏：
所有路径、命令、provider 名称与旧机完全一致，新机器照做即可，不需要重新摸索。

> 本文覆盖的是 **Python 引擎（`forge_council/`）+ 本机运行环境**。
> **新机器部署请先看 [INSTALL.md](../INSTALL.md)** —— 那是写给 AI 代理执行的运行手册，
> 本文是它背后的环境快照与踩坑记录。技能/智能体的分发格式说明见 [README.md](../README.md)，
> 模型调用约定见 [model-call-conventions.md](model-call-conventions.md)，
> 数据审计与清理见 [data-hygiene.md](data-hygiene.md)。

## 0. 迁移清单总览

| # | 东西 | 旧机位置 | 在仓库里？ | 新机器怎么办 |
|---|------|---------|-----------|-------------|
| 1 | 仓库本体 | `D:\ProgramData\Projects\ForgeCouncil` | ✅ | `git clone`，**路径不必与旧机一致** |
| 2 | Python 包（editable） | 系统 Python 3.13 site-packages | ✅ 源码 | `pip install -e .` |
| 3 | cc-switch（模型来源） | `C:\Users\<user>\.cc-switch\` | ❌ 含密钥 | 整体复制目录 |
| 4 | Claude Code 配置 | `C:\Users\<user>\.claude\` | ❌ | **机器级**，大部分由 `workstation` 仓库的 `setup.ps1` 部署；只有本项目的持久记忆随本仓库载荷走，见第 4 节 |
| 5 | 评审数据与成长数据 | `C:\Users\<user>\.forge-council\` | ❌ | **必须复制**，见第 5 节 |
| 6 | 本机引擎配置（`config.yaml`） | 仓库根目录 | ❌ gitignored，**但随载荷走** | 由 `migration/config.yaml` 放回（本地已有则不覆盖，落成 `.incoming`），见第 5 节 |
| 7 | forge CLI（可选） | 未安装 | ❌ | 不装也行，见第 4 节说明 |

第 6 项是 2026-10-02 才浮出来的：`config.yaml` 不在 git，漏了它的症状是"代理通、端口开、
但评审全专家失败（HTTP 400）"。现在它进载荷（载荷是它唯一的自动通道），
`verify-deployment.ps1` 也会在"载荷有、本机没有"时记 FAIL。

**最容易被漏掉、代价最大的是第 5 项**：那是跨项目积累的全部评审会话与 L1/L2/L3 成长数据，
仓库里没有，丢了就是从头再来。

仓库里附带四个脚本（纯 ASCII PowerShell，幂等、可重复执行）：

| 脚本 | 作用 | 详见 |
|------|------|------|
| `scripts/link-skills.ps1` | 把 agents + 7 个 council 技能挂到 `~/.claude`（Junction） | 第 4.1 节 |
| `scripts/restore-migration.ps1` | **新机器**：校验载荷 → 按 session id 合并数据（默认并集）→ 还原本项目持久记忆 | 第 5 节 |
| `scripts/verify-deployment.ps1` | **新机器**：一条命令跑完第 6 节的全部检查，带 PASS/FAIL 与退出码 | 第 6 节 |
| `scripts/backup-data.ps1` | **旧机器**：备份 `~/.forge-council` + 持久记忆 | 第 5 节 |
| `scripts/pack-migration.ps1` | **旧机器**：把上面两样打包进 `migration/` 走 git 过去 | 第 5 节 |
| `scripts/test-migration.ps1` | **任何机器**：这三个脚本的端到端测试（合成夹具 + 故意破坏用例，退出码即结论） | 第 5 节 |

> `pack-migration.ps1` 打包前会**清空** `migration/` 下的两个子目录。
> 这不是洁癖：robocopy `/E` 只合并不删除，不清空的话，源端已经清理掉的污染数据
> 会在下一次打包时"复活"进载荷（2026-09-28 实际发生过一次，427 个 pytest 泄漏会话被重新带回）。

同一条教训的第二个面：**载荷的范围本身也是默认收窄的**。载荷是**快照**，还原会把里面
有的东西落回 `~/.claude`，所以「上次打包之后删掉的记忆」会在下一次还原时复活，
而且是落在一台从来没有过它们的机器上。默认范围与 `-AllProjectMemory` 的语义、
以及 2026-10-02 那次 13 个项目目录（12 个属于别的项目）的事故，见第 5 节。
（2026-10-04 起载荷里 `~/.claude` 只剩**本项目记忆**一项；技能已整个退出载荷。）

迁移脚本共用的判定（项目 slug 与归属）与密钥模式集中在
`scripts/lib/`（`payload-common.ps1` + `secret-patterns.ps1`）：**别单独复制某个 .ps1 文件**，
它们按同目录相对路径加载这两个库，只有整份 `scripts/` 一起才跑得起来。

## 1. 路径约定

> **2026-10-02 起现役机器是 `MATEBOOK-X-PRO`，仓库在 `D:\Projects\forge-council`。**
> 下文出现的 `SURFACEPRO` / `D:\ProgramData\Projects\ForgeCouncil` 是旧机，只作历史对照：
> 路径**不再需要**与旧机一致（Junction 由 `link-skills.ps1` 按脚本自身位置重建，已实测），
> 迁移载荷也已在现役机器上重打（见第 5 节）。

旧机仓库固定在：

```
D:\ProgramData\Projects\ForgeCouncil
```

这不是随手放的位置——`~/.claude/skills/` 与 `~/.claude/agents` 是指向该目录的
**绝对路径 Junction**（见第 4 节）。

但**新机器不必保持同一路径**：`scripts/link-skills.ps1` 用脚本自身位置推导仓库根
（`$PSScriptRoot`），所以仓库放哪都行，换路径只要**重跑一次该脚本**重建链接即可。
真正硬编码路径的只有 `settings.json` 里的 hooks 与 `permissions.additionalDirectories`，
`restore-migration.ps1` 会在恢复时把旧用户名替换成新机的。

## 2. Python 侧

旧机实测：

| 项 | 值 |
|----|-----|
| 解释器 | `D:\Program Files (x86)\Python\Python313\python.exe`（Python 3.13，**系统级，无 venv**） |
| 安装方式 | `pip install -e .`（editable，改源码立即生效，无需重装） |
| 入口 | `forge-council`（console script，见 pyproject `[project.scripts]`） |
| 依赖 | `anthropic`、`pydantic`、`python-dotenv`、`pyyaml`、`rich` |
| 要求 | `requires-python = ">=3.10"` |

新机器：

```sh
# 装一个 Python 3.10+（旧机是 3.13），确认 pip 可用
python --version
pip --version

cd /d/ProgramData/Projects/ForgeCouncil
pip install -e .
# 或只按锁定清单安装依赖：pip install -r requirements.txt
pip show forge-council          # 应显示 Editable project location: ...\ForgeCouncil
forge-council --help            # 入口可用
```

没有用 venv 是刻意的：这个引擎要能被任意目录下的项目（quant、hos-ralph 等）
通过 `forge-council` 命令直接调用，venv 反而增加"哪个环境"的摩擦。
若新机器想用 venv，需保证激活后 `forge-council` 仍在 PATH 中。

## 3. cc-switch（模型来源）

ForgeCouncil **不直接持有任何 API 密钥**，它调用本机代理 `http://127.0.0.1:15721`
（cc-switch），由 cc-switch 按当前选中的 provider 转发到真实模型。

- 默认地址常量：`forge_council/config.py` 的 `DEFAULT_PROXY_URL`
- 密钥处理：代理接受任意非空 key（`_normalize_api_key`），真正的密钥在 cc-switch 里

### 迁移方式

cc-switch 的全部状态（provider 列表、密钥、界面设置、健康记录）都在：

```
C:\Users\<user>\.cc-switch\          # 主要是 cc-switch.db（44 MB，含 23 个 provider 及其 token）
```

新机器：装好 cc-switch 应用后，**把整个 `.cc-switch` 目录覆盖过去**，
再在设置里确认 `enableLocalProxy = true`（本地代理开关，旧机为 true）。
这样 provider 与密钥全部保留，不需要重新录入。

### 当前映射快照（2026-09-23；provider 会变，见下）

当前选中 provider：**Command Code**（`https://api.commandcode.ai/provider/v1`），
四个 tier 全部映射到 `deepseek/deepseek-v4.1-flash`。
（2026-10-02 实测时选中的是 **OpenCode Go** —— 同一套映射思路，但多一个请求头要求，
见下。）

ForgeCouncil 发送**裸 tier 名**（`haiku`/`fable`/`sonnet`/`opus`），
由 cc-switch 通过 `ANTHROPIC_DEFAULT_*_MODEL` 映射——详见
[model-call-conventions.md](model-call-conventions.md)。**不要**在代码里硬编码 Claude 版本 ID。

### provider 兼容性：形状转换在 cc-switch，缺的请求头在引擎侧补（2026-10-02 实测）

> **归属**：这条坑是**机器级**的（影响任何经 cc-switch 调用模型的客户端），登记在
> `workstation` 仓库的 `gotchas.md` C4；本节只讲**本引擎**侧的落点（`config.yaml` 的
> `proxy_headers`）与验收。机器级清单把相关的两件也做成了条目：`cc-switch`（程序 + 配置库）与
> `claude-skill-essential` / `claude-skill-rag` / `claude-skill-verify`（三个机器级技能）。

cc-switch 的 provider 可以是 OpenAI Chat Completions 形状（例如 **OpenCode Go**，
DB 里 `meta.apiFormat = openai_chat`）——**形状转换由 cc-switch 完成**，引擎说 Anthropic
是对的，不需要也不应该为此加协议层。

但这类上游可能要求一个 Claude Code 客户端会带、裸 SDK 调用不带的请求头。OpenCode Go 要
`x-opencode-session`，缺了就是 `400 MissingSessionID`，表现为"代理通、端口开、但全专家失败"。
补法是本仓库根目录的 **`config.yaml`**（gitignored）：

```yaml
proxy_headers:
  x-opencode-session: "{uuid}"
```

- 判定顺序：`curl -s http://127.0.0.1:15721/status` 看 `current_provider`；再跑一次
  `forge-council discuss "连通性验证" -r SystemArchitect -n 1 -q`。引擎的健康检查会区分
  "连不上"与"上游拒绝（HTTP 400）"，按提示定位。
- 换 provider 后若报 400，先去掉 `proxy_headers` 再试（别的 provider 可能不需要）。
- `config.yaml` 不在 git（gitignored），所以**载荷是它唯一的自动通道**：pack 把它抄进
  `migration/config.yaml`，restore 在本地没有时放回（本地已有则不覆盖，载荷版本落成
  `config.yaml.incoming`），verify 在"载荷有、本机没有"时记 FAIL。
  换 provider 后若报了 400 又不想动这个文件，也可以临时用环境变量覆盖。

provider 会随订阅切换而变，需要最新映射时重新导出（只读，密钥自动打码）：

```sh
python - <<'EOF'
import sqlite3, json, pathlib
db = pathlib.Path.home()/".cc-switch"/"cc-switch.db"
c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
for pid, name, cur, cfg in c.execute(
    "select id, name, is_current, settings_config from providers where app_type='claude' order by is_current desc"):
    print(f"{'== ' if cur else '   '}{name}")
    for k, v in json.loads(cfg or "{}").items():
        if isinstance(v, (dict, list)): continue
        s = str(v)
        if any(t in k.lower() for t in ("key","token","secret","auth")): s = f"<{len(s)} chars>"
        if k.startswith(("ANTHROPIC_DEFAULT","ANTHROPIC_MODEL")): print(f"      {k} = {s}")
EOF
```

## 4. Claude Code 侧

`~/.claude` **不在 git 里**，需要单独迁移。旧机实测结构：

### 4.1 指向本仓库的目录链接（关键）

```
~/.claude/agents                                  -> D:\...\ForgeCouncil\agents
~/.claude/skills/council                          -> D:\...\ForgeCouncil\skills\council
~/.claude/skills/DebateCouncil                    -> D:\...\ForgeCouncil\skills\DebateCouncil
~/.claude/skills/DeveloperCouncil                 -> D:\...\ForgeCouncil\skills\DeveloperCouncil
~/.claude/skills/HiringCouncil                    -> D:\...\ForgeCouncil\skills\HiringCouncil
~/.claude/skills/KnowledgeCouncil                 -> D:\...\ForgeCouncil\skills\KnowledgeCouncil
~/.claude/skills/ProductCouncil                   -> D:\...\ForgeCouncil\skills\ProductCouncil
~/.claude/skills/ResearchCouncil                  -> D:\...\ForgeCouncil\skills\ResearchCouncil
```

这些是 **Windows 目录 Junction**（不是符号链接，也不是副本），
所以既不需要管理员权限也不需要开发者模式，改仓库源码立即生效。

**本机没有用 `make install`**：`forge` CLI 未安装（`which forge` 为空），
技能与智能体以 Junction 方式挂到用户级——这正是 `skills/` 单一来源策略的落实
（见 [AGENTS.md](../AGENTS.md)），代价是路径必须与旧机一致。

新机器重建（**一条命令，幂等**）：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File D:\ProgramData\Projects\ForgeCouncil\scripts\link-skills.ps1
```

脚本会重建全部 8 个 Junction；若某个目标位置已是**真实目录**则整体中止不覆盖。
`make link` 是同一件事的 Makefile 包装（本机没装 make，见第 7 节）。

⚠️ 不要用 git-bash 的 `ln -sfn`：MSYS 默认建不了目录链接，实测报
`failed to create symbolic link 'agents': Not a directory`。
PowerShell 的 `New-Item -ItemType SymbolicLink` 在本机也会失败（无开发者模式），
Junction 才是不需要任何额外权限的方式。

### 4.2 settings.json

`~/.claude/settings.json` 中与模型相关的环境变量**由 cc-switch 切换 provider 时自动重写**，
不要手改。旧机实际包含的键：

```
ANTHROPIC_BASE_URL               = http://127.0.0.1:15721     # 指向本地代理
ANTHROPIC_AUTH_TOKEN             = PROXY_MANAGED              # 占位符，真密钥在 cc-switch
ANTHROPIC_DEFAULT_{HAIKU,FABLE,SONNET,OPUS}_MODEL(_NAME)
CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS = 1                      # 委员会并行执行必需
CLAUDE_CODE_EFFORT_LEVEL         = max
ENABLE_TOOL_SEARCH               = true
```

其余键：`model = opus`、`effortLevel = max`、`theme = dark`、
`permissions.additionalDirectories = ["C:\\Users\\BenH\\.claude"]`、
hooks：`PermissionRequest` 与 `Stop`（调用 `~/.claude/play-sound.ps1` 播放提示音）。

**本仓库不再带它**（2026-10-04）：`settings.json` 是机器级的，归 `workstation` 仓库。
`env` 段换机时拷 `~/.cc-switch`，由 cc-switch 自己重写；非 `env` 的半（`model` /
`effortLevel` / `theme` / `permissions` / `hooks`）照该仓库的
`claude-home/settings.fragment.json` 人工合并——`C:\Users\BenH` 已替成 `<home>` token。

### 4.3 一并要带的本地文件

**除下列一项外，`~/.claude` 里的文件都归机器级**，由 `workstation` 仓库的 `setup.ps1`
部署（`claude-home/` 与 `skills/`），本仓库的迁移载荷一概不带（2026-10-04）：

| 文件/目录 | 作用 | 来源 |
|-----------|------|------|
| `~/.claude/projects/*/memory/` | 各项目的持久记忆（`MEMORY.md` + 事实文件） | **唯一走本仓库载荷的**：默认只带本项目，见第 5 节 |
| `~/.claude/CLAUDE.md` | 全局约定（含识图能力走 vision 技能） | `workstation` 的 `claude-instructions`（`setup.ps1` 部署） |
| `~/.claude/play-sound.ps1` + `Little_Crystal.mp3` / `Naughty.mp3` | hooks 提示音 | `workstation` 的 `claude-sound-hook`（`setup.ps1` 部署） |
| `~/.claude/skills/vision`、`rag-skill`、`verify` | 归机器级的全局技能 | `workstation` 的 `skills/`，家目录是联接（`setup.ps1` 建） |
| `~/.claude/skills/{lark-*,docx,pdf,pptx,...}` | 其余技能 | 按需装，出处与命令见 `workstation/skills.md` 的「装回来」表 |
| `~/.claude/settings.json` | 模型/钩子/主题配置 | 见 4.2：`env` 由 cc-switch 写，其余照 `claude-home/settings.fragment.json` 合并 |
| `~/.claude/keybindings.json`、`config.json` | 界面偏好 | 可选，手工复制 |

> 隶属该仓库的 7 个 council 技能仍由本仓库经 `link-skills.ps1` 挂接（第 4.1 节），
> 不属于上表的「机器级技能」。
> 上表里标「可选」的 `keybindings.json` / `config.json`、以及任何本地 `agents/`、`commands/`
> 都不在载荷里，需要就手工复制。

`~/.claude/skills/` 下的 council 系列与三个机器级技能是**联接**（指向仓库），
`lark-*` 也是联接（指向 `~/.agents/skills`）；`robocopy /E` 会把联接跟随成副本，
所以换机时**别拷 `skills/`**——照 `workstation/skills.md` 重新挂。

## 5. 数据迁移（最容易漏）

```
C:\Users\<user>\.forge-council\
├── projects\           # 会话层：6 个项目 28 场真实评审 + Markdown 产物
│   ├── forge-council\  quant\  hos-ralph\  noteforge\  balloonstamp\  cc-connect\
└── growth\
    ├── experiences.db      # L1 跨项目经验（83 条，全部已校准）
    └── role_overrides.yaml # L3 进化成果（2026-08 产出，控制各角色的评审视角）
```

这是**唯一不可再生**的部分：会话是历史事实，`role_overrides.yaml` 是模型看了历史数据后
进化出的角色视角。

### 走 git 的通道：`migration/`

2026-09-24 起，这些数据**已经进仓库**（`migration/`，私有仓库专用，`.gitignore` 里
用 `!migration/**` 显式放行）。所以新机器的主路径是 **clone 即得**，不再需要 U 盘：

```powershell
# 旧机器：打包（会先清空 migration/ 下的两个子目录，见第 0 节的说明）
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\pack-migration.ps1
git add migration && git commit -m "chore: refresh migration payload" && git push

# 新机器：恢复（校验 SHA256 -> 按 session id 合并 -> 还原持久记忆）
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\restore-migration.ps1

# 先看计划再动手：打印将要执行的每一次复制，且一个字节都不写
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\restore-migration.ps1 -DryRun
```

`-DryRun` 打印将要执行的每一次复制与落点，且**写不了**任何东西——它把 `Copy-Item` /
`robocopy` / `New-Item` 这三个写原语在本次运行里换成记录器（PowerShell 的函数优先于同名
cmdlet 与外部命令），而不是在十几处调用点各判一次标志位：漏判一处就是"干跑却写了"，
那比没有干跑更糟。唯一不是 cmdlet 的写入（外部的 `forge-council growth-import`）在它的位置
显式守卫。载荷校验在计划之前，所以坏载荷连计划都不会给。

**已知边界**：载荷对**文件**只增不删——本地已有、载荷里没有的文件（持久记忆、`config.yaml`、
growth 快照）原样保留，"源端删掉的文件"不会在目标端消失。**会话不走文件级复制**，它按 id
有显式语义：默认并集（不删本地）、`-Prune` 载荷权威（删本机多出的会话）、`-Force` 整树替换，
见下文「会话数据按 id 合并」。

`restore-migration.ps1` 的合并策略是**不覆盖用户的东西**：`~/.forge-council` 已有数据时
按会话 id 合并（默认不删任何本地会话；要整树替换得显式 `-Force`，且会先备份）；本地文件
与载荷不同时保留本地、载荷版本落成 `<名字>.incoming`。所以它在同一台机器上重跑也安全。
脚本最后还会执行 `forge-council growth-import`，把仓库的成长基线并进本机（见下）。

#### 载荷范围：默认只带本项目

`migration/` 里三类东西的范围是**刻意区分**的：

| 载荷内容 | 范围 | 理由 |
|---------|------|------|
| `forge-council/`（会话层 + `growth/`） | 全部项目 | 评审历史本身，跨项目都要带走；库副本 VACUUM、不带 `reports/` |
| `config.yaml`（仓库根） | 本机一份 | gitignored，载荷是它唯一的自动通道；provider 要额外请求头时靠它 |
| `claude-home/projects/*/memory/` | **只带本项目**（`-AllProjectMemory` 放宽），且以**项目名**为键 | 各项目的持久记忆互相独立；**这是载荷里唯一的 `~/.claude` 内容** |
| 其余 `~/.claude`（`CLAUDE.md`、`play-sound.ps1`、两个 mp3、`settings.json`、**全部技能**） | **一概不带**（2026-10-04） | 机器级，归 `workstation` 仓库由其 `setup.ps1` 部署（见第 4 节）；带副本就是分叉：它不再跟随来源更新，还会在新机落成**真目录**、从此挡住宅的联接 |

为什么默认收窄：**载荷是快照**。`restore-migration.ps1` 会把载荷里有的东西落回
`~/.claude`，所以「上次打包之后删掉的记忆」会在下一次还原时复活，还落在一台从来没有过
它们的机器上。2026-10-02 新机部署时真实发生过一次：载荷里 13 个项目目录（12 个属于别的
项目）被一次性带回，而这个用户此前在老机上**已经特意删过**它们。技能副本当时也一起复活了
8 个（按目录名认不出来，形如 `Cu4Oo2k3`，要靠 SKILL.md 里的 `name: DeveloperCouncil` 判定）；
2026-10-04 起技能整个退出载荷、渠道交给 `workstation`，这类副本不会再出现。

`-AllProjectMemory` 是唯一的放宽开关（打包与还原各一个同名参数），语义是「这台机器是
所有项目记忆的唯一来源，我就是要全部带走」。默认不要加。

**记忆以「项目名」为键，与路径无关**：Claude Code 把持久记忆存在**按绝对路径命名**的目录里
（`~/.claude/projects/d--Projects-forge-council/memory/`），而那个名字在别的机器、别的路径下
必然不同。所以载荷**不**沿用这个名字，本项目的记忆固定存成
`claude-home/projects/<项目名归一化>/memory`（本项目即 `projects/forgecouncil/memory`）——
认它靠精确相等，不靠猜。`-AllProjectMemory` 带上的其他项目仍用它们各自的本机目录名。

还原时**落点会被改写到本机 slug**：Claude Code 只读
`~/.claude/projects/<本机 slug>/memory/`，照载荷里的键名写回等于没还原——文件在盘上、
助手照样空白（这正是 2026-10-02 事后要手工修的一件事）。键只是标识，落点由本机决定。

因此**旧格式载荷（本项目目录名 = 打包机路径的 slug，如 `D--ProgramData-Projects-ForgeCouncil`）
不再被认作本项目**：脚本会明确报告"载荷里没有属于本项目的目录"并给出它期望的键，不会
误还原到错名字的目录里。2026-10-02 之前打的载荷都属于这种，重打一次即可。

载荷把范围声明写进 `MANIFEST.txt`（`Memory scope:  this-project` / `all-projects`），
`verify-deployment.ps1` 据此断言。2026-10-02 之前打的载荷没有这一行，按「未声明」处理：
未声明不等于允许全带。

**现役机器**（2026-10-02 起）：`MATEBOOK-X-PRO`，仓库在 `D:\Projects\forge-council`。
`migration/` 就是在这台机器上按新范围重打的（`MANIFEST.txt` 里 `Packed:` / `Host:` 是凭据），
越界的 13 个项目目录与 8 个技能副本随这次重打一起消失——**重打自动收窄，不要手工删**：
打包会整棵清空 `claude-home/` 重建，手工删只会制造一个「任何脚本都不会再产生」的中间状态，
还让 `MANIFEST.txt` 的计数与内容对不上。旧的全量载荷仍在 git 历史里（`3e42263`、`771f15c`），
真需要那份快照可以从历史里取，不会因为重打而丢。

换机器或换路径时重打包的顺序（打包必须在**持有权威数据的那台机器**上跑）：

```powershell
# 旧机器（或任何仍持有更新数据的机器）：先拉到当前脚本，再重打
git pull
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\pack-migration.ps1
git add migration && git commit -m "chore: refresh migration payload" && git push

# 新机器：再拉一次即可
git pull
```

`verify-deployment.ps1` 在 `payload scope` 段把「载荷里出现别家项目的 memory」或「出现技能
目录」记为 **FAIL**：看到就说明手上这份载荷是重打之前的旧版本，不是本机部署出了问题。

#### 会话数据按 id 合并，不按文件覆盖

会话的"身份"是它的 **id**，不是文件名或路径。所以还原不再把载荷的目录树覆盖过来，而是
**按 id 合并**（`scripts/lib/merge_sessions.py`），三种语义各自显式：

| 模式 | 语义 | 什么时候用 |
|------|------|-----------|
| 默认 | **并集**：载荷里有的、本机没有的会话被加入（含逐字稿），本机已有的原样保留；跑两次不会重复 | 平时。多机都写过也不会丢东西 |
| `-Prune` | 载荷是权威：本机有、载荷里没有的会话被删除，连同它的逐字稿与**经验**（data-hygiene R5） | 交班/归零，确认载荷已覆盖全部历史之后 |
| `-Force` | 用载荷整棵树替换 `~/.forge-council`（先备份成 `.bak-<时间戳>`） | 从已知良好快照做一次彻底重置 |

只有 `-Prune` 会删东西，所以它是显式开关：**"源端删掉的"与"这台机器从来没有过"在默认
模式下不会混为一谈**——这正是旧的文件级复制永远表达不了、导致 2026-09-28 那次 427 条
已删会话复活的原因。另：**载荷里没有对应归档的本机项目会保留并报告**（`not in the
payload - kept as-is`），因为"打包机没有这个项目"不等于"这个项目被删了"。

成长层（`growth/`）不走这套：它有自己的并集通道（`growth-import` + 文本基线），所以载荷里的
`growth/experiences.db` 只在**本机没有**时才放，绝不覆盖（覆盖会丢掉还没进基线的本地经验）。

#### 载荷不带什么东西（派生品与已删内容）

| 不带 | 为什么 | 怎么拿回来 |
|------|--------|-----------|
| `reports/*.md`（1.24 MB / 16 个） | 同一场会话的**渲染稿**，与 `sessions/*.md` 内容重复 | `forge-council report --id <session-id>`（写回 `<数据目录>/reports/`） |
| SQLite 自由页 | `auto_vacuum=0` 时删除的行不会归还给文件——**已删会话的内容会物理留在库里并随载荷走**（实测曾占 2.0 MB / 7.2 MB） | pack 对载荷里的库副本执行 `VACUUM`（WAL 也会被 checkpoint 进主文件） |

#### 技能不由本仓库承载（2026-10-04 起）

技能清单与安装策略是**机器级**关注点（第二个消费者＝每一台新机器），归
**`workstation` 仓库**（`D:/Projects/workstation/skills.md`，remote `BenHPM/workstation`）。
本仓库**不再是技能的承载方**：

- 载荷既不带自著技能（`vision` / `rag-skill` / `verify` 的源已进那个仓库的 `skills/`，
  家目录改由它的 `setup.ps1` 建联接），也不带任何第三方技能；
- `restore-migration.ps1` 随之去掉 `-Skill` / `-AllSkills` 两个参数；
- `verify-deployment.ps1` 的 `payload skill inventory` / `essential skills installed` /
  `local skills captured by payload` / `skills mounted from a repo` 几行，合并成**一条**
  断言 `no skills in payload`（载荷里出现技能目录即 FAIL——那一定是旧版本的载荷）；
- `scripts/lib/payload-common.ps1` 里的技能判定（council 技能表、可重装表解析器、
  `$essentialSkills`）随之删除。

机器级技能怎么装、从哪装、命令是什么，只看 `workstation/skills.md` 的「装回来」表——
**别在别处复述**（一条事实一个地方）。

#### 什么时候重打载荷（别每次评审都打）

载荷是**交接用的快照**，不是持续同步的管道——它自己的合并语义（按 id 并集）也支持这一点：
陈旧载荷只会"少带新会话"，不会覆盖任何东西。所以：

- **在交接时打**（新机器部署、换机、临时留档），或按计划周期性打；
- 不要每次评审后都打：每次重打都会把整份载荷的变化提交进 git 历史（仓库 `.git` 现在
  ≈ 19.8 MiB，几乎等于载荷本身体积）；
- 本机的持久保障另有通道：`scripts/backup-data.ps1`（离线兜底）+ `growth/` 文本基线。

载荷构成（2026-10-04 起：只剩会话层、成长层与本项目记忆）：

| 内容 | 体积 | 能否由别处恢复 |
|------|------|---------------|
| `forge-council/projects/*`（会话 + 库） | ≈9.6 MB | ❌ 不能（评审历史） |
| `forge-council/growth/*` | 小 | ❌ 不能（L1/L3 成长；另有 `growth/` 文本基线通道） |
| `claude-home/projects/*/memory` | 0.12 MB | ❌ 不能（本项目记忆） |
| `config.yaml` | 0.6 KB | ❌ 不能（gitignored，载荷是它唯一的自动通道） |

技能的 8.9 MB、以及 `CLAUDE.md` / `play-sound.ps1` / 两个 mp3 / `settings.json` 那
0.14 MB（2026-10-03 那次实测）**已不在载荷里**——归机器级，由 `workstation` 的
`setup.ps1` 部署（见第 4 节）。所以载荷从 19.3 MB 掉到 ≈9.8 MB，且以后只会随会话增长。

### 成长层通道：`growth/`（`git pull` 即升级）

`migration/` 走的是**一台机器**的状态快照。成长层另有一条文本基线：仓库 `growth/` 下的
`role_overrides.yaml` + `experiences.jsonl`，由 `forge-council growth-export` 发布、
`growth-import` 吸收，两边都是**并集**（不会删本地东西、不会覆盖本地进化）。

```bash
forge-council growth-status     # pull would add / push would add
forge-council growth-import     # 吸收仓库基线（新机器、git pull 之后）
forge-council growth-export     # 发布本机进化（然后 git add growth && git commit）
```

所以新机器拿到的是**所有发布过的机器的累积**，而不是出厂视角。机制、合并规则与前提
（writer 必须保持"只追加"）见 `docs/growth-baseline.md`。

### 离线/带外通道（保留）

没有网络或不想走 git 时，`scripts/backup-data.ps1` 仍然可用：

```powershell
# 旧机器备份（默认落到 %USERPROFILE%\forge-council-migration-<日期>）
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\backup-data.ps1 -Destination E:\migration\forge-council

# 新机器恢复
robocopy "E:\migration\forge-council\.forge-council" "$env:USERPROFILE\.forge-council" /E
```

这条通道的口径与 `migration/` 载荷**不同**，别混用：`backup-data.ps1` 是**本机全量备份**——
除 `~/.forge-council` 之外，它还**整棵**复制 `~/.claude\projects`，各项目的 `.jsonl`
会话流水也在其中（可达 GB 级；`-SkipMemory` 是跳过整棵，不是只跳记忆文件）。
所以手工还原记忆时要**只挑本项目的那个目录**复制回去：

```powershell
# 只还原本项目的持久记忆（<slug> 换成 ~/.claude\projects 下属于本项目的目录名）
robocopy "E:\migration\forge-council\.claude\projects\<slug>" "$env:USERPROFILE\.claude\projects\<slug>" /E
```

理由与载荷范围同源：多带一个目录，就是把已经删掉的记忆复活一次——包括复活的落点
写错（见上一节「记忆的落点会被改写」）。

不迁移的后果：
- `forge-council history` 空
- `calibrate --all` / `evolve --auto` 没有数据，L2/L3 直接停摆（门槛是 `--min-sessions`）
- 各专家系统提示词里不再注入历史经验（`Past Evaluations` 段为空）
- 8 月进化出的 role_overrides 全部丢失，角色回到出厂视角

## 6. 新机器验证清单

**一条命令跑完全部检查**（PASS/FAIL 表格 + 退出码，含 pytest）：

```sh
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\verify-deployment.ps1 -WithTests
```

它检查：仓库与分支、Python ≥ 3.10、editable 安装、8 个 Junction 指向本仓库、
`settings.json` 里引擎自己要走的两键（代理 URL、agent teams）、`~/.forge-council` 与成长文件、
**每个项目的会话数与载荷基线是否吻合**、
**载荷范围**（第 5 节：载荷里有没有别家项目的 memory、有没有混进技能目录）、`config.yaml` 落点、
**数据卫生**（R3 空壳 WARN / R5 孤儿 FAIL / L2 待校准队列 WARN /
可回收空间 WARN，见 data-hygiene.md）、
cc-switch 代理端口、git hooks。加 `-WithTests` 才跑 pytest。
（`~/.claude` 里的机器级文件——`CLAUDE.md`、提示音、技能——由 `workstation` 的 `verify.ps1`
检查，这里不再复述那份清单。）

「载荷范围」这几条是对 `migration/` 本身的断言，不看本机状态：载荷里出现其他项目的
memory 目录、出现**任何技能目录**（技能已整个退出载荷）、出现能识别的凭据，都记 **FAIL**
（载荷声明了 `-AllProjectMemory` 即 `all-projects` 时第一条跳过）；载荷带了 `config.yaml`
而本机没有，同样 **FAIL**。修法不是在现场删文件，而是让持有数据的机器重新打包。

退出码 0 = 全过；1 = 有 FAIL（WARN 不失败）。不开 `-WithTests` 时几秒出结果。

手工等价做法：

```sh
git -C <repo> status                                        # 干净
forge-council --help                                        # 入口可用
forge-council history                                       # 应有 6 个项目的会话
ls ~/.forge-council/growth/                                 # experiences.db + role_overrides.yaml
python -m pytest -q                                         # 测试套件全绿

# 模型链路（真实调用一次，只有这一步能暴露 provider/密钥问题）
forge-council discuss "连通性验证：一句话说明当前模型" -r SystemArchitect -n 1

# Claude Code 侧
powershell -NoProfile -Command "(Get-Item \"$env:USERPROFILE\.claude\skills\council\").LinkType"  # 应为 Junction
# 会话内执行 /council 冒烟一次
```

## 7. 已知偏差与坑（旧机实测）

- **`make` 未安装**：本机没有 make（`make --help` 报 command not found），
  Makefile 里的 `make install` / `make link` 都跑不了。等价操作：
  链接用 `scripts/link-skills.ps1`，校验用 `bash .githooks/pre-commit` + `python -m pytest -q`。
- **`forge` CLI 未安装**：要部署到 Codex/Gemini/OpenCode 才需要它；
  本机走 Junction，不需要。上游是 [N4M3Z/forge-cli](https://github.com/N4M3Z/forge-cli)
  （Rust，EUPL-1.2，**未发布到 crates.io**，所以 `cargo install forge-cli` 不成立；
  装的话从 [releases](https://github.com/N4M3Z/forge-cli/releases) 取预编译包
  `forge-cli-windows-x86_64.zip`，或源码 `cargo build --release`）。详见第 8 节。
- **Windows 应用商店的 `python3` 别名会让 `validate.sh` 误报 2 个错误**：
  `command -v python3` 命中的其实是应用执行别名存根
  `C:\Users\BenH\AppData\Local\Microsoft\WindowsApps\python3`，
  它在非交互 shell 里**不输出任何内容、直接非零退出**。上游 `validate.sh` 的 YAML
  检查因此对 `module.yaml`、`defaults.yaml` 各记一次错误，最后只打印
  `2 errors found`、**不打印任何明细**。这不是仓库的问题：同一个脚本在真解释器
  `python`（3.13.5，PyYAML 可用）下两个文件都合法。
  处置（二选一）：① 关掉别名——Windows 设置 → 应用 → 高级应用设置 →
  应用执行别名 → 关闭 `python3.exe`；② 什么都不做，只要不启用 git hooks 就无影响。
  ⚠️ 但若你执行了 `git config core.hooksPath .githooks` **启用钩子**，这个幽灵错误会让
  **每次提交都被拒绝**，且看不到原因。本机 `core.hooksPath` 为空（钩子一直休眠），
  所以至今没暴露。
- **MSYS 的 `cmd` 已损坏**：`cmd //c ...` 报
  `/c/msys64/usr/bin/cmd: line 8: : command not found`，
  所以 `mklink` 走不通；用 PowerShell 建 Junction。
- **git-bash 的 `ln -sfn` 建不了目录链接**（报 `Not a directory`），
  PowerShell 的 SymbolicLink 在无开发者模式下也失败——只有 Junction 可用。
- **Windows PowerShell 5.1 按 GBK 读 `.ps1`**：脚本里写中文会让字符串字面量
  在解析期就崩。`scripts/link-skills.ps1` 因此保持**纯 ASCII**，改动时勿加中文。
- **路径必须与旧机一致**：Junction 是绝对路径；换盘符要做第 4.1 节的重建。
- **cc-switch 必须在跑**：本地代理不启动时所有模型调用失败；
  旧机设置为开机自启 + 最小化到托盘。
- **不要提交 `~/.cc-switch`、`~/.claude`、`~/.forge-council` 进仓库**：
  含密钥与 44 MB 二进制库，靠本文档的复制步骤迁移即可。
- 旧机备份文件（2026-09-09 数据清理产物）在 `%TEMP%\*-backup*-20260909.db`，
  确认新机器数据无误后可删。
- **载荷是快照，范围默认收窄**：越界的 `migration/` 会把已删的记忆与技能副本"复活"到
  新机器上（2026-10-02 实测：13 个项目目录，其中 12 个属于别的项目，外加 8 个技能副本），
  且记忆的落点还要改写到本机 slug 才会被读到。范围、`-AllProjectMemory` 语义与收窄顺序
  见第 5 节「载荷范围」。

## 8. 上游生态：forge-cli 与 forge-core 是什么

本项目**不是**自成一体，它是 **forge 生态的一个模块**。生态的源头是
[N4M3Z](https://github.com/N4M3Z)（Martin Zeman，`~/.claude` 下这份
`.claude-plugin/plugin.json` 的作者字段就是他）：

| 仓库 | 语言 | 作用 | 与本项目的关系 |
|------|------|------|---------------|
| [N4M3Z/forge-cli](https://github.com/N4M3Z/forge-cli) | Rust | Assemble / validate / deploy markdown 内容到各 AI provider | **部署工具**。`Makefile` 的 `FORGE ?= forge`、`.githooks` 的 `forge validate`、`AGENTS.md` 的 `forge install` 都指它；`module.yaml` 是本项目的模块声明 |
| [N4M3Z/forge-core](https://github.com/N4M3Z/forge-core) | Python | 模块构建技能（BuildSkill/BuildModule/BuildAgent…）与约定 | **约定来源**。commit 4de5121 “adopt forge-core conventions”；`ResearchCouncil` 引用的 `ResearchTopic` 技能也在它这里 |

同族模块还有 forge-dev / forge-text / forge-docs / forge-media / forge-obsidian /
forge-finance / forge-gm / forge-apple / forge-util 等（本项目未引用它们）。

历史沿革（见 CHANGELOG）：

- 早期用 **git 子模块** `lib/`（forge-lib）承载这套工具链；
- commit `4de5121`（2026-05-24）“migrate to forge-cli, drop forge-lib submodule,
  adopt forge-core conventions”——改为依赖外部 `forge-cli` 二进制，**子模块已删除**，
  所以仓库里再也找不到它们的源码，这不是缺失；
- v0.5.0 做过一次**脱敏**，把用户名/邮箱换成占位符（CHANGELOG 有记录）；
  2026-09-23 已按“私有仓库不脱敏”的要求还原（`CODEOWNERS`/`module.yaml`/`.githooks`）。

**结论**：forge-cli、forge-core 都不是本项目的组成部分，本机没装也不影响使用
（Junction 挂载 + Python 引擎自足）；只有 `make install` 那条多 provider 分发路径需要 forge CLI。

### 需要删除它们吗

**没有可删的东西**：`lib/` 子模块和 `.gitmodules` 在 4de5121 已随迁移一起删除，
仓库里不存在 forge-cli / forge-core 的源码或二进制。剩下的只是**文本引用**
（`Makefile` 的 `FORGE ?= forge`、`.githooks/pre-commit` 与 `pre-push` 的 `forge validate`、
`module.yaml` 的模块声明、`AGENTS.md`、`INSTALL.md` 等）。这些引用是零运行时成本的，
且删掉会切断"将来想部署到 Codex/Gemini/OpenCode"这条路（`module.yaml` 是模块契约）。
**建议保留**，只把文档说清楚——`docs/deployment.md` 第 4.1 节与 `INSTALL.md` 已注明
本机走 Junction、`forge` 未装。

### 与上游的关系：互不可见

本仓库是**独立私有仓库，不是 GitHub fork**（API 返回 `fork: false`、`parent: null`），
所以它**不会出现在上游的 fork 列表里**，上游也收不到任何通知、看不到任何提交内容。
上游的迭代同样不会自动流进来——两边只在**共同的历史根**上相连（见下）。

查上游是否领先（只读，不建立 remote、不留 ref）：

```sh
git fetch https://github.com/N4M3Z/forge-council.git main && \
  git log --oneline FETCH_HEAD --not HEAD
```

2026-09-23 实测：共享 17 个提交（共同根 `9c1a78d`），本仓库独有 **53** 个，
上游独有 **2** 个（`d4effa8 feat: add HarnessCouncil skill` 及其 merge commit）。
想取上游的新技能时，用上面的 fetch 后 `git cherry-pick d4effa8`；
不想取就忽略，两边永久并行。

**唯一的结构性关联是共享的提交 SHA**——它只有在**本仓库变为公开**时才会被人发现。
只要保持私有，上游无从感知本项目的任何迭代。另外上游是公开仓库、
**EUPL-1.2** 许可，本仓库已保留同一份 `LICENSE`（EUPL 是 copyleft：私有使用无义务，
一旦公开分发或对外发布，需维持 EUPL 许可与版权声明）。

## 9. 若要把本仓库公开（清理清单）

本仓库**当前是私有的，且不脱敏**（第 3 节、`docs/data-hygiene.md` 都依赖这一点）。如果哪天
要公开或给第三方看，**代码本身很干净，要清的是数据与路径**——按下面这份清单走，别只删
`migration/`：

| 要清的东西 | 里面有什么 | 处理 |
|-----------|-----------|------|
| `migration/`（≈9.8 MB） | 6 个项目的真实路径/用户名、本项目记忆、评审逐字稿 | 整目录删除（并把 `.gitignore` 的 `!migration/**` 放行删掉），历史上也要清（filter-repo） |
| `growth/experiences.jsonl` | 每条经验的 topic/position 摘要，含真实项目与业务细节 | 清空或替换为示例集（`role_overrides.yaml` 是视角文本，相对可留） |
| `docs/deployment.md`、`INSTALL.md` 的路径与 provider 段 | 真实用户名、盘符、cc-switch provider 名与订阅信息 | 脱敏重写 |
| `CLAUDE.md` / `AGENTS.md` | 跨项目集成表里列了 7 个私有项目名 | 替换为占位 |
| `config.yaml`（gitignored，本来就不在仓库里） | provider 与请求头 | 不涉及 |
| 密钥 | **已经不在仓库里**：cc-switch 从未被追踪（真密钥在其 `~/.cc-switch` 配置库里），`settings.json` 也从未进过仓库——它不在载荷里（第 4.3 节） | 仍建议跑一次全历史扫描（`pack-migration.ps1` 的 10 条模式可复用） |

`.gitattributes` 已把 `migration/**` 标为 `linguist-vendored`，所以哪怕忘了清，它也不会被
当成源码统计——那只是显示层的保护，**不是**脱敏。
