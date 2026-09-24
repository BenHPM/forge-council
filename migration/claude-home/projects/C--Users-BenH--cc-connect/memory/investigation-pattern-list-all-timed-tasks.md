---
name: ""
description: "当用户提到某个时间间隔的规律性行为（如\"每30分钟弹一次\"），必须枚举所有定时任务并对齐间隔，不能只看名字相关的那个"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 32078c69-8e55-4df0-9d9f-83aa50d09c81
---

用户提到"每30分钟弹窗"→ 我查计划任务时只看了名字含 watchdog 的任务，忽略了 WatchdogHeartbeat（PT30M）。

**教训**：
1. 时间规律是强线索 — 用户说30分钟，就要把所有任务的 Repetition.Interval 列出来逐一对齐
2. 不要"只看名字匹配的" — 输出里所有任务都是候选，逐一过一遍再排除
3. 对比启动链差异 — watchdog 走 VBS 隐藏，heartbeat 直接 powershell.exe，这个对比本可以早发现

**Why:** 本次排查弹窗根因时遗漏了真正的元凶 CC-Connect-WatchdogHeartbeat，导致来回好几轮才定位到。

**How to apply:** 以后涉及定时/周期性行为排查，第一步先列出所有任务及其完整触发间隔，再结合用户提到的时间规律做交叉匹配。
