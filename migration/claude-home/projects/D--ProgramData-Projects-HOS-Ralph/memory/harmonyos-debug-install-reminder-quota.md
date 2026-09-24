---
name: harmonyos-debug-install-reminder-quota
description: HarmonyOS NEXT debug/hdc 安装应用系统侧提醒配额=0——publishReminder 必报 1700002，须 release 签名（AGC）才解除；勿再误判为设备故障或权限问题
metadata:
  node_type: memory
  type: project
  originSessionId: 74052338-965a-4fa4-b078-64602b361ccf
  modified: 2026-09-15T09:09:15.176Z
---

HarmonyOS NEXT（华为真机 + 平板 AVD 双端实测，2026-09-15）：**debug 签名 / hdc 安装（appDistributionType "none"、appProvisionType "debug"、installSource "unknown"）的应用，系统侧代理提醒配额 = 0**，`publishReminder` 无论 ALARM 还是 TIMER 类型一律抛 1700002「The number of reminders exceeds the limit.」，且系统日志明示 `count = 0` / `The number of reminders exceeds the limit[0].`——limit 本身是 0，不是占用满了。

关键证据链：
- 卸载重装 / 清数据不恢复（配额判定跟安装形态走，不跟数据走）
- 与提醒类型无关（ReminderRequestAlarm / ReminderRequestTimer 同拒）
- `bm dump -n <bundle>` 对照市场应用（飞书：release / appgallery / 华为应用市场）可区分安装形态
- 通知开关开启、ohos.permission.PUBLISH_AGENT_REMINDER 已声明均不影响——卡在系统配额
- 无公开 API 可查询/提升该配额

**Why:** 1.0.39 轮曾误判为「AVD 配额记账损坏」（卸载重装仍复现就归因设备侧），真机用户实测同样不弹提醒后才由真机日志 + bm dump 对照实锤——浪费一个下午的是配套的**静默失败**（publish catch 吞掉 1700002，UI 显示成功），已在 1.0.40（Idiom-V6 commit 9bf5d08）修为失败 toast 上抛。

**How to apply:** ① 提醒/通知类「永不生效」问题，先 `bm dump -n` 看安装形态再排查权限；hdc 装的 debug 包提醒配额恒 0，模拟器/真机一样，别再当设备 bug 修。② 端到端验证提醒必须走 AGC release 签名包（与上架同一条解锁路径）。③ 应用侧能做的是把 publish 失败可见化（toast/状态），别让配额拒绝静默吞掉。相关：[[idiom-v6-1-0-39-batch]]、[[regression-tour-instrument-gaps]]（坑 #17 已改写）。
