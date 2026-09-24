---
name: idiom-v6-1-0-39-batch
description: 1.0.39 批次收口（4dd0855）——R1 时间胶囊 by-ref + 孤儿清扫根治、R2 搜索一镜到底、R3 转场回退默认
metadata: 
  node_type: memory
  type: project
  originSessionId: 74052338-965a-4fa4-b078-64602b361ccf
  modified: 2026-09-15T09:09:28.698Z
---

1.0.39 批次（2026-09-15，commit 4dd0855，Idiom-V6 master）：

- **R1 提醒时间显示冻结**：根因 @Builder 按值传参（详见 [[arkts-builder-byvalue-freeze]]）；顺带根治孤儿清扫漏洞——`cancelOwnByTitle` 按 title 过滤使跨版本改题的旧提醒永生、撑爆 30 条/应用配额（1700002 实锤），改为全量清扫 `cancelOwnAll`（getAllValidReminders 本就只查本应用）。~~AVD 配额记账损坏~~ 已修正：1700002 真根因 = debug 安装应用提醒配额 0（详见 [[harmonyos-debug-install-reminder-quota]]），真机同样复现。
- **R2 搜索一镜到底**：四个坑详见 [[geometry-transition-cover-pitfalls]]。核验链：假框变形→浮层引导态→inputText 拼音搜索→结果行→详情→返回→取消→网格，全通。
- **R3 二级页转场回退系统默认**（用户裁定真机体感不自然）：PageTransition.ets 删除、customNavContentTransition 移除、15 二级页残留全清；文档 §7.3 留档。
- 真机 3KZ0224C23000300 已推最终版并启动。

待用户事项：隐私说明模板、打赏收款码图（支付宝/微信）、AGC API Client 凭据（client_id + client_key，不收密码）。

**1.0.40 追加（2026-09-15，commit 9bf5d08）**：提醒静默失败修复——publish/cancel/applySettings 返回布尔，SettingsService 两个 setter 返回 Promise<boolean>，SettingsPage 失败 toast「提醒设置失败，请检查通知权限或稍后重试」；平板机械核验逐字命中（AVD publishReminder 拒绝耗时 ~10s，截图须设备侧 sleep 11s）。提醒端到端生效仍待 AGC release 签名。
