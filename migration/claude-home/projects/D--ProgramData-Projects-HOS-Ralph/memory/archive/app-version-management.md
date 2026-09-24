---
name: app-version-management
description: Idiom-V5 版本号配置位置和递增规则
metadata:
  type: project
  originSessionId: current
---

# App 版本号管理

**配置文件**: `D:\ProgramData\Projects\Idiom-V5\AppScope\app.json5`

**当前版本**: `versionCode: 1000001`, `versionName: "1.0.1"`

## 递增规则

| 场景 | versionName | versionCode |
|------|-------------|-------------|
| 正式发布 | X.0.0 | X00000 |
| bug 修复 / UI 微调 | X.0.x | X0000x |
| 新功能 / 体验升级 | X.1.0 | X00100 |

## 版本号位置

- **不在** `build-profile.json5`（schema 不认）
- **不在** `module.json5`（schema 不认）
- **在** `AppScope/app.json5` 的 `app` 层级：
  ```
  "versionCode": 1000001,
  "versionName": "1.0.1",
  ```

## hdc install 覆盖行为

`versionCode` 递增后，`hdc install` 自动覆盖安装，无需手动卸载。

## 迭代流程

1. 修改 `AppScope/app.json5` 版本号
2. `hvigorw.bat assembleHap --no-daemon`
3. `hdc install <hap>`

**Why**: 版本号递增确保 hdc install 自动覆盖，避免用户手动卸载
**How to apply**: 每次提交前递增 versionCode 和 versionName