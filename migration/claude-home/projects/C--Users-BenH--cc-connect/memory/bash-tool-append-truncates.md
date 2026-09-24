---
name: bash-tool-append-truncates
description: Bash 工具里「外部命令 >> 文件」会先截断再写，静默丢内容；只有内建命令(echo/printf)的 >> 才是真追加
metadata: 
  node_type: memory
  type: project
  originSessionId: 8e078fe7-5278-4220-8736-819b5dfd7419
  modified: 2026-09-20T01:44:34.480Z
---

在 Bash 工具里，**`>>` 只在左侧是 shell 内建命令时才是追加**；左侧是外部二进制（`cat` / `sed` / `grep` 等）时，重定向会先截断文件再写，**原有内容静默丢失**，退出码仍是 0。

2026-09-20 实测（每个文件先写入 `C`，再用外部命令追加 `A`）：

| 命令 | 实测结果 | 期望 |
|---|---|---|
| `printf 'B\n' >> f` | `A B` ✅ | 追加 |
| `echo D >> f` | `C D` ✅ | 追加 |
| `sed -n '1p' a >> f` | `A` ❌ | `C A` |
| `cat a >> f` | `A` ❌ | `C A` |
| `grep A a >> f` | `A` ❌ | `C A` |

`sed -i`（原地编辑）不受影响，可以正常用。

**Why:** 用「`cat > file` 写头 + `外部命令 >> file` 追加正文」这种夹具拼文件时，只剩最后一段。症状极具误导性——文件内容少了前半截，PowerShell 报出莫名其妙的语法错误（`意外的标记 }`）或变量为 null，让人以为是被测代码坏了。2026-09-20 排查健康探针告警时，这个坑让我连续三次误判测试结果。

**How to apply:** 在这个环境里拼接/追加文件，别用 `外部命令 >> 文件`。改用 Edit/Write 工具，或让 PowerShell 来拼（`[System.IO.File]::WriteAllText` / `Add-Content`）。看到「我明明写进去的行不见了」时，先怀疑这条，别先怀疑被测代码。

相关：[[write-tool-no-bom-ps1-trap]]
