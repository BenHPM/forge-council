# 成长基线（growth baseline）

本文档说明"多专家用得越多越强"这件事**怎么随产品一起升级**：哪些数据以什么形式进仓库、
两台机器各自进化后怎么合并、什么时候该 export 什么时候该 import。

相关：`docs/data-hygiene.md`（数据分层与清理守则）、`docs/deployment.md`（新机迁移）、
`INSTALL.md`（AI 执行手册，B5 会调用这里的命令）。

## 为什么要基线

成长数据活在 `~/.forge-council/growth/`，**不在仓库里**，原因有两条：`experiences.db` 是
44 MB 级二进制（git 无法合并），而且这个目录不可再生。于是出现一个矛盾：

- 新机器 `git clone` 之后，成长层要么是空的，要么只能靠 `migration/` 载荷恢复**一台机器**的状态；
- 但项目的承诺是"用得越多越强"，那么从仓库拉取就应该拿到**累积后的**专家能力，
  而不是"恢复出厂设置后再慢慢长一遍"。

解法是把成长层导出成**文本基线**放进仓库：

```
growth/role_overrides.yaml   L3：进化后的角色视角与提示框架（就是 roles.py 直接读的那份格式）
growth/experiences.jsonl     L1：每行一条经验，按 id 排序
```

导出统一写 **LF**（`newline="
"`）：之前走平台换行，Windows 上每次 `growth-export` 都会
变成整文件 CRLF diff，被 git 归一后又"没有差异"，评审一次单行改动要翻整篇。

文本进 git 带来三件事：能看到 `git log growth/` 里"每一代进化加了什么"；两台机器的改动
是**逐行**的，git 能合并；新机器 clone 完就自带全部历史进化。会话层（按项目隔离的评审
语料）不进这里——它是项目事实，走 `migration/`。

## 删除之后的基线对齐（R5 → `--prune`）

`growth-export` 是**并集**：本地删掉的条目不会从文本基线消失，下一次 `growth-import`
还会把它带回来（2026-10-03 实测：删掉一场重复会话的经验后，基线里那条仍在，import 会复活）。
要让基线也对齐：

```bash
forge-council growth-status --json     # 先看 only_local：必须是 0
forge-council growth-export --prune    # 镜像：基线里本地没有的条目被删掉
forge-council growth-import            # 确认带不回来
```

⚠️ 前提是 `only_local` 为 0。否则 `--prune` 会把**别的机器发布过、你还没吸收**的条目一起
抹掉——"镜像"是双向语义，删除前先吸收。

## 三个命令

```bash
forge-council growth-status    # 本地 vs 基线：pull 会补进什么、push 会发布什么
forge-council growth-export    # 本地 → 基线（然后 git add growth && git commit）
forge-council growth-import    # 基线 → 本地（新机器 / git pull 之后）
```

`--dir` 可指定基线目录（默认是仓库的 `growth/`）。`growth-export --prune` 让基线**镜像**
本机（只有刻意删除才用它，比如清理孤儿经验要传播出去）。

日常循环：

```bash
forge-council discuss "..."            # 用
forge-council calibrate --all          # L2
forge-council evolve --role <name>     # L3
forge-council growth-status            # 看有没有新东西要发布
forge-council growth-export && git add growth && git commit -m "growth: ..." && git push
```

新机器或 `git pull` 之后：

```bash
forge-council growth-status            # 看 pull would add 是不是 0
forge-council growth-import            # 非 0 就吸收
```

## 合并规则：两边都只增，所以并集

### L1 经验（按 `id` 并集）

`id` 是 uuid 派生的主键，永不复用，所以并集不会撞车。**本地行优先**，唯一例外：本地
`calibrated_at` 为空而基线有校准结果时，用基线补齐（校准是人工判断，不会被基线覆盖，
也不会因为本地后到而丢失）。

未知 `role` 的记录跳过而不报错——基线可能由认识更多角色的版本产出，恢复流程不该因此崩。

### L3 角色进化（追加式并集）

`EvolutionWriter` 只会**追加**：

| 位置 | 写法 | 分隔 |
|------|------|------|
| `ROLE_PERSPECTIVES` | 在现有视角末尾追加一句话 | 一个空格 |
| `ROLE_PROMPTS` | 在 `{perspective}` 占位符**之前**插入一段框架 | 段后空行 |

所以两边的值都是"打包基线 + 追加文本"，并集不需要知道两段追加的分界在哪：

- 一边的追加文本已经**逐字出现在**另一边的追加部分里 → 那一边没有新东西，取较长的；
- 否则把两段追加**拼接**起来——这正是 writer 依次应用两边追加会得到的结果。

拼接而不是按最长公共前缀切分，是刻意的取舍。按前缀切分会把共享的开头只留一份、把两个
不同的结尾粘在一起（`Add a required column X. Y.`），等于把两条独立追加悄悄改写成一条；
拼接最多重复一次相同的开头短语，但每条追加都还是作者写的那句话。**重复只是啰嗦，丢一条
追加不是。**

并集是**幂等**的：合并结果同时含有两边的追加，再拿任意一边去合并，都会命中上面的第一条
分支原样返回。这一点是必须的——同步是个循环（import → evolve → export → 另一台再
import → export），不幂等的话每过一轮视角就会长一截。

手改过、或未来版本换了写法的值无法这样合并，此时**报冲突并保留本地**（`conflicts` 列表 +
CLI 输出），绝不猜。`tests/test_growth_sync.py::test_published_baseline_is_mergeable_
against_packaged_roles` 会在真实产物上守住这条前提：如果哪天 writer 不再"只追加"，
测试立刻红。

### 其它顶层键

`role_overrides.yaml` 还可以带 `REVIEW_DIMENSIONS`（`roles.py` 会从这个文件读维度）。
合并会保留并并集**所有**顶层键：一个不认识的键被丢掉，等于 import 时删掉本地自定义维度、
export 时不再发布它。

## 边界

- **永远不要**把 `~/.forge-council` 或 `~/.claude` 提交进仓库（含密钥与 44 MB 数据库）。
  进仓库的只有 `growth/` 这两个文本文件。
- `growth/` 是**产品数据**，改动要有意义：`git log growth/` 就是"这个产品强在哪"的记录。
- `growth-import` 只做并集，不会删本地东西；它只在**确实会改写**本地 `role_overrides.yaml`
  时才备份成 `.bak-<时间戳>`（空操作不留垃圾备份）。
- 发布前先 `growth-status`：`pull would add` 不为 0 说明你还没吸收别人的进化，
  此时 export 是安全的（并集），但先 import 会让本机也立刻用上。
