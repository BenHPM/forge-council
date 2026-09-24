---
name: cc-connect-power-sleep-dropout
description: cc-connect 掉线根因——笔记本 Modern Standby：插电永不睡眠，电池 60 分钟空闲即 S0 睡眠冻结进程
metadata: 
  node_type: memory
  type: project
  originSessionId: 8e078fe7-5278-4220-8736-819b5dfd7419
  modified: 2026-09-13T04:44:18.998Z
---

# cc-connect 掉线 = 电池供电下 Modern Standby 睡眠（2026-09-13 定位）

用户笔记本（Windows 11）只有 **S0 低电量待机（Modern Standby）** 可用（S3/休眠均不可用）。平衡方案睡眠超时：**AC（插电）= 0x0 从不睡眠；DC（电池）= 0xE10 即 60 分钟空闲**。

掉线机制：拔电源 + 锁屏闲置 60 分钟 → 进入 S0 睡眠 → 桌面进程（cc-connect/claude）被 DAM 冻结、断网 → 飞书桥接掉线。唤醒后进程恢复、websocket 自动重连，watchdog 下个 10 分钟周期兜底。2026-09-13 11:21:41 进入 / 12:11:57 退出的 50 分钟睡眠窗口与用户报告的掉线吻合。

睡眠期间 watchdog/心跳计划任务同样停摆，唤醒后第一条 heartbeat stale 告警（gap>20min）属预期误报，不是故障。

处置（用户默认 A）：不改电源策略，习惯插电即永远在线。若用户要求改：`powercfg /change standby-timeout-dc 0`（电池也永不睡，代价是电池耗尽时突然断电）或延长 DC 超时。查询命令注意：msys bash 会把 powercfg 的 /a /q 参数当 POSIX 路径转换，必须写成 .ps1 用 powershell -File 执行。

关联 [[cc-connect-log-rotation-silent-failure]]（同为后台静默故障排查）
