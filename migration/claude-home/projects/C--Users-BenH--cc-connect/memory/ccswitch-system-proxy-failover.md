---
name: ccswitch-system-proxy-failover
description: cc-switch 走 Windows 系统代理（WinINET）转发上游请求；Clash 节点故障时境外 provider 全断但国内 provider 正常，排查入口是 Clash sidecar 日志
metadata: 
  node_type: memory
  type: project
  originSessionId: 55487aa7-3490-4d86-9959-f5223c96e832
  modified: 2026-09-27T08:59:28.923Z
---

cc-switch（v3.20.3，监听 127.0.0.1:15721）的**上游转发走 Windows 系统代理**（WinINET `ProxyEnable=1` → Clash `127.0.0.1:7897`），reqwest system-proxy 行为。已排除：环境变量（用户级/进程级均无 proxy）、TUN（verge.yaml `enable_tun_mode: false`、无 TUN 网卡）、WinHTTP（直连）、自身 db 配置（settings 表无 proxy key）。

**Why:** 2026-09-27 Command Code 订阅（余量充足）38 连败"上游连接失败"，failover 到火山CodingPlan。根因：Clash MATCH 兜底节点 NCloud（cloud9-easia-b.orbit-clouds.com:739 → 111.29.20.107）昨夜挂掉，**Clash 全部境外流量断**（含 crl3.digicert.com 证书 CRL），国内地址走 DIRECT 不受影响。curl 直连测试会"假通"——curl 不读 WinINET 系统代理，与 cc-switch 行为不一致。

**How to apply:**
- 排查"某 provider 有余量却连不上"：先看 `~/.cc-switch/logs/cc-switch.log`（FWD-001/CB-001 熔断日志）确认失败模式，再看 **Clash sidecar 日志** `~/AppData/Roaming/io.github.clash-verge-rev.clash-verge-rev/logs/sidecar/sidecar_latest.log` grep 域名——里面直接记进程名、匹配规则、节点、底层 dial 错误，一步定位。
- cc-switch 故障转移队列存在 providers 表 `in_failover_queue`+`sort_index`（当前：Command Code #1 → 火山CodingPlan #2），`proxy_config.auto_failover_enabled=1`；熔断 8 败开、90s 半开探测。
- 修复优先换 Clash 节点；可选给具体域名加 DIRECT 规则使其不依赖节点。
- 相关：[[cc-connect-empty-response-fix]]、[[windows-schtasks-logon-elevation-and-repetition]]
