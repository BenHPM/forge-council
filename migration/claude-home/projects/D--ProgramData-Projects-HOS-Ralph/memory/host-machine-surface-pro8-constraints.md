---
name: host-machine-surface-pro8-constraints
description: 本机硬件画像（Surface Pro 8 / i5-1135G7 U 系列 / 15.82GB）——官方模拟器要求明写不推荐 U 系列且内存低于其 16GB 下限，这是「一次只能开一台 AVD」的根因；换机已裁定：MateBook X Pro 2024 + 自装 Win11 专业版 25H2 官方原版（否掉 LTSC 与一切精简版）
metadata: 
  node_type: memory
  type: project
  originSessionId: 6c8fb2e0-7225-4c96-814a-da75f9398ce1
  modified: 2026-09-23T07:42:42.501Z
---

开发机 = **Microsoft Surface Pro 8**（2026-09-21 实测）：

| 项 | 实测值 | 官方要求对照 |
|---|---|---|
| OS | Windows 11 专业版 **22H2 / 22621.4317**（`Caption` 报 11，注册表 `ProductName` 仍写 "Windows 10 Pro"——Win11 已知遗留，两者不矛盾） | DevEco Studio: Win10/Win11 64 位 ✓；DevEco Code: Win11 **22H2 及以上** ✓（恰好踩线） |
| CPU | **i5-1135G7**，4C/8T，2.40GHz = **U 系列** | 官方模拟器要求页原文：**「由于性能不足，不推荐使用 Intel® Core™ N 系列和 U 系列处理器」** ← 直接命中 |
| RAM | **15.82GB**（8×2GB LPDDR4x 4267，板载焊死不可扩展） | 模拟器**最低 16GB** / 推荐 32GB ← **低于下限** |
| GPU | Intel Iris Xe（满足 OpenGL 4.1）+ 另挂 3 个远程桌面虚拟显示适配器（Todesk / GameViewer / Sharing Monitor） | — |
| 虚拟化 | Hyper-V 已启用（vmms/hvhost/vmcompute 均 Running） | 模拟器可跑 ✓（不在虚拟机内） |
| 磁盘 | D: 空闲 1236GB | 要求 100GB ✓ |

**Why:** 这两条硬件短板是本会话反复出现的症状的**根因**，不是偶发故障：巡检时可用内存只剩
2.42GB、三台 AVD 一次只能开一台（Mate 80 RS / MatePad 11 S / MateBook Pro 逐个开）、
`verify-all` 的 4608MB 内存预检被顶穿。把这些当"设备故障"排查过一次就浪费一轮。

**How to apply:**
- **别再把"AVD 起不来/慢/被杀"当设备或工具链问题**——先看主机可用内存；换形态取证时
  **逐个启停**，不要并发。
- **升级 Windows 只解决安全更新与驱动面，不会改善并发能力**（CPU 与内存都焊死）；
  要改善只能换机。2026-09-21 查得 22H2 已 **停更 712 天**（2024-10-09 到期，官方最终补丁
  `22621.6060` 而本机停在 `22621.4317`），在支持版本中 24H2 只到 **2026-10-13** /
  **25H2 到 2027-10-12** / 26H1 到 2028-03-14 ⇒ 升级目标是 **25H2**，不要停在 24H2。
- **换机已裁定（2026-09-21 定机 / 2026-09-22 定系统）**：华为 MateBook X Pro 2024
  （Ultra 7 / 32GB / 1TB）+ 自装 **Win11 专业版 25H2 官方原版**（build 26200）。
  **曾考虑并否掉 IoT Enterprise LTSC 2024**（build 26100，安全补丁到 2034-10-10，支持窗口最长）：
  理由是它**冻结在 24H2 基线**、且笔记本 OEM 生态（触控板/指纹/Fn/电源策略）只在消费版上证过、
  激活需批量授权；**若将来是台式机/驻场机，结论会反过来**。**明确不用任何"纯净简化版"**——
  精简掉的 Hyper-V/WebView2/VC++ 正好是模拟器与工具链的硬前提。
  ⚠️ 一条未决：华为整机**出厂预装**是家庭版还是专业版没核实到（※家庭版装 Pro 不会自动激活，
  需单独 Pro 许可）。换机全程清单 = HOS-Ralph 的
  `docs/new-machine-migration-and-verification-2026-09-21.md`，体检命令 =
  `node tools/shared/env-preflight.js`（**硬编码 DevEco 路径实为 7 处**，不是文档原写的 4 处；
  已加"清单 == 仓库实际集合"的守卫测试）。**两个仓库现在都是私有远端、新机都能 clone**：
  HOS-Ralph `BenHPM/HOS-Ralph`；**Idiom-V6 于 2026-09-22 建私库并首推 `99a0283`**
  （原先无远端、只能手工拷）。V6 新机的两条注意：签名要重做（仓库里那份是 `"signingConfigs": []`，
  本机签名被 `skip-worktree` 挡在库外）；clone 后**标记不跟着来**，配了自动签名要重打
  `git update-index --skip-worktree build-profile.json5`。见 [[git-ignores-skip-worktree-files]]。
  **拷贝迁移能省 ≈ 29 GB**（Studio 展开 12 + 镜像 15.89 + IDE 配置/索引 6.5 中的可复用部分）但要看清两类：
  自包含目录能拷，**环境变量 `DEVECO_SDK_HOME` 与 PATH 里的 DevEco 条目（本机 8 条）是安装过程写注册表的、拷不走**；
  于是有两条路线——"全拷+手建环境变量"（风险：注册表面缺失后 Studio/devecocli 是否照常**未实测**）
  与"照常装 Studio 到同一路径 + 覆盖 sdk/镜像/配置"（推荐）。**硬前提两条：盘符仍为 `D:`、用户名仍为 `BenH`**，
  判据 = `node tools/shared/env-preflight.js --sizes` 的 ⑤ 段六行与旧机基线对比。分账与体积见迁移清单 §3.1。
  **另有一条本机手动配置（安装器不写）：`HVIGOR_USER_HOME = D:\hvigor_cache`（用户作用域，0.07 GB）**
  ——有意把 hvigor 构建缓存挪出 C 盘；不设只回默认 `~/.hvigor`（构建照常，故不算故障），
  但**设成相对路径或指向文件会被 hvigor 静默回退默认**（分支语义见 hvigorw.js 的
  `getHvigorUserHomeCacheDir()`，条款写进迁移清单 §3.1.2.1）。
- **未决假设（不是结论）**：三个远程桌面虚拟显示适配器可能截走渲染——与 [[regression-tour-instrument-gaps]]
  里 L035「三台 AVD 的 ArkWeb 都不渲染任何网页」可能同源。**换机正是把这两个变量分开的唯一机会**：
  清单里写了三选一判据映射（跑「我的 → 意见反馈」站住 45s + 同机浏览器开 baidu.com）。

相关：[[emulator-automation]]、[[idiom-v6-data-enrichment-pipeline]]（首启重灌 31k 行的慢也叠在这台机器上）
