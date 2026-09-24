---
name: forge-council-utf8-gotcha
description: 本机 forge-council CLI 用 Git Bash 管道注入中文上下文必须先设 PYTHONUTF8=1，否则 GBK 解码炸 UTF-8
metadata: 
  node_type: memory
  type: reference
  originSessionId: 616c9d47-2269-43c0-8419-a8f1e507d973
  modified: 2026-09-07T20:00:51.432Z
---

本机 ForgeCouncil CLI（`D:\Program Files (x86)\Python\Python313\Scripts\forge-council.exe`，源码 `D:\ProgramData\Projects\ForgeCouncil`）：在 Git Bash 里用 `cat 文件 | forge-council discuss ... --context -` 注入**中文**上下文时，Windows Python 默认按 GBK+surrogateescape 解码 stdin，产生的代理字符让所有专家调用在 round 1 即以 `UnicodeEncodeError: surrogates not allowed` 失败（模型一次都不会被调用，token 不烧，但 session 不落盘）。修复：命令前加 `export PYTHONUTF8=1 PYTHONIOENCODING=utf-8`。项目数据目录用 `--data-dir C:/Users/BenH/.forge-council/projects/hos-ralph`（按 CWD 自动探测会错指到 documents）。长评审跑后台（3 专家×2 轮 fable 约 10-30 分钟），`-o` 落盘到项目 docs/reviews/。
