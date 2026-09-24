---
name: hdc-gitbash-path-traps
description: hdc 在 Git Bash 下的三重路径陷阱与临时产物落点——四坑已迁入框架 skill，本文仅作指针
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 74052338-965a-4fa4-b078-64602b361ccf
  modified: 2026-09-17T04:03:21.130Z
---

**唯一事实源已迁入框架仓库**（2026-09-17，防双源漂移）：

`<框架根>/skills/hvigor-build/skill.md` → 节「本机 shell 陷阱」第 2 条
（`hdc` 在 Git Bash 下：设备路径改写 / 必须 `export` 而行内前缀无效 / 本地目标须反斜杠盘符 /
临时产物落 `.ralph\artifacts\` 不落盘根）。

⚠️ 迁移时修掉了一处**错误副本**：skill 曾写「或该条命令前置，仅对 hdc 生效」——
行内 `MSYS_NO_PATHCONV=1 hdc ...` 前缀**不起作用**（路径转换发生在 bash exec 层、读父进程环境），
必须先 `export`。真机推送演练三坑连踩 + `snapshot_display` 静默失败，浪费两轮排查。

**Why:** 这些参数被转换时**不报错**，表现为"命令成功但什么都没发生"——是最贵的一类失败。

**How to apply:** 真机/模拟器自动化脚本涉及 hdc + 路径时，开头统一
`export MSYS2_ARG_CONV_EXCL="*" MSYS_NO_PATHCONV=1`；细节读上面那个 skill。
相关：[[emulator-automation]] [[regression-tour-instrument-gaps]] [[msys2-cmd-shadowing]]
