- [NoteForge 项目](noteforge-project.md) — v5.1.0 架构全景 + 关键约定 + 模块地图
- [后续迭代路线](noteforge-roadmap.md) — 5 梯队优化方向（测试补全→大文件拆分→测试重组→架构优化→质量增强）
- [飞书同步修复](noteforge-feishu-sync-fix.md) — 2026-06-16 修复 quote/list/code block 兼容性，22/22 同步成功
- [v5.1 收尾](noteforge-v5.1-cleanup-2026-07-09.md) — feishu_sync+compare 迁入包、101 新测试、425 全通过、scripts/ 清理
- [Git 工作流教训](git-workflow-lesson.md) — 本地是 source of truth，远程只是备份，绝不用 reset 对齐远程，force push 即可
- [LLM 评审验证](llm-eval-validation-2026-07-15.md) — 5 文档实测 CV<15% 通过 + 条件触发方案 + 启发式护栏 M1-M4
- [CLI 可靠性计划](cli-reliability-plan-impl.md) — 阶段 0-2 实现（18 缺口修 12 + 270 新测试 + 8459 行新增）
- [飞书分类截胡修复](feishu-category-fix-2026-08.md) — exclude 模式 + YAML 重排 + 跨域截胡防护
- [飞书分页修复](feishu-list-pagination-fix-2026-08.md) — list_child_nodes 无翻页→超50篇重复创建/误报缺失，加翻页+删除重试+clean-title匹配
- [飞书同步慢/卡排查](feishu-sync-slow-hang-2026-08-09.md) - 同步没坏是慢：_collect_all_titles 递归 ~880 次 API + 主循环每篇 list；has_child 字段可省绝大多数调用

- [流水线实测发现](noteforge-pipeline-test-2026-08-09.md) - 5h访谈全流程实测：ASR 4x变慢+末块截断无重试+R11同音字误报+缓存未生效
- [cc-switch 声明式模型配置](cc-switch-declarative-model-config-2026-08-10.md) - served_model 声明 + model_pricing 配置覆盖 + 缓存警告分级，切换模型无需改代码
- [门禁误报修复](noteforge-gate-fp-fix-2026-08-10.md) - 7h访谈实测：R3反转逻辑缺陷+R9引用被打分+R11/R12碎片+gate fatal过严 → 修后 0.98 通过
- [飞书 dry-run 预览失真修复](feishu-dryrun-readonly-2026-08-10.md) - dry-run 全 mock 的预览不可信 → readonly 模式（GET 真实+写 mock），预览 4 新增==真实同步 4 篇
- [私有仓库配置同步](noteforge-private-repo-config-sync.md) - 仓库转 private：.env 与配置随仓库同步，clone 即用；转 public 前须轮换密钥
- [装配契约 bootstrap](noteforge-bootstrap.md) - 新机器 AI 驱动装配：清单+引擎，Phase 0-4 完成；解释器策略 3.10–3.12（方案 A）；冷启动禁 import infra barrel；探活连接要 RST 关闭；本地 clone 即可演练冷启动
- [机器接口文件必须纯 ASCII](machine-interface-files-must-be-ascii.md) - requirements*.txt / *.bat 里放中文会让 pip（按本地代码页解码）和 cmd.exe 在解析阶段就炸，只有新机器才踩到
- [人工环节的取舍](human-handoff-preferences.md) - 需要人配合的第三方软件只记"提示+验证"，不追下载地址；能二选一就二选一

