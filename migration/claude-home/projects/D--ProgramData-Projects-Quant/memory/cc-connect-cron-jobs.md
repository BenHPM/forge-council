---
name: cc-connect-cron-jobs
description: CC-Connect 内置 cron 调度——2 个活跃任务（工作日12:00 fetch+nav+指数深史补齐合并自愈任务 / 工作日21:00 缠论方案A盘后诊断+周一例行），幂等自愈解决晚开机错过问题；12:00盘中跑安全性靠 save_kline 盘中护栏（15:05前剔当日bar）；2026-09-19 起两个任务均工作日 1-5（周末已取消）
metadata: 
  node_type: memory
  type: project
  originSessionId: 4cf979a2-2b8f-42c1-8fca-c3556c928e14
  modified: 2026-09-19T09:17:26.744Z
---

# CC-Connect 内置 cron 调度的定时任务

## 核心事实
自动任务由 **CC-Connect（飞书机器人代理）的内置应用层 cron 调度器**运行，**不是**来自 Windows 任务计划程序/crontab/Python scheduler/Claude CronCreate。2026-09-09 整合后 **3 个活跃**。

## 当前任务（2026-09-09 三次调整：整合后移时 12:00/21:00）

| id | cron | 时间 | 内容 |
|----|------|------|------|
| `fc5970b2` | `0 12 * * 1-5` | **工作日**12:00（timeout 75min） | **数据更新+nav巡检+缠论诊断补跑+指数深史补齐（合并·幂等自愈）**：⓪前置 `tools/ensure_tdx.py` 按需拉起 TDX ①幂等自检 fetch_data_log.json（今日 quality_check/success 记录缺失→补跑 fetch_data.py）②`finchina_sediment.py --nav-check`（幂等 upsert）③`chanlun signal` 盘中重放昨晚诊断（盘中沿用库内K线=截至上一交易日，信号按(代码,日期)去重幂等——昨晚 21:00 错过则此处补上信号，执行日=下一交易日当晚 fill-auto 正常成交）④`index_deepfill_driver.py --run --limit 10 --delay 10 --budget 200`（指数 2018 截断深史补齐，CSIndex 免费通道优先+财汇兜底）⑤nav exit 0 静默/exit 1 详细背离报告/exit 2 报失败 |
| `20fe4a1d` | `0 21 * * 1-5` | 工作日21:00（timeout 60min） | **盘后诊断+周一例行总合并**：步骤0 fetch兜底自检 → `chanlun signal` 写状态+推送 → `chanlun fill-auto`（执行日11:30价幂等成交）→ `structural_bull fill-auto` 等权池影子账户 → **步骤6 仅周一**：C4跨源对账 + 结构性牛调仓检查 + 方案A命中率回验 + 黄金基本面刷新 + 财汇事件日历周度刷新 + 池结构监控（仅当月第一个周一，`--pool-structure`）；周一不擅自 adopt（等用户确认） |

**时间调整依据（2026-09-09，用户拍板）**：用户电脑可能 9 点后才开机 → 上午任务 09:00→**12:00**（午盘休市时段，开机捕获率最大）；下午 15:30→**21:00**（用户要求两个下午任务合并到晚上）。安全性验证：
- **12:00 盘中跑 fetch 安全**：`save_kline`/`save_kline_many` 有盘中护栏（提交 9133870，2026-09-03）：15:05 前剔除当日半根 bar（08-24 盘中脏K线事故结构性根治），当日完整 bar 由 21:00 任务补写；指数 K 线（index_kline.py）也走 db.save_kline 同受保护。盘中拉取的"至昨日完整数据"正常写入，无污染
- **21:00 跑 chanlun signal 无损失**：信号本就是"次日执行"性质（fill-auto 取次日 11:30 价），21:00 出信号信息量与 15:30 等价；signal/fill-auto 运行前自动增量刷新当日K线（15:05 后当日 bar 完整）
- 12:00 触发时若用户早上已手动 fetch → 幂等自检静默跳过 ✓

**信号丢失闭环（2026-09-09 补齐）**：「昨天触发、今天已消失」的真风险=昨晚 21:00 整体错过→信号从未生成（已写入状态文件的信号永久存在，fill-auto 过期可回填）。补法=12:00 任务第③步盘中重放：盘中 K 线截至上一交易日收盘，与昨晚 21:00 视角**完全一致**，asof=最后K线日期 → 信号 date=昨日、执行日=今日、当晚 fill-auto 按 11:30 价成交，闭环无损；昨晚已跑过则 (code,date) 去重零副作用。**残余缺口=连续两天不开机**（周一21:00错过+周二全关机 → 周三12:00只能重放周二诊断，周一信号若被周二bar破坏则永久丢失）——重放架构无法逐日回放，接受该尾部风险。

**幂等自愈设计（2026-09-09）**：解决"电脑晚开机→任务错过→需手动补指令"痛点。自检判据 = `data/fetch_data_log.json` 中 run_id 前缀==今日 YYYYMMDD 且 step=='quality_check' 且 status=='success'。09:00 任务自检补跑 fetch；15:30 任务步骤 0 二次兜底。cc-connect cron 无 catch-up 机制（错过触发点即丢失），自愈全靠任务内幂等检查。

## 历史任务（已删除/停用）
- `fa9ac6a3`（工作日08:00 每日数据更新）：**2026-09-09 删除**，逻辑并入 fc5970b2。其 prompt 曾有 MSYS 路径损坏残留（`D;\ProgramData`），agent 执行时自行纠错未出过事故
- `0472a2b0`（每周一18:00 每周例行）：**2026-09-09 删除**，六动作作为步骤 6 并入 20fe4a1d（weekday()==0 判断），18:00 触发点也是错过窗口（17点关机即丢）
- `3d0f94ec`（每日结构性牛 15:40）：2026-08-09 删除，并入每周例行
- V1 盘后模拟盘：2026-08-09 停用（V1 无 alpha 实证）

## 执行链路
1. Windows 计划任务 `CC-Connect-Watchdog`（wscript.exe 静默启动）→ 常驻运行 `cc-connect.exe`（Node.js 守护进程）
2. cc-connect.exe 内部 cron 调度器读取 `crons/jobs.json`，到点时通过 Claude Code SDK 启动 agent session 执行 prompt
3. 执行结果通过飞书消息返回

## 调用的是本项目程序
- `fetch_data.py`（一键数据拉取）— fc5970b2 / 20fe4a1d 兜底
- `experiments/finchina_sediment.py --nav-check` — fc5970b2
- `experiments/index_deepfill_driver.py --run`（指数深史补齐）+ `experiments/clean_nontrading_index_rows.py`（非交易日脏行清理，手动） — fc5970b2
- `python -m etf_quant.strategies.chanlun signal/fill-auto` — 20fe4a1d
- `tools/cross_source_reconcile.py` + `structural_bull signal` + `chanlun track` + `gold_analyzer.py --fundamental` + `finchina_sediment.py --events-weekly/--pool-structure` — 0472a2b0

## 为何其他AI找不到
CC-Connect cron 完全在**应用层进程内部**运行：
- Windows 计划程序只能看到 `CC-Connect-Watchdog` 等守护进程，看不到内部 cron 任务
- 进程列表只能看到 `node.exe`/`cc-connect.exe`，无法区分 cron 触发还是用户触发
- 项目代码无任何 Python 调度库（schedule/apscheduler 均未安装）
- **唯一发现途径**：读取 `C:\Users\BenH\.cc-connect\crons\jobs.json`

## 管理
- 查看/禁用/修改：`cc-connect cron list/info/edit <id> <field> <value>`（Claude Code Bash 内可用）；或直接编辑 `jobs.json`（`enabled` 字段）
- cc-connect 是本地安装的开源插件，位于 `C:\Users\BenH\.cc-connect`（Windows cmd 无 PATH，须用 Claude Code Bash 内命令或完整路径调用）
- ⚠️ **改 prompt 含路径时的 MSYS 风险**：2026-08-09 曾发生 `D:/`→`D;\`、`/V2`→`\V2` 转换事故；2026-09-09 用 `cron edit` 传含 `D:/` 与 `.venv/Scripts` 的长 prompt **实测未触发转换**（python 直读 jobs.json 验证路径完好）。稳妥流程：edit 后用 python 直读 jobs.json 验证 `D:/` 未被破坏，坏了就 python 直写 jobs.json 修复（备份 `crons/jobs.json.bak-*`）
- ⚠️ `cron edit` 的字段名是 `description` 不是 `desc`（desc 报 read-only）

## 2026-09-17 变更（用户要求「周末也不要停」→ 已于 2026-09-19 取消，见上）
用户原话：「定期抓取…全部都整合到每日 12:00 的任务中吧，但是这个只在工作日进行，而我希望周末也不要停」
- `fc5970b2` 从 `0 12 * * 1-5` → **`0 12 * * *`**（每日 7 天）；`timeout_mins` 45→75（09-17 12:45 曾因全量 fetch 超时 45m）；新增 step④ 指数深史补齐（B 项）
- **周末分支设计**（已写进 prompt 步骤①）：无新行情但**周六必须跑 fetch**——周五 12:00 是盘中拉取（save_kline 护栏剔当日 bar），且**北向资金/融资融券是周五晚才发布**（T+1），只有周六这轮能取到；**周日跳过**（判据=参照 510300 的最大 K 线日期是否已 = 上一交易日/周五，未到位才补跑，自愈上周五漏跑）
- 深史补齐（step④）纯追赶性质，无新行情照跑，周末反而是补进度主力时段
- `20fe4a1d`（21:00 缠论诊断）**保持工作日**：周末无新 bar，重放无信息量

## 2026-09-19 变更（用户要求取消周末）
用户原话：「没活干，也就是说每天的任务就够了，只需要拿取前一交易日的数据就行，那么周六周日的定时任务是不是也就可以取消掉？只需要周一到周五每天中午一次，晚上9点一次就行了。」
- `fc5970b2` 从 `0 12 * * *` → **`0 12 * * 1-5`**（timeout 75min 不变）；description 改「工作日(周一至五)数据更新+nav巡检+深史补齐（幂等自愈）」；prompt 里「周末分支」整段替换为一行工作日说明，step④ 的「周末照跑…是补进度主力时段」删除
- **功能上无损**，依据是 09-18 自己搞清楚的（见下节「周末触发的真实价值」）：北向是增量补拉、融资融券固定拉最近 30 天 → **周一跑同样取到周五数据**，只是晚 1-2 天入库；周五当日 bar 也已由周五 21:00 任务入库。周末多买的只是「周末库里就是最新」的新鲜度
- 另两条周末步骤本就无收益：step④ 深史补齐 09-19 已出 `[ALL_DONE]` 空转（0 请求 0 积分）；step③ 缠论重放是为补「**工作日**晚上错过」，周六重放的是周五晚诊断，周一 12:00 同样会重放
- `20fe4a1d`（21:00）本就是 1-5，无需改
- ⚠️ 改 prompt 用的是「python 读 `cron info` JSON → 程序化替换 → 写文件 → `cron edit <id> prompt "$(cat file)"`」流程（而非手工重打 2278 字），避免长中文串被 MSYS 改写；改后 `cron list` 复核表达式与 description

## 2026-09-18 首次 7 天例行实战
- 全链路通过：fetch（TDX 降级→腾讯，amount/盘中护栏生效）→ nav-check 干净 → chanlun 无调仓 → 深史补齐 **10/10 成功、CSIndex 未封、52 分**（详见 [[finchina-mcp]]）
- ⚠️ 发现当日 fetch 的**全量重拉**会把已删的非交易日脏行重建（155/793）；根因与结构性修复方案见 [[finchina-mcp]]（写入路径日历过滤 → 归入 B 类那一轮）
- ⚠️ **排查工具坑**：不要在 Bash 里用 MSYS 的 `timeout` 包住这些 Python 脚本（SQLite 会报 `unable to open database file`）——用 Bash 工具自带的 timeout 参数
- ✅ **深史补齐完工哨兵（2026-09-18 加，用户问「补完会不会有提示」）**：driver 侧全部候选结案时输出 `🎉 [ALL_DONE]` 哨兵（分类统计+累计新增行数+「此后每日空转」），时间戳写入状态文件 `all_done_at`，**只报一次**；之后每日仅一行空转说明；若将来出现新候选则自动重置标记、下次结案再报。cron 提示词 step4 已加对应规则（完工当次单列一段说明）。完工判据口径=**有 ETF 下游的候选**（--run 默认口径），无下游的另计（`--include-no-etf` 才纳入），哨兵文案已注明
- **周末触发的真实价值＝新鲜度，不是数据完整性（2026-09-18 更正自己先前的错误论断）**：我曾称「退回工作日会永久丢周五晚发布的北向/融资融券」——**错**。实证：北向 `fetch_northbound_flow(days=365, since_date=库内最大日期)` 是增量补拉（since=2026-09-16 实测返回 2026-09-17），融资融券 `fetch_margin_market(days=30)` 每次固定拉最近 30 天（实测含 09-17）→ **周一跑同样能取到周五数据，只是晚 1-2 天入库**；周五的当日 bar 也已由周五 21:00 任务（工作日，signal 运行前增量刷新当日K线）入库，即便漏跑周一 fetch 也会补回。故 `0 12 * * *` 与工作日版本**在数据完整性上等价**，7 天多买的只是「周末库里就是最新」+ 一次提前自愈；成本=周六一次 fetch（~10-15 分钟机器时间、0 积分，周日通常自检空转静默）。用户当时明确要周末不停 → 曾维持 7 天；**2026-09-19 用户改口取消周末**（依据正是这一节：等价性），已回退为 `1-5`；step④ 完工后每日仅一次 0 积分候选扫描，留作自愈看门狗

## 2026-09-09 变更（三次调整：二次整合 4→2 + 移时 12:00/21:00）
背景：用户电脑可能晚开机（周一 9 点后才开机）+ 期待任务数量最少化 + 用户偏好上午 12 点/晚上 9 点两个触发点。
- **上午**：`fa9ac6a3`（08:00 fetch）删除 + `fc5970b2` 改造为合并自愈任务（09:00→12:00）；timeout 15→45min
- **下午**：`0472a2b0`（周一18:00 每周例行）删除，六动作作为步骤 6 并入 `20fe4a1d`（15:30→21:00，python weekday()==0 判断）；timeout 30→60min（周一跑 6+6 个动作）
- **移时安全性已验证**：12:00 盘中 fetch 靠 save_kline 盘中护栏（9133870）防半根 bar；21:00 盘后信号无信息损失
- 报告原则不变：干净静默/简短，异常详细；周一简报开头注明「周一例行已并入盘后诊断」
- ⚠️ 本次用 `cron edit` 传含路径长 prompt **未触发 MSYS 转换**（python 直读 jobs.json 验证完好），但保留 edit 后验证的习惯

## 2026-08-09 变更（历史）
- V1/V2 无 alpha 实证后 4→2 活跃精简（详见 git history 与 2026-08-09 memory 版本）

## 排查教训（见 [[scheduled-task-popup-investigation]] 同类方法论）
"定时任务找不到"时，排查顺序：Windows任务计划程序 → crontab → Python scheduler库 → Claude CronCreate → **应用层内置cron（CC-Connect等代理工具）**。最后一步最易被忽略，因为完全在进程内部。
