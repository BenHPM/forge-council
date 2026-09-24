---
name: low-code-project-overview
description: 低代码引用引擎项目——design/code 双轨 + NocoBase v2.1.32 运行基线；v2 主力/v1 保留；默认凭证与登录 API 已验证
metadata: 
  node_type: memory
  type: project
  originSessionId: 1c88a98f-3a50-45d9-a655-6b8b68e7f0c9
  modified: 2026-07-30T14:49:22.447Z
---

## 项目路径
`D:\ProgramData\Projects\working\Low-Code`

## 项目定位
面向供应链金融的低代码系统重构。核心创新：将传统低代码的「字段级联绑定」降维为「实体级引用」（ref_edges 统一表 + 双向索引），借鉴 Logseq/Obsidian 双链笔记思想。

## 当前状态（2026-07-30）
- design/code 双轨结构已落地（commit aa35faf）
- NocoBase v2.1.32 fork 本地运行基线已建立并验证（登录→token→受保护 API 全链路 OK）
- Fork: https://github.com/BenHPM/nocobase · 基线 tag: `v0.0.1-baseline-untouched`（已推送）

## 双客户端版本说明（重要，已决策）
NocoBase v2.1.32 同时运行**两个客户端**。**v1 保留不删，开发只用 v2。**

### 版本对比
| | 端口 | 版本 | 前缀 | 定位 |
|---|---|---|---|---|
| `http://localhost:13000` | 13000 | **Legacy v1**（`@nocobase/client`，SchemaComponent） | `/` | 旧版，**保留但非主力** |
| `http://localhost:13002/v/` | 13002 | **Client v2**（`@nocobase/client-v2`，FlowEngine/FlowModel） | `/v/` | **当前主力，唯一开发入口** |

### 为什么 v1 不能删（已查证）
v1 不是"少数遗留代码"，而是**每个插件都配了 v1 客户端目录**，且约一半插件 v1 独占或 v1 为主：

| 插件 | v1 文件 | v2 文件 | 备注 |
|---|---|---|---|
| workflow | 123 | **0** | v1 独占 |
| mobile | 177 | **0** | v1 独占 |
| data-visualization | 79 | 34 | v1 为主 |
| calendar | 45 | 21 | v1 为主 |
| acl | 33 | 12 | v1 为主 |
| theme-editor | 12 | 313 | v2 为主（少数） |

- **删 v1 = 直接搞垮 workflow、mobile 等大量插件**
- v1 的 `@nocobase/client` 库是 **v2 的基础依赖**（v2 依赖 v1）
- 这是 NocoBase 官方主仓库的半迁移状态，fork 改本体**不能动这个结构**

### 开发纪律（必须遵守）
- ✅ **开发、调试、测试 只走 v2（13002）**
- ✅ **不修改任何 `src/client/`（v1）目录**
- ✅ **新增插件/页面只写 `src/client-v2/`**
- ❌ 不要在 v1 上花时间、不要把 v1 当开发入口
- v1 是"必须容忍的累赘"：构建慢一点可以接受，删掉会崩

### 其他注意
- 登录 API（后端 13001）对两个客户端通用
- 前端页面路由在 `yarn dev` 模式下直接访问子路由（如 `/v/admin`）会 404（rsbuild dev 服务器无 SPA history fallback），这是 dev 模式的正常现象。从根路径 `/` 进入后前端路由跳转即可；生产构建（`yarn build`）无此问题
- 保留 v1 原因：`--client-v2-only` flag 会跳过 server 启动，强行拆两进程需改 CLI 源码，不值得；v1 空闲时不占 CPU，标准 `dev` 模式三进程共存最稳

## 默认账号密码（.env.example 默认值）
```
用户名: nocobase
密码:   admin123
邮箱:   admin@nocobase.com
昵称:   Super Admin
```

## 登录 API（已验证）
```
POST http://localhost:13001/api/auth:signIn
Headers: Content-Type: application/json
         X-Authenticator: basic        ← 必须带
Body:    {"account":"nocobase","password":"admin123"}

→ HTTP 200 → { data: { user, token } }
→ 后续请求 Header: Authorization: Bearer <token>
```

## 关键环境决策（2026-07-30）
- **必须 Node 20**（v25 触发 `buffer-equal-constant-time` 的 SlowBuffer TypeError，Node 21+ 已移除 SlowBuffer）
- **包管理器 yarn 1.22.22**（非 pnpm，有 yarn.lock + packageManager 字段）
- yarn cache 损坏修复过（`yarn cache clean`）
- Docker Desktop 需 PowerShell `Start-Process` 启动（Git Bash 下 daemon 不自动启）
- fnm 路径：`/c/Users/BenH/AppData/Local/Microsoft/WinGet/Packages/Schniz.fnm_Microsoft.Winget.Source_8wekyb3d8bbwe/fnm.exe`
- Node 20 二进制：`/c/Users/BenH/AppData/Roaming/fnm/node-versions/v20.20.2/installation`

## 启动命令备忘（Windows Git Bash）
```bash
# 1. PG 容器
docker start nb-postgres 2>/dev/null || docker run -d --name nb-postgres -e POSTGRES_USER=nocobase -e POSTGRES_PASSWORD=nocobase -e POSTGRES_DB=nocobase -p 5432:5432 --restart unless-stopped postgres:latest

# 2. 用 Node 20 启动（标准三进程模式）
NODE20="/c/Users/BenH/AppData/Roaming/fnm/node-versions/v20.20.2/installation"
export PATH="$NODE20:$PATH"
cd D:/ProgramData/Projects/working/Low-Code/code/nocobase
yarn dev
# → server 13001 / client 13000 / client-v2 13002
```

## 目录结构
```
Low-Code/
├── README.md                  / .gitignore
├── design/  块A：PRD + concept(7) + analysis(3) + outputs/v1.0(3) + prototypes/
└── code/    块B：nocobase/（fork v2.1.32 运行中） + apps/（待开发）
```

## 架构：五层 + 横切层
1.表单层(Amis) 2.视图层(G6图谱) 3.引用引擎层(ref_edges) 4.数据层 5.存储层(PG+AGE) 6.横切业务层

## 下一步
- 在 `code/apps/` 启动 ref_edges 引用引擎开发（NocoBase plugin 或独立模块）
- 在 `design/prototypes/` 产出原型页面
- 参考 `design/concept/supply-chain-reference-model.md` 落地数据模型
