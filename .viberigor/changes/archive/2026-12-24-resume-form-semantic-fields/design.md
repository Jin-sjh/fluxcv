# Design

## Context

- 99c1865 的编辑模式 `frontend/src/components/resume-form-editor.tsx` 将 `ResumeDocument` 的 `entry.fields` 原样渲染为 `[key 输入][value 输入]`，条目抬头固定「条目 N」；`99c1865:.viberigor/specs/resume-editor/spec.md:106` 只要求「模块内条目（字段可增删改、条目可增删）」与双向同步，并未规定这种行级摊平。本次要改的是需求与实现，不是修实现偏差。
- 已有雏形：`preferredEntryKeys`（`resume-form-editor.tsx:55-61`）已按 `education` 与六类经历模块给出默认字段顺序；`SchoolTagsEditor`（`:195-281`）与 `EntryLogoControl`（`:283-362`）已实现标签与 Logo 控件；`FIELD_LABELS`（`resume-source.ts:82-93`）提供常见 key 的中文名。
- 归档经验 `.viberigor/changes/archive/2026-12-17-resume-editor/knowledge.md`：表单追加模块要滚动到新元素，快捷插入按钮要 `onMouseDown` 保留选区；预览用 React 文本节点渲染，不引入 HTML 注入。本次不新增快捷插入交互，保持 `appendQuickModule` 现有的 `scrollToLastRef` 逻辑不动。
- 无前端单测框架（`frontend/package.json` 无 vitest/jest），验证用 `npx tsc --noEmit`、`npm run lint`、`npm run build` 与浏览器端实际交互走查。

## Goals / Non-Goals

**Goals:**

- 让教育经历与六类经历模块在编辑模式下按语义结构呈现（中文标签 + 固定字段顺序 + 可读摘要抬头），不暴露模板字段的裸 key。
- 保持源码往返无损：语义字段按原顺序写回，模板外字段可展开编辑，不丢任何 key。

**Non-Goals:**

- 不打通项目点库（`Project` / `ExperiencePoint`），不改后端、源码语法、数据模型与鉴权。
- 不为技能、荣誉、证书、求职意向、自我评价、自定义与未知模块定义语义模板。

## Impact Analysis

- **Direct changes**: `frontend/src/components/resume-form-editor.tsx`；`.viberigor/changes/resume-form-semantic-fields/specs/resume-editor/spec.md`；`frontend/src/app/workspace/resume-editor.tsx` 不变。
- **Upstream / downstream and interfaces**: `ResumeFormEditorProps`、`ResumeFormEditorHandle` 与 `ResumeDocument` 结构不变；`handleDocChange` 继续调用 `serializeResumeDocument`。
- **Existing data and state**: 不动磁盘数据与快照 `markup`；现有源码在编辑模式中按模板字段 + 折叠「其他字段」重新分组呈现，切回源码模式仍等价；只读快照下所有输入与增删按钮继续禁用。

## Decisions

### D1 语义模板与固定字段顺序

实现 `SEMANTIC_TEMPLATES: Record<string, ReadonlyArray<SemanticFieldSpec>>`（`preferredEntryKeys` 由它派生）：

- `education`: `school` 学校、`major` 专业、`degree` 学历、`time` 时间
- `internship_experience` / `work_experience` / `project_experience` / `campus_experience` / `research_experience` / `other_experience`: `organization` 组织、`project` 项目、`role` 角色、`time` 时间

模板字段全部显示；源码缺失的字段以空值呈现。写入时按模板顺序更新 `entry.fields`：模板字段有值则保留/新增，空值则移除；模板外字段保持原有顺序追加在后。放弃「只显示已有字段」：那会迫使记住 key 才能补字段，不能解决结构感问题。

### D2 条目抬头摘要

`entrySummary(entry, template)`：对模板字段按模板顺序取非空末值（`lastFieldValue`，与预览 `values.set()` 取末值口径一致）以「 · 」拼接；全空时回退 `教育经历条目 N` 或 `经历条目 N`（按 `sectionKey === "education"` 区分）。非模板模块仍显示「条目 N」。放弃带预览浅色底条样式：编辑区与预览保持视觉区分，不引入额外样式耦合。

### D3 模板外字段折叠区

模板字段之外的 `entry.fields`（含同 key 重复项的其余条目）归入「其他字段」，`<details>` 默认折叠并显示非空额外字段数量（如「其他字段 (2)」），非模板模块不套用此区。展开后沿用现有 `[key 输入][value 输入][删除]` 与「添加字段」按钮；「添加字段」在模板模块中生成不与模板字段和现有字段冲突的 `field_N` key，`withExtraFields` 对改写成模板 key 或重复 key 的输入自动避让为 `field_N`，避免编辑模板字段时丢字段。放弃只读展示：那会收窄 `.viberigor/specs/resume-editor/spec.md:106` 的「字段可增删改」现有能力。

### D4 保留控件与只读语义

`SchoolTagsEditor`、`EntryLogoControl`、`BlocksEditor` 与「删除条目」保持在语义条目内，位置与行为不变；`hasSchool`/`logoKind` 同时认模板字段集中的 key，确保新建空条目在编辑其他字段后学校标签与 Logo 控件不闪退；`readOnly` 一路透传。语义字段输入框的 `aria-label` 用中文标签（如「学校」「组织」），非模板模块保留 `字段 key` / `字段值` / `删除字段` / `添加字段` 的现有可访问名称，避免破坏既有浏览器回归断言。

## Compatibility

- 源码语法与 `serializeResumeDocument` 不变；`parseResumeSource` 解析出的任意顺序字段都会在语义模板中按「模板字段顺序 + 其他字段原顺序」规范化回写，属于编辑模式内可见的排序规范化，不丢字段、不改预览渲染规则。
- 只读快照、源码模式、快捷插入、参考案例、样式工具栏与导出不受影响。

## Regression Scope

- `npx tsc --noEmit`、`npm run lint`、`npm run build`（并还原 `frontend/dist`）。
- 浏览器实际走查：教育/经历语义字段显示与编辑、模板字段缺失/清空、摘要抬头、「其他字段」折叠与增删改、学校标签与 Logo 控件、非模板模块通用编辑、只读快照、源码↔表单双向同步与快捷插入滚动。

## Rollback

本变更只改前端源码与需求文档，回退 `frontend/src/components/resume-form-editor.tsx` 至任务起点提交即可恢复原编辑模式；存量数据与快照 `markup` 未被修改，无需数据恢复。

## Risks / Trade-offs

- 语义字段的规范化回写会改变模板字段在源码中的先后顺序（模板顺序优先） → 只发生在编辑模式保存时，字段内容与预览均不变，且模板顺序与现有 `preferredEntryKeys` 一致。
- 模板外字段默认折叠可能让用户暂时找不到 `logo`/`tags`/`city` → 折叠区显示非空额外字段数量提示（如「其他字段 (2)」），展开即可编辑。
- 无前端单测框架，交互只能靠浏览器走查 → 逐条对照验收条件做手动断言并记录在 `verification.md`。

## Open Questions

None
