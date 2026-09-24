---
name: toolchain-evaluation-idiom-v6
description: 2026-09-07 工具链评估 v3 定稿（B1-B5 落实+机械核验通过）：报告 docs/reviews/toolchain-evaluation-idiom-v6-2026-09-07.md；三大归因裁决；P0-1 已完成（030bd74）；2026-09-17 更新：P0-4 对比度/资源落地+V6 声明、B8/B9 闭合、页面覆盖三源合一已实施并提交（7b9600d/167e4c7/ec039a0）、门禁强度已裁定为"阶段感知"、SPEC-RULE-STALE 补齐生成器触发缺口（规则 108 条）、V5 已封存；2026-09-18 设备轮收口：实弹 #43–#53（含 #52 视觉判据无动态范围且排序反向、#53 框架模板塞了条不可能通过的 UI 断言），判据全面改为"与宣称同宽"；2026-09-18 对比度复核轮：V6 两处真 AA 缺陷已用 *_on_tint 修完、colorPairs 10 对全过，并修掉推导器两个判据缺陷（B 层误报成真实缺陷 / 多行实参断链漏报）；2026-09-18 深夜第二轮：用户三条观感缺陷（波浪步长 17.3%→0.4% 行程、左右对称 4vp→0、分享图四角黑边→方角）全部设备实测修完（V6 21a1607），长链截断 F1 收口为"画得下多少画多少 + 尾注"（放大画布被 SDK 文档证伪），并修掉 hdc.dumpLayout 同族缺口（框架 c75eff0）
metadata: 
  node_type: memory
  type: project
  originSessionId: 8a6c4784-5aeb-4491-976b-806ffa9a95b1
  modified: 2026-09-18T08:37:10.477Z
---

2026-09-07 完成 HOS-Ralph 工具链评估 v2（v1 → ForgeCouncil 评审 6 条件 → 两路取证 → v2）。报告：`docs/reviews/toolchain-evaluation-idiom-v6-2026-09-07.md`（v2 含完整证据与路线）。

三大归因裁决（v1 表述均已修正）：
1. **25+ tmp-sdk 手搓脚本** ≠ "缺工具"——知识库（框架仓 knowledge-base/harmonyos/，2026-06/07 已同步 2.1 万示例）**从未接入循环**：init.ps1 不分发 KB/doc-sync 到项目 + prompt-builder 注入路径解析到项目内不存在位置**静默短路**（kb-cache.json 从未生成=铁证）+ C85 空指令；且 KB 本身无签名/枚举/@useinstead 层（api-reference 从未同步）；agent 每轮收到的唯一具体指令是 CLAUDE.md 模板"grep SDK d.ts"（理性行为非 agent 之过）。修法 P0-3 三层：init 分发+marker 绝对路径+WARN / 一次性 SDK 809 个 d.ts 离线索引 / 统一 fallback 链
2. **专家评审走走停停** = 经济性问题非健康问题——cc-switch 网关日志实数：迭代期 opus 429×939/402×67/503×125；5 小时窗口是确定性预算事件，引擎按轮计数必然空转 3 轮。修法 P1-1：静态任务→模型路由 + 窗口 token 预算 + 步骤粒度断点续跑 + 上下文瘦身（保护白名单：spec/严格模式/本机陷阱）。flash 撑不住是溢出还是推理不足未定性（影响路由前提）
3. **视觉链路"不可用"** 四段式：≤08-25 路由假象（vision-client openai 格式打错 Codex 池，403×73 从未到达模型）→ 08-27 41506ad 修复 → 09-05 doubao 实战 42 次调用全 200 跑通（能力基本胜任；全程 310 次全 200 = V6 窗口 08-27~09-06 共 100 + 08-26 修复验证日 107 + V5 期与后续其余，窗口内仅 2 个可解释反例）→ 09-06 假 FAIL 锅在 OpenRouter 逃生门 50/天 + sonnet 槽换 glm-5.3-flash。"额度不够"是张冠李戴（那是主循环 opus）。review.js 五处链路配置缺陷（raw 不落盘/无 backend 身份/无 input 指纹校验/逃生门无水位/换槽无回归）→ P0-1 **已完成**（commit 030bd74：调用证据契约 v1.1 + --canary 阳性对照 + input 指纹下限（默认 0，glm usage 不含图片 token 勿开）+ OpenRouter 配额水位；24/24 单测 + 真机 canary 过）。canary 首跑即抓到 glm-5.3-flash 三处真链路缺陷：探测 prompt 颜色示例泄漏（text-only 复述即骗过）、thinking 型模型耗尽 max_tokens 致空 text 被原始 JSON 伪装成响应、输出预算 64/4096 不足（已全修：512/8192）

ForgeCouncil（20260907_b33f7cbf5c4e，3 专家 3 轮）：程序缺陷=报告正文未进评审上下文（结论条件性）；核心定性=三事件共享"fail-open"根因模式（门禁放行基于自我声明非证据）；建议=视觉门禁插桩升 P0（证据契约+canary+NOT RUN≠PASS）+ 经济性治理 + 安全工作流（tmp 密钥/.ralph 状态可篡改/KB 注入向量/MaaS 出境）+ 度量基线。6 条件已在 v2 落实。

改进路线 v2：P0（视觉门禁插桩/行为验证层/API 查证管道/资源+对比度规则）→ P1（经济性治理/loop 状态机形式化/修复沉淀纪律）→ P2（爬虫重写/LAYOUT fixture）→ P3（CLI/模板同步/KB 时效）→ P4（安全）。度量基线 7 项在报告 §八。

**状态**（2026-09-07）：v3 定稿——定稿轮评审（报告正文经 stdin 进上下文，3 专家×2 轮+元评审）裁决"结构结论全批准，B1-B5 编辑级修订后定稿"，机械核验通过
（**两轮评审的转录稿 2026-09-18 已从仓库清理**，裁决逐条吸收进报告 §九；被吸收的中间产物不当事实源）。P0-1 已完成（030bd74）；用户已指令"排查的问题按优先级依次处理好"——接下来 P0-2 行为验证层 → P0-3 API 查证管道 → P0-4 资源+对比度 → P1-0 立即项 → P1-1/2/3。App 质量主诉维度未答复，默认按功能正确性排序。**2026-09-17 状态更新（框架加固批次 A/B/C 收尾）**：P0-4（资源完整性 + 对比度）落地并**在 V6 声明**——
`resourceIntegrity.colorPairs` 5 对（都经三态核验通过）+ `derive-pairs.js` 推导器 + RES-006 补「局部底」`backdrop`
（半透明底的配对会因底不同**翻转结论**：error/error_10 压 surface 4.60 达标 / 压 background 4.27 不达标）。
V6 现网 `ERROR: 0 | WARN: 24 | INFO: 16`。同批闭掉 B8（`skill-sync` 体检 + **框架推** `push.js` + `.stamp.json` 来源戳，
把"陈旧 vs 本地改动"从 mtime 启发式升级为哈希证据）与 B9（`tools/run-tests.js` 逐项跑完再汇总，
取代会截断的 `&&` 长链）。**框架工作已提交（54f9ccc，21 文件）**，全量套件 74/74 通过（160.4s），
纪律门禁 55 提交 0 违规。运行器首次实跑即逮到自身一处缺陷（subprocess stdin 管道没关 →
`Read-Host` 永久阻塞、整套件静默挂死 6 分钟），已修 + 加回归锚 —— 这正是 B9 修法要暴露的那类问题。

**待裁定项已清空**：页面覆盖归属提案**已实施**（2026-09-17 用户裁定"页面覆盖提案是可以优化的，
双源对照需要进行"）——`spec-rule-generator.js` 按导航形态选证据形态（`detectNavStyle`，
byname/unknown → `filePattern` 按文件定位的 `struct X`；bypath → 路径字面量）、`spec-rules.js` 新增
`filePattern` 通道、`spec-coverage-check.ps1` 检查 1 退场（报告口径写实）、V6 删 20 条手写
`PAGE-IMPL-*` 并重生成 20 条 `SPEC-PAGE-*`。V6 实测 `ERROR 0 | WARN 24→23`，端到端力证
（真配置真引擎跑合成项目）报出 19 条缺失、在的不误报。
详见 `docs/reviews/spec-page-coverage-triple-source-2026-09-17.md` 第六节。
**框架侧已提交**：`7b9600d`（页面覆盖三源合一，8 文件）+ `167e4c7`（chore：按 DevEco 26 新 SDK
重建离线索引 872→928 文件/5159→5653 符号，与上条无逻辑耦合故单独成提交）。
**同批顺带修** `ec039a0`：`scan-stale-refs.js` 的 `COUNT_RE` 原为 `/(\d{2,3})\s*条/`，
判据宽于宣称（它要宣称的是「N 条**规则**」计数）——CLAUDE.md 新正文里一句正确的散文
「V6 曾是 20 条路径形态里 19 条零命中」把 sync-all 必备阶段顶红了；更贵的是 `--write-total`
盲改 `(\d{2,3})\s*条`，会把「20 条路径形态」写成「107 条路径形态」（改坏文档）。已收紧 +
同源判据 + 3 项测试。**同族第 4 例**（B9 / runtime-traps / 本条的 ①②）。
**两项未决已由用户委托裁决并落地**（2026-09-17 用户："裁决1我不好判断，感觉有取舍，但如果以开发高质量
APP 的角度怎么合适；2可以按建议做，一处小措施也先改"——即把取舍判断权授给"开发高质量 App"这个标准）：

① **门禁强度 → 裁定"阶段感知"，不调 severity**。`verification/verify-all.ps1` 的 `[PAGES]` 段：
终局阶段（integration/polish/polish-review）有页面缺失 → `FAIL` 且不放行；渐进期 → `ADVISORY`（点名放行）；
无 `SPEC-PAGE-*` 规则 → `ADVISORY`+「无判据」；缺 `check-engine.json` → `SKIP`。**PS1 不解析 `ui.md`**，
只读 check-engine 的 `verification-reports/check-engine.json` 里 `SPEC-PAGE-` 打头的 issue
（**判定归引擎，强度归阶段**）。不选"族级 severity 改 ERROR"的两条硬理由：WARN 在主循环里是**惰性**的
（只有 `ERROR` 进修复流水线，WARN 只被计数）；而族级 ERROR 会让骨架期每轮都因"App 还没建完"判不通过
→ 不 auto-commit（工作堆积）→ 连败 3 次把**正常完成**的任务误标 `[!]`（`verify-all.ps1` 里 SPEC 终局门
注释记录的旧病理）。判据全文 `docs/reviews/spec-page-coverage-triple-source-2026-09-17.md` 第八节。
**行为锚 `test/page-gate.test.ps1`**（4 项，已登记 `tools/run-tests.js` SUITES）：跑**真实的** verify-all
四遍，锁"同一份缺 1 个页面的项目状态、因阶段不同而结论不同"——没有这道锚，"阶段感知"改坏了不会有东西变红。

② **生成器触发缺口 → 按推荐做成只读报告**：新增 **`SPEC-RULE-STALE`**（WARN，规则总数 **107 → 108**，
刻意不取 `SPEC-PAGE-` 前缀——那是生成器页面规则的命名空间）——`rules/spec-rules.js` 的
`checkSpecRuleStaleness` 比对「`SPECS/ui.md` 页面表 ↔ 配置里的 `SPEC-PAGE-*`」，报漏生成的页面 /
已删页面留下的死规则；**未启用页面规则时不报**（没声明 ≠ 缺陷，避免逼出"谁负责同步"的无解问题）。
另加 `spec-rule-generator.js --check` 只读模式（有漂移 exit 1）供 CI/手动。
（一处小措施同时改：`templates/new-app/` 三处措辞——页面覆盖判据 = `pages/X.ets` 声明 `struct X`，
`main_pages.json` 注册只是 `router` 导航的**运行时**要求，不是覆盖判据。）


**V6 两处真 AA 缺陷（2026-09-18 已修，勿再当待办）**：`brand_primary` 文字压 `brand_primary_10` 底
base 4.02:1、`text_tertiary/divider` base 3.76 / dark 3.46 均已换成同色系加深的 `*_on_tint`
（保留淡染胶囊底、只动文字色），详见文末"对比度复核轮"。
**IDE 升级已发生（2026-09-17 用户手动完成）**：DevEco Studio **26.0.0.821**（build 261.23567.138.36.2600821），
安装路径不变 `D:\ProgramData\Huawei\DevEco Studio`，旧配置/模拟器/最近项目都在。
实测：`cli-detector` 路径解析干净（hvigorw.bat 同路径、hdc 在 PATH ver 3.2.0f、ohpm 26.0.0.630、devecocli 1.3.2）；
SDK 已变 **HarmonyOS 26.0.0 / apiVersion 26**（`sdk/default/sdk-pkg.json`），SDK 离线索引已按新 SDK 重建
（872→928 文件、5159→5653 符号，`knowledge-base/sdk-index/api-index.json` 未提交）。
**版本号迁移的预测已被实测证伪（2026-09-17 深夜，用户清出内存后实跑）**：V6 保持旧格式
（`targetSdkVersion "6.1.1(24)"` / `compatibleSdkVersion "6.1.0(23)"` / `modelVersion "6.1.1"`）
直接在新工具链下 **BUILD SUCCESSFUL（1 min 41 s，34 tasks，产出 entry-default-signed.hap 50.4 MB）**，
**不需要任何版本号迁移**——改动前"很可能要先迁移"的说法作废（hvigor 错误目录里那两条是别的触发条件）。
一整套流程实跑结果（`verify-all.ps1 -Quick`）：框架一致性门禁 PASS(5 不变量) / Check Engine PASS
(70 文件，ERROR 0·WARN 23·INFO 16) / **构建 PASS** / 路由·imports PASS / 暗色模式 WARN(缺 2 个 float token) /
Lint SKIP→PASS（hvigor 无 lint 任务）/ SPEC 覆盖率 PASS(7/7) / **页面覆盖 PASS（20 条页面规则全满足）**
——唯一红的是 UI 验证（`hdc not connected`，当时按用户要求刚把模拟器/内存相关进程清掉，未启 AVD）。
构建工具选择经确认是设计如此：`cli-detector.js --build` → **hvigorw.bat**，无 `--build` → devecocli。
工具链变化：hvigor 26 首次运行会 **装 pnpm@10.28.2**（旧版用 npm）。
**新暴露的判据盲区**：编译器新增 device-define API 可用性检查，本次构建出 35 条 ArkTS 警告，其中
`ArkTS:WARN` 的两类经查是真信号（见 [[emulator-textreader-stub]] 的 setWindowStage 2in1-only），
而 `Circle().fill()` 那 5 条是**假信号**（SDK 26 给 `CircleAttribute.fill` 重新标注 `@since 26.0.0`，
但同一成员在 `common.d.ts` `@since 11` / `shape.d.ts` `@since 7` 就有，传 `ResourceColor` 走的是老重载）。
**而主循环只读 BUILD SUCCESSFUL/FAILED，这 35 条警告一条都没进验证链**——"构建通过"≠"代码没问题"。

**V5 相关**：用户已裁定 Idiom-V5 **封存不迭代**，技能副本分叉不推、也不再排查该项目 —— 见 [[idiom-v5-archived]]。
（原先列为"待裁定"的 V5 一项**已关闭**，不占待决位。）

**2026-09-18 完整设备轮收口（DevEco 26 全链路跑通）**：V6 polish 期项目在 26.0 工具链下跑完整轮
（真实编译 BUILD SUCCESSFUL，非增量跳过）——设备交互 27/27 页、27 张截图**逐字节互不相同**、
0 崩溃 0 导航失败；ArkTS **35 条告警进入验证链**（需处理 1 / 已确证假阳性 6 / 需人工裁定 28），
唯一真阳性是 `px2vp` 全局函数 deprecated（已改 `UIContext.px2vp`）。**26.0 对 V6 兼容性有效**。
轮次结论与"为何没执行到位"的逐条分析见 `docs/reviews/deveco26-device-round-2026-09-18.md`
（实弹 #43–#51）。**两条与本项目直接有关的教训**：① `-ForceBuild` 曾顺手把阶段改成"编译修复"
（实弹 #51），导致 polish 期整轮 **UI 验证 SKIP、两项门禁降级**，而报告抬头只写"阶段: 编译修复 (未知)"
——看起来像检测失败，不像验收标准被换过；② `Baseline Compare` 曾是**恒真**的（实弹 #50）：
爬图先把本轮截图抄进 `baselines/`，25 秒后再拿它比 `screenshots/`，27 张逐字节相同 → `regressions: 0`
写死在构造里（现在改成"暂存 → 先比 → 后提升"）。轮次本身 PASS，但**这两条都是"跑了却等于没跑"**，
所以"报告是绿的"在这一轮里不能单独当证据用。

**2026-09-18 复盘轮（把 #51 修好后重跑，UI 验证第一次真的跑，随即翻出两条）**：两条都是
**被"跳过"遮住的旧故障**。① **实弹 #52 视觉回归判据没有动态范围且排序反向**：原判据取「整条 JPEG
字节流里 200 个采样字节的 16 桶直方图 + 尺寸百分比」，熵编码流近似伪随机 → 纯抽样噪声
`diff*50≈11`，而阈值只有 5。实测 V6 27 对视觉相同的图**判成 25 个回归**，且不同页
`home vs settings`（18.9% 像素不同）得 **17** < 视觉相同的 `catdim-2`（0.027%）得 **23**
——排序信息是负的。已换成 **sharp 解码后的像素级「变化像素占比」**（容差 12/255，阈值 0.5%；
实测噪声地板 0.023–0.031%、真阳性 ≥18.9%）。容差扫描证明**不能靠抬容差消噪**（tol 12→64
噪声带 2.43%→2.03%，阳性对照 22.65%→5.37%）。中间带 5 页（guess/quizgame/merge/dragon/fill）
经 vision 对拍确认是**内容随机**（每次启动换题），已在 `hos-check.config.json` 的
**`visualBaseline.volatilePages`** 显式声明 → 记 `SKIP`（未判定 ≠ 通过）且**不提升进参考集**；
没声明的随机页照报 REGRESSION。判据边界一并写进输出：**检出下限 ≈0.5% 画幅（一个按钮量级），
单个数字改字看不见**。② **实弹 #53 一条不可能通过的断言**：`ui-check.json` 断言
`originalText="首页"`（**框架模板 init 时塞的占位串**，App 只把「首页」写在注释里，入口页标题栏
渲染的是「**早背成语**」）→ polish 期必然 FAIL，而报告只写 `element not found`。
它没被发现，正因为 UI 验证一直被跳过（内存预检中止 / `-ForceBuild` 改判阶段）。三条修法：
模板默认 `elements: []`（**没声明=没查**，空 → `SKIP` + **退出码 3**，不再当 PASS）；
失败报告列出「找的是什么」+「屏幕上实有文本」；`Start-App` 先 `aa force-stop`（否则
`aa start` 只把已在运行的 App 切前台，检查的是**上一阶段剩了什么**——而爬图恰跑在 UI 验证之前）。
V6 的 `ui-check.json` 已按实测改为断言「早背成语」+「分类」，设备实测 PASS。
**两条新教训**：③ 判据的**噪声地板高于阈值**时，它的排序可以是反向的——这种判据不是"不够准"，
是"信息为负"，调阈值无用必须换判据；④ 一条永远失败的断言躺在流水线里，唯一能暴露它的动作
恰好被跳过（同族于 #46b 的"0 条告警=没编译"）。

相关：[[idiom-v6-loop-status]] [[visual-review-model-bias]] [[global-vision-skill-setup]]

**2026-09-18 收口（已推送 GitHub，framework `ca4cd0a..74fde6d` 13 提交）**：设备轮实弹 #43–#53
**全部处理完毕**——框架仓 `a800ed1`（#43–#49/#51/#53，28 文件）+ `b53aa88`（#52/#50b 像素判据）
+ `5a3902e`（报告）；V6 仓 `ec732d3`（px2vp / TextReader 挂靠时机 / volatilePages 声明；
**V6 没配 remote，只本地提交**）。`node tools/run-tests.js` **82/82 绿**。
剩余三类都不是"没处理"：① BACKLOG 新增 **E1/E2** 两条形态增强（ArkTS 段 `--last-compiled` 回退；
ui-check 缺导航前置条件）——不是缺陷；② `watchdog.ps1` 泄漏**已交出**给 cc-connect 项目迭代
（用户裁定：那是连接所有飞书的通道，在那边修更合理）；③ **当时唯一需人定夺项**＝V6 两处已确证但
不达标的对比度（`brand_primary` 压 `brand_primary_10` base 4.02:1；`text_tertiary` 压 `divider`
base 3.76/dark 3.46），已由用户裁定"核验后该优化就直接做"并于当日晚修完（见文末对比度复核轮）。同批：BACKLOG **B6 收口**（`verify-fix-discipline` 57 提交 0 违规，4 条历史违规
里两条经查是假违规）；`docs/reviews` 清掉 4 份 0 入链的 superseded 文档，留 9 份有活引用的。

**2026-09-18 对比度复核轮（用户指令"这 6 个配对核验下，要优化就做"）**：核验 6 个 tint 配对时
发现**工具侧的判据比它的宣称更宽/更窄**，两处都修了——
① **B 层的 fail 被报成"真实缺陷，不是工具噪声"**（`fail` 取的是含 B 层的 `rows`），
而工具自己的 `--strict` 一直只看 A 层；现按证据强度分派，B 层另立
「只有命名推导、没有渲染证据——不算缺陷」框，`--json` 的 `failFirst` 只含 A 层、B 层进
`failWithoutEvidence`。② **多行实参把修饰符链劈成两截 → 真画了却报不出来**：
`extractChains` 原先"非点号行即断链"，`.padding({...})` 一出现 `fontColor`/`backgroundColor`
就分成两条链（V6 实测：每日成语卡变体胶囊整对消失、`success/success_10` 少报 3 处站点）。
改为**按括号深度分槽**（不按缩进——缩进会把同层兄弟组件并进上一条链、造出假配对），
A 层 5 对 → **8 对**。测试 36 → **42 项**。
**V6 侧**：新增 5 个 `*_on_tint` token（base+dark），把最后 6 处不达标全修好（**不是把 tint 调淡**——
淡到 5% 也只有 4.34，同色相淡染这条路到不了 AA），`colorPairs` 5 → **10 对**、
`ERROR 0`，并做阳性对照（塞一对真不达标的 → 门禁当场报 ERROR）证明 0 是真的都过。
`colorPairsReason` 不再手抄"命名推导候选"清单（那是推导器的输出，抄一份就双源分叉）。
`docs/reviews` 9 → 7（再清两轮评审转录稿 2155 行，裁决吸收进报告 §九）。
用户同期裁定两条工作纪律：**小问题核验/优化不必反复确认**；**V6 未提推送就不必强调**
（要推云端得用户自己建 remote，量大了自然会工程化）。

**2026-09-18 设备轮（用户真机实测 + 顺带撞见，V6 commit `d0284f5`）**：
① 用户报「接龙详情页记录卡上沿与 💡 提示按钮贴死」——根因不在这一页，在**间距模型**：
本项目 `Card` 只带 `bottomGap`，**上方间距由它上面的元素给出**，而按钮当时只声明 `top`。
修后实测页面底色像素行 **0px → 54px = 16.00vp**（卡片上沿 y 1058 → 1112）。判据用像素不用观感：
两块同为 `surface` #FCF9F2、页面底 `background` #F5F0E8，"有没有间距"= "两者之间有没有一段
background 行"，不依赖视觉模型。
② **分享卡长链截断**（不是用户报的，是做长图时"顺手点一下 📤"撞见的）：出图 1283×2848px，
而 2848 = 844vp(窗口高) × 3.375 —— **离屏渲染根节点没声明高度就被离屏容器的窗口尺寸夹住**。
链长 64 本应约 7352px，实测只画到第 0–21 行、页脚（App 图标/语录/QR）整块缺失。
修：根 Column 显式 `.height(cardHeight())`；三个常数（行 29.1vp / 头 187.6vp / 尾 128.3vp）
**从修前那张图反推**并能单独自洽验证（预测"第 22 行画一半被切"＝实测"最后可读第 21 行"）。
**教训是"一个组件两条出图路径（页面内滚动 / 离屏快照）只验证了一条"**——页面上 64 行都在、
能滚，分享出图是坏的；**判据覆盖面 ≠ 功能实际入口**。
③ AVD 本轮反复起不来，根因是**主机内存压力**（15.8GB 里只剩 2.4GB；Emulator 起到 ~630MB
RSS 就在 hdc 报 Ready 前死掉），**不是**框架或 V6 缺陷——分享卡的修**尚待设备复测**。

**2026-09-18 晚：接龙波浪修复 + §九 被复测证伪一半（用户关掉 docker/浏览器腾出内存后，模拟器起来了）**

④ **接龙波浪「只摆到卡片一半」**（用户报：从第二行起首字右移，末字靠近卡片右侧后下一行再往左靠，
某行与首行一致即一轮循环；但截图只到卡片一半就往回移）。根因是把原型的动态量压成了常量：
原型 `swing = max(0, containerW - textW - 8px)`，ArkTS 两处都写死 `WAVE_SWING = 72vp`
（注释自称"离屏/页面同参近似"）。**波形一直是对的，错的只是振幅**——记录页可用行程
331.1 − 104 = 227vp，写死的 72 只有它的 31.7%。修法：缩进量不再自己算，改为
`Row(){ Row(){}.layoutWeight(ratio); <成语行>; Row(){}.layoutWeight(1-ratio) }.width('100%')`，
容器宽与字宽交给布局引擎（无魔法数、无测量 API、任意宽度自适应）。设备实测峰值行首字左墨 x
相对容器左缘 **247px(53.3%) → 726px(99.9% 可用行程)**；末字距右缘 522px → 1.5vp
（首字距左缘 0.6vp，对称）；i=14 回落到 i=0 同一位置（124 vs 125px）＝14 行一轮 ✓。
V6 commit `e68d7c1`；框架侧记录 `docs/reviews/deveco26-device-round-2026-09-18.md` §十。
刻意去掉规范里的 `-8px`（原型防溢出余量，交给 layoutWeight 后溢出不可能发生，留着反而破坏对称）。

⑤ **§九 的分享卡高度修法被证伪一半，已更正**（这一条比 ④ 更值得记）。实测
`createFromBuilder` 的**离屏画布高 = min(声明高度, 窗口高)**：
3 行链声明 345vp → 出图 1361px = 345.0vp（生效）；21 行链声明 927vp → 出图 2848px = 843.9vp
（= 窗口高，应 3030px）。即 `.height(cardHeight())` 把"任何链都被夹"缩小成">18 行才被夹"，
**长链截断这个缺陷本身仍在**（21 行卡只画到第 19 行、页脚整块丢失）。
**这正是本轮统摄规则「判据必须与宣称同宽」的新实例**：§九 宣称的判据是"出图高度对不对"，
实际只验了短卡，判据比宣称窄，于是倒向绿灯。候选修法 `BuilderNode` +
`RenderOptions.selfIdealSize`（`api/arkui/BuilderNode.d.ts:117`），但 `get/getWithUniqueId`
文档明写不支持未挂载组件，**必须先在设备上做最小对照**才能定——已登记 BACKLOG **F1**，
不作臆断。`ShareLearningCard` 是同一枚雷（内容目前恰好不足一窗，无余量声明）。
框架 commit `a6f4b3d`。

**2026-09-18 深夜第二轮（用户三条观感缺陷，全部设备实测，V6 `21a1607`）**

用户原话三件事：波浪每行右/左移的距离忽长忽短不工整；左右贴边距离不一致（"最靠近右侧边缘的
那一行...最后一个字距离右边框比第一行第一个字靠左边框要多一点"）；分享图四角黑边（疑原型圆角）。
**三条都判对了**，且根因都不在原型、在 ArkTS 侧：

⑥ **波浪不工整 = 原式是正弦**。`ratio = 0.5 + 0.5·sin(iπ/7 − π/2)` 相邻位移
0.05/0.14/0.20/0.22/0.20/0.14/0.05，**极差 17.3% 行程**（两端慢中间快）。改**等步长三角波**
`ratio(i) = p<=9 ? p/9 : (18−p)/9`（p = i%18），相邻位移恒为 1/9 行程。
记录页实测（量**布局盒** x1，不是墨迹——墨迹有字体侧边距噪声）：
步长 88,88,87,87,88,87,87,88,88px，**极差 1px = 0.4%**（修前 17.3%）；行程 788px = 233.5vp
= 容器 331.3 − 字宽 98.4 ✓。半周期 7→9（一轮 14→18 行）。
**顺带解开一根绳**：`WAVE_HALF_PERIOD` 原先**一变量两用**（既是半周期又是 7 色循环的模），
7→9 会连带改坏配色 —— 色循环现一律取 `DRAGON_COLORS.length`。

⑦ **左右不对称 = `letterSpacing` 在末字之后也留一份**。文本盒比墨迹宽一个 letterSpacing，
峰值行末字距右缘因此比首行首字距左缘多这一份。改用**逐字右外边距、末字不给**
（`margin({ right: last ? 0 : ls })`）。记录页实测 0.9vp / **4.9vp → 1px / 1px**（差 ≈4vp → 0）。
**更值得记的是理由**：`layoutWeight(ratio)` + 文本 + `layoutWeight(1−ratio)` 是**精等分**，
对称是结构性的，不靠测量。原型侧**不能**照抄（`.m` 装 2 字，逐字外边距会破坏 `.m` 内部字距），
改法是 `.dc` 加 `margin-right:-<ls>`。

⑧ **四角黑边 = 圆角在离屏出图里是透明像素**（没有底可合成 → JPEG 黑角）。根节点去掉
`.borderRadius`（保留 `clip(true)`）。三张图 (0,0) 采样：全由 (0,0,0) → 卡头本色
（接龙 (196,58,48) / 学习 (74,124,89)），边缘纯黑像素 0。

⑨ **§九 的 F1（长链截断）本轮收口 = 承认"画不下"并说清楚**。`SnapshotOptions.scale`
明写超屏幕尺寸直接失败、`getWithUniqueId` 明写不支持未挂载组件 → **放大画布这条路被 SDK
文档堵死**（不必再试 BuilderNode）。改 `shownCount()` 由屏幕高反算行数，截断留一行
「……　共 N 条接龙」。22 条链实测：1283×2848 被夹 → 1283×**2790** = 826.7vp（= 声明高）；
头部红渐变下沿 y=65px → **y=205px**（与短图同位）；页脚整块缺失 → 完整；16 行 + 尾注。
**代价明确写出**：长链不再全画（要全画得分片拼接，没做）。
`ShareLearningCard` 也量了：1283×2518 = 746.1vp，余量 97.8vp，**刻意不加 `.height()`**
（内容与数据无关，硬写数只把"居中裁切"换成"按声明高裁切"，一样静默、更难发现）。
新规矩入规范 §4.1.1：**新增分享卡前必须先出一次图量高度，确认 < 843.9vp 且余量 ≥ ~50vp**。

**原型同步改了，且验证用的是"原型自己的输出"**：Edge `--headless --dump-dom` 注入只读探针
读 JS 算出的 `padding-left`（share-dragon 0/23/46/…/205/…，步长 22–23px，极差 1px =
`round(205/9)`；swing 205 = 324−32−(92−5)，与静态兜底逐项相同）。**比在抗锯齿 PNG 上做
像素取证干净得多** —— 本机不能装 Playwright，headless Edge + 探针是可行替代。

⑩ **顺带修掉框架第 3 例同族缺口**：`hdc.dumpLayout` 与修前的 `asyncSnapshot` 一样
**把调用方路径原样透传给 file recv**（铁律①宣称"由本层拼装"）。正斜杠路径 → hdc.exe
当相对路径 → `open path:D:\cwd\D:/…` → 3 次重试全失败 → **静默 null**。`path.resolve()` 归一，
测试 6 → **10** 项（框架 `c75eff0`）。
**同族第 4 例是自伤**：写这份记录时又用了 shell `cat >>`，MSYS2 下把 494 行的文档头覆写掉
（→475 行）—— 该纪律本就在本机陷阱清单里，读过还是踩了。
