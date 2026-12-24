# Proposal

## Why

用户指出简历编辑页「编辑模式」把每行内容变成了一个编辑框，并不是按项目结构等构建的。经核对，`99c1865:.viberigor/specs/resume-editor/spec.md:106` 的「表单与源码双向同步」只要求「模块内条目（字段可增删改、条目可增删）」与双向同步，并未规定 `[key 输入][value 输入]` 或「条目 N」抬头；行级摊平、裸 key 暴露与固定抬头是 `frontend/src/components/resume-form-editor.tsx:779-828` 的实现现状。因此本次是「改需求 + 改实现」，不是修实现偏差或渲染错乱：用户要的是按简历模块类型组织的语义表单，不做这项改动，编辑模式就无法按教育/项目经历的结构填写。

## Classification

- **Type**: feature
- **Level**: L2（C2：仅 `resume-form-editor.tsx` 一个前端组件与 `resume-editor` 一份规格；R1：不改接口、不改数据结构、不改鉴权、不改源码语法，回退=还原前端源码）

## What Changes

1. 编辑模式按模块类型提供语义表单：教育经历（`education`）显示「学校／专业／学历／时间」，六类经历模块（`internship_experience`、`work_experience`、`project_experience`、`campus_experience`、`research_experience`、`other_experience`）显示「组织／项目／角色／时间」；模板字段用中文标签，不向用户暴露裸 key。
2. 模板字段固定全显示；源码中缺失的字段显示为空输入框，填写后按模板顺序写回 `@[key](值)`，空值不写入源码。
3. 语义模板条目的卡片抬头改为可读摘要（按非空字段以「 · 」拼接，如「南京大学 · 地球探测与信息技术 · 硕士 · 2024.09 - 2027.06」），全部为空时回退「教育经历条目 N／经历条目 N」；不套用预览的浅色底条样式。
4. 模板外字段（`logo`、`tags`、`city` 及任意自定义 key）收进默认折叠的「其他字段」，展开后仍可增删改，保留原 key/value 编辑能力；学校等级标签与 Logo 控件保持在语义条目内。
5. 非模板模块（技能、荣誉、证书与语言、求职意向、自我评价、自定义及未知模块）仍保持现有「条目 N + `[key][value]`」编辑方式。

## Existing Behavior To Preserve

1. 源码语法与双向同步不变，任意 key、异常行、未知模块原样往返（`.viberigor/specs/resume-editor/spec.md:10,106`、`frontend/src/lib/resume-source.ts`）。
2. 学校等级标签与 Logo 控件照常工作（`.viberigor/specs/resume-editor/spec.md:201,220`、`frontend/src/components/resume-form-editor.tsx:195-362`）。
3. 只读快照（`submitted`/`archived`）禁用编辑与保存；快捷插入、参考案例、样式工具栏、A4 预览、保存/导出状态提示不变（`frontend/src/app/workspace/resume-editor.tsx`）。
4. 非模板模块仍保持「条目 N + `[key][value]`」编辑方式（`frontend/src/components/resume-form-editor.tsx:707-865`）。
5. 基本信息、标题与简介、模块标题/顺序/增删、条目要点与段落增删改不变（同上，`:487-706`）。

## Acceptance Criteria

1. 教育模块条目显示「学校／专业／学历／时间」4 个中文标签输入框，经历模块条目显示「组织／项目／角色／时间」4 个中文标签输入框，均不出现 `school` 等裸 key 作为可见标签。
2. 源码中缺失的模板字段显示为空输入框；填入后切到源码模式出现对应 `@[key](值)`，清空后该字段不出现在源码中；模板字段顺序固定。
3. 语义模板条目的抬头按非空字段以「 · 」拼接；全部为空时显示「教育经历条目 N／经历条目 N」。
4. 模板外字段默认折叠，展开后可增删改，修改后源码往返不丢字段；学校标签与 Logo 控件在语义条目内可正常操作。
5. 非模板模块、只读快照、源码模式、双向同步、快捷插入、参考案例、样式工具栏与 A4 预览行为与改动前一致。

## Capabilities

### New Capabilities

None

### Modified Capabilities

- `resume-editor`: 修改「表单与源码双向同步」需求，加入按模块类型的语义字段表单、可读摘要抬头、模板外字段折叠区与非模板模块通用编辑的区分。

## Impact

- 直接改动：`frontend/src/components/resume-form-editor.tsx`。
- 调用方：`frontend/src/app/workspace/resume-editor.tsx`（`form` 模式挂载 `ResumeFormEditor`，`handleDocChange` 序列化回 `sourceText`），契约 `ResumeFormEditorProps` 与 `ResumeFormEditorHandle` 不变。
- 存量数据：无迁移；现有简历源码按 `parseResumeSource` 解析后直接呈现在语义模板中，未识别字段落入「其他字段」；预览与后端导出不受影响。
