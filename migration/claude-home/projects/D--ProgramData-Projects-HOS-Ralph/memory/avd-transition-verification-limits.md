---
name: avd-transition-verification-limits
description: AVD 验证转场动画的三重阻断（watchdog/快照延迟/无声死亡）+ hilog 可见性未证实——动画手感判定直接上真机
metadata: 
  node_type: memory
  type: project
  originSessionId: 74052338-965a-4fa4-b078-64602b361ccf
  modified: 2026-09-13T05:23:36.508Z
---

Idiom-V6 二级页转场（分支 polish/zoom-fade-transition e17cbdc，回退点 master 8ffb139）在模拟器验证受限的实证（2026-09-13）：

- 慢放验证不可行：长时长/长 timeout 转场触发 sceneboard appfreeze THREAD_BLOCK_6S 杀死应用
- snapshot_display 延迟 ~300-400ms > 350ms 动画窗，中间帧拍不到
- 偶发无声进程死亡：pidof 空、faultlogger 无 com.morning.idiom 记录、无 jscrash，不可归因（疑模拟器软件渲染+自定义转场合成相关）
- hilog 应用域日志可见性未证实：%{public}s 格式化后 TransDebug 仍零输出，且始终缺基线对照
- aa start 会终止既有实例再启动（onProcessDied），复测前先确认 pidof

**Why:** 转场/动画类特性在 AVD 上死磕中间帧验证是收益黑洞，三重阻断都有实证。
**How to apply:** 编译+功能+静止终态在 AVD 验证即可，动画手感判定直接上真机（用户手机连接后装 HAP 体验）；复测前先解锁屏（power-shell wakeup + uinput 滑动）再操作。相关：[[emulator-automation]] [[hdc-gitbash-path-traps]]
