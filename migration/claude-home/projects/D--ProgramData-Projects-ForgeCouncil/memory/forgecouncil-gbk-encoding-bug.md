---
name: forgecouncil-gbk-encoding-bug
description: 中文Windows控制台(GBK)下CLI输出崩溃，Rich渲染含特殊符号话题时触发UnicodeEncodeError
metadata: 
  node_type: memory
  type: feedback
  modified: 2026-07-30T11:49:19.068Z
  originSessionId: 8abec665-bb44-4315-a412-84d8f5e0ac9f
---

# ForgeCouncil GBK 编码 Bug

**触发条件**：中文 Windows（系统编码 GBK）+ 话题含特殊符号（如 `│`、`—`、`·` 等 box-drawing 或标点）

**症状**：`_print_header` 渲染 Panel 时崩溃 `UnicodeEncodeError: 'gbk' codec can't encode character ...`

**根因**：`rich.console.Console()` 默认使用系统编码（中文 Windows = GBK），而 CLI 输出包含大量 UTF-8 特殊字符（Rich 的 Panel 边框、项目符号、em-dash 等），GBK 无法编码这些字符。

**绕过方案（用户）**：`set PYTHONIOENCODING=utf-8` 环境变量

**修复（已应用）**：`cli.py` 模块顶层在 import 时强制 reconfigure stdout/stderr 为 UTF-8：
```python
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
```

**Why**：`sys.stdout.reconfigure()` 是 Python 3.7+ 标准方法，在 Windows 上把文本流从系统编码切换到 UTF-8，无需用户手动设环境变量。`errors="replace"` 保证即使有极端情况也不会崩溃。

**How to apply**：其他面向中文用户的 CLI 工具都应在入口模块顶层做同样的 reconfigure。Rich 的 Console() 本身不处理这个问题，需要手动配置。

[[forgecouncil-cli-regression-bug]]
