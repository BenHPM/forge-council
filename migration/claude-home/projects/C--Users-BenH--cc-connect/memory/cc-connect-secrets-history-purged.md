---
name: cc-connect-secrets-history-purged
description: 7 个飞书 app_secret 曾泄露在公开 git 历史（2026-09-11 已 filter-repo 抹除并转 private，未轮换）；2026-09-20 用户确认长期私有后，凭据又被有意重新提交进仓库 —— 重新公开前必须先轮换
metadata: 
  node_type: memory
  type: project
  originSessionId: 8e078fe7-5278-4220-8736-819b5dfd7419
  modified: 2026-09-20T06:50:03.604Z
---

# cc-connect 密钥泄露处置（2026-09-11 闭环）

**状态：历史部分已闭环**（旧 blob 已抹除、仓库已转 private）。但 2026-09-20 起凭据又被**有意重新提交**进仓库（v2.12，见下）——若日后仓库重新设为 public，必须先轮换密钥。

## 时间线

1. 发现仓库 BenHPM/cc-connect 为 public，7 个飞书 app_secret 明文存在于 git 历史（config.toml、.notify-bots.json、旧版脚本、versions/ 归档）
2. v2.5（重写后 hash c817b95）先把敏感文件移出版本库 + 新增 config.example.toml + 脚本凭据统一走 .notify-bots.json
3. 用户确认后用 `git filter-repo` 重写全部历史：--invert-paths 删除 config.toml / scripts/.notify-bots.json / versions 路径，--replace-text 把 7 个 secret 在所有 blob 中替换为 `*REMOVED*`；force push master + v2.0 tag（42→39 commits，旧 hash 全部失效：8e08fee→137c33b、eb82aed→c2b91e6、3892c62→c817b95、45512a2→c7e9e78）
4. 验证：全历史 grep 7 个 secret 零命中；本地 config.toml / .notify-bots.json / versions 工作树完好未动
5. 用户同日将仓库转为 private。转私当时 gh 实测仍显示 PUBLIC（设置未生效或缓存），**2026-09-17 用户从仓库页面确认 Private，gh 复核 `{"visibility":"PRIVATE"}`，闭环**
6. **密钥未轮换（用户决策）**：已提醒公开期间存在被第三方抓取的理论可能；重新公开前必须轮换

## v2.12 反转：凭据被有意重新提交（2026-09-20）

v2.5「凭据出库」的代价是新电脑 clone 下来缺 `config.toml` 和 `scripts/.notify-bots.json`，必须手工重建才能跑。用户确认：**当初是误设为 public、当日即改回 private，此后只会保持私有**，因此要求把细节留在仓库里、新机器拉下来即可运行。commit `7f282c5` 把两个文件重新纳入版本库。

- 代价评估过：`config.toml` 全量 key 扫描后，**只有 `app_secret` 是密钥**，无任何模型/网关 API key；`.notify-bots.json` 的 2 个 bot secret 是那 7 个的子集，没有引入新密钥。外泄面就是原来那 7 个。
- `config.toml.*`（备份）仍忽略；`config.example.toml` 保留为结构参考。

**这条比 v2.5 时期的约束更硬**：以前「重新公开要轮换」针对的是**历史 blob**（已被 filter-repo 抹除），现在 secret 明文就在 **HEAD** 里 —— 只要仓库变公开，同一秒就重新暴露。所以改可见性之前**必须先在飞书开放平台轮换全部密钥**，顺序不能反。

## 防复发约定

凭据存两处：`config.toml`（cc-connect 用）+ `scripts/.notify-bots.json`（各通知脚本统一从它读，v2.11 起实际只由 `notify-feishu.psm1` 读）。新增脚本需凭据照此模式，绝不硬编码。**注意：这两个文件自 v2.12 起是入库的**（见上），别再假设它们被 gitignore。

## 操作要点（复用价值）

- filter-repo 重写前 `cp -r .git` 做本地备份，验证（全历史 grep secret 零命中 + 工作树完好）通过后删除备份与替换表
- filter-repo 会移除 origin remote（需重加）并重写 tag（push 要 `--force --tags`）
- 重写使全部旧 commit hash 失效——README/memory 里引用过 hash 的地方要同步更新（commit-map 在 `.git/filter-repo/commit-map`）

关联 [[cc-connect-log-rotation-silent-failure]]
