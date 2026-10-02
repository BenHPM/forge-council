---
name: forgecouncil-migration-review-2026-10
description: 7 专家迁移评审的结论与核实结果；P0 三件已落地(b37cdf5)，引擎侧三件与迁移大改待办
metadata:
  node_type: memory
  type: project
  originSessionId: 843a23e5-5ad8-45a6-b716-806eebbe0730
  modified: 2026-10-02T14:23:48.654Z
---

2026-10-02 用本机（MATEBOOK-X-PRO，provider = cc-switch 的 OpenCode Go）跑了 7 专家 × 3 轮评审，
话题「通过在线仓库迁移这套系统还缺什么」，会话 id `390bebf29602`，报告在
`%TEMP%/forge-council-review/report.md`（388 KB，含简报与证据包）。评审产出 7 条 P0 / 7 条 P1 / 5 条 P2。

**它的结论**：仓库只对「不可变文本」是正确的载体（引擎/skill/`growth/` 文本基线 = 批准）；
密钥与可变实例状态不该走这条路；会话/数据载荷在 P0 闸门落地前暂停迁移。唯一产品级分歧：
WebResearcher 主张把会话库降级为「可丢弃缓存」只迁 `growth/`——会动摇 L2/L3 的"真实底册"承诺，
**这个决定没人拍板，是待办里的第一决策项**。

**我核实后的修正**（模型输出不能当事实）："密钥已入库"不成立（cc-switch 从未被追踪，
载荷里 settings.json 是 `PROXY_MANAGED` 占位符，全历史无真 key）；"载荷无 manifest/hash" 半对
（只有 growth 两个文件有）；"需 tombstone" 半对（pack 已整棵重建，但 restore 仍是只增不删）；
"迁移脚本零测试" 成立（已修）; "project_id 不稳定致 L1 错标" 是旧账（8 月已改 origin 指纹）。

**已落地（batch 1，commit `b37cdf5`，65 条脚本测试 + 445 条 pytest 全绿）**：
① 密钥模式扩到 10 条并**逐条正样本自测**（原来 `oc_sk_`/`ccs-` 两类真前缀全漏），
pack 扫描前先证网、verify 新增 `no credentials in payload`；
② `config.yaml` 入载荷（gitignored 导致它是唯一通道；pack 抄、restore 本地没有才放、verify 缺则 FAIL）；
③ `scripts/test-migration.ps1` 端到端测试台进仓库（含"故意破坏必须 FAIL"用例）；
④ 顺带修：restore 校验不等即中止（原来只警告然后照拷）、pack 在非 git 仓库不再中断。

**已落地（batch 2 + 3）**：
- 输出上限可配（`output_max_tokens`，默认 4096/256/16384）+ **截断聚合到会话层**
  （`partial_reasons` + `completion=partial`）——实测那套上游 7/7 成员与 7/7 摘要全员打满；
- 元评审**模板回显防护**（`is_template_echo`：全 `...` 或 attribution 全是 `RoleN` → 视作解析失败走修复重试）；
- `growth/` 导出改 LF（消除 Windows 上每次导出都整文件 CRLF diff）；
- verify 新增 `data hygiene` 段（R3 空壳 WARN + id / R5 孤儿 FAIL）；
- restore 新增 `-DryRun`：**写原语被替换成记录器**所以物理上写不了（不是逐处判标志位），
  校验仍在前、坏载荷不给计划；已知边界写进文档：**restore 只增不删**（墓碑/-Prune 待决策）。
- 提交：`6069c62`（引擎三件）、`b042d8e`（干跑）。三关全绿：pytest 461、脚本测试 76、verify ALL CHECKS PASSED。

**待办**：
- 迁移通道剩余大改：墓碑语义/`-Prune`（删源端删掉的）、`migration/` 移出源码树
  （现在靠 `testpaths=["tests"]` 打补丁挡 135 个外来测试）、载荷换载体（release artifact/OCI）。
- 决策项：会话层到底迁不迁（见上）、`growth/` 是否要来源签名（SecurityArchitect vs SoftwareDeveloper 分歧）。

相关：[[forgecouncil-payload-scope-2026-10]]、[[forgecouncil-migration-payload-2026-09]]。
