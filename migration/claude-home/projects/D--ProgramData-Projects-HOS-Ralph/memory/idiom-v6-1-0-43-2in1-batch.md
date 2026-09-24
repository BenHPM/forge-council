---
name: idiom-v6-1-0-43-2in1-batch
description: Idiom-V6 1.0.43 批次——2in1(二合一电脑) XL 档适配已落地并实测；附手表/车机多端结论的硬证据（HDS 手表不可用、车机无模拟器镜像）
metadata: 
  node_type: memory
  type: project
  originSessionId: 6621f257-f6cd-44e6-9d14-aaf569a241e9
  modified: 2026-09-19T06:02:54.770Z
---

2026-09-19 完成 Idiom-V6 的 **2in1 兼容**（本地 commit `37ed361`，仓库无 remote 未推；versionCode 1000042 → 1000043）。

**2in1 落地要点（改前 → 改后，2in1 AVD 3120×2080px / density 1.901）**
- 断点判据：`mediaquery (min-width)` 在 2in1 下**不反映窗口宽度**（窗口 1641vp 时 `(min-width:600vp)` 不命中，档位停 SM）→ 换 `UIContext.getWindowWidthBreakpoint()` + `window.on('windowSizeChange')`
- 左栏四项 y=395/491/587/683vp（96vp 等距；改前竖栏均匀铺满 1028vp，间距 248vp）
- 首页拼音行 1582 → 1060vp、子页正文行 1562 → 1041vp（限宽挂在 Navigation 节点上，一处覆盖 15 个子页）
- LG 档逐像素未变（tab 文本坐标不变、底部浮栏 56vp 不变）→ 手机/平板零风险
- HdsTabs **没有 bar-alignment 属性**，竖向栏体只能居中；`barMode(Scrollable)` 求顶对齐会把栏体压成单页只剩 1 项可见（已回退，勿再试）

**多端结论的硬证据（比上一次评估更硬，别再重新推演）**
- 模拟器镜像目录 70 个：2in1 7 / phone 13 / foldable 11 / triplefold 7 / widefold 7 / tablet 11 / wearable 5 / tv 2 / wearablekid 2 —— **没有任何 car 镜像**，车机在本机无法做可重复验证
- 手表两类：`wearable` 5 镜像（API 20/21/23/24/26）、`wearablekid` 2 镜像（23/24）；**`wearablekid` 不是合法 deviceTypes 值**（构建报 `00303038 Schema validate failed … deviceTypes[4]`），一个 `"wearable"` 声明覆盖两类
- **手表缺 `UIDesign.HDSComponent.Core` 等 3/4 UIDesignKit** → HdsTabs 壳在手表上不可用；好在全仓 HDS 只在 `pages/Index.ets` 一处 import → "换壳"可控。手表另缺 TTS/ASR(2/2)、AppGallery(5/7)、NotificationSettings；**保住 RDB+preferences、ArkUI 全量、振动、路由**
- 车机缺 146 项（含手机 TTS + 振动）；官方主线是手机投屏（超级桌面/HiCar），呈现形态 = 大屏+指针 = 2in1 刚做完的那套
- 每日成语切片：DailyIdiomCard 201 行 + DailyIdiomService 306 行（依赖 9 个服务，含无 TTS 可用的 SpeechService）；rawfile 库 15,790,080 B 可瘦身到 6,963,200 B（31,240 条全保留）

完整证据见 HOS-Ralph `.ralph/artifacts/multidevice-assessment-2026-09-19.md` 与 `syscap-device-diff.txt`。
相关：[[idiom-v6-1-0-41-batch]]、[[hds-tabs-floating-bar-official-recipe]]、[[summary-specificity-requirement]]
