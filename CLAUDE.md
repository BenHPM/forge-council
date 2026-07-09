# ForgeCouncil — 架构治理中心

## 定位
ForgeCouncil 是一个多模型技术决策讨论平台。通过 4 个不同的 Claude 模型并行讨论，综合出技术决策建议。

## 核心命令

```bash
forge-council discuss "话题" [-r 角色1,角色2,...] [-n 轮数] [-t fast|strong]
forge-council config
```

## 可用角色
SystemArchitect, SoftwareDeveloper, SecurityArchitect, TheOpponent, DevOpsEngineer, ProductManager, WebResearcher, QaTester

## 项目结构
```
forge_council/    核心引擎（Python 包）
  engine.py       多模型并行讨论 + 3轮收敛 + 综合裁决
  models.py       数据模型
  cli.py           CLI 入口
  store.py        持久化层（SQLite + Markdown）
  config.py       配置加载
skills/council/   Claude Code skill（/council 命令）
```

## 技术栈
Python 3.10+, Anthropic SDK (async), Pydantic v2, Click, Rich, SQLite

## API 代理
通过 cc-switch 本地代理 http://127.0.0.1:15721 调用 Claude 模型
