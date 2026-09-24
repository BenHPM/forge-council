---
name: shell-append-loses-o-append
description: "本机 MSYS 外部命令用 `>>` 追加会从偏移 0 覆盖文件（O_APPEND 失效）——静默毁文件，禁止用 cat/sed/grep/sort 等 `>>` 写文件"
metadata: 
  node_type: memory
  type: project
  originSessionId: e15425d7-58d1-40af-8e89-c71bef41ed1c
  modified: 2026-09-23T10:02:30.957Z
---

在本机（Windows 11 + Git Bash/MSYS2 coreutils 8.32）**外部命令的 `>>` 追加会退化成"从偏移 0 原地覆盖"**：
结果 = 待写内容 + 原文件[写入字节数:]，**文件长度不增长**。bash **内建**命令不受影响。

2026-09-20 实测（可确定性复现，同一目录连续 2 次结果一致）：
```
printf 'A1\nA2\nA3\n' > sa; printf 'B1\nB2\n' > sb; cp sa m1; cat sb >> m1
# 期望 A1|A2|A3|B1|B2  实际 B1|B2|A3|   ← 从偏移 0 覆盖
```
- **受影响（全部 MSYS 外部二进制）**：`cat` / `sed` / `sort` / `grep` / `head` / `tr` 等配 `>>`
- **不受影响**：bash 内建 `echo` / `printf` 的 `>>`；`tee -a file`（自己 open 文件，O_APPEND 正常）；
  Python `open(..., 'a')`；`cat a b > out`（截断式写入正常）；Edit/Write 工具
- 机制推测：MSYS 把**继承来的** stdout HANDLE 转 Windows HANDLE 时丢了 FILE_APPEND_DATA，
  自建 fd（tee -a）正常

**已造成的真实损失**（两处，均已回捞）：
1. `tests/regressions/test_regression_index_identity_official.py` —— 530 行文件被 `cat block >> file`
   改成 518 行且**头 309 行被 block 覆盖**（test 数量 29→17、模块级 import 与 `_conn()` 全丢）。
   靠**重放 transcript 里的 Write/Edit 调用链**恢复（见 [[experiments-index]] 式做法）；
   注意该文件当时**未入 git**，git 救不了 —— 未提交的新文件是这种事故里最脆的一类。
2. `.env`（254 B / 6 行）—— 2026-09-02 那次 `cat >> .env << 'EOF'` 追加财汇 key 时把**头部覆盖掉**，
   现在第 4 行残着半截 `可选）=`，前面 `ANTHROPIC_BASE_URL`/`OPENAI_API_KEY` 等（`.env.example` 模板内容）丢了。
   `.env` 是 gitignore 的 → 无版本可回滚。

3. `tests/test_finchina_index.py`（2026-09-23）—— `cat >> tests/test_finchina_index.py <<'PYEOF'`
   追加新测试类，315 行文件变 309 行，`ast.parse` 在第 86 行报 SyntaxError（旧内容被新块从偏移 0 覆盖）。
   这次幸运：**该文件在会话开始时是干净的（无未提交改动）**，`git checkout -- tests/test_finchina_index.py`
   一行恢复、315 行 + AST 校验通过，随后改用 Edit 工具重做追加。⚠️ 但「git-tracked 所以能救」是**假的安全感**
   —— 若该文件当时带着本轮未提交的编辑，`git checkout` 会连真改动一起丢掉（等同事故 #1 的不可恢复形态）。

**Why**（三次都发生在"手动追加代码块"这一个动作上）：`>>` 是**静默**的——不报错、退出码 0、文件甚至还在长，
唯一的可见信号是 `wc -l` 变小或语法/解析报错。而且越是"我只加几行"的轻量编辑越容易顺手写 `>>`。
**How to apply**：写文件一律用 Edit/Write 工具或 Python；确需 shell 追加时用 `tee -a`（已验证安全）。
**任何 `>>` 之后都要核对 `wc -l`/首行**。
相关：[[quant-project-purity]]
