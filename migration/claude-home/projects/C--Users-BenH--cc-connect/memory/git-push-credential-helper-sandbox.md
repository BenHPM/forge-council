---
name: git-push-credential-helper-sandbox
description: "本机 Bash 工具里 git push 会因 Git Credential Manager 取不到凭据而报 \"could not read Username\"，用 gh token 临时喂 credential.helper 即可"
metadata: 
  node_type: memory
  type: project
  originSessionId: 8e078fe7-5278-4220-8736-819b5dfd7419
  modified: 2026-09-17T02:33:56.777Z
---

# git push 在 Bash 工具里要绕开 Git Credential Manager（2026-09-17 实证）

## 症状

`git push` 报：

```
fatal: 对路径"C:\WINDOWS\system-commandline-sentinel-files"的访问被拒绝。
bash: line 1: /dev/tty: No such device or address
error: failed to execute prompt script (exit code 1)
fatal: could not read Username for 'https://github.com': No such file or directory
```

`git config --get credential.helper` → `manager`（Git Credential Manager，凭据存 Windows 凭据管理器）。受限（沙箱）环境下 GCM 拿不到凭据，于是回退成交互式提示，而 Bash 工具没有 tty，直接失败。

**别把它误判成网络/代理问题**——这和 TLS 报错（`unexpected eof while reading`）是两回事，看报错行就能区分。

## 绕法（不改全局配置）

```bash
GIT_TERMINAL_PROMPT=0 git -c credential.helper='!f() { echo username=x-access-token; echo "password=$(gh auth token)"; }; f' push origin master
```

前提 `gh auth status` 已登录（token 存 keyring）。这个 `-c` 只在本次命令生效，不落盘。

## 备注

- 同样的坑对 `git fetch` / `ls-remote` 也适用（只读操作有时能过，因为不需要凭据）
- 本机 git 走 `http.proxy=http://127.0.0.1:7897`（Clash Verge）；代理海外出站挂掉时才是真 TLS 错误，两种情况要分开判断

关联 [[cc-connect-secrets-history-purged]]
