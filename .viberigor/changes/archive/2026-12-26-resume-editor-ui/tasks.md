# 任务清单：简历编辑器编辑模式优化（P0）

## [x] 任务 1.1 新增前端数据适配层 normalizeModule / denormalizeModule
Files: `frontend/src/lib/resume-source.ts`
Steps:
- 在 `resume-source.ts` 中新增 `normalizeModule(doc): ResumeDocument`：按 `section.key` 归类为 experience/text/tags/custom，保留模块级 `blocks` 作为摘要段落，不改字段。
- 新增 `denormalizeModule(doc): ResumeDocument`：按原结构回写，`key`/`title`/`entries`/`blocks`/`basicFields` 保持不变。
- 导出两个函数，供 `ResumeFormEditor` / `ResumeEditor` 在加载与保存时调用。
Verify: `npx tsc --noEmit` 退出码 0，0 错误；对含模块级段落、条目级段落、`custom` 模块的样例文档做 `parseResumeSource → normalizeModule → denormalizeModule → serializeResumeDocument` 往返，输出与输入等价。
Depends on: 无

## [x] 任务 1.2 重构基本信息区：删除 hover 显示 + 宽度自适应
Files: `frontend/src/components/resume-form-editor.tsx`
Steps:
- 拆出 `BasicInfoSection` 子组件：标签/值输入，宽度自适应（`flex-1 min-w-0`），超长值通过 `title` 浮层显示完整内容。
- 基本信息字段删除按钮（垃圾桶）仅 hover/focus 显示，非 hover 状态不可见。
- 保持「添加信息项」常驻入口。
Verify: `npx tsc --noEmit`、`npm run lint` 对改动文件无新消息；浏览器走查：未聚焦时不显示垃圾桶，聚焦/移入后显示，超长值 hover 有完整提示。
Depends on: 1.1

## [x] 任务 1.3 重构模块卡片：模板徽章 + 折叠 + 隐藏 ::key
Files: `frontend/src/components/resume-form-editor.tsx`
Steps:
- 拆出 `SectionCard` 子组件：标题输入框、模板徽章（`defaultModuleTitle(key)`）、折叠开关、更多菜单/hover 显示的上下移与删除、删除确认与可撤销提示。
- 不再在 UI 可见区域渲染 `::{section.key}`；改为徽章 + 可编辑标题并列。
- 折叠态显示「模块名 + 条目数 + 时间范围 + 首行摘要」。
Verify: `npx tsc --noEmit`、`npm run lint` 无新消息；浏览器走查：不出现 `::education` 等标识，折叠/展开正常，折叠态有摘要，删除有确认。
Depends on: 1.1

## [x] 任务 1.4 重构条目与要点：条目卡片 + BulletListEditor（项目符号默认，无常驻下拉）
Files: `frontend/src/components/resume-form-editor.tsx`
Steps:
- 拆出 `EntryCard` 子组件：语义字段输入（教育 4 字段 / 经历 4 字段）、Logo、学校标签，不显示模块级「添加要点/添加段落」。
- 拆出 `BulletListEditor` 子组件：默认全部为 `bullet`，去掉每行常驻「要点/一级」下拉；文本区占满整行并自动增高；Enter 新增下一条，空行 Backspace 删除或合并；Tab/Shift+Tab 控制层级；复制/删除/拖拽手柄仅 hover/focus 显示；提供「合并到上一条」与「删除空段落」。
- 条目级「添加要点」常驻于条目卡片底部。
Verify: `npx tsc --noEmit`、`npm run lint` 无新消息；浏览器走查：要点行无常驻下拉，文本区不截断，Enter/Backspace/Tab 均可用，悬浮按钮仅 hover 显示。
Depends on: 1.1, 1.3

## [x] 任务 1.5 新增文本类与标签类模块编辑器
Files: `frontend/src/components/resume-form-editor.tsx`
Steps:
- 新增 `ParagraphEditor`（`text` 类模块）：仅模块级段落，通过 `BlocksEditor`（仅 paragraph kind）编辑，不显示条目卡片和要点下拉。
- 新增 `TagsEditor`（`tags` 类模块）：技能标签芯片 + 输入框，不显示条目和要点下拉。
- 在 `ResumeFormEditor` 渲染时根据 `section.key` 分类分发到 SectionCard/EntryCard/ParagraphEditor/TagsEditor。
Verify: `npx tsc --noEmit`、`npm run lint` 无新消息；浏览器走查：自我评价模块仅显示段落，专业技能模块仅显示标签，均无条目卡片与要点下拉。
Depends on: 1.3, 1.4

## [x] 任务 1.6 左侧/顶部大纲导航 + 模块折叠联动 + 保存状态优化
Files: `frontend/src/app/workspace/resume-editor.tsx`, `frontend/src/components/resume-form-editor.tsx`
Steps:
- 在 `resume-editor.tsx` 左侧栏（桌面）/顶部（移动端）新增 `SectionOutline`：列出模块，点击定位到 `data-resume-section` 锚点；支持折叠/展开与拖拽排序，上下箭头保留为兜底。
- `SectionCard` 折叠状态随大纲联动；展开/折叠后摘要更新。
- 底部状态栏显示「已保存 HH:MM」/「有未保存的修改」/「保存中…」三种状态，不再同时显示「草稿」与「有未保存的修改」。
Verify: `npx tsc --noEmit`、`npm run lint` 无新消息；浏览器走查：大纲点击可定位，模块可折叠且联动，保存状态三种显示互斥。
Depends on: 1.3, 1.5

## [x] 任务 1.7 信息架构修正：技能/荣誉分离 + 迁移提示 + 合并建议
Files: `frontend/src/components/resume-form-editor.tsx`
Steps:
- `TagsEditor` 检测标签含「奖学金/竞赛/奖」关键词时，显示「迁移到荣誉奖项」提示按钮；点击后弹窗确认，用户确认时在 `honors` 模块新增条目，原技能项保留，取消则不做改动。
- `honors` 模块单独成模块，支持国家级/省级/校级/院级标签芯片。
- 对 `campus_experience` / 校园活动 / 园科普活动 等高度重叠模块关键词命中时，提供「合并到校园实践」操作，需用户确认。
Verify: `npx tsc --noEmit`、`npm run lint` 无新消息；浏览器走查：技能模块输入奖学金关键词出现迁移按钮，确认后在荣誉模块新增且原项保留；取消无改动。
Depends on: 1.5

## [x] 任务 1.8 集成回归：视觉降噪 + 旧数据兼容 + 检查命令
Files: `frontend/src/components/resume-form-editor.tsx`, `frontend/src/lib/resume-source.ts`, `frontend/src/app/workspace/resume-editor.tsx`
Steps:
- 减少嵌套边框：模块用浅色分隔线/留白，条目内部去掉多余外框，输入聚焦高亮；危险操作弱化并 hover 显示。
- 旧数据兼容回归：含模块级段落、条目级段落、`custom` 模块的样例文档加载编辑保存不丢内容。
- 运行 `npx tsc --noEmit`、`npm run lint`、`npm run build`，通过后按规则还原 `frontend/dist`。
Verify: 三项检查命令全部通过；旧数据样例文档往返不丢内容；浏览器走查全部 P0 验收条件。
Depends on: 1.1–1.7

## [x] 集成检查组（P0 验收逐条取证）
Files: 无（沿用上述任务验证记录）
Steps:
- 对照验收清单 1–11 条，在 `verification.md` 中逐条填写证据与结论。
Verify: 11 条验收均有对应证据；无新增失败。
Depends on: 1.8
