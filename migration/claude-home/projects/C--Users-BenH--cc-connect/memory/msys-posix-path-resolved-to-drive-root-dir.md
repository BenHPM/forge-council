---
name: msys-posix-path-resolved-to-drive-root-dir
description: "Node/原生程序在 cwd=盘根 时把 POSIX 风格 /d/... 解析成 D:\\d\\...（凭空造出一棵 D:\\d 树），且上游 check-engine 会「扫 0 个文件 = PASS」假通过"
metadata: 
  node_type: memory
  type: reference
  originSessionId: 8e078fe7-5278-4220-8736-819b5dfd7419
  modified: 2026-09-23T08:15:50.406Z
---

# `/d/...` 路径双跳：cwd 在盘根时被解析成 `D:\d\...`（2026-09-21 实锤）

`D:\d\ProgramData\Projects\HOS-Ralph\.ralph\artifacts\v6-widened-report\check-engine.json`
（1 个文件、475 B、整棵 `D:\d` 只有 1.0 K）就是这条链的残留物，2026-09-21 11:46 生成。

## 机制

Win32 下 Node 的 `path.resolve()` **不认 `/d` 是盘符**：前导 `/` 被当成「**当前盘根**」，
紧跟的 `d` 就成了一个**字面目录名**。实测（cwd = `D:\`）：

```
path.resolve('/d/ProgramData/Projects/Idiom-V6')  →  D:\d\ProgramData\Projects\Idiom-V6
```

于是任何「拿 git-bash 风格路径喂 Windows 原生程序、而它的 cwd 恰好在某个盘根」的组合，
都会**静默**在盘根造出一棵镜像树 —— 目录创建成功、程序退出 0，只有盘根多出来的东西能作证。

## 附带的假 PASS（比多一个目录贵得多）

那份 `check-engine.json` 自己写着：

```json
"projectPath": "D:\\d\\ProgramData\\Projects\\Idiom-V6",
"status": "PASS", "ok": true, "exitCode": 0,
"summary": { "filesScanned": 0, "checksRun": 8, "totalIssues": 0 }
```

—— 对一个**并不存在**的项目路径「成功」跑了 8 项检查、扫了 **0 个文件**、判定 **PASS**。
真正的 Idiom-V6 一个文件都没被看过。这与 skill.md 陷阱 #4/#8 同族：
**判据比它宣称的窄，却照样给出确定性结论**；`status` 字段在这里毫无信息量，
唯一能拆穿它的是 `filesScanned: 0`。

（注：这份产物落在 `HOS-Ralph` 目录下，`projectPath` 却是 `Idiom-V6` —— 写入端与受检端
两条路径各自被跳了一次，也说明发起方是在 HOS-Ralph 的 harness 里对 Idiom-V6 跑校验。）

## 怎么办

- 跨 shell 传路径给原生程序/Node：**别用 `/d/...`**，写 `D:\...` 或 `D:/...`。
- 怀疑「路径参数没生效但没报错」时，**别只看 status/exitCode**：找计数字段
  （`filesScanned` / scanned / matched），0 就是证据。
- 与 [[msys64-cmd-openwith-popup]]、[[bash-tool-append-truncates]] 同属「MSYS↔原生边界」家族；
  HOS-Ralph 的 `skills/hvigor-build/skill.md` 已记 hdc 参数改写与反斜杠折叠两族，**本族尚未入册**。
