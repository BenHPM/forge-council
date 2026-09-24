---
name: windows-schtasks-logon-elevation-and-repetition
description: "两个 Windows 计划任务静默坑：带 LogonTrigger 的任务必须用 Register-ScheduledTask（schtasks /XML 非提权必\"拒绝访问\"）；New-ScheduledTaskTrigger -Once 的 Repetition 默认 StopAtDurationEnd=True 会杀掉常驻进程"
metadata: 
  node_type: memory
  type: reference
  originSessionId: 8e078fe7-5278-4220-8736-819b5dfd7419
  modified: 2026-09-20T07:13:39.665Z
---

# Windows 计划任务注册的两个坑（2026-09-20 实测）

## 一、LogonTrigger + schtasks /Create /XML = 非提权一律失败

| 方式 | 触发器 | 非提权 shell 结果 |
|---|---|---|
| `schtasks /Create /XML` | TimeTrigger | 成功 |
| `schtasks /Create /XML` | **LogonTrigger** | **rc=1「错误: 拒绝访问」** |
| `Register-ScheduledTask`（cmdlet） | LogonTrigger | **成功，State=Ready** |

**不是 XML 写错了**：拿既有生产任务的 XML 原样注册同样被拒；把 LogonTrigger 的
`<Repetition>` 整段删掉（regex 验证确实少了 154 字符）也照样被拒 —— 与 Repetition 无关，
纯粹是触发器类型 + 提权要求。所以 TimeTrigger 用 `schtasks /XML` 没问题，带 LogonTrigger
的一律改用 cmdlet：

```powershell
$act = New-ScheduledTaskAction -Execute 'wscript.exe' -Argument '"C:\...\run-session-watcher.vbs"' -WorkingDirectory $WorkDir
$trg = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$set = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable `
       -ExecutionTimeLimit (New-TimeSpan -Days 365) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
$pn  = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName "cc-connect-session-watcher" -Action $act -Trigger $trg -Settings $set -Principal $pn -Force
```

猜不到的坑：排查时"生产环境明明用的是 XML 类脚本却能跑" —— 其实生产那个任务早先是用
cmdlet 建的，风格不一致让人误以为 XML 也能行。

## 二、StopAtDurationEnd 默认 True = 定时炸弹

`(New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval ...).Repetition`
造出来的对象 **`StopAtDurationEnd` 默认是 `$true`**，语义是「重复窗口结束后把正在跑的
任务实例停掉」。把它直接赋给一个常驻任务的触发器，进程会在重复窗口结束时被任务计划程序
杀掉，而 **任务状态自始至终显示正常**（Ready/Running），日志里也没有任何线索。

```powershell
$rep = (New-ScheduledTaskTrigger -Once -At (Get-Date) `
        -RepetitionInterval (New-TimeSpan -Minutes 1) `
        -RepetitionDuration (New-TimeSpan -Minutes 10)).Repetition
$rep.StopAtDurationEnd = $false      # ← 必须显式写，别删
$trg.Repetition = $rep
```

赋值本身会持久化（已验证注册后读回 stop=False）。

## 通用教训

**改注册脚本后，别只信"注册成功"，要把脚本里的 here-string/参数实际注册一遍，
再 dump 出来与生产在跑的任务逐字段比对**（Triggers 类型/Repetition/StopAtDurationEnd、
Action、WorkingDirectory、ExecutionTimeLimit、MultipleInstances、RestartCount、
Principal）。上面第二个坑就是靠这个比对才发现的 —— 只看"Ready"完全看不出来。

用 AST 取出脚本里未执行的 here-string 来测，不必真跑整个脚本：
```powershell
$ast = [System.Management.Automation.Language.Parser]::ParseFile($file, [ref]$null, [ref]$null)
$ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.AssignmentStatementAst] }, $true) |
    Where-Object { $_.Left.Extent.Text -eq '$watcherXml' } | ForEach-Object { $_.Right.Expression.Value }
```

验证任务是否存在用 `Get-ScheduledTask` cmdlet，**不要用 `schtasks /Query` 文本匹配** ——
中文系统输出是「任务名」不是「TaskName」。（另见 [[cc-connect-log-rotation-silent-failure]]）

关联 [[msys64-cmd-openwith-popup]]
