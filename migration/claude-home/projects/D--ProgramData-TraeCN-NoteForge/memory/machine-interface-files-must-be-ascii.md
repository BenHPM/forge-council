---
name: machine-interface-files-must-be-ascii
description: 机器接口文件（requirements*.txt / *.bat）在 Windows 上必须纯 ASCII，非 ASCII 会让 pip/cmd 在解析阶段就炸
metadata: 
  node_type: memory
  type: project
  originSessionId: b72c3f62-7ac3-4d62-bcb7-2b172e3701df
  modified: 2026-09-25T10:06:43.781Z
---

被工具**直接解析**的文件是机器接口，不是散文：`requirements*.txt`、`*.bat`（还有
`*.cmd`）在中文 Windows 上必须纯 ASCII。中文说明写在 YAML / JSON 里（UTF-8），
或写成英文注释。

两处触发点都已实测：

- **pip**：`pip install -r` 读文件走 `pip._internal.utils.encoding.auto_decode`，
  它按**本地代码页**（本机 GBK）解码而非 UTF-8 → 文件里任何一个非 ASCII 字节都会让
  装任何东西之前失败：`UnicodeDecodeError: 'gbk' codec can't decode byte 0xaa in
  position 39`。2026-09-25 冷启动演练发现：两个 requirements 文件里加了中文注释，
  **本机与 3.11 沙箱同时复现**——而这条路径只有新机器或手工执行才会走到，平时全绿。
- **cmd.exe**：`chcp 65001` 下解析含多字节字符的批处理文件时，重新定位读取位置会落到
  错误的字节偏移上，把某行后半截当命令执行（约 1/5 命中率，`^` 转义治不好）——
  `noteforge.bat` 因此重写为纯 ASCII 启动器，菜单迁进 `cli/menu.py`。

**Why**：这类故障的共同点是"藏在冷启动路径上"——测试全绿、本机全绿，只有别人
`git clone` 之后才炸，且报错（UnicodeDecodeError / 随机 'xx' is not recognized）
指向的位置离真正的原因很远。

**How to apply**：往这类文件里加注释前先问"这是给机器看的还是给人看的"；给人看的
写进 `config/bootstrap.json`（渲染成 `docs/INSTALL.generated.md`）或英文注释。
`tests/test_release_hygiene.py` 已把 `noteforge.bat` 与 `requirements*.txt` 的纯 ASCII
钉成测试——约束漏了就是测试漏了。

另一条同类约束：`-c` 脚本（清单里的 `venv_command` 等）的输出也只能是 ASCII——
子进程按控制台代码页写出、探针先按 UTF-8 收，中文会有概率变乱码。

相关：[[noteforge-bootstrap]]
