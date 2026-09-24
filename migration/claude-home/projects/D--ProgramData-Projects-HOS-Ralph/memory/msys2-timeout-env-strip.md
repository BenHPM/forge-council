---
name: msys2-timeout-env-strip
description: 本机 MSYS 的 timeout 会丢环境变量（LOCALAPPDATA 实测 undefined）——规则已迁入框架 skill，本文仅作指针
metadata: 
  node_type: memory
  type: reference
  originSessionId: 6621f257-f6cd-44e6-9d14-aaf569a241e9
  modified: 2026-09-18T04:30:14.763Z
---

**唯一事实源在框架仓库**：`<框架根>/skills/hvigor-build/skill.md` → 节「本机 shell 陷阱」第 6 条。

规则：**别用 MSYS 的 `timeout <秒> <命令>` 包一层**——它给子进程的环境是被清过的。
实测同一 shell、同一个 node：裸 `node -e "console.log(process.env.LOCALAPPDATA)"` 有值，
`timeout 5 node -e "同上"` 得 `undefined`。限时改用工具自带的 `--timeout` 或 harness 后台任务机制。

**Why:** 代价是**误诊**——`node tools/emulator-manager/index.js --action start` 被包住后报
「LOCALAPPDATA is not set; cannot resolve .emu_config path.」，看起来完全是模拟器/AVD 故障
（当时还有 AVD 反复掉线的独立现象叠在一起），实际是自己的包装层切的，空转约 20 分钟。

**How to apply:** 子进程报「某环境变量没设置」而你的 shell 里明明有时，**先怀疑中间包装层**
（`timeout` / `env -i` / 类似的转发调用），再怀疑工具。这与框架的统摄规则同族：
**判据比它宣称的窄**——"有没有这个变量"被偷换成"包装层有没有把它传下去"。
相关：[[msys2-cmd-shadowing]] [[msys2-append-redirect-corruption]]
