# 全局约定（所有项目生效）

## 识图能力

当前会话模型可能不具备原生识图能力。**遇到图片（本地路径 / 网络 URL / "Saved attachments:" 列表）时，不要用 Read 工具读图片**，改用全局 vision 技能：

```bash
node ~/.claude/skills/vision/vision.js "<图片路径>" "用中文描述这张图片"
```

- 网络图加 `--url`：`node ~/.claude/skills/vision/vision.js --url "<链接>" "描述"`
- 默认走 cc-switch 本地代理；失败换 `--backend dashscope`
- 状态查看：`node ~/.claude/skills/vision/vision.js --list`
- 识图失败先看错误类型定位根因，不要盲目重试
- 该技能由 workstation 仓库提供（`skills/vision/`）；本机若没 clone 它，或家目录那条联接断了，这条不可用——直接告诉用户，不要重试。
