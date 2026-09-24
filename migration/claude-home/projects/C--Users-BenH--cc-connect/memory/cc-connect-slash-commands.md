---
name: cc-connect-slash-commands
description: cc-connect 飞书 slash 指令 + CLI 管理命令清单，以及 send -s 会话键路由语义（只按 chat_id 路由、不要求会话已注册、传错不回落）与落点验证方法
metadata: 
  node_type: memory
  type: reference
  originSessionId: 32078c69-8e55-4df0-9d9f-83aa50d09c81
  modified: 2026-09-20T04:02:15.774Z
---

# cc-connect 指令清单

> 来源：agent-prompts/cc-connect-system.md + CLI --help
> 版本：CLI 已到 v1.5.0（本清单初稿基于 v1.4.1，命令仍通用）

## 飞书对话中的 Slash 指令

用户直接在飞书对话框发送：

| 指令 | 作用 |
|---|---|
| `/stop` | 停止当前正在执行的任务 |
| `/clear` | 清除对话上下文 |
| `/help` | 查看帮助信息 |
| `/cron` | 查看定时任务列表（循环调度） |
| `/timer` | 查看一次性延时任务 |
| `/bind` | 列出项目名称（用于 bot-to-bot relay） |
| `/relay` | 查看/使用跨项目 relay |

## CLI 管理命令

从终端执行：

```bash
# 定时任务管理
cc-connect cron list                              # 列出所有定时任务
cc-connect cron info <job-id>                     # 查看任务详情
cc-connect cron exec <job-id>                     # 立即触发任务
cc-connect cron edit <job-id> <field> <value>     # 编辑任务（不重建）
cc-connect cron del <job-id>                      # 删除任务

# 延时任务管理
cc-connect timer list                             # 列出延时任务
cc-connect timer del <timer-id>                   # 取消延时任务

# 会话管理
cc-connect sessions list                          # 查看所有活跃会话
cc-connect sessions show <id>                     # 查看会话消息（-n N 查看最近N条）

# 跨项目通信
cc-connect relay send --to <target_project> "msg" # 给另一个 bot 发消息

# 配置管理
cc-connect config path                            # 查看配置文件路径
cc-connect config format                          # 格式化配置文件
cc-connect config example                         # 打印示例配置

# 其他
cc-connect --version                              # 查看版本
cc-connect update                                 # 升级到最新版
cc-connect daemon status                          # 查看 daemon 状态
cc-connect daemon logs -f                         # 查看 daemon 日志（实时）
```

## `send -s` 的路由语义（2026-09-20 实测，文档里没写）

会话键格式 `feishu:<chat_id>:<user_open_id>`。三条反直觉但已验证的行为：

| 行为 | 实测 |
|---|---|
| **只按 `chat_id` 路由** | `-s feishu:<chat_id>:probe-placeholder` 照样投进该群，第三段被忽略 → 键可从 chat_id 完全推导，不用嵌任何人的 open_id |
| **不要求会话已注册** | 目标群从未有过 `sessions/*.json` 条目（会话是收到消息才建的），照样送达。所以给一个没聊过的新群发消息**不需要先 bootstrap**，也不必手工改会话注册表 |
| **`-s` 传错也不回落** | 传一个不存在的 chat_id → `exit=1`、**stdout 为空**（不是静默退回"第一个活跃会话"）。所以"exit=0 且输出 `Message sent successfully.`"就说明真进了指定目标 |

不带 `-s` 时才会挑"第一个活跃会话"投递 —— 定时探针 ping 因此曾经每 10 分钟落进用户工作私聊。

**验证投递落点别只看 exit code**：`send` 完全不写 daemon 日志（grep `health-probe` 在
`cc-connect-stdout.log` 里 0 命中）。可靠办法是拿 `.notify-bots.json` 里的凭据换
`tenant_access_token`，再 `GET /open-apis/im/v1/messages?container_id_type=chat&container_id=<chat_id>&sort_type=ByCreateTimeDesc`
把消息读回来逐码点比对。

## 特殊标记

在回复末尾加 `NO_REPLY`（独立一行，不区分大小写）可抑制消息发送——用于不需要回复的场景（定时触发空结果、ack 确认等）。
