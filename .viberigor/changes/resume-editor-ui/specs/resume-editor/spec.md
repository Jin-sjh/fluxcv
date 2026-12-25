# Spec Delta

## MODIFIED Requirements

### Requirement: 模块模板化与入口去重
编辑模式的 `ResumeFormEditor` 按 `section.key` 将模块归为四类，并据此决定显示哪些编辑入口：

- `experience`（`education`、`internship_experience`、`work_experience`、`project_experience`、`campus_experience`、`research_experience`、`other_experience`）：结构为「条目 + 条目内要点」。移除模块级「添加要点/添加段落」按钮，只保留条目级「添加条目」与条目内「添加要点」。
- `text`（如 `self_evaluation`）：结构为模块级段落（`blocks`），不显示条目卡片和条目级要点编辑器；段落通过保留的 `BlocksEditor`（仅 `paragraph` kind）编辑。
- `tags`（`skills`）：结构为标签/技能项（`entries` 的 `fields` 作为技能项），不显示条目卡片和要点下拉；通过新增 `TagsEditor` 编辑。
- `custom` 与未知 key：保持通用编辑（条目 + `blocks`），不向用户暴露 `::key`。

模块标题保持用户可编辑；标准模块名（`defaultModuleTitle(key)`）与自定义副标题（`section.title`）分开显示，用模板徽章代替 `::key` 标识。

#### Scenario: 经历类模块无模块级添加入口
- **WHEN** 打开一份含 `education` 模块的草稿，进入编辑模式
- **THEN** 该模块内不出现「添加要点」与「添加段落」按钮，仅出现条目卡片与每条条目的「添加要点」

#### Scenario: 文本类模块仅显示段落
- **WHEN** 打开一份含 `self_evaluation` 模块的草稿
- **THEN** 该模块不显示条目卡片与要点下拉，仅显示模块级段落编辑区

#### Scenario: 标签类模块仅显示标签
- **WHEN** 打开一份含 `skills` 模块的草稿
- **THEN** 该模块不显示条目卡片与要点下拉，仅显示技能标签芯片与输入框

#### Scenario: 不暴露系统标识
- **WHEN** 渲染任意模块标题区
- **THEN** 不出现 `::education`、`::campus_experience`、`::custom` 等内部标识，改为模板徽章与可编辑标题

### Requirement: 条目内要点重构（项目符号默认，无常驻下拉）
条目内要点编辑器 `BulletListEditor` 默认全部为 `bullet` kind：

- 不再每行显示「要点/一级」下拉框；层级由 Tab/Shift+Tab 或行首悬浮缩进按钮控制（hover/focus 显示）。
- 文本输入区占满整行并自动增高，不被下拉框挤压截断。
- Enter 新增下一条要点；当前行为空行按 Backspace 删除或与上一条合并；提供「合并到上一条」与「删除空段落」。
- 每行的复制、删除、拖拽手柄仅在 hover/focus 时显示；条目级「添加要点」常驻于条目卡片底部。

#### Scenario: 要点行无常驻下拉且文本区占满
- **WHEN** 编辑一条经历条目的要点列表
- **THEN** 每行没有「要点/一级」下拉框，文本输入区占满整行且不截断，Enter 新增下一条，空行 Backspace 删除或合并

#### Scenario: 悬浮操作按钮
- **WHEN** 鼠标移入/移出某条要点行
- **THEN** 复制、删除、拖拽手柄仅在 hover/focus 时显示，非 hover 状态下不可见

### Requirement: 清理常驻删除按钮
- 基本信息字段删除按钮仅 hover/focus 显示；宽度自适应，超长值 hover 时通过 `title` 浮层显示完整内容。
- 模块/条目的删除/复制改为「更多」菜单或 hover 显示，常驻的只保留主要操作。
- 删除有内容的模块/条目时调用 `window.confirm` 确认；删除成功后顶部显示「已删除，可撤销」可撤销提示，点击撤销恢复前一份 `doc`。

#### Scenario: 基本信息删除 hover 显示
- **WHEN** 鼠标不在基本信息字段上
- **THEN** 该字段后的垃圾桶图标不可见；移入或聚焦该字段时垃圾桶图标出现

#### Scenario: 删除有内容模块有确认
- **WHEN** 点击删除含条目的模块
- **THEN** 先弹出确认对话框，用户确认后才删除；删除后顶部出现「已删除，可撤销」提示

### Requirement: 大纲导航与模块折叠
- 桌面端左侧 / 移动端顶部增加 `SectionOutline` 大纲导航：列出基本信息、教育经历、项目经历、实践经历、专业技能、荣誉奖项等，点击定位到对应 `data-resume-section` 锚点；支持模块折叠/展开与拖拽排序。
- `SectionCard` 默认可折叠；折叠态显示「模块名 + 条目数 + 时间范围 + 首行摘要」；展开态显示完整条目编辑。
- 模块与条目支持拖拽排序，保留上下箭头作为兜底。

#### Scenario: 大纲可定位与排序
- **WHEN** 点击大纲中的某个模块名
- **THEN** 页面滚动并高亮对应模块卡片；拖拽大纲项可调整模块顺序

#### Scenario: 模块折叠态有摘要
- **WHEN** 折叠一个含 3 条条目的模块
- **THEN** 折叠态显示「模块名 + 3 条 + 时间范围 + 首行摘要」

### Requirement: 视觉降噪
- 模块卡片用浅色分隔线/留白区分，取消四层嵌套边框；条目内部去掉多余外框，输入聚焦时高亮。
- 按钮层级统一：主要操作明显，危险操作弱化并 hover 显示。
- 基本信息输入框宽度自适应，超长内容通过 hover 浮层或展开查看，避免截断。

#### Scenario: 常驻操作按钮减少
- **WHEN** 浏览编辑页
- **THEN** 可见的常驻垃圾桶图标与嵌套边框层级明显少于改动前

### Requirement: 信息架构修正辅助
- `tags`（专业技能）模块只放技能标签/技能描述；检测到标签含「奖学金/竞赛/奖」关键词时，给出「迁移到荣誉奖项」提示按钮，点击后用户确认才在 `honors` 模块新增条目，原技能项保留（不自动删除）。
- `honors`（荣誉奖项）单独成模块，支持国家级/省级/校级/院级标签芯片。
- 对 `campus_experience` / 校园活动 / 园科普活动 等高度重叠模块，关键词命中时提供「合并到校园实践」操作，需用户确认后才执行。

#### Scenario: 技能模块检测到奖学金关键词给出迁移提示
- **WHEN** 在专业技能模块输入含「奖学金」的标签
- **THEN** 标签旁显示「迁移到荣誉奖项」按钮，点击后弹窗确认；用户确认时在荣誉奖项模块新增条目，原技能项保留；用户取消时不做任何改动

### Requirement: 旧数据兼容与保存状态
- 新增前端适配层 `normalizeModule / denormalizeModule`：加载时按 `section.key` 分类并保留模块级 `blocks` 作为摘要段落；保存时回写原结构，`key`/`title`/`entries`/`blocks`/`basicFields` 字段保持不变，旧数据加载编辑保存不丢内容。
- 保持现有手动「保存」按钮；底部状态栏显示「已保存 HH:MM」/「有未保存的修改」/「保存中…」三种状态，不再同时显示「草稿」与「有未保存的修改」。

#### Scenario: 旧数据加载编辑保存不丢内容
- **WHEN** 加载一份含模块级段落、条目级段落、`custom` 模块的旧简历，在编辑模式修改后保存
- **THEN** 切回源码模式与预览，所有原文字内容保留，`key`/`title`/`entries`/`blocks` 结构等价

## Existing Behavior To Preserve

- 源码语法与 `serializeResumeDocument` / `parseResumeSource` 不变；`normalizeModule`/`denormalizeModule` 仅在内存层做分类，序列化输出字段与旧结构完全一致。
- 只读快照（`submitted`/`archived`）禁用编辑与保存；快捷插入、参考案例、样式工具栏、A4 预览、保存/导出状态提示不变。
- 非模板模块、源码模式、双向同步、快捷插入、参考案例、样式工具栏与导出行为与改动前一致。
- 基本信息、标题与简介、模块标题/顺序/增删、条目要点与段落增删改不变。

## Capabilities

### Modified Capabilities

- `resume-editor`: 修改「编辑模式」需求，加入模块模板化分类、条目内要点项目符号重构、常驻删除按钮清理、系统标识隐藏、大纲导航与模块折叠、视觉降噪、信息架构修正辅助、保存状态提示。

## Compatibility

- 无新依赖，复用 shadcn/ui、lucide-react、Tailwind、Radix UI；前后端数据结构手工保持一致，本次仅改前端，不改后端契约。
