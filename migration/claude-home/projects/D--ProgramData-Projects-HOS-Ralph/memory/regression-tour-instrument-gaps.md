---
name: regression-tour-instrument-gaps
description: 发布回归走查的仪器坑 #1-14——dump 失真/hdc 陷阱/视觉误报/AVD 崩溃/hilog 尾差分失效/锁屏骗判定/dump 空壳/跨形态坐标
metadata: 
  node_type: memory
  type: project
  originSessionId: 74052338-965a-4fa4-b078-64602b361ccf
  modified: 2026-09-15T09:09:01.181Z
---

**2026-09-13/14 早背成语 1.0.34 发布回归（19 页走查）实测仪器坑**：

1. **dumpLayout 对 Navigation 覆盖栈失真**：被盖住的页面（NavDestination 下层 Tab 页/下层栈页）文本照样上报且 `visible:"true"`——不能用它判断"当前在哪个页面/按钮属于谁"。页面真伪唯一可靠信号 = `hilog -x | grep AceNavigation` 的 onWillAppear/onShown 生命周期；找栈顶元素用 dump **尾部**（Navigation 在 HdsTabs 之后、新页在后）。
2. **hdc file recv 本地路径里不能用 shell 变量**：Bash 工具复合命令里函数参数 `$1`/`$n` 被外层吞掉，19 张截图全部覆写进一个字面文件 `reg$1.jpeg`。recv 本地路径必须**全字面反斜杠盘符**（正斜杠也失败，见 [[hdc-gitbash-path-traps]]）。
3. **视觉审查宽屏误报模式**：2800px 平板上"左标签右数值"行布局（得分+Blank+🏆分数）被模型报成"标签无数值"（×4 复现）；"未作答可跳过"设计语义被报成"按钮未置灰"。**视觉结论必须与源码/dump 对拍后才定性**。
4. **AVD 会话中途崩溃 1 次**：emulator-manager（2c8027a 修复后）`--action start --name "MatePad 11 S"` 重启成功。空栈按 Back 会最小化应用（T066 语义），回归脚本禁在根态多发 Back。
5. **rawfile 数据修复后重装不清 preferences 缓存**（1.0.35 实证）：每日一语按日期键缓存于 prefs，`install -r` 后仍命中脏缓存，视觉验证与磁盘干净数据"矛盾"——必须 `bm clean -n <bundle> -d` 清数据再验。
6. **浮动栏遮挡类缺陷必须滚到底判定**：滚动顶部截图里内容与浮动 Tab 栏交叠是正常中间态，视觉模型连报两次"未修复"皆因此；先 `uitest uiInput swipe` 滚底再截图。

**Why:** 本轮走查 60% 的返工时间花在这四个坑上；都已在报告 docs/reviews/release-regression-2026-09-13.md 过程发现节留档，框架 ui-tour/ui-introspect 提案（P0）直接消灭它们。

**How to apply:** 回归/自动化走查：页面判断走 hilog、recv 用字面反斜杠路径、视觉结论先对拍再定性、AVD 挂了用 emulator-manager 重启。**#1-#8 全部已代码化进 `tools/ui-tour/`**（2026-09-14 P0 迭代）——新回归直接写 spec，不再手搓 hdc 命令；常驻看护用 `tools/watchdog/`（P2-2）。

**多形态验证实况（2026-09-14，ui-tour 双 AVD 串行）**：平板 LG（1278vp）与手机 SM（~391vp）各 17/17 过；SM 80vp / LG 112vp 避让、SM 2 列网格、引文净数据三断点均视觉+机械双确认。坑 #9：**跨设备 spec 禁用硬编码坐标**——用 tapText（配 expectText 防首击）+ spec 内 swipe 参数；坑 #10：**bm clean 对运行中进程无效**（install -r 不杀进程，clean 后 1s 内 force-stop+start 有恢复旧 tab 的竞态）——确定性路径 = 先 force-stop 再 clean 再 start 带 settle。

**1.0.36 点击穿透回归实锤坑 #11-#14（2026-09-14，全部已代码化进 ui-tour，commit b9e7a2e）**：
11. **hilog 文本尾差分在环形缓冲下必然失效**：`indexOf(prevTail)` 要求整段上次 dump 在新 dump 中完整出现，系统日志持续写入使头部随时转动 → idx=-1 回退**全量文本**——waitPage 从来没过滤过任何东西（正向匹配对旧事件不敏感所以一直没暴露），waitPage(none) 负断言被启动以来的合法导航事件污染假失败。修法 = **时间戳下限过滤**（hilog 行首 `MM-DD HH:MM:SS.mmm` 写入即定，免疫头转动/行延迟可见；floor 取缓冲区最后一行 ts = 设备时域"现在"），`hilogMark` 步显式推进 floor，hilogDelta 已退役。
12. **挂机 AVD 空闲自动锁屏骗过启动判定**：平板 AVD idle 后锁屏，`aa start` 报 10106102"开发者模式无法自动解锁"**但 hdc shell 退出码为 0**——旧 launch 的 ok 判定被骗；dump 落锁屏时钟/dock/最近任务（"最近无运行应用"栈顶即最近任务页）。修法 = `power-shell wakeup` + 底部上滑解锁（实弹 #26 配方泛化 `wakeScreen`，分辨率自适应）+ **pidof 就绪轮询**（aa start 报成功 ≠ 进程就绪）。
13. **dump 瞬态截断/空壳**：app 冷启动、转场、滚动进行中 uitest dumpLayout 可返回半截 JSON 或合法 JSON 但零节点空壳（平板 8 步连环失败实锤；空壳 root 仍有 bounds，单查 `"bounds"` 不够时叠加非空判断）。修法 = dumpLayout 逐次 JSON 合法性 + 非空壳校验，坏则 800ms 重试 ×3；runner 步骤包 try-catch（异常转 FAIL 不崩）。
14. **跨形态绝对坐标落系统手势区**：手机 spec swipe y=1800 在 1840 高横屏平板 = 底部手势条 → 触发系统导航手势 app 退后台，后续 dump 全空壳且 scrollToBottom 被"空签名稳定"骗过。修法 = scrollToBottom swipe 按设备分辨率比例生成（w/2, 65%→30% 高度）；tap 类一律 tapText。

**1.0.37 补坑 #15（2026-09-15）**：**拿错形态 spec = 整齐可复现的假产品 bug**——平板坐标 spec（idiom-smoke.json，3 个绝对坐标 tap）跑手机 AVD，6 步失败且"栈顶文本只剩状态栏时钟+电量"，签名稳定极像锁屏/崩溃/仪器劣化，实际只是 tap 落屏幕中部无所指。先核对 spec/device 矩阵（`examples/idiom-smoke.json`=平板坐标、`idiom-smoke-phone.json`=形态自适应 tapText、fallthrough/interactions 通用）再排查产品；coordTaps=0 的 spec 双端通用。
另：多设备并行（手机 5555 在线时拉平板）平板拿 5557——`--device`/`--outDir` CLI 覆盖防打错靶/覆写证据。

**1.0.38 补坑 #16（2026-09-15）**：**文本 dump 无法区分锁屏与桌面挂件页**——手机 AVD 桌面第三页的时钟挂件+应用图标在 dump 文本层与锁屏签名几乎同构（时钟 12,:,26 + 电量 100 + 应用名），凭"无服务"/日期缺席误判了两轮（明明已解锁却以为还在锁屏、漏发解锁 swipe）。定性必须 vision 看图或 pidof+aa start 实测，别单靠 dump 文本签名。同理 install -r 杀旧进程后 `aa start` 会假成功（进程其实没起），pidof 轮询才是真判定（坑 #12 配方复用）。

**1.0.39 补坑 #17（2026-09-15，09-15 晚修正）**：~~AVD reminder 配额记账损坏~~ → **真根因：debug/hdc 安装的应用系统侧提醒配额 = 0**（详见 [[harmonyos-debug-install-reminder-quota]]）——当时判"AVD 设备侧问题、真机为准"是错的，真机 debug 安装同样复现（count = 0 / limit[0]，ALARM/TIMER 全被拒，卸载重装不恢复，bm dump 对照市场应用 release/appgallery 实锤）。教训：**"配额 0" 这种反常值应先怀疑安装形态（appProvisionType/appDistributionType/installSource）而不是设备故障**——bm dump 一条命令就能证伪"设备坏了"假说。同轮：**vision 坐标/分辨率会漂**——按钮 y 偏 ~57px 差点没点到、截图分辨率报错（2800x1840 报成 2560x1600）导致错误缩放把对坐标改错；交互坐标以 dumpLayout bounds 为准（系统弹窗可 dump，1.0.40 补：uitest dumpLayout 新版输出为 **JSON**（attributes.text/bounds），grep XML 属性会静默全空，须 json.load 遍历），vision 只用于定性。另 emulator-manager 启动假报 ready（真机 AVD 未起报 OK）+ 平板 display 黑屏自愈（重启后 30s 内截图全黑，属启动未稳），黑屏先等再判死。**AVD 定时器类 API 慢**：publishReminder 拒绝（1700002）耗时 ~10s 才回调——验证 toast 等异步 UI 反馈必须设备侧 sleep 延迟截图（`click; sleep 11; snapshot_display` 单 shell 串），主控侧即时截图必早于反馈。

**1.0.41 补坑 #18（2026-09-18）**：**ArkUI TextInput 不因点空白而失焦 → 输入页截图永远带软键盘**。接龙页跑完 24 步后，点页面空白区（记录区/标题）都不能收起 IME（连续两轮截图全是键盘占下半屏），keyBack 也不可靠（可能被 IME 吞、也可能直接退栈）。因此**不能用亮度/像素启发式判断键盘是否在**——鸿蒙 IME 是浅色主题，键盘区均值 229.7 与页面 240.8 几乎同量级，我的"底部偏暗=键盘"判据完全失效；正确判据是**结构化特征**（键盘行是等宽按键网格，ASCII 像素图里呈现整排均匀小块）或干脆**别用输入页截图当证据**。实测**确认后输入框虽自动清空（dump 显示 text:""）但键盘仍在**，所以"跑完链再截图"并不等于无键盘。可靠办法两条：①按键盘上沿裁切取证据区（本轮 y1150~1810 的原生分辨率裁切即可读全 5 行记录，清晰可用）；②拿 App 自己保存到相册的分享图/分享预览当证据。