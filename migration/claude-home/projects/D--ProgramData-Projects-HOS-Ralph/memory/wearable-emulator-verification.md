---
name: wearable-emulator-verification
description: 手表模拟器 watch23 其实能截图、能注入点击、能 dumpLayout——2026-09-19 推翻了旧的「不合成第三方窗口」结论；圆屏几何判据与倒推值照旧有效
metadata: 
  node_type: memory
  type: project
  originSessionId: 6621f257-f6cd-44e6-9d14-aaf569a241e9
  modified: 2026-09-19T10:23:59.236Z
---

**手表模拟器（watch23 / 127.0.0.1:5555 / HarmonyOS 6.1.0.115 wearable / 466×466px、density 2 = 233×233vp
圆屏）的三条取证通道全部可用**（2026-09-19 复测，**推翻同日前一版的结论**）：

| 通道 | 状态 | 说明 |
|---|---|---|
| `snapshot_display -f /data/local/tmp/x.jpeg` | ✅ 可用 | 应用窗口正常出图（修复 `.hideNavBar(true)` 后首次；文件 12–22KB、均值 ≈ #F2ECE4） |
| `uitest uiInput click X Y` | ✅ 可用 | 点击页面按钮能导航（首页「练习」「猜谜」「‹」「下一题」全实测走通） |
| `uitest dumpLayout -p … -i` | ✅ 可用 | 节点树完整（本次全程用 `-i`；旧记录的「默认 `-m true` 只回 3 个空节点」很可能同源于页面没渲染，未复核） |

⚠️ **旧结论「watch23 不合成第三方应用窗口：截图全黑、输入打不进」是误判**（黑屏的真因是
`WatchHome` 的 `.hideNavBar(true)` 把首页整个藏了，见 [[arkts-navigation-hide-navbar-swallows-root]]）。
**不要再据旧结论绕道**——不用改临时入口页、不用写「按 bounds 重绘」的替代图，直接截图就行。
截图命令与文件回传与手机/平板同款（`hdc file recv` 的本地路径必须**反斜杠 Windows 绝对路径**）。

**圆屏几何判据（照旧有效）**：466×466px / density 2 = 233×233vp，圆心 (116.5,116.5)vp、r=116.5vp；
判据 = 每个**绘制**节点的外接矩形四角都在圆内（绘制 = 有文字/图片，或 backgroundColor 不是 `#00000000`）。
内容宽 161vp（左右留白 36vp）⇒ 容许高 168.4vp；实测取 **164vp** 定高，四角 229.8px
（余 3.2px，圆角形状实际余量约 7.9px）。判据脚本 `.ralph/artifacts/round-safety.js`
（用法 `node round-safety.js <dump.json>`）。修复后复测五态全 OK：
首页 11 / 每日练习答题 27 / 每日练习判定 18 / 猜谜答题 19 / 猜谜判定 19 个绘制节点。

**真截图拼图**：`.ralph/artifacts/watch-shots.js` → `watch-shots.png`（6 态圆屏裁切并排，
给用户看效果用；与 `round-safety-figure.js` 的「按 bounds 重绘」互补）。

相关：[[idiom-v6-1-0-45-tier2-watch-batch]]、[[arkts-layoutweight-definite-parent]]
