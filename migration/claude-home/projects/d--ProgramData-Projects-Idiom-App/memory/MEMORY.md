# Memory Index

## Feedback (经验教训)

### 开发流程
- [骨架阶段验收标准](feedback_skeleton_checklist.md) — 必须产出可交互的最小闭环：Tab可切换、按钮可点击、素材数据就绪
- [资源/数据文件同步](feedback_resource_readiness.md) — docs/assets+data 是唯一真相源，凭"文件已存在"跳过是最常见错误
- [UI 质量三大错误](feedback_ui_quality.md) — 硬编码颜色、布局溢出、风格不一致的预防方法
- [Tab 组件规则](feedback_tab_patterns.md) — 条件渲染不用Swiper、AppStorage切Tab不用router、export组件不写占位符
- [Stack 浮层穿透](feedback_touch_blocking.md) — 全屏浮层必须加 hitTestBehavior(Transparent)

### 开发习惯
- [文档与Agent耦合](feedback_doc_agent_coupling.md) — Agent不读的文档就是摆设，只保留 PROMPT.md+CLAUDE.md
- [外部文档获取流程](feedback_external_docs.md) — 官方文档让用户贴内容，不要自己抓取或猜测
- [先查SDK再写代码](feedback_check_sdk_api.md) — API 不确定时先 grep SDK .d.ts，不能猜签名
- [SVG 着色兼容性](feedback_svg_tint_compat.md) — fill-based 图标才能被框架 tint，stroke-only 无法动态变色

### harmonyos-design Skill
- [玻璃材质用 BlurStyle 而非 backdropBlur](feedback_blurstyle_over_backdropblur.md) — 毛玻璃效果必须用 backgroundBlurStyle，坐标映射正确无偏移

## Reference (项目参考)
- [HOS-Ralph 架构](ralph_architecture.md) — 阶段管理架构设计（phases.json + phase_state.json）
- [OpenHarmony 官方设计文档](openharmony_docs_source.md) — 克隆到本地的 56 个结构化 Markdown 设计文档，优于 HTML 爬虫数据
