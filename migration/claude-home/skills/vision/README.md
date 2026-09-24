# Vision Skill — 全局识图能力

给无原生视觉的模型（DeepSeek / 经 cc-switch 路由的编码模型等）提供看图能力：
`vision.js` 把图片 base64 后发给视觉模型，用文字描述回来。

来源: [asuojun/claude-vision-skill](https://github.com/asuojun/claude-vision-skill)（增强版）

## 文件

| 文件 | 用途 |
|------|------|
| `SKILL.md` | Claude Code 技能定义（全局可用，所有项目） |
| `vision.js` | 核心脚本，多后端识图 |
| `README.md` | 本说明 |

## 用法

```bash
node ~/.claude/skills/vision/vision.js <图片路径> [问题]      # 本地图
node ~/.claude/skills/vision/vision.js --url <链接> [问题]     # 网络图
node ~/.claude/skills/vision/vision.js --backend dashscope <图> # 换千问后端
node ~/.claude/skills/vision/vision.js --list                   # 查看后端状态
```

## 后端

| 后端 | 地址 | key | 模型 |
|------|------|-----|------|
| `cc-switch`（默认） | `http://127.0.0.1:15721`（`CC_SWITCH_BASE_URL` 可改） | 无需（代理注入） | `CC_SWITCH_MODEL`，默认 `claude-sonnet-4-5` |
| `dashscope` | `https://dashscope.aliyuncs.com/compatible-mode/v1` | `DASHSCOPE_API_KEY` | `VISION_MODEL`，默认 `qwen-vl-max` |
| `custom` | `VISION_BASE_URL` | `VISION_API_KEY` | `VISION_CUSTOM_MODEL` |

优先级: CLI `--backend` > `VISION_BACKEND` > 默认 cc-switch。

## 配置

把 key 写入用户环境变量（避免明文入库）：

```bash
# 千问（阿里云百炼，新用户有免费额度）
setx DASHSCOPE_API_KEY "你的key"
```

或临时：
```bash
DASHSCOPE_API_KEY=xxx node ~/.claude/skills/vision/vision.js <图> "描述"
```

## 图片压缩

环境有 `sharp` 时（HOS-Ralph 等已装），超 2048px 图片自动降采样省 token；无 sharp 则原样发送。

## HOS-Ralph 备注

HOS-Ralph 的 `tools/visual-review/` 已有独立的视觉审查工具链（cc-switch 模型映射 + sharp 压缩）。
本 skill 面向 **agent 层面的临时看图**（分析截图/报错图/设计稿），二者互补不冲突。
