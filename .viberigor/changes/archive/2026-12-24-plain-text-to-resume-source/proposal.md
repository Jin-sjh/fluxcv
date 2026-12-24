# Proposal

## Why

用户打开一份由完整简历导入（`POST /api/import/{user_id}/source`）保存的纯文本简历后，发现编辑模式显示「还没有基本信息项」、标题为空、正文被一行行塞进「简介段落」，教育/项目等模块完全丢失；若在编辑模式改动任意字段并保存，`serializeResumeDocument` 会把整份简历压平为简介段落，造成结构不可逆丢失。

根因已核实：`frontend/src/app/workspace/resume-editor.tsx:204-212` 对任何简历都调用 `parseResumeSource(source.content)`，而 `frontend/src/lib/resume-source.ts:206-296` 只识别 `@[key](值)`、`::模块`、`- 要点` 语法；纯文本 `markup`（如 `backend/data/resumes/user_1798036151206_c5n1pm.json` 中的 `教育经历`、`南京⼤学 · 地球探测与信息技术 · 硕⼠ 2024.09 - 2027.06`）不含源码记号，全部落入 `doc.summary`。后端 `GET /api/resumes/{user_id}/{resume_id}/source` 按 `.viberigor/specs/resume-import/spec.md:83` 必须逐字返回原文，不能由后端直接改写。

不做这项改动，用户导入的纯文本简历无法在编辑模式按模块结构化编辑，且一编辑就会丢失原有排版结构。

## Classification

- **Type**: feature
- **Level**: L2（C2：一个前端纯函数模块 + `resume-editor.tsx` 加载分支；R1：不改后端接口、不改数据结构、不改鉴权、不改导入的逐字保存契约；回退=还原前端源码与规格变更）

## What Changes

1. 新增前端纯文本→源码转换纯函数（`frontend/src/lib/plain-text-to-source.ts`）：检测源码格式记号，非源码格式时做 NFKC 归一化、去 NUL/控制字符、PDF 折行合并、错位基本信息块归位、中文模块标题映射为 `::education`／`::project_experience`／`::internship_experience`／`::work_experience`／`::campus_experience`／`::research_experience`／`::other_experience`／`::skills`／`::honors`／`::certificates`／`::self_evaluation`、项目/教育抬头行拆成 `@[key](值)`、要点行（含 `· ` 前缀）转为 `- ` 要点、其余行保留为段落块。
2. `resume-editor.tsx` 加载时若 `source.content` 不是源码格式，就在前端内存把 `doc` 设为 `parseResumeSource(convert(source.content))`，`sourceText` 同步为转换结果；**不自动保存**，未点保存前后端 `markup` 仍逐字为原文。
3. 源码模式展示转换后的源码，编辑模式呈现语义表单（教育/经历模块套用既有语义模板）；用户点「保存」时把转换后的源码写回 `markup`，此后按正常源码简历编辑。

## Existing Behavior To Preserve

1. `POST /api/import/{user_id}/source` 与 `GET /api/resumes/{user_id}/{resume_id}/source` 的逐字保存/逐字返回契约不变（`.viberigor/specs/resume-import/spec.md:83`）。
2. 源码简历加载、编辑、预览、保存、导出、双向同步与语义模板表单行为完全不变（`.viberigor/specs/resume-editor/spec.md:10,106,108`）。
3. 只读快照（`submitted`/`archived`）禁用编辑与保存；快捷插入、参考案例、样式工具栏、场景选择、A4 预览与 `frontend/dist` 还原约定不变（`frontend/src/app/workspace/resume-editor.tsx:225,274-281,462-570`）。
4. 无 LLM Key 时编辑页全部功能可用；转换纯函数不调用后端或 LLM。

## Acceptance Criteria

1. 打开纯文本 `markup` 的简历草稿，编辑模式显示「基本信息」（姓名、年龄、电话、邮箱、政治面貌、籍贯等）与「标题与简介」，并显示教育/项目/实践/专业技能等模块卡片，不再出现「还没有基本信息项」或整篇每行塞进简介段落。
2. 教育经历条目显示「学校／专业／学历／时间」语义字段，经历条目显示「组织／项目／角色／时间」语义字段，抬头为可读摘要；条目要点以「要点文本」输入框呈现。
3. 源码模式可见转换后的 `@[key](值)`、`::模块`、`- 要点` 源码，且与编辑模式表单双向同步；切换模式不丢内容。
4. 打开纯文本简历后未点保存时，不发起任何 `PUT /api/resumes/{user_id}/{resume_id}/source` 请求，`GET .../source` 仍逐字返回原文。
5. 用户点「保存」后，`PUT` 请求体为转换后的源码，`GET .../source` 与 `export?format=markup` 返回该源码，刷新页面后编辑模式仍为结构化模块。
6. 源码简历（含 `@[` 或 `::` 记号）与空简历加载、解析、双向同步、保存、只读行为与改动前逐字一致；中文模块标题、PDF 折行与错位基本信息块（如正文中间插入的姓名/联系方式/「教育经历」标题）在转换后归位，不丢原始文字内容。

## Capabilities

### New Capabilities

None

### Modified Capabilities

- `resume-editor`: 修改「表单与源码双向同步」需求，增加「非源码格式的纯文本简历在编辑模式加载时内存转换为源码格式呈现，不自动保存，保存时才写回」的场景（不改既有源码语法与双向同步规则）。

## Impact

- 直接改动：`frontend/src/lib/plain-text-to-source.ts`（新增）、`frontend/src/lib/plain-text-to-source.test.ts`（新增）、`frontend/src/app/workspace/resume-editor.tsx`、`frontend/src/lib/resume-source.ts`（仅导出 `escapeDirective`/`escapeLine` 供转换器复用）、`frontend/tsconfig.json`（启用 `allowImportingTsExtensions` 让 tsc 接受 `.ts` 扩展名导入）、`.viberigor/changes/plain-text-to-resume-source/specs/resume-editor/spec.md`。
- 调用方：`ResumeFormEditor` 与 `ResumeCodeEditor` 契约不变；`parseResumeSource` / `serializeResumeDocument` 行为不变；`backend/` 零改动。
- 存量数据：已保存的纯文本 `markup` 不自动迁移；用户打开并保存后才转换为源码格式。未打开/未保存的简历保持原样。
