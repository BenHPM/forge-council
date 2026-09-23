# 安全

## 报告漏洞

发送邮件至 **安全漏洞请通过 GitHub Security Advisory 提交**（项目仓库 → Security → Advisories → Report a vulnerability），主题中包含 `[forge-council security]`。请注明受影响的文件、复现步骤以及影响程度。我们将在 72 小时内确认收到。

## 范围

forge-council 纯由 Markdown 文件构成——包括代理定义、技能编排提示词和 YAML 配置。此模块不包含编译代码、运行时，也不拥有任何网络表面。因此，威胁模型仅限于提示词注入和内容完整性问题。

范围内：

- 代理或技能中的提示词内容可能被利用来窃取数据、绕过工具限制或劫持委员会讨论。
- `defaults.yaml` 中的工具分配可能授予超出代理角色所需的更广泛访问权限。
- 提供商特定的转换（kebab-case、TOML 转换）可能相对于规范 Markdown 源实质性地改变行为。

范围外：

- AI 提供商运行时（Claude Code、Gemini CLI、Codex、OpenCode）中的漏洞——请向上游报告。
- `forge-cli` 本身的漏洞——该 CLI 本机未安装，其仓库也不在 `BenHPM` 账号下（见 [docs/deployment.md](docs/deployment.md)）。
- 与安全无关的代理行为问题——请打开普通 issue 报告。

## 缓解措施

- 代理文件将工具访问权限限制为最低必要范围（大多数代理使用 Read/Grep/Glob，仅在需要执行时才使用 Bash，Write/Edit 仅限 SoftwareDeveloper 和 QaTester）。
- `defaults.yaml` 是工具的唯一事实来源；代理 frontmatter 无法扩展允许列表。
- 委员会技能仅限于编排角色——它们通过 `Task` 生成专家，从不直接调用 shell 命令。

## 维护者职责

- 在代理角色扩展时审查工具分配。
- 每次执行 `forge install` 后验证 SLSA provenance sidecar（`forge provenance ~/.claude`）。
- 合并更改前运行 `forge validate`，以确保代理和技能规范得以保持。
