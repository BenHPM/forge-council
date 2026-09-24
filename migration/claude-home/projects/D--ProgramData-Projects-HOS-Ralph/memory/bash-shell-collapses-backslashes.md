---
name: bash-shell-collapses-backslashes
description: "经 shell（heredoc/printf/echo 四种写法全中招）写文件时 `\\\\` 会被再折叠一层，且折叠后语法照样合法 ⇒ 需落盘 `\\\\` 一律用 Write 工具"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 6c8fb2e0-7225-4c96-814a-da75f9398ce1
  modified: 2026-09-22T04:47:31.065Z
---

〔指针〕规则正文在框架仓库 `skills/hvigor-build/skill.md` 陷阱 #8（2026-09-21 立）。

**为何值得记住**：它属于"**静默给错结果**"一类——`[\\/]` 落盘成 `[\/]` 后，正则仍合法、脚本仍跑完、
退出码 0，只是判据变了。本会话为写一个"扫盘符路径字面量"的临时脚本踩到它，扫描结果全错、白跑一轮，
最后用 `cat -A` 才看出来。危险面正好是最常写的东西：正则里的转义、Windows 路径字面量。

**要点**（细节与实钉表见 skill）：引号 heredoc 本来不做任何转义处理，**它也被折叠** ⇒ 折叠点在
bash 之外，**没有一种引号能护住**。打 4 个反斜杠落 2 个（可用，但丑）；单个反斜杠不受影响。
**首选做法 = 用 Write 工具写**（实测逐字落盘）。

**同族的另一种**（2026-09-22 实钉）：**双引号里的反引号 / `$( )` 是命令替换**——用 `node -e "…
\`--sizes\` …"` 改文档时，那串被当命令执行，写进文件的是 `（ 统计）`，脚本照样退出 0。
这类"**内容被替换**"和"反斜杠被折叠"是同一族的静默错误：凡含反引号 / `$` / 反斜杠的内容，
一律走 Write / Edit 工具，别在 shell 里拼。

相关：陷阱 #4（MSYS2 grep 的 `\|` 静默零匹配，同族）、[[msys2-append-redirect-corruption]]、
[[hdc-gitbash-path-traps]]
