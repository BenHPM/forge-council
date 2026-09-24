---
name: machine-runtime-version-policy
description: 本机运行时选型已定：Node 24 LTS（不是 25 Current）+ Python 3.11（不是 3.13 默认），基础设施统一放 D:\Infra；本机现有 Node 3 套 / Python 5 套
metadata: 
  node_type: memory
  type: project
  originSessionId: 8e078fe7-5278-4220-8736-819b5dfd7419
  modified: 2026-09-23T08:45:10.131Z
---

# 本机运行时版本策略（2026-09-23 定，用户确认）

**推荐任何新装/新机器时用：Node 24 LTS + Python 3.11，基础设施根放 `D:\Infra`。**
不是「装最新」——理由与完整论证写在 cc-connect 仓库 README §0.2 与 v2.14 差异清单里，
这里只留结论和本机现状，避免在其他项目里给出反向建议。

## 本机现状（实测，供对照）

| 运行时 | 装了几套 | 实际生效的 |
|---|---|---|
| Node | **3 套**：fnm（v20.20.2 LTS，闲置）/ nvm-windows（**0 个版本**，死重）/ 独立安装在 `D:\Program Files (x86)\nodejs` | **v25.2.1（Current，非 LTS）** |
| Python | **5 套**：系统 3.13（默认）/ 3.11（Quant venv 基点）/ TraeCN 内嵌 3.10 / uv 托管 3.12+3.11 | `python` 命令 = **3.13**，但项目实际跑 **3.11** |

- 全局 npm 有 `pnpm@11.18.0`、`yarn@1.22.22`、`svgexport@0.4.2`（2018 年老包，如报错先怀疑它）。
- `C:` 200 G 只剩 **23 G**；`D:` 1.7 T 剩 1.3 T —— 基础设施一律放 D。
- 代价可量：同一套量化栈装了两遍（系统 Python site-packages 2.6 G + `Quant\.venv` 1.9 G），
  pip cache 634 M 落在 C 盘。

## 两条硬事实（别忘）

1. **`Quant\.venv\pyvenv.cfg` 的 `home =` 是绝对路径**（`...\Python311`）——
   「Python 装哪个盘」被 venv 钉死，换位置 = 现有 venv 全部失效要重建。一次性决定。
2. **`cc-connect\scripts\auto-update.ps1` 支持 `CC_CONNECT_NODE_DIR` 覆盖**（v2.14 起），
   Node 装在非标准位置时设它即可；脚本找不到 node/npm 会记 `ERROR` 而不再静默。

## 尚未执行（等用户点头）

本机整治（删 nvm-windows、卸独立 Node 25、统一到 fnm、把 cache 挪出 C 盘）**尚未做**——
用户当时只确认「写进文档」，没确认动运行时。

关联 [[msys-posix-path-resolved-to-drive-root-dir]]、[[write-tool-no-bom-ps1-trap]]
