---
name: feedback_check_sdk_api
description: 遇到 API 不确定时必须先查 SDK .d.ts 定义，不能猜 API 签名
metadata: 
  node_type: memory
  type: feedback
  originSessionId: fc4f38e3-d17f-4573-a0c8-df78fc46acd6
---

遇到 HarmonyOS 组件 API 不确定时，第一步是查 SDK 类型定义文件，不能凭经验猜。

**Why:** 连续猜错 `BottomTabBarStyle` 的构造函数（3参数）和方法（selectedIcon/unselectedIcon），浪费了两轮编译时间。正确答案就在 `.d.ts` 里。

**How to apply:**
1. SDK 类型定义路径：`D:\ProgramData\Huawei\DevEco Studio\sdk\default\openharmony\ets\component\` — 按组件名找对应 `.d.ts`
2. HDS 组件定义：`D:\ProgramData\Huawei\DevEco Studio\sdk\default\hms\ets\kits\@kit.UIDesignKit.d.ts` — 追踪 import 找到实际定义
3. 习惯：`find + grep SDK .d.ts` → 再写代码，不是先写代码再修编译错误
