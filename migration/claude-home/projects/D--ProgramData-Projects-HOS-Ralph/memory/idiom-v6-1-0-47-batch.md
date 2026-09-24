---
name: idiom-v6-1-0-47-batch
description: Idiom-V6 1.0.47 批次 —— 2in1/平板导航判据按形态收口（债①/②/③）+ 形态增量表 + 两台 2in1 镜像取证
metadata: 
  node_type: memory
  type: project
  originSessionId: 6c8fb2e0-7225-4c96-814a-da75f9398ce1
  modified: 2026-09-21T07:06:43.821Z
---

**1.0.47（2026-09-21）**：把「2in1 左栏」判据从**只判窗口宽度**收紧为**宽度 且 形态**，并补上用户裁定的「形态增量表」机制。

**代码（V6，4 文件 + 1 处证据注）**
- `constants/BreakpointConst.ets`：新增 `resolveLeftRail(breakpoint)` = `breakpoint === XL && deviceInfo.deviceType === '2in1'`（**唯一出口**）；`resolveTabBottomPadding(breakpoint, leftRail)` 第二参数**必传**（漏改即编译错误），且 `LG|XL` 合档——非左栏的 XL 现在拿 112vp 而非旧的 32vp（旧实现按档位推「屏底无栏体」，与左栏判据是同一件事的两次写法 = 债②）。
- `StorageConst.ets` 加 `APP_KEY_LEFT_RAIL`；`Index.ets` 的 `publishBreakpoint` 同时广播；Home/Interactive/Profile 三页 `@StorageProp` 消费，不再自行重推。
- 构建：`hvigorw.bat assembleHap --no-daemon` **BUILD SUCCESSFUL in 42s**；check-engine V6 **0 ERROR / 25 WARN / 18 INFO**，FORM-001~004 全绿。

**债务的原始判据（债①，值得记住的推理）**：官方 `WidthBreakpoint` 只按**窗口**宽度分档（SDK `ets/component/enums.d.ts` 原文 "based on **window** width breakpoints"），故 XL 区分不出「2in1 最大化」与「一台够宽的平板」。旧代码的注释宣称「只按 2in1 判」，代码判的却是窗口宽度——那个结论是从本机设备群（唯一平板 MatePad 11 S 横屏 1120vp，距 XL 差 320vp）**推**出来的，不是断言的。详见 [[form-criterion-vs-size-lesson]]。

**设备轮实测（三台，逐个开启，用户按本机内存要求）**
| 设备 | 镜像桶名 | 系统 | `const.product.devicetype` | 冒烟 |
|------|---------|------|---------------------------|------|
| MateBook Pro | 2in1 | 6.1.0(23) | **`2in1`** | 12 过/0 败/1 跳过（窗口 2004px < 2738 前提） |
| Huawei MateBook Fold | 2in1_foldable | 6.1.1(24) | **`2in1`** | 同上（窗口 1921px） |
| MatePad 11 S | tablet | 6.1.0(23) | `tablet` | 答题 spec **21/21**（含新增 `onlyIfForm=tablet` 底栏锚） |

- **两台 2in1 镜像都报 `2in1`** ⇒ 镜像桶名（`2in1_foldable`）不是 `deviceTypes` 值，`resolveLeftRail` 的枚举**无需扩充**；`BreakpointConst.ets` 里那句「待设备取证」已就地结案。
- **XL 左栏锚仍是 SKIP**（窗口宽度不可编程：本机无 `wm`、`aa help` 无窗口模式参数）——这不是缺陷，是前提未满足；要跑成真判定需人工最大化窗口后重跑。
- **新装后首启 >30s 会打假 FAIL**：MateBook Fold 第一次跑冒烟时 `launch` 30s 超时（`pidof` 无进程）、第二次即过；根因是首启要重灌 31k 行数据（同 [[idiom-v6-data-enrichment-pipeline]]）。已把 `idiom-smoke-2in1.json` 的 `launch` 加 `readyMs: 90000`。
- 冒烟里 `waitIdle` 在 launch 失败后仍报 OK（无判据步骤），排查时不要被它误导。

**框架侧（同一批）**：FORM-004「形态增量表」规则 + `onlyIfForm/onlyIfFormIn` 形态前提门；机制与用户裁定见 [[form-increment-table-mechanism]]，判据纪律见 [[form-criterion-vs-size-lesson]]。

**发布**：V6 `AppScope/app.json5` 1.0.46→**1.0.47**（versionCode 1000047）；框架提交见 git log。
