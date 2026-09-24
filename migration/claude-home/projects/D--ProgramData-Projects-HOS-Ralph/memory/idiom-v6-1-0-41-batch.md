---
name: idiom-v6-1-0-41-batch
description: 1.0.41 批次收口（dbadadb）——方型图标替换（App+开屏，根治黑角）、学习设置夜间模式开关+跟随系统、原型/文档同步；含设备实测数值
metadata: 
  node_type: memory
  type: project
  originSessionId: 6621f257-f6cd-44e6-9d14-aaf569a241e9
  modified: 2026-09-18T09:51:19.393Z
---

1.0.41 批次（2026-09-18，commit dbadadb，Idiom-V6 master，**本地未推**）：

**图标**（用户报"圆角透明"）——根因不是源图是方块，而是**打包用的 foreground.png 四角有纯黑不透明像素**（12,122 px，`rgba(0,0,0,255)`），被启动器 squircle 遮罩外切后残留即黑角。改法：background = 512² 满幅方形底图（透明像素 0），foreground = 512² **全透明**画布（0 黑像素），startIcon（开屏）保持 144² 原占地、内容换新（黑像素 891 → 0）。原始母版放 `docs/assets/icons/source/`（`checkResourceSync` 有 `if (!fs.statSync(srcPath).isFile()) continue;`，**子目录对 RES-002 不可见**，所以母版放子目录既不删用户文件也不破规则）；`docs/assets/icons/{background,foreground,startIcon}.png` 与 `base/media/` 逐字节同源。

**夜间模式**：`🌙 夜间模式` 主开关 + 无图标 `跟随系统` 子行；跟随系统开时主开关 `enabled=false` 且置灰（`isOn` 反映 appIsDark），关掉跟随系统才可手动切。StorageConst 加 `settings_dark_mode` / `settings_follow_system` / `appIsDark`；EntryAbility `onCreate` 应用配色并广播、`onConfigurationUpdate` 重新应用并广播。**设计（主开关+子开关、跟随系统时置灰）是我自己定的，没问用户。**

**设备实测（Mate 80 RS AVD）**：桌面图标框 [91,276][287,472] 纯黑像素 0、vision 确认无黑角；夜间模式页面均值亮度 **237.4 → 31.8**、背景 `#f5f1e8 → #101727`，冷启动后仍深色（40.6）；跟随系统开→主开关 enabled=false、关→true（dump 实证）。版本 1.0.39 → 1.0.41（1.0.40 的提交漏了 bump）。check-engine ERROR 0 / WARN 25 → 23 / RES-002 2 → 0。

**接龙实跑**：老骥伏枥 与 尽其所长 各自动接满 24 步（`已接 N` 逐步校验 1..24 全 OK），分享图存进模拟器相册；分享卡尾注实测存在——全屏读到「共 24 条接龙」（卡片截断分支 = 16 行 + 尾注，与 [[idiom-v6-loop-status]] 记的 826.6vp/16 行预算吻合；App 计数不含起点成语）。接龙记录行左缘步进 ≈87px（25.7vp）均匀 ±5%。

**遗留**：相册全屏查看器 `uitest uiInput click` 打开不稳定（本轮 6 次尝试仅 1 次成功，与冷启动后 settle 时长有关）；学习记录分享卡的 App 内预览图仍在。

详见 [[regression-tour-instrument-gaps]] 坑 #18（ArkUI TextInput 点空白不收起键盘）。
