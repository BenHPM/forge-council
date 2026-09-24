---
name: v5-visual-iteration-2026-07
description: V5项目视觉审查迭代 — 12项代码修复 + uitest兼容发现 + 坐标校准方法
metadata: 
  node_type: memory
  type: project
  originSessionId: 9a694ffe-f164-4fe1-b921-88332a8fcc2f
---

## V5 视觉审查迭代（2026-07-06/07）

### 执行流程
1. 启动模拟器（`Emulator.exe -start "Mate 80 RS"`）
2. 构建（`D:\ProgramData\Huawei\DevEco Studio\tools\hvigor\bin\hvigorw.bat` assembleHap）
3. 卸载旧版→安装HAP→等待35秒DB初始化（31240条成语批量导入）
4. page-crawler 截图23个页面
5. 人工对比截图 vs 原型图，记录差异
6. 修复差异 → 重新构建 → 重新截图验证

### 已修复代码（12项）

#### P0 主Tab修复
1. **InteractivePage** 游戏列表箭头：文字→→SymbolGlyph chevron_right
2. **CategoryPage** 分类卡片增加描述文字（按字数/按主题等）
3. **ProfilePage** 学习统计卡片升级：简单文本→三栏数字（累计答题/正确率/连续天数）
4. **HomePage** 每日名言增加❝❞引号装饰

#### 关键Bug修复
5. **DatabaseHelper** DB导入：synonyms/antonyms数组→join('、')字符串转换
   - idioms.json从index 22990开始synonyms变为array类型
   - 导致批次23000+全部导入失败（RDB TEXT列不接受数组）
   - 修复：`Array.isArray(x) ? x.join('、') : (x ?? '')`

#### uitest兼容性修复
6. **HomePage** 每日成语卡片添加"查看详情 ▸"按钮
   - Column onClick无法被uitest uiInput click触发
   - 添加可见的Row子元素让uitest能定位和点击

#### 导航坐标校准（基于dumpLayout）
7. **visual-review.config.json** 所有子页面坐标校准
   - idiom-detail: 点击"查看详情"(182,1408)
   - quiz: 点击"开始"按钮(660,2237)
   - 游戏列表项: 基于dumpLayout精确bounds计算
   - 难度选项: 练习模式(660,1260)
   - Profile菜单: 基于dumpLayout精确bounds计算

#### 样式修复
8. **IdiomDetailPage** InfoSection标签升级：灰色文字→品牌色胶囊标签
   - maxLines从2改为5，长文本不被截断
9. **HomePage** ItemAlign编译错误修复
10. **ProfilePage** @StorageProp→waitForDb轮询（@ComponentV2不兼容@StorageProp）

### uitest 关键发现
- **Column/Row 的 onClick 无法被 uitest uiInput click 触发**
- 只有 Button、TabBar 等标准可点击组件的 onClick 能被触发
- 解决方案：在需要 uitest 点击的容器中添加 Button 或可见的可点击子元素
- [[tab-navigation-visual-model-lesson]] 记录了 TabBar 毛玻璃问题

### 坐标校准方法
1. 在目标页面停留2秒
2. `hdc shell uitest dumpLayout` 获取布局JSON
3. 解析 JSON 找到目标元素的 bounds `[x1,y1][x2,y2]`
4. 中心坐标 = `(x1+x2)/2, (y1+y2)/2`
5. 更新 visual-review.config.json 的 physical 坐标

### page-crawler 导航现状
- ✅ 4个主Tab：坐标正确
- ✅ idiom-detail：通过"查看详情"按钮导航成功
- ✅ quiz：通过"开始"按钮导航成功
- ✅ difficulty-dragon/merge/quiz2/guess/fill：坐标校准后正确
- ✅ dragon游戏页：可正常导航和截图
- ✅ Profile子页面（learning-record/favorites/wrong-answers/settings/about）：可正常导航
- ⚠️ 连续导航后backAfter可能不精确：游戏页返回后可能回到错误层级

### 待后续处理
1. page-crawler backAfter 多层返回时序问题
2. 连续游戏页面导航的稳定性（merge/quiz2/guess/fill在连续爬取时可能截图重复）
3. DB首次导入性能优化（31240条分批插入需约5秒）

**Why:** 记录V5视觉审查的完整经验和修复列表，避免重复踩坑
**How to apply:** 后续视觉审查时参考uitest兼容性问题和坐标校准方法
