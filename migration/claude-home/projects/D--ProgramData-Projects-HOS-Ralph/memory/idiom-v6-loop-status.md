---
name: idiom-v6-loop-status
description: Idiom-V6 已完结（09-06 Option A 收尾）：骨架 55/55 全部完成，四道门禁全过，收尾 commit 29ba420；循环退役，看门狗 e525268e 停用勿复启
metadata: 
  node_type: memory
  type: project
  originSessionId: d615c7af-a710-46dd-96e8-53148d51b97b
  modified: 2026-09-06T01:10:30.166Z
---

Idiom-V6（com.morning.idiom）自动迭代开发 2026-08-27 22:00 启动（用户指令"执行到底"），
**2026-09-06 经 Option A 收尾完结**：骨架 55/55 任务全部完成，构建+静态分析+结构+视觉
四道门禁全过，收尾 commit 29ba420（Idiom-V6 仓 master）。

**Option A 收尾（循环退役）**：最后两项任务 T054（视觉审查）/T055（SPEC 收尾）因专家
端点反复墙钟超时（09-04 晚 arch 1200s 三连、09-05 墙钟 2400s 后仍不达），用户选
Option A：本会话直接用同一工具链与质量门禁做掉两项任务，跳过 loop 引擎。执行链：
- T054 视觉复审 9/9 页无 P0：catdim-3 假 ERROR（模型报"缺 TabBar+底部空白"）由
  ui.md:149/184 子页 Tab 隐藏规格 + 基线原型同设计双证排除；quizgame/dragon/guess
  良性 INFO；home 3 连 UNKNOWN（review.js 把解析失败按 FAIL 处理的策略坑）改走
  全局 vision 技能直评 + 代码核对（Home.ets 🔔）闭环
- T055 全绿：spec-coverage 23/23、interaction-checklist 全勾验、lessons 追加 7 条、
  07 文档 L005/L007 关闭 + L008-L010 补录
- OpenRouter 免费池（50/天，08:00 北京重置）撑起 vision 后端；Nvidia 池 worker
  16/16 ResourceExhausted 需 45-180s 冷却重试
- 循环状态：进程已死未再重启；看门狗 cron e525268e enabled=false **勿复启**（任务
  已全完成，复启只会空转）。loop 期间 18 个 verified tag（至 v1.0.18）留存 git 历史

**历史运行史（08-27 ~ 09-05，六次重启七次 BLOCKED）**：429 限流 3 崩 / 402 余额耗尽 /
glm-5.2 慢端点空烧 ~7.5h / 火山月配额+5h 配额双限 / tokenrouter 大上下文跑不完 /
arch 30 轮上限回退（f7aee2f）/ 1200s→2400s 墙钟（cd6152f）。每次 BLOCKED 均为
186facf 空烧拦截生效（探针+专家超时短路，未烧 claude 主跑）。真实运行产出框架修复
序列 a4d5a36→cd6152f 全在 HOS-Ralph git 历史。

**运行期沉淀的运维协议（若未来重启其他项目循环仍适用）**：
- 启动器 Idiom-V6/.ralph/start-loop.ps1（ASCII-only！PowerShell 5.1 把无 BOM UTF-8
  中文注释按 GBK 解码吞换行）；恢复时清 phase_state blocked + crash-state
  consecutiveSameCategory + 删残锁（硬杀 finally 不跑；锁自检 PID 回收复用会误拒）
- /stop 打不断 detached 循环：正路=聊天里说"停止循环"（agent 杀进程+写 user-stopped
  标记+停看门狗），重启前删标记
- 看门狗两级协议：blocked/完成→自停；健康 streak≥2→降频 1h；重启/异常→升频 */30
  清零 streak（streak 记 .ralph/watchdog-streak.json）
- pong 探针判网关死活足够；专家预验（真实评审烧 20min API）被用户否决——
  "不要再做小范围验真浪费 token"
- 规划 agent 图例含行中 `- [ ] Txxx` 会致幻影任务死锁——任务行正则必须行首锚定（6b5c91b）

**环境事实**：cc-switch 网关（127.0.0.1:15721）当前 provider=火山CodingPlan
（ark.cn-beijing.volces.com/api/coding，09-02 起）：opus 槽=glm-5.3[1M]、sonnet=
doubao-seed-2.0-lite[1M]、fable/haiku=deepseek-v4-flash[1M]。503"所有供应商已熔断"
为暂态（熔断器自动恢复，curl 探 /v1/messages 三槽位可验活）。

**项目侧结构**：project/prompts/ 放 9 个阶段 PROMPT-*.md——因项目根 PROMPT.md 会
覆盖框架阶段提示词，必须用 project/prompts/ 目录保留框架富提示词（C1-C86 约束）。

相关：[[idiom-v6-preinit-status]]（已归档级）[[loop-engineering-framework]]
[[smoke-app-drill-findings-2026-08]]（循环工程方法论演练）
