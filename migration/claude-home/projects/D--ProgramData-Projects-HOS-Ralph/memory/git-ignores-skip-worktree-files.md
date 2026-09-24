---
name: git-ignores-skip-worktree-files
description: git grep / status / diff 静默无视 skip-worktree 标记的文件 ⇒ 「没扫到」≠「文件里没有」；发布前扫密文必须扫 HEAD 的内容
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 6c8fb2e0-7225-4c96-814a-da75f9398ce1
  modified: 2026-09-22T02:03:30.524Z
---

〔指针〕规则正文在框架仓库 `skills/hvigor-build/skill.md` 陷阱 #9（2026-09-22 立）。

**为何值得记住**：它属于"**假阴性代价最高**"的一类——2026-09-22 给 Idiom-V6 建私库推送前做密感扫描，
`git grep -c "BenH"` 零命中，而 node 读同一文件读到 3 行。差异是**取哪一份内容**：
`build-profile.json5` 被标了 `skip-worktree`（`git ls-files -v` 显示 `S`），git 在**索引态**上工作 ⇒
看见的是**仓库里那份（签名块已清空）**，工作树那份（DevEco 写回的本机绝对路径+加密口令）被跳过。
`git status`/`git diff` 同样静默。

**要点**：扫**推送目标的真实内容**要显式指定修订 `git grep … HEAD -- .`；先
`git ls-files -v | grep -v "^H "` 列出被标记的文件；用 `git ls-files -s` 与 `git hash-object` 对哈希确认。
这个标记是**索引局部状态、不随 clone 走**——新机 clone 后不重打，`git add -A` 就会把签名块提交进去。

相关：陷阱 #7（沙箱内查凭据必得假阴性）、陷阱 #4（MSYS2 grep 的 `\|` 静默零匹配）——同属"工具没报错但答案错"
