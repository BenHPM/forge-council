---
name: deveco-build-environment
description: 本机 DevEco Studio 构建环境事实——IDE 已安装、hvigor 版本、sibling 工程证据
metadata: 
  node_type: memory
  type: project
  originSessionId: 7caf05d3-71b6-4c74-a1ab-12b1f7b14f09
  modified: 2026-08-21T12:17:10.868Z
---

本机（SurfacePro，Windows）DevEco Studio **已安装**于 `D:\ProgramData\Huawei\DevEco Studio`（`where.exe devecocli` / `where.exe ohpm` 可命中其 tools 目录，devecocli 在 npm 全局 PATH 上）。其 `tools\hvigor\` 目录包含 `bin/hvigor/hvigor-ohos-plugin`，hvigor 核心与 ohos 插件随 IDE 内置，**无需**在项目 oh-package.json5 写 devDependencies 版本。

**How to apply:** 项目构建链 = 项目根 `hvigorw.bat`（委托 `D:\ProgramData\Huawei\DevEco Studio\tools\hvigor\bin\hvigorw.bat`）+ `hvigor/hvigor-config.json5`（`modelVersion: "6.1.1"`，实测值来自本机 sibling 工程 Idiom-V5 的 `.hvigor/outputs/build-logs/build.log`，与 SDK 6.1.0(23) 兼容）。bash 版 `hvigorw` 有 DEVECO_SDK_HOME 路径含空格 bug，必须用 `.bat`。若 DevEco 路径变更，同步改 `hvigorw.bat` 的 HVIGORW_HOME。

**Why:** 此前 12 轮迭代误判"构建链缺失、需用户从 DevEco Studio 生成工程"，实际 IDE 已装且可通过委托 wrapper 补齐——参考 [[ralph-compile-guard]] 与 lessons-learned.md 中该 PITFALL 的修正版。

**Sibling projects:** 本机另有 `D:\ProgramData\Projects\Idiom-App`、`Idiom-V4`、`Idiom-V5`（早背成语），均为可用作版本/模式参考的同 SDK 工程。
