---
name: noteforge-bootstrap
description: NoteForge 装配契约（bootstrap manifest）的设计要点与冷启动禁区
metadata: 
  node_type: memory
  type: project
  originSessionId: b72c3f62-7ac3-4d62-bcb7-2b172e3701df
  modified: 2026-09-27T02:26:04.937Z
---

把 NoteForge 当独立产品做：新机器 `git clone` 后要有一条 **AI 驱动、可重复、可续跑**
的装配路径。方案是「一份机器可读清单 `config/bootstrap.json`（唯一事实源）+ 一个能
检测/安装/交接的引擎 `noteforge/bootstrap/`」，把 AI 能做的和必须人做的彻底分开。

进度（2026-09-25）：
- **Phase 0 已完成**（commit `a8c8889`）：`infra.env.project_root()` 收敛、
  `pyproject.toml` 4 处修正、版本号单一来源（`noteforge/__init__.py::__version__`）、
  `CHANGELOG.md` / CI / `.gitattributes` / `tests/test_release_hygiene.py`。
  **额外发现**：`noteforge.bat` 长期随机报错的根因是 cmd.exe 在 `chcp 65001` 下解析
  多字节内容时读取位置错位（约 1/5 命中率，转义治不好）→ 已重写为纯 ASCII 启动器，
  菜单迁到 `noteforge/cli/menu.py`。
- **Phase 1 已完成**（`65e118a` 清单 + `paths`/`lark_cli` 抽取；`9dff489` 装配引擎
  + 只读 plan 路径）：13 条清单、`noteforge/bootstrap/` 八个模块、
  `-m noteforge bootstrap` 热路径别名、菜单第 24 项。
- **Phase 2 已完成**（`92c6d82`）：`executor.py`（检测唯一权威 → 第二次 apply 零命令；
  动手前完整打印计划；提权失败记 `blocked` 而非 `failed`）+ `journal.py`（只为预热项
  记断点，且明说"本次未重新验证"）+ `--scope`（带依赖闭包，拼错层级当场报错，
  不退化成"全部就绪"的假绿）+ `--json` 别名。`setup.py` 从独立安装器收敛为
  `bootstrap apply --scope project` 的**别名**。全仓 1924 passed。
- **Phase 3 已完成**（`35213af`）：人工交接块（设备码 URL + code，`device_code` 是轮询
  凭证=密码，**永不打印**）、`feishu_auth.py` 收敛为共享 `infra/lark_cli.py` +
  `device_code_login()`。
- **Phase 4 已完成**（`018ffc5`）：`--doctor` 与 `--health-check-asr` 都是**清单视图**
  （检测项/必需性/修复建议全来自清单，两份手写检查一起消失）；
  `docs/INSTALL.generated.md` 由 `bootstrap plan --format md` 生成并随仓库提交；
  README/CLAUDE.md/RUNBOOK/requirements.txt 四份安装说明收敛为「指向清单 + 生成表」；
  CI 重生成安装表**逐行**比对（逐字节会在 `core.autocrlf` 这类无关设置上误报），漂移即失败。
  **Phase 4 的关键设计**：`to_markdown(manifest)` **只收 `Manifest`、不收 `RunResult`**
  ——签名就是这份文件能被 checkin 的全部理由。拿不到检测结论 ⇒ 不可能因某台机器装没装、
  路径长什么样而变味；一次性链接（`verification_url`）在构造上到不了这里；CI 因此能在
  没有 venv 的 ubuntu-latest 上秒级重生成再逐行比对。命令保留 `<venv_python>` 这类
  token（文末有对照表）而不展开成本机绝对路径——这也是它机器无关的一部分。
  四个视图现在必然同结论：`bootstrap plan` / `plan --json` / `--doctor` /
  `--health-check-asr` 跑的是同一段检测代码。

**Windows 上重新生成安装表的一个无害假象**：`... plan --format md > file` 会把 Python
stdout 的 `\n` 翻成 `\r\n`，于是 `git diff` 显示**全部 117 行都变了**。内容逐字节相同，
只是行尾——所以漂移测试坚持用 `Path.read_text()`（universal newlines）而不是读 bytes：
它要抓的是文档漂移，不是行尾。别为此去"修"生成器。

**"该修 bug 还是该删实现"第二次生效**：`doctor._expected_venv_python` 只服务于旧的手写
ASR 检查，那 4 条检查一改成清单视图它就没有调用者了（它的测试唯一测的也是它自己）。
它守的"venv 布局回落"不变式本来就有 `find_venv_python` / `get_paraformer_python` 的
测试覆盖。删掉实现时顺带删掉只测那份实现的测试，不是丢覆盖率。

**冷启动演练（2026-09-25，`b71dcf5` 起）逼出来的两个"只有新机器才会踩"的真 bug**：
- **`pip install -r requirements*.txt` 必然失败**：pip 按本地代码页解码，中文注释让
  pip 在装任何东西之前 `UnicodeDecodeError`。修法与教训见
  [[machine-interface-files-must-be-ascii]]。
- **ASR 依赖装完即坏**：`funasr`/`torch`/`modelscope` 谁都没声明 numpy 依赖，于是
  fresh install 解析到 numpy 2.x，而 torch 2.2.0 是按 numpy 1.x 的 C ABI 编的——
  `torch.zeros(1).numpy()` 抛 `RuntimeError: Numpy is not available`（启动时只有一句
  `Failed to initialize NumPy` 的 UserWarning）。本机没事只因为 venv 建于 numpy 2.0
  之前。已钉 `numpy==1.26.4`。
  **检测的教训比 bug 本身重要**：`asr-deps` 原来只 `import funasr, torch`，而这种坏法下
  两者都返回 0 → 一个装好了却跑不了的环境被报成"已就绪"。现在检测多跑一句
  `torch.zeros(1).numpy()` 并断言 numpy 主版本；`apply` 一次 pip 即自愈。
  **推广**：凡是"能 import 但用不了"的依赖，检测必须碰一下**真正要用的那条路**。
- 顺带：`venv_command` 探针的失败原因原本取 stderr **首行**，而 Python 的报错在末行，
  于是一律显示 `Traceback (most recent call last):`。已改 `_last_line`（与那段代码
  自己的注释一致）。`plan --format md > file` 生成不出仓库里那份文档也是同类问题：
  `to_markdown()` 已以换行结尾，出口用 `print` 会再加一个，漂移测试永远红 → 改 `stream.write`。

**"不换机器也能演练冷启动"**（RUNBOOK §10，用户明确不想为验证重建环境）：
`git clone ../../ temp/sim/newmachine`（约 6MB；`.env` 在里面，已提交）→ 用任意
3.10+ 解释器跑 `-m noteforge.bootstrap plan`。**边界**：沙箱只隔离**树**，PATH 工具、
ModelScope 模型缓存、cc-switch 端口、lark-cli 的 OAuth 状态都属于宿主，所以"全新检出"
照样报 `llm-access`/`feishu-oauth` 为 OK。**坑**：clone 是快照不是镜像——改了清单/引擎
后要重新同步源码进去，否则是在拿上一个版本测这一次的改动（真的发生过）。
本机 `py -3.11` 未被劫持，只有 `py -3.10` 被别的项目 venv 劫持。

**3.11 可行性（用户问过，已实测到端到端）**：3.11.9 + numpy 1.26.4 + torch 2.2.0+cpu
的沙箱里，`funasr.AutoModel`（paraformer+vad+punc）加载并出了转写结果——
ASR 链路在 3.11 上是通的。唯一只对 3.10 成立的失败是
`TestTokenExpansion.test_python310_resolution_returns_a_usable_prefix`
（版本**策略**，不是兼容性）。即"3.11 也行"目前只差一个决定：见下。

**解释器版本策略（F2，用户 2026-09-25 拍板 = 方案 A，commit `031832b`）**：放宽为
**3.10–3.12**，3.10 优先（全新安装仍 winget 3.10），3.13+ 明确排除（装不上钉死的
torch==2.2.0+cpu）。落地方式：清单条目更名 `python310`→`python`、token `<python310>`→
`<python>`（名字跟语义走——`<python>` 在 3.11 机器上解析成 py -3.11 还叫 python310
会骗人）；新增 `python_version` 检测类型；版本断言支持 `min`/`max` 闭区间（`expect`
精确保留）；判定收拢 `probes._version_result` 一处；策略在清单与
`platform.PYTHON_VERSION_RANGE` 各写一份、由测试交叉校验（同类漂移测试）。
演练确认：py -3.10 被劫持的本机，全新 clone 的 plan 经 py -3.11 判 `python` satisfied
（就绪 10 / 待处理 6 / exit 1）。沙箱确认后已删（用户：模拟机没必要留着）。

**同一轮抓到的第三个"机器才教你的 bug"（`031832b`）**：`_probe_tcp_port` 用优雅关闭
会在本机留 TIME_WAIT（~240s），而这台 Windows 的 TCP 栈实测总把出站连接分到**同一个**
临时源端口（SO_LINGER=0 实验证实：源端口 10 次全是 60768）——同一进程里第二次探活
必然 `WSAEADDRINUSE`（10048「套接字地址只允许使用一次」），把活着的 cc-switch 报成
不可达，且只在全量 pytest 里出现（探测次数够多才触发）。修法：探测连接带
`SO_LINGER=0` 用 RST 关闭（不留 TIME_WAIT，对端无感）+ 失败重试 2 次。
**推广**：探活类连接一律 RST 关闭，不要"connect 后立刻 with 关"。

**Phase 2 里测试逼出来的三个真 bug**（都有反直觉的地方，值得记）：
- winget 的"已安装"错误码 `0x8A15002B` 经 subprocess 回来是**负数**（Windows 退出码
  32 位无符号），`==` 永远不成立 → 成功被误判成失败 → AI 会无限重试。必须
  `& 0xFFFFFFFF` 再比。
- 失败的 `detail` 回落成检测细节，真原因（"未找到可执行文件 (winget)"）被吞掉——
  这就是"看起来莫名其妙反复失败"的来源。
- 打桩点必须选对：把存在性过滤挂在"候选目录表"上，测试一打桩就绕过了过滤。

**装配引擎的几条硬约定**（改它之前先读）：
- 退出码：`0` 全就绪 / `1` 还有 AI 能做的 / `2` 只剩人工。**1 优先于 2**——全新机器上
  两者同时存在，正确动作是先去装。AI 据此分支，不解析文本。
- 检测不得有副作用（`.env` 只读校验键非空，不写 `os.environ`）；`apply` 靠"每项先检测
  满足就跳过"实现幂等，第二次跑必然零命令。
- 清单字段名拼错要当场报错（`schema.py` 未知字段直接抛），不用默认值兜。
- 输出出口统一过 `report.redact()`。**踩过的坑**：`\bapp_secret` 在 `FEISHU_APP_SECRET=`
  里不匹配（`_` 也是词字符），本项目最可能的凭证形态原本是漏的；JSON 引号形态
  `"token": "x"` 也漏。现按"键名含 key/secret/token/password + 允许引号的分隔符"匹配。
- 热/冷两条入口共用 `bootstrap.__main__.run()`；`cli/main.py` 的 parser 已抽成
  `build_parser()` 以便断言。子解析器 dest 必须加 `bootstrap_` 前缀——argparse 会用
  子解析器的默认值静默覆盖用户在主子命令上给的 `--format`/`-v`。同理 `--json` 这类
  别名要各自独立 dest 再合并，不能与 `--format` 共用 dest。
- **同一件事只许有一份实现**：`setup.py` 的三个 bug（系统 3.13 建 venv 装不上 torch、
  从不装 `requirements-asr.txt`、覆盖 `.env` 清空真实凭证）不是被逐个修好的，而是随
  那份重复的安装器一起消失。判断"该修 bug 还是该删实现"，先问是不是有第二个副本。

**冷启动禁区（实测）**：`noteforge/infra/__init__.py` 是重量级 barrel，所以
`from noteforge.infra.env import project_root` 要 **0.73s**（`import noteforge` 仅 0.13s）。
`bootstrap/` **不得 import `noteforge.infra` 的任何子模块**（哪怕只是 env）；项目根在
`bootstrap/platform.py` 里自带最小推导。`cli/menu.py` 同样刻意不 import infra。
另有一个测试用**子进程**断言 import 后 `noteforge.infra`/`requests`/`yaml` 不在
`sys.modules`——进程内测会被别的测试污染，测不出真相。

真正卡人的只有两项：**飞书 OAuth 授权**（点一下）与 **cc-switch 或直连 API key**
（见 [[human-handoff-preferences]]）。其余新机器上都能自动跑完。
