# 技能登记（`~/.claude/skills`）

记录于 **2026-10-03**。这份表是"这个技能要不要装、能不能重装"的**唯一依据**：载荷里
52 个按需技能中，只有 `vision` 在自己的 README 里写了来源，
其余的来源与用途已无法从文件查证——多数是旧机 AI 探索期装的（2026-09-24 那批 mtime
就是它们被搬到本机的时间）。

## 策略（2026-10-03 起）

> 新机尽量**追求有用才安装**，不再追求多而大的规模。

| 类别 | 默认行为 | 判据 |
|------|---------|------|
| **必需技能** | **默认安装** | 被指令文件引用。目前只有 `vision`——`~/.claude/CLAUDE.md` 的识图路径就是 `node ~/.claude/skills/vision/vision.js` |
| **按需技能** | 载荷带着（不丢），**不默认装** | 其余全部。装法：`restore-migration.ps1 -Skill lark-doc,docx`，或 `-AllSkills` 全装 |
| **挂到别的仓库的技能（Junction）** | **不进载荷**，靠重新挂链接 | 共 11 个（本仓库 7 个 council + Quant 4 个），见下 |

`verify-deployment.ps1` 每次都报这几行，所以"装了什么、还差什么"不再是黑的：
`payload skill inventory`（几个必需 / 几个按需）、`essential skills installed`（必需的都在吗）、
`install-on-demand skills`（哪些还没装）、`skills mounted from a repo`（哪些是挂来的）。

## 挂到别的仓库的技能（Junction，不随载荷走）

**本仓库的 council 系列**（由 `scripts/link-skills.ps1` 挂，仓库是唯一源）：

| 技能 | 目标 |
|------|------|
| `council` | `D:\Projects\forge-council\skills\council` |
| `DebateCouncil` | `D:\Projects\forge-council\skills\DebateCouncil` |
| `DeveloperCouncil` | `D:\Projects\forge-council\skills\DeveloperCouncil` |
| `HiringCouncil` | `D:\Projects\forge-council\skills\HiringCouncil` |
| `KnowledgeCouncil` | `D:\Projects\forge-council\skills\KnowledgeCouncil` |
| `ProductCouncil` | `D:\Projects\forge-council\skills\ProductCouncil` |
| `ResearchCouncil` | `D:\Projects\forge-council\skills\ResearchCouncil` |

**其他项目衍生**（各自项目仓库是唯一源）：

| 技能 | 目标 |
|------|------|
| `caihui-mcp` | `D:\Projects\Quant\.claude\skills\caihui-mcp` |
| `experiment-methodology` | `D:\Projects\Quant\.claude\skills\experiment-methodology` |
| `kline-data-health` | `D:\Projects\Quant\.claude\skills\kline-data-health` |
| `sim-trading-orchestrator` | `D:\Projects\Quant\.claude\skills\sim-trading-orchestrator` |

这些在 `~/.claude/skills/` 里是 **Windows 目录 Junction**，本质是那些仓库的源码。载荷
**不能**携带副本——副本会在新机器上变成真目录，之后那些仓库再想挂链接就会被"目标已是真目录"
挡住，技能静默脱离源仓库（2026-10-03 修）。恢复方式：在对应项目里重新挂链接。

## 载荷里的技能（53 个）

```
skill                              files      KB  changed    kind              cat    source                  description
------------------------------------------------------------------------------------------------------------------------------------------------------
brainstorming                          1      10  2026-09-24 install-on-demand flow   -                       You MUST use this before any creative work - creating feat
dispatching-parallel-agents            1       6  2026-09-24 install-on-demand flow   -                       Use when facing 2+ independent tasks that can be worked on
docx                                  61    1125  2026-09-24 install-on-demand doc    -                       Use this skill whenever the user wants to create, read, ed
executing-plans                        1       2  2026-09-24 install-on-demand flow   -                       Use when you have a written implementation plan to execute
feature-dev                            4      13  2026-09-24 install-on-demand flow   -                       Guided feature development with codebase understanding and
finishing-a-development-branch         1       7  2026-09-24 install-on-demand flow   -                       Use when implementation is complete, all tests pass, and y
frontend-design                        1       8  2026-09-24 install-on-demand flow   -                       Guidance for distinctive, intentional visual design when b
lark-approval                         17     106  2026-09-24 install-on-demand lark   -                       飞书审批：查询和处理审批待办/已办/实例，搜索可发起审批定义、查看定义详情并发起原生审批实例。当用户要处理审批任务、
lark-apps                             53     538  2026-09-24 install-on-demand lark   -                       妙搭（Spark/Miaoda）应用开发与托管：应用创建、本地全栈开发、云端生成迭代、创意设计（UI mockup 
lark-attendance                        1       2  2026-09-24 install-on-demand lark   -                       飞书考勤打卡：查询自己的考勤打卡记录
lark-base                             26     328  2026-09-24 install-on-demand lark   -                       飞书多维表格（Base）操作：建表、字段、记录、视图、统计、公式/lookup、表单、仪表盘、workflow、角色
lark-calendar                         11      60  2026-09-24 install-on-demand lark   -                       飞书日历：管理日历日程和会议室。查看/搜索日程、创建/更新日程、管理参会人、查询忙闲和推荐时段、预定会议室。当用户需
lark-contact                           3       8  2026-09-24 install-on-demand lark   -                       飞书 / Lark 通讯录:按姓名 / 邮箱解析成 open_id,或按 open_id 反查姓名 / 部门 / 邮
lark-doc                              19     147  2026-09-24 install-on-demand lark   -                       飞书云文档（Docx / Wiki 文档）：读取和编辑飞书文档内容。当用户给出文档 URL 或 token，或需要查
lark-drive                            48     442  2026-09-24 install-on-demand lark   -                       飞书云空间（云盘/云存储）：管理 Drive 文件和文件夹，包含上传/下载、创建文件夹、复制/移动/删除、查看元数据
lark-event                             8      38  2026-09-24 install-on-demand lark   -                       Lark/Feishu real-time event listening / subscribing / cons
lark-im                               59     288  2026-09-24 install-on-demand lark   -                       飞书即时通讯：收发消息和管理群聊。发送和回复消息、搜索聊天记录、管理群聊成员、上传下载图片和文件（支持大文件分片下载
lark-mail                             34     282  2026-09-24 install-on-demand lark   -                       飞书邮箱：Use when user mentions 起草邮件、写邮件、草稿、发送/回复/转发邮件、查阅邮件、看邮
lark-markdown                          6      24  2026-09-24 install-on-demand lark   -                       飞书 Markdown：查看、创建、上传、编辑和比较 Markdown 文件。当用户需要创建或编辑 Markdown
lark-minutes                           9      51  2026-09-24 install-on-demand lark   -                       飞书妙记：搜索妙记、查看妙记基础信息、下载/上传音视频、读取或编辑妙记的产物内容、改标题、替换说话人/关键词、申请妙
lark-note                              3       8  2026-09-24 install-on-demand lark   -                       飞书会议纪要（Note）直查：已知 note_id 时查询纪要详情、展示类型、关联文档 token，并读取 unif
lark-okr                              19     121  2026-09-24 install-on-demand lark   -                       飞书 OKR：管理目标与关键结果。查看和编辑 OKR 周期、目标、关键结果、对齐关系、量化指标和进展记录。当用户需要
lark-openapi-explorer                  1       5  2026-09-24 install-on-demand lark   -                       飞书/Lark 原生 OpenAPI 探索：从官方文档库中挖掘未经 CLI 封装的原生 OpenAPI 接口。当用户
lark-shared                            2      13  2026-09-24 install-on-demand lark   -                       Use for lark-cli setup/auth tasks: auth login/status/logou
lark-sheets                           21     319  2026-09-24 install-on-demand lark   -                       飞书电子表格：创建和操作电子表格。支持创建表格、管理工作表与行列结构（增删/合并/调整尺寸/隐藏/冻结）、读写单元格
lark-skill-maker                       1       2  2026-09-24 install-on-demand lark   -                       创建 lark-cli 的自定义 Skill。当用户需要把飞书 API 操作封装成可复用的 Skill（包装原子 A
lark-slides                           28    1452  2026-09-24 install-on-demand lark   -                       飞书幻灯片：创建和编辑幻灯片。创建演示文稿、读取幻灯片内容、管理幻灯片页面（创建、删除、读取、局部替换）。当用户需要
lark-task                             18      41  2026-09-24 install-on-demand lark   -                       飞书任务：管理任务、清单和任务智能体。创建待办任务、查看和更新任务状态、拆分子任务、组织任务清单、分配协作成员、上传
lark-vc                                5      42  2026-09-24 install-on-demand lark   -                       飞书视频会议：搜索历史会议记录、查询会议纪要（总结/待办/章节/逐字稿）、查询参会人快照。当用户查询已结束的会议、获
lark-vc-agent                          6      64  2026-09-24 install-on-demand lark   -                       飞书视频会议会中能力：用于让应用机器人真实加入或离开正在进行的会议，并读取当前身份可见的会中事件、发送会中文本消息或
lark-whiteboard                       30     220  2026-09-24 install-on-demand lark   -                       >
lark-wiki                             14      65  2026-09-24 install-on-demand lark   -                       飞书知识库：管理知识空间、空间成员和文档节点。创建和查询知识空间、查看和管理空间成员、管理节点层级结构、在知识库中组
lark-workflow-meeting-summary          1       6  2026-09-24 install-on-demand lark   -                       会议纪要整理工作流：汇总指定时间范围内的会议纪要并生成结构化报告。当用户需要整理会议纪要、生成会议周报、回顾一段时间
lark-workflow-standup-report           1       5  2026-09-24 install-on-demand lark   -                       日程待办摘要：编排 calendar +agenda 和 task +get-my-tasks，生成指定日期的日程与
pdf                                   12      59  2026-09-24 install-on-demand doc    -                       Use this skill whenever the user wants to do anything with
pptx                                  56    1136  2026-09-24 install-on-demand doc    -                       Use this skill any time a .pptx or .potx file is involved 
rag-skill                              5      28  2026-09-24 install-on-demand own    -                       面向本地知识库目录的检索和问答助手。核心流程：(1)分层索引导航 (2)遇到PDF/Excel时必须先读取refer
receiving-code-review                  1       6  2026-09-24 install-on-demand flow   -                       Use when receiving code review feedback, before implementi
requesting-code-review                 1       3  2026-09-24 install-on-demand flow   -                       Use when completing tasks, implementing major features, or
skill-creator                          7      44  2026-09-24 install-on-demand flow   -                       Guide for creating effective skills. This skill should be 
subagent-driven-development            1      12  2026-09-24 install-on-demand flow   -                       Use when executing implementation plans with independent t
systematic-debugging                   1      10  2026-09-24 install-on-demand flow   -                       Use when encountering any bug, test failure, or unexpected
test-driven-development                1      10  2026-09-24 install-on-demand flow   -                       Use when implementing any feature or bugfix, before writin
ui-ux-pro-max                         31     535  2026-09-24 install-on-demand other  -                       UI/UX design intelligence with searchable database
using-git-worktrees                    1       8  2026-09-24 install-on-demand flow   -                       Use when starting feature work that needs isolation from c
using-superpowers                      4      12  2026-09-24 install-on-demand flow   -                       Use when starting any conversation - establishes how to fi
vercel-react-best-practices           73     224  2026-09-24 install-on-demand other  -                       React and Next.js performance optimization guidelines from
verification-before-completion         1       4  2026-09-24 install-on-demand flow   -                       Use when about to claim work is complete, fixed, or passin
verify                                 1       3  2026-09-24 install-on-demand own    -                       原型与规格文档一致性验证。当用户输入 /verify 或提到"验证一致性""检查原型和文档是否一致""逐项对比"时使
vision                                 6      32  2026-09-24 essential         own    [asuojun/claude-vision-skill](https://github.com/asuojun/cla识图能力。当当前模型无原生视觉、需要分析用户分享的图片/截图/附件（本地路径、网络 URL、"Saved attac
writing-plans                          1       6  2026-09-24 install-on-demand flow   -                       Use when you have a spec or requirements for a multi-step 
writing-skills                         1      22  2026-09-24 install-on-demand flow   -                       Use when creating new skills, editing existing skills, or 
xlsx                                  53    1100  2026-09-24 install-on-demand doc    -                       Use this skill any time a spreadsheet file is the primary 
------------------------------------------------------------------------------------------------------------------------------------------------------
total 53 skill(s), 8.9 MB   lark=4.6MB  doc=3.3MB  other=0.7MB  flow=0.2MB  own=0.1MB
```

分类是**人工判断**（工具只把可查证的事实摆出来）：`lark` = 飞书/Lark 家族；
`doc` = 文档技能（docx/xlsx/pptx/pdf）；`flow` = 开发流程系列（superpowers 一类）；
`own` = 看起来自著（中文说明、无上游 README：vision / rag-skill / verify）；`other` = 其余第三方。

## 重新生成这份表

```sh
python scripts/skill-inventory.py                                       # 本机（含 junction）
python scripts/skill-inventory.py --root migration/claude-home/skills   # 载荷里的副本
python scripts/skill-inventory.py --csv > skills.csv                    # 表格版
```

`kind` 列由工具算（`essential` / `install-on-demand` / `link`）；**必需技能清单的唯一来源**是
`scripts/lib/payload-common.ps1` 的 `$essentialSkills`——要让某个技能默认安装，**先让指令文件引用它，
再加进那个清单**。

## 待办（需要人的判断，不是机器能定的）

- 52 个按需技能里有没有**实际在用**的？用得上就加进 `$essentialSkills`（先让指令文件引用它）；
  用不上就一直留在载荷里，但新机器不默认装。
- `vision` 与 **HOS 项目的视觉能力可能重复**——HOS 未完全部署，现在分不清。等 HOS 落地后裁决
  谁去谁留（用户 2026-10-03 点出）。
- `lark-*`（4.6 MB）与 `doc`（3.3 MB）占按需技能的 90%：**若确认没被本地改过**且有公开来源
  （lark-cli 的分发物 / `anthropics/skills`），可考虑不再随载荷带、改为来源重装；只要动过本地
  副本，载荷就是唯一忠实副本，就不能这么做。
