---
name: user-quant-profile
description: 用户BenH的量化项目偏好：ETF轮动策略、风险偏好中等、偏好简单方案
metadata: 
  node_type: memory
  type: user
  originSessionId: 262d7ca6-b022-4cbf-bc05-2ea86d23610e
---

- 之前手动整理ETF数据，提炼了 qi-os skill（已整合到量化项目并删除原项目）
- 偏好数据驱动的方案（ETF池从数据库优选，不硬编码）
- 风险偏好中等（A/B对比后选择纯ETF方案，放弃个股选股以降低回撤）
- 不喜欢依赖不稳定的外部服务（如 AKShare，已替换为腾讯财经）
- 本地 Windows 11 电脑，非持续运行（需考虑懒刷新、失败不阻塞等容错机制）
- 沟通语言：中文为主
- 已有飞书机器人，通过 CC Connect 连接单独控制此项目（信号推送/数据查询/异常告警等通过该管道实现）
