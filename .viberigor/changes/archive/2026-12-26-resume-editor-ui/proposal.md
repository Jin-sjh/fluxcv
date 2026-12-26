# Proposal

## Why

简历编辑页「编辑模式」现状存在：模块级与条目级同时出现「添加要点/添加段落」入口重复；每条要点常驻「要点/一级」下拉挤压文本区；基本信息字段常驻垃圾桶图标；页面超长且模块不可折叠、无大纲导航、排序仅靠上下箭头；`::education`、`::campus_experience`、`::custom` 等系统标识直接暴露；技能模块混入奖学金/竞赛，教育条目混入项目内容；卡片嵌套边框过多、操作按钮常驻、视觉碎片化。用户要求把编辑模式改为「左侧/顶部大纲导航 + 可折叠模块卡片 + 模板化条目编辑 + 要点自动项目符号 + 悬停操作 + 可选实时预览」，并保持现有数据兼容。

## Classification

- **Type**: feature
- **Level**: L3（C3：跨 `resume-form-editor.tsx`、`resume-editor.tsx`、`resume-source.ts` 三个模块，涉及表单结构、数据适配层与预览联动；R3：改动用户简历编辑核心链路，但仅前端，后端契约与鉴权不变，改动可回退）

## What Changes

P0 必须改造项（全部纳入本次范围）：

1. 模块模板化，去掉重复添加入口：按 `section.key` 归类为 `experience`（教育/实习/工作/项目/校园/研究/其他）、`text`（自我评价等，仅模块级段落，不显示条目卡片和要点下拉）、`tags`（专业技能，仅标签项，不显示条目和要点下拉）、`custom`（自定义，保持通用编辑）。经历类模块内移除模块级「添加要点/添加段落」，只保留条目级「添加要点」；文本/标签类模块不再显示条目卡片和条目级要点编辑器。
2. 重构条目内要点编辑：默认项目符号（bullet），不再每行显示「要点/一级」下拉框；文本输入区占满整行并自动增高；Enter 新增下一条要点，空行 Backspace 删除或与上一条合并；Tab/Shift+Tab 或行首悬浮按钮控制层级；复制、删除、拖拽手柄仅 hover/focus 显示；支持「合并到上一条」与「删除空段落」。
3. 清理常驻删除按钮：基本信息字段删除改为 hover/focus 显示；模块、条目的删除/复制改为 hover 显示或更多菜单；删除有内容的模块/条目提供确认或可撤销提示。
4. 隐藏系统标识，规范模块标题：不直接显示 `::education` 等内部标识，用模板徽章/图标代替或直接隐藏；模块标题保持用户可编辑，标准模块名与自定义副标题分开显示。
5. 增加大纲导航与折叠：桌面端左侧 / 移动端顶部增加简历大纲导航（基本信息、教育经历、项目经历、实践经历、专业技能、荣誉奖项等），支持点击定位、折叠/展开、拖拽排序；模块卡片默认可折叠，折叠态显示「模块名 + 条目数 + 时间范围 + 首行摘要」；模块和条目支持拖拽排序，保留上下箭头作为兜底。
6. 视觉降噪：减少四层嵌套边框，模块用浅色分隔线/留白区分，条目内部去掉多余外框，输入聚焦时高亮；统一按钮层级，主要操作明显，危险操作弱化并 hover 显示；基本信息输入框宽度自适应，超长内容通过悬浮或展开查看。
7. 信息架构修正辅助：专业技能模块只放技能标签/技能描述，荣誉奖项单独成模块支持国家级/省级/校级/院级标签；技能模块检测到「奖学金/竞赛/奖」关键词时给出「迁移到荣誉奖项」提示按钮但不自动删除原内容；对实践经历/校园活动/园科普活动等高度重叠模块提供合并建议或「合并到校园实践」操作，需用户确认。

数据兼容与状态：
- 现有数据中模块级段落/要点、条目级段落/要点、`custom` 模块共存，旧数据能正常加载、编辑、保存，不丢内容。
- 保存格式尽量兼容旧结构；新增字段提供迁移函数和回退逻辑。
- 增加自动保存草稿与明确的保存状态提示，避免「草稿」与「有未保存的修改」同时造成焦虑。
- 成本允许时增加全局撤销/重做；至少支持条目级撤销或删除恢复。

可选增强（P1，本次不做，先完成 P0 后询问是否继续）：右侧固定 A4 实时预览、粘贴大段文字自动拆分为要点、一键「段落转要点」、日期格式规范化、切换模板时自动适配模块顺序与字段显示。

## Existing Behavior To Preserve

1. 源码语法与双向同步不变，任意 key、异常行、未知模块原样往返（`.viberigor/specs/resume-editor/spec.md:10,106`、`frontend/src/lib/resume-source.ts`）。
2. 学校等级标签与 Logo 控件照常工作（`.viberigor/specs/resume-editor/spec.md:201,220`、`frontend/src/components/resume-form-editor.tsx:195-362`）。
3. 只读快照（`submitted`/`archived`）禁用编辑与保存；快捷插入、参考案例、样式工具栏、A4 预览、保存/导出状态提示不变（`frontend/src/app/workspace/resume-editor.tsx`）。
4. 非模板模块、源码模式、双向同步、快捷插入、参考案例、样式工具栏与 A4 预览行为与改动前一致。
5. 基本信息、标题与简介、模块标题/顺序/增删、条目要点与段落增删改不变（同上，`:487-706`）。
6. 前后端数据结构分别定义在 `frontend/src/types/` 与 `backend/app/models/`，手工保持一致，本次仅改前端，不改后端契约。
7. 不引入新依赖，复用 shadcn/ui、lucide-react、Tailwind、Radix UI 等已有组件。

## Acceptance Criteria

1. 经历类模块不再出现模块级「添加要点/添加段落」重复入口，只保留条目级「添加要点」。
2. 文本/标签类模块不再显示条目卡片和要点下拉；文本类仅显示模块级段落，标签类仅显示标签项。
3. 要点行不再常驻「要点/一级」下拉框，文本区占满且不截断，Enter 新增/Backspace 删除或合并/Tab 层级可用。
4. 基本信息字段删除按钮不再常驻，hover/focus 才显示。
5. 内部标识 `::education` 等不再直接暴露给用户，用模板徽章/图标或隐藏代替。
6. 模块可折叠，折叠态有摘要；大纲可定位、可排序。
7. 模块/条目支持拖拽排序，上下箭头仍可用。
8. 旧数据加载、编辑、保存不丢内容。
9. 技能与荣誉可分离，提供迁移提示但不自动删数据。
10. 页面视觉层级减少嵌套边框，常驻操作按钮明显减少。
11. 自动保存/保存状态明确，删除有确认或撤销。
12. `npm run lint`、`npx tsc --noEmit` 均通过（0 错误，Lint 0 警告）；`npm run build` 通过并还原 `frontend/dist`。

## Capabilities

### New Capabilities

None

### Modified Capabilities

- `resume-editor`: 修改「编辑模式」需求，加入模块模板化分类（experience/text/tags/custom）、条目内要点项目符号重构、常驻删除按钮清理、系统标识隐藏、大纲导航与模块折叠、视觉降噪、信息架构修正辅助、自动保存与状态提示。

## Impact

- 直接改动：
  - `frontend/src/components/resume-form-editor.tsx`：重写模块/条目/要点编辑逻辑，拆分 BasicInfoSection、SectionCard、EntryCard、BulletListEditor、ParagraphEditor、TagsEditor、BlocksEditor。
  - `frontend/src/lib/resume-source.ts`：新增 `normalizeModule / denormalizeModule` 前端适配层。
  - `frontend/src/app/workspace/resume-editor.tsx`：左侧/顶部大纲导航、模块折叠联动、保存状态提示优化。
- 调用方：`frontend/src/app/workspace/page.tsx`（挂载 `ResumeEditor`，契约不变）。
- 存量数据：经 `normalizeModule` 加载时适配，`denormalizeModule` 保存时回写原结构，不丢内容；`key`、`title`、`entries`、`blocks`、`basicFields` 等字段保持不变。
- 后端契约：不变，不涉及接口、鉴权、数据结构。
