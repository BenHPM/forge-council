# Memory Index

> 归档见 `archive/`（20 个已完成/过期项：alignment-tasks、idiom-v4-doc-redo、idiom-v5-project、refactoring-plan-2026-07、framework-experience-review-2026-07、framework-hardening-p2-5-2026-08、ai-execution-protocol-plan-2026-08、causal-chain-improvement-plan、manual-verification-guide-p2、check-engine-94rules-2026-07、check-engine-false-positive-fix-2026-07、deveco-cli-integration、index-ets-navigation-fix-2026-07、low-priority-tasks-completed、ralph-framework-gaps、ralph-framework-gaps-verification-2026-07、tabbar-bottom-gap-fix-2026-08、v5-visual-iteration-2026-07、app-version-management、session-model-native-vision-2026-09）
>
> ⚠️ 2026-09-17 起：**本机 shell/工具链陷阱的唯一事实源在框架仓库**
> `<框架根>/skills/hvigor-build/skill.md`（由 init.ps1 复制进各项目 `.claude/skills/`）。
> 下列带「指针」标记的记忆只保留为何值得记住，正文不复述，避免与 skill 双源分叉。

- [ForgeCouncil 数据目录机制](forge-council-data-dir-mechanism.md) - 数据集中存 ~/.forge-council/projects/<项目名>/，勿用 --data-dir 相对路径（legacy 反模式），用 FORGE_COUNCIL_PROJECT env
- [cc-switch 代理认证教训](ccswitch-proxy-auth-lesson.md) - PROXY_MANAGED 管 key，ANTHROPIC_API_KEY env 覆盖无效，测坏 key 走 base_url 覆盖或断代理
- [Command Code API 接入](commandcode-api-setup.md) - Provider plan 只含 OSS 模型（claude-* 403）；OSS 只能走 /chat/completions；cc-switch 需 apiFormat=openai_chat_completions；已修（DB 9067e6e4）
- [claude -p 自治副作用](claude-p-autonomous-side-effect.md) - claude -p 模糊 prompt 会启动完整自治编码会话并改仓库，测试命令必须精确、改动前 git status
- [HOS-Ralph 工具链](hos-ralph-toolchain.md) - check-engine 规则（manifest 单一事实源，勿记数字）+ ui-tour 交互回归探针 + watchdog
- [HarmonyOS 工具链路径](harmonyos-toolchain-paths.md) - DevEco/hdc/模拟器/SDK 在 D 盘的完整路径
- [模拟器自动化](emulator-automation.md) - verify.sh 一键脚本：构建->模拟器->安装->截图->报告
- [hvigorw bash bug](hvigorw-bash-bug.md) - 必须用 hvigorw.bat 构建，bash 版有空格路径 bug
- [Loop 工程框架](loop-engineering-framework.md) - 架构定位：以循环为一等公民，工程化围绕循环构建
- [透明开发模式](transparent-dev-mode.md) - 当前会话=agent 替代 ralph.ps1 后台 loop，功能开发阶段更高效
- [视觉审查双 API 模式](visual-review-dual-api-mode.md) - cc-switch 控制模型映射（opus编程/sonnet视觉），多后端支持
- [视觉审查工具链状态](visual-review-toolchain-status.md) - cc-switch 按端点分流（openai=Codex池/anthropic=Claude池）+sharp压缩+全链路
- [视觉审查模型误判模式](visual-review-model-bias.md) - 77%误判率+配色幻觉+prompt校准建议+doubao 310次全200澄清；glm-5.3-flash 三陷阱（thinking 耗预算/探测泄漏/usage 不含图 token）
- [执行纪律：视觉模型不可用时暂停](execution-discipline-visual-model.md) - 发现能力不匹配立即暂停，禁止盲目重试
- [Tab栏导航失效->视觉模型方案](tab-navigation-visual-model-lesson.md) - 毛玻璃TabBar致dumpLayout/坐标全部失效，视觉模型看图导航才可靠
- [臆断API判断教训](hallucinated-api-judgment-lesson.md) - 不查证就下结论->错误技术方向，涉及API能力必须先查knowledge-base
- [安全区矛盾组合教训](safe-area-anti-pattern-lesson.md) - expandSafeArea语义误用+跨文件因果链断裂+工具链三层改进
- [Tab栏透视调参教训](tab-bar-visual-tuning-lesson.md) - 8次迭代根因+barFloatingStyle参数速查+调参纪律
- [全局 vision 技能](global-vision-skill-setup.md) - ~/.claude/skills/vision 多后端识图；已激活（cc-switch anthropic 路径=供应商 sonnet 视觉映射；openai 路径=Codex 池勿用）
- [视觉能力统一](vision-unification-2026-08.md) - vision-client.js 单一事实源（全局 skill）+ review.js 委托 + OpenRouter 逃生门 + fail-closed 门禁（commit a5e4c2f）
- [知识库 sync-all 编排器](knowledge-base-sync-all-orchestrator.md) - doc-sync/sync-all.js 串联 requirement-sync→sync→repo-sync→build-index→build-recipes
- [Smoke-App 演练发现](smoke-app-drill-findings-2026-08.md) - 50轮演练：骨架可构建但 expert 502 空转，3 缺口已修（98b76f8）+ Windows 构建调用陷阱
- [续跑演练 B/C/D 发现](drill-bcd-findings-2026-08.md) - 9 缺口清单+20 通过项；报告 docs/reviews/sandbox-drill-bcd-2026-08-25.md
- [B/C/D 演练修复完成](drill-bcd-fixes-2026-08.md) - 9 缺口全修（16412aa）：回滚上限/[!!]可达/级联门禁/blocked硬退；task-contract 18→28；含 validateEntryChecks 参数形态与演练超时教训
- [步骤 7-8 演练+资格切片](step7-8-drill-qualification-2026-08.md) - 4 场景全过 + Gates 1-3 过 + Gate 4 两轮复跑；共修 7 缺口：锁泄漏(853301f)/部署竞态+假阳性(ba6ec29)/管道死锁+max-turns误判+评审豁免+专家max_turns(37b829a)；报告 docs/reviews/step7-8-drill-and-qualification-2026-08-26.md
- [P1 清单 13 项全修](p1-fixes-2026-08-26.md) - 专家评审解析正则错位/spawnSync .cmd shim/计数口径三大根因；init 集成测试逮到模板断裂契约复发（0ed5715）
- [Idiom-V6 循环运行状态](idiom-v6-loop-status.md) - 已完结（09-06 Option A 收尾）：骨架 55/55 全部完成、四道门禁全过（commit 29ba420）；循环退役，看门狗 e525268e 停用勿复启
- [工具链评估 Idiom-V6 实证](toolchain-evaluation-idiom-v6.md) - 09-07 v3 定稿；三大归因裁决；门禁强度已裁定为"阶段感知"（终局 FAIL/渐进 ADVISORY，判据仍单一源自 check-engine）+ SPEC-RULE-STALE 补齐生成器触发缺口；09-18 对比度复核轮收口（*_on_tint，colorPairs 10 对全过）；09-18 设备轮：接龙页间距 0→16vp、AVD 起不来是主机内存压力；09-18 晚复测：接龙波浪峰值 53%→99.9% 容器宽已修（14 行一轮），但分享卡 `.height()` 修法**被证伪一半**——离屏画布高 = min(声明, 窗口高)，长链仍截断（BACKLOG F1）；09-18 深夜第二轮三条观感缺陷全修（波浪步长 17.3%→0.4% 行程 / 左右对称 4vp→0 / 四角黑边→方角）+ F1 收口为"画得下多少画多少 + 尾注"
- [Idiom-V5 封存](idiom-v5-archived.md) - 用户裁定 V5 不迭代（存档案例）；不再排查/修复/推技能，push.js --scan 的 V5 分叉是噪声不是待决项
- [MSYS2 cmd 截胡](msys2-cmd-shadowing.md) - 〔指针〕规则正文在框架 skills/hvigor-build/skill.md；本机 C:/msys64/usr/bin 居 PATH 首位，裸 cmd 命中 shim，一律写 cmd.exe
- [MSYS timeout 丢环境变量](msys2-timeout-env-strip.md) - 〔指针〕规则正文在框架 skills/hvigor-build/skill.md 陷阱#6；`timeout <秒> <命令>` 给子进程的环境是清过的（LOCALAPPDATA→undefined），曾把模拟器"起不来"误判成设备故障
- [Idiom-V6 启动前状态](idiom-v6-preinit-status.md) - （已归档级）用户 4 项审查已过、init 已完成；框架修复 a4d5a36+eedae86 均来自真实运行
- [工具链评估进度](toolchain-evaluation-p0-progress.md) - P0+P1 收官；实弹 #0-#10 全修（最新 aa63ecb：设备主题守卫=爬图强制浅色）；用户裁定深色=正式产品主题态；剩 P2/P3/P4
- [MSYS2 >> 覆写陷阱](msys2-append-redirect-corruption.md) - 〔指针〕正文在框架 skills/hvigor-build/skill.md；状态文件禁用 shell 追加（曾偏移 0 字节覆写毁文件头），一律 node appendFileSync/Write
- [框架定位裁定](framework-positioning-incremental-iteration.md) - 框架=迭代已有 App（打磨是常态），禁止造新 App 做机制实验；实弹载体=Idiom-V6 打磨轮；API 不锁定单一平台渠道；含完结态项目重启循环手工步骤
- [cc-connect NO_REPLY 陷阱](cc-connect-noreply-gotcha.md) - NO_REPLY 只抑制标记本身，前面文字照常投递；哨兵静默必须裸标记；哨兵已升级 exit-report kind 分类协议（实弹#37，框架 commit 853b6ce）
- [hdc Git Bash 路径陷阱](hdc-gitbash-path-traps.md) - 〔指针〕正文在框架 skills/hvigor-build/skill.md；行内 MSYS_NO_PATHCONV 前缀无效必须 export；临时产物进 .ralph/artifacts 禁落盘根
- [shell 写文件折叠反斜杠](bash-shell-collapses-backslashes.md) - 〔指针〕正文在框架 skills/hvigor-build/skill.md 陷阱 #8；heredoc/printf/echo 全把 `\\` 折成 `\` 且语法照样合法（静默给错结果）⇒ 需落盘 `\\` 用 Write 工具
- [AVD 转场验证三重阻断](avd-transition-verification-limits.md) - watchdog 杀慢放/快照延迟>动画窗/偶发无声死亡；动画手感判定直接上真机；转场已落分支 polish/zoom-fade-transition e17cbdc 待真机判定
- [.overlay 挂载拦截全页触摸](overlay-touch-interception-lesson.md) - overlay+hitTestMode.None 仍杀宿主全部 onClick；浮层一律 Stack 子节点挂载（TabFadeShield 16198c1 实证，该组件后因官方配方返工删除见 0d0442c）
- [HdsTabs 浮动栏官方配方](hds-tabs-floating-bar-official-recipe.md) - systemMaterialEffect(ADAPTIVE/ADAPTIVE)+gradientMask；maskHeight 单位=px 须 vp2px；EXQUISITE 系样例错抄；禁手搓遮罩（0d0442c）
- [品类交互画像方法论](interaction-profiles-methodology.md) - 隐性先验→KB 资产显性化；阅读类试点落地（4a62505）；后续 init 注入+check-engine 规则下沉+模式收割
- [监控 cron 生命周期纪律](monitoring-cron-lifecycle-discipline.md) - 完结任务必须删监控 cron，周期提醒仅用于未完结任务；用户报告残余消息先 cron list 清理
- [发布回归仪器坑](regression-tour-instrument-gaps.md) - 17 坑代码化：dump 失真/锁屏骗判定→wakeScreen+pidof/跨形态坐标/拿错形态 spec/debug 安装配额 0 非 AVD 故障/dump 输出 JSON 化/vision 坐标漂移以 dump 为准
- [HarmonyOS debug 安装提醒配额 0](harmonyos-debug-install-reminder-quota.md) - debug/hdc 装包 publishReminder 必报 1700002（limit 本身=0），卸载重装不恢复；须 AGC release 签名解除，勿当设备故障/权限问题
- [跨阶段合谋防线批次](cross-phase-defense-batch-2026-09.md) - B 交互清单资产化/C 门禁化/D ARCH-DECISIONS 已完成；A 复核门机械化记 docs/BACKLOG.md，Idiom-V6 下轮打磨或新 App init 时必查
- [deveco-cli 集成评估](deveco-cli-integration-eval-2026-09.md) - 已落地：docs.zip 为主源（Playwright 爬虫默认关）、fallback chain 重排、deveco-mcp 双仓 .mcp.json、SDK 升级流程入 CLAUDE.md；check compat 需装 CLT
- [ArkUI ForEach 键值冻结](arkts-foreach-key-freeze.md) - 键值只用常量 label 时异步更新被吞、常量源永不重 diff；1.0.37 R4"累计 0 vs 月历 2"真根因；键值必须含内容（243d67e）
- [ArkTS @Builder 按值传参冻结](arkts-builder-byvalue-freeze.md) - 按值传参状态变化不刷 UI（官方明载）；对象字面量按引用才刷新；1.0.39 R1 时间胶囊冻结真根因
- [geometryTransition+bindContentCover 四坑](geometry-transition-cover-pitfalls.md) - follow 杀点击/id 须窗口期/@Builder 直呼传参/详情被 cover 盖住；官方 SearchComponent 逐字配方
- [1.0.37 批次收口](idiom-v6-1-0-37-batch.md) - R3/R4/震动默认开/提醒授权门禁（243d67e+99beb73）；TTS 方向已裁定 B（续见 1.0.38 批次）
- [1.0.38 批次收口](idiom-v6-1-0-38-batch.md) - TTS 方案 B 落地 TextReader+播放确认探针（f65062e）、AGENTS.md 指针化（4cead90）；待真机验证小艺面板、AGC 凭据已具备条件
- [1.0.39 批次收口](idiom-v6-1-0-39-batch.md) - R1 时间胶囊+清扫根治/R2 一镜到底/R3 转场回退（4dd0855）+ 1.0.40 静默失败 toast（9bf5d08）；待隐私模板/收款码/AGC 凭据
- [1.0.41 批次收口](idiom-v6-1-0-41-batch.md) - 方型图标替换（黑角根因=foreground 四角纯黑像素 12,122→0）/ 夜间模式开关+跟随系统（亮度 237.4→31.8）/ 接龙 24 步实跑存图尾注「共 24 条接龙」本地 commit dbadadb 未推
- [1.0.43 批次收口：2in1 适配](idiom-v6-1-0-43-2in1-batch.md) - 二合一 XL 档落地（左栏 96vp 等距 / 内容 1582→1060vp / LG 逐像素未变，本地 commit 37ed361 未推）+ 手表车机硬证据（HDS 手表不可用、wearablekid 非法 deviceTypes、无 car 模拟器镜像）
- [模拟器 TextReader 空壳](emulator-textreader-stub.md) - AVD init/start 假成功零管线活动；须 showPanel/stateChange 事件确认真播放，否则静默无声；确认探针+四级超时已落 SpeechService
- [总结要具体到数值](summary-specificity-requirement.md) - 收尾总结必须点名"改了什么 + 修前/修后数值"，不接受标签式罗列（用户 2026-09-18 明确要求）
- [cc-connect watchdog 进程泄漏](cc-connect-watchdog-process-leak.md) - watchdog.ps1 每 10 分钟 tick 不退出，实测堆到 70 个/4.1GB，顶穿 verify-all 的 4608MB 内存预检；安全清理口径见正文（勿动 session-watcher/cc-connect）
- [手表模拟器取证](wearable-emulator-verification.md) - 推翻旧结论：watch23 截图/点击/dump 三条通道全可用（黑屏真因是 .hideNavBar(true)）；圆屏几何判据与 164vp 倒推值照旧
- [Navigation hideNavBar 吞首页](arkts-navigation-hide-navbar-swallows-root.md) - Navigation 的 {} 内容就是 NavBar 本体，.hideNavBar(true) 让整页不渲染（树全对、像素为空）；元纪律：像素为空先问自己的树，别把「环境不支持」当结论
- [ArkUI layoutWeight 定高父容器](arkts-layoutweight-definite-parent.md) - 父容器无定高时 layoutWeight(1) 子节点撑满整页（圆屏实测 434px/出圆 37.2px）；修父容器，不是给子节点加 maxHeight
- [1.0.45 批次收口：手表第 2 梯队](idiom-v6-1-0-45-tier2-watch-batch.md) - 每日练习+成语猜谜落地 + 圆屏五态几何全绿（270.2px→229.8px）+ 无马达隐藏触感开关（平板实测不占位）+ 首页不渲染真根因修复（570eb67 / 5d9f623）+ 选项截断订正为「不存在」（cbf4747）
- [渲染断言必须有像素证据](render-claims-need-pixel-evidence.md) - 换算≠测量：1em 步进≠字号、影响面要用渲染层输入；错值会同时污染三处
- [Idiom-V6 数据增强管线](idiom-v6-data-enrichment-pipeline.md) - 31,121 条（124 坏词条已处置）+ 内容派生版本清单（现 2026.09.20.3，覆盖安装只换 idioms 表，同版本不重灌）+ zdic 抓取已完成入库（例句 65.6%→84.0%）；四条判据级教训：同一 URL 两套标记世代会静默丢 58% 数据、文档里的「合并」箭头从无实现、backup.js 只备份一次会把旧快照报成本次备份、数据版本变化后首启要重灌 31k 行（31~40s）会打假 FAIL
- [1.0.47 批次：2in1 导航判据按形态收口](idiom-v6-1-0-47-batch.md) - 债①/②/③ 全修（`resolveLeftRail()` 唯一出口 + `resolveTabBottomPadding` 第二参数必传 + 锚拆成独立形态门）+ 形态增量表落地；设备轮三台实测：两台 2in1 镜像都报 `deviceType=2in1`（枚举无需扩充）、平板 21/21、XL 左栏锚仍 SKIP（窗口宽度不可编程）
- [判据要按形态写、别按尺寸写](form-criterion-vs-size-lesson.md) - 宽度断点推不出设备形态；回归锚与实现共用判据 = 锚替债背书（债③ 实证）；注释宣称的结论可能是从设备群推的，审计要读判据本体
- [形态增量表机制 + 多端导航裁定](form-increment-table-mechanism.md) - 用户 2026-09-21 裁定：只 2in1 切侧栏 / 平板恒底栏 / 门槛保持 xl（不跟官方 lg）；手机基线+差异项，判据 FORM-004（只判有无该行），对账 scan-form-coverage
- [手机版基线冻结机制](phone-baseline-freeze-mechanism.md) - 用户 2026-09-21 裁定「先人工确认手机版」要升级成机制：--freeze 落锁（观测≠判据）之后每轮自动比对「手机版不该变」；实弹两修（版本号取到占位值 / 截图仪器故障被判成漂移）
- [git 静默无视 skip-worktree 文件](git-ignores-skip-worktree-files.md) - 〔指针〕正文在框架 skills/hvigor-build/skill.md 陷阱 #9；`git grep`/`status`/`diff` 在索引态工作 ⇒ 「没扫到」≠「文件里没有」，发布前扫密文必须 `… HEAD -- .`
- [本机硬件画像与官方要求对照](host-machine-surface-pro8-constraints.md) - Surface Pro 8 / i5-1135G7（U 系列，官方明写不推荐）/ 15.82GB（低于模拟器 16GB 下限）⇒ 「一次只能开一台 AVD」的根因；22H2 已停更 712 天；换机已裁定 MateBook X Pro 2024 + 自装 Win11 专业版 25H2 官方原版（否掉 LTSC 与一切精简版）
