# Design

## Context

- 当前 `frontend/src/components/resume-form-editor.tsx` 为单一大组件：基本信息、标题与简介、模块卡片（`::key` 暴露、常驻上下移/删除按钮、模块级 `BlocksEditor`「添加要点/添加段落」）、条目卡片（`[key][value]` 行级摊平、常驻「删除条目」）、条目内 `BlocksEditor`（每行「要点/一级」下拉 + 常驻删除按钮、文本区 `min-w-[160px]` 被挤压截断）。
- 数据模型 `frontend/src/lib/resume-source.ts`：`ResumeDocument { basicFields, headline, summary, sections }`，`ResumeSection { key, title, entries, blocks }`，`ResumeEntry { fields, blocks }`，`ResumeBlock { kind, level, text }`。`BlocksEditor` 同时用于模块级段落和条目级要点，层级混乱。
- 预览组件 `frontend/src/components/resume-preview.tsx` 已有 A4 实时预览，可复用；`ResumeEditor` 容器（`frontend/src/app/workspace/resume-editor.tsx`）已有源码/表单双视图、保存状态、脏数据、快捷插入入口，无需新建页面。
- 归档经验 `.viberigor/changes/archive/2026-12-17-resume-editor/knowledge.md`：表单追加模块要滚动到新元素，快捷插入按钮要 `onMouseDown` 保留选区；预览用 React 文本节点渲染，不引入 HTML 注入。本次不改快捷插入，保持 `appendQuickModule` 现有逻辑不动。
- 无前端单测框架，验证用 `npx tsc --noEmit`、`npm run lint`、`npm run build` 与浏览器实际交互走查。

## Goals / Non-Goals

**Goals:**
- 编辑模式改为「大纲导航 + 可折叠模块卡片 + 模板化条目编辑 + 要点自动项目符号 + 悬停操作」，减少重复入口与常驻控件。
- 旧数据加载、编辑、保存不丢内容；不改后端契约、不引入新依赖。
- 响应式与键盘可访问性：focus 可见、Enter/Tab/Backspace 可用、移动端可用。

**Non-Goals:**
- P1 可选增强（右侧固定 A4 实时预览已有、粘贴自动拆分、一键段落转要点、日期规范化、切换模板自动适配）不在本次范围，先完成 P0 后另询问。
- 不打通项目点库，不改后端、源码语法、数据模型与鉴权。
- 不新增持久化字段；新增的 `moduleType` 仅内存使用，不写入序列化输出。

## Impact Analysis

- **Direct changes**:
  - `frontend/src/components/resume-form-editor.tsx`：拆分为 BasicInfoSection、SectionCard、EntryCard、BulletListEditor、ParagraphEditor、TagsEditor、BlocksEditor（文本类段落保留）。
  - `frontend/src/lib/resume-source.ts`：新增 `normalizeModule / denormalizeModule` 前端适配层。
  - `frontend/src/app/workspace/resume-editor.tsx`：左侧/顶部大纲导航、模块折叠联动、保存状态提示优化。
- **Upstream / downstream and interfaces**: `ResumeFormEditorProps`、`ResumeFormEditorHandle` 与 `ResumeDocument` 结构不变；`handleDocChange` 继续调用 `serializeResumeDocument`。
- **Existing data and state**: 不动磁盘数据与快照 `markup`；加载时 `normalizeModule` 按 `section.key` 分类并保留模块级 `blocks` 作为摘要段落；保存时 `denormalizeModule` 回写原结构，`key`/`title`/`entries`/`blocks`/`basicFields` 字段保持不变；只读快照下所有输入与增删按钮继续禁用。

## Decisions

### D1 模块类型分类与入口去重

按 `section.key` 归类：

- `experience`（`education`、`internship_experience`、`work_experience`、`project_experience`、`campus_experience`、`research_experience`、`other_experience`）：结构为「条目 + 条目内要点」。移除模块级 `BlocksEditor`「添加要点/添加段落」，只保留条目级「添加条目」与条目内「添加要点」。
- `text`（`self_evaluation`）：结构为模块级段落（`blocks`），不显示条目卡片和条目级要点编辑器；段落通过 `BlocksEditor`（仅 `paragraph` kind）编辑。
- `tags`（`skills`）：结构为标签/技能项（`entries` 的 `fields` 作为技能项），不显示条目卡片和要点下拉；新增 `TagsEditor`（标签芯片 + 输入框）。
- `custom` 与未知 key：保持通用编辑（条目 + `blocks`），不展示 `::key` 给用户。

放弃「在每个模块顶部都保留「添加要点」」：那是现状的重复入口，与「减少重复入口」目标冲突。

### D2 条目内要点重构

条目内要点编辑器 `BulletListEditor`：
- 默认全部为 `bullet` kind，去掉每行常驻的「要点/一级」下拉框；层级由 Tab/Shift+Tab 或行首悬浮缩进按钮控制（hover/focus 显示）。
- 文本区占满整行，自动增高（`rows` 动态），不再被下拉框挤压截断。
- Enter 新增下一条要点；当前行为空行按 Backspace 删除或与上一条合并；提供「合并到上一条」与「删除空段落」避免孤立碎片。
- 每行的复制、删除、拖拽手柄仅在 hover/focus 时显示；条目级「添加要点」常驻于条目卡片底部。
- 放弃保留「要点/一级」常驻下拉：它占用大量宽度并截断文本，与 P0 目标冲突；层级改为键盘 Tab/Shift+Tab 与悬浮按钮，足够覆盖二级要点场景。

### D3 清理常驻删除按钮

- 基本信息字段：删除按钮（垃圾桶）仅 hover/focus 显示；宽度自适应，超长值 hover 时通过 `title` / 浮层显示完整内容。
- 模块/条目：删除/复制/上下移改为「更多」菜单或 hover 显示，常驻的只保留「添加条目」等主要操作。
- 删除有内容的模块/条目：调用 `window.confirm` 确认；删除成功后在顶部显示「已删除，可撤销」的可撤销提示（短时自动消失），撤销则恢复前一份 `doc`。
- 放弃「全部常驻」：常驻垃圾桶是视觉噪音与误删来源，与 P0 目标冲突。

### D4 隐藏系统标识与规范模块标题

- 不再在 UI 可见区域渲染 `::{section.key}`；改为模板徽章（如「教育经历」「实习经历」）与可编辑标题输入框并列，徽章不可点编辑，标题可编辑；标准模块名（`defaultModuleTitle(key)`）与用户自定义副标题（`section.title`）分开显示，保存时按现有逻辑 `::${key} ${title}` 序列化，用户不可见 `::key`。
- 放弃「直接显示 `::key`」：那是给开发者看的内部标识，用户不应暴露。

### D5 大纲导航与折叠

- `resume-editor.tsx` 左侧栏（桌面）或顶部（移动端）增加 `SectionOutline`：列出基本信息、教育经历、项目经历、实践经历、专业技能、荣誉奖项等，点击定位到对应 `data-resume-section` 锚点；支持模块折叠/展开与拖拽排序。
- `SectionCard` 默认可折叠；折叠态显示「模块名 + 条目数 + 时间范围 + 首行摘要」（摘要取第一条非空条目的入组字段拼接）；展开态显示完整条目编辑。
- 模块与条目支持拖拽排序（HTML5 拖拽或按键盘上下箭头兜底）；上下箭头按钮保留作为兜底，不删除。
- 放弃「只在顶部放大纲」：桌面端左侧大纲更适合长页面定位，移动端改为顶部下拉，保持响应式。

### D6 视觉降噪

- 模块卡片用浅色分隔线/留白区分，取消四层嵌套边框；条目内部去掉多余外框，输入聚焦时用 `ring-2 ring-[#2563EB]` 高亮。
- 按钮层级统一：主要操作（保存、添加条目/要点）用 solid/outline 明显样式；危险操作（删除）弱化为 ghost，hover 前红色隐藏，hover 后显示 `hover:text-red-600`。
- 基本信息输入框宽度自适应（`flex-1 min-w-0`），超长内容通过 hover 浮层或展开查看，避免截断。
- 放弃「保留四层边框」：边框过多导致视觉碎片化，与 P0 目标冲突。

### D7 信息架构修正辅助

- `TagsEditor`（`skills`）仅放技能标签/技能描述；检测到标签文本含「奖学金/竞赛/奖」关键词时，在标签旁显示「迁移到荣誉奖项」提示按钮，点击后弹窗确认「将此技能项迁移到荣誉奖项模块？」，用户确认后在 `honors` 模块新增条目并保留原技能项（不自动删除）；用户取消则不做任何改动。
- `honors` 模块单独成模块，支持国家级/省级/校级/院级标签芯片。
- 对 `campus_experience` / 校园活动 / 园科普活动 等高度重叠模块，在关键词命中时提供「合并到校园实践」操作，需用户确认后才执行合并。
- 放弃「自动迁移」：自动删除或移动用户数据有丢数据风险，与「保持现有数据兼容」冲突，改为提示 + 用户确认。

### D8 自动保存与状态提示

- 保持现有手动「保存」按钮（`handleSave`）作为明确保存入口；新增底部状态栏显示「已保存 HH:MM」/「有未保存的修改」/「保存中…」三种状态，不再同时显示「草稿」与「有未保存的修改」两个焦虑词。
- 放弃「全局撤销/重做」：成本高且需跨组件状态管理库，改为「删除可撤销短时提示」作为最小可行方案，满足「删除有确认或撤销」验收条件。

## Compatibility

- 源码语法与 `serializeResumeDocument` / `parseResumeSource` 不变；`normalizeModule`/`denormalizeModule` 仅在内存层做分类与标题/徽章映射，序列化输出字段与旧结构完全一致，旧数据加载编辑保存不丢内容。
- 只读快照、源码模式、快捷插入、参考案例、样式工具栏与导出不受影响；`ResumeFormEditorProps` 契约不变。
- 无新依赖，复用 shadcn/ui、lucide-react、Tailwind、Radix UI。

## Regression Scope

- `npx tsc --noEmit`、`npm run lint`、`npm run build`（并还原 `frontend/dist`）。
- 浏览器实际走查：经历类模块无模块级添加入口；文本/标签类模块无条目卡片与要点下拉；要点行无常驻下拉且 Enter/Backspace/Tab 可用；基本信息删除 hover 显示；不出现 `::education` 等标识；模块可折叠且折叠态有摘要；大纲可定位与排序；拖拽与上下箭头均可；技能与荣誉分离且有迁移提示；边框与常驻按钮减少；旧数据加载编辑保存不丢内容；删除有确认/撤销。

## Risks / Trade-offs

- 风险：旧数据中模块级 `blocks` 与条目级 `blocks` 混存，`normalizeModule` 需决定哪些保留为摘要、哪些丢弃。对策：全部保留，模块级 `blocks` 作为折叠摘要段落展示，不丢任何文本。
- 风险：拖拽排序在移动端触控体验不一。对策：桌面端优先支持拖拽，移动端保留上下箭头兜底，且大纲导航本身支持点击定位，降低对拖拽的依赖。
- 权衡：条目内层级改为 Tab/Shift+Tab 与悬浮按钮，不再常驻下拉；极少数用户习惯下拉选择层级会有迁移成本，但能显著减少宽度占用与截断。
- 权衡：不引入全局撤销/重做，只做删除可撤销；用户如需更完整的撤销可在 P1 续做。
