---
name: git-push-credential-helper-sandbox
description: "本机 Bash 工具里 git push 会因 Git Credential Manager 取不到凭据而报 \"could not read Username\"，用 gh token 临时喂 credential.helper 即可"
metadata: 
  node_type: memory
  type: project
  originSessionId: 8e078fe7-5278-4220-8736-819b5dfd7419
  modified: 2026-09-26T14:58:49.422Z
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

## 另一种失败：TLS eof = 代理挂了，不是凭据（2026-09-26 实证）

```
fatal: unable to access 'https://github.com/BenHPM/cc-connect.git/':
  TLS connect error: error:0A000126:SSL routines::unexpected eof while reading
```

判别法（一条命令分清真凶）：

```bash
curl -sS -o /dev/null -w 'proxy: %{http_code}\n' --max-time 12 -x http://127.0.0.1:7897 https://github.com
curl -sS -o /dev/null -w 'direct: %{http_code}\n' --max-time 12 --noproxy '*' https://github.com
```

实测：代理 `000`（TLS eof）、直连 `200` —— 即 Clash Verge 进程在跑、7897 在监听，但**代理隧道到 GitHub 断了，直连反而通**。

绕法（临时，不落盘）：`-c http.proxy=`（空值）覆盖 `.gitconfig` 里写死的 `http://127.0.0.1:7897`。

```bash
GIT_TERMINAL_PROMPT=0 git -c http.proxy= -c https.proxy= \
  -c credential.helper='!f() { echo username=x-access-token; echo "password=$(gh auth token)"; }; f' \
  push origin master
```

两个开关互相独立，**经常要叠加**：凭据关（沙箱里 GCM 拿不到）+ 代理关（节点挂）可以同时需要。

> 治本还是换 Clash 节点/修订阅。迁移新机器时如果 Clash 订阅没搬过去，会同时踩这个坑。

## 备注

- 同样的坑对 `git fetch` / `ls-remote` 也适用（只读操作有时能过，因为不需要凭据）
- **两个失败模式看报错行就能分**：`could not read Username` = 凭据；`unexpected eof while reading` = 代理/网络

关联 [[cc-connect-secrets-history-purged]]
