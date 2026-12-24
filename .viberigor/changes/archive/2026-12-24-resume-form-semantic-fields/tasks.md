# Tasks

## 1. 语义字段模板与纯函数

- [x] 1.1 新增语义模板定义与字段分组/摘要/回写纯函数
  - Files: `frontend/src/components/resume-form-editor.tsx`
  - Steps: 定义 `SEMANTIC_TEMPLATES`（education 与六类经历模块）、`lastFieldValue`、`entrySummary`、`splitEntryFields`、`withTemplateFieldValue` 与 `withExtraFields`；`preferredEntryKeys` 由模板派生；保持 `ResumeFormEditorProps` / `ResumeFormEditorHandle` 不变
  - Verify: `cd frontend && npx tsc --noEmit` 与 `npm run lint` 均 0 错误 0 警告；纯函数经浏览器走查中语义字段与源码往返验证

## 2. 语义条目渲染与交互

- [x] 2.1 语义模板模块渲染中文标签字段与可读摘要抬头
  - Files: `frontend/src/components/resume-form-editor.tsx`
  - Steps: 模板模块内每个条目用 `entrySummary` 作为抬头；四个模板字段固定渲染为中文标签输入框，空值不写入源码；`SchoolTagsEditor`、`EntryLogoControl`、`BlocksEditor`、「删除条目」与 `readOnly` 保持一致
  - Verify: `cd frontend && npx tsc --noEmit`、`npm run lint`；浏览器打开含教育/项目经历源码的草稿，抬头为中文摘要、主区只有中文标签无裸 key

- [x] 2.2 模板外字段折叠区与非模板模块通用编辑
  - Files: `frontend/src/components/resume-form-editor.tsx`
  - Steps: 模板模块中模板外字段放入默认折叠的「其他字段」，带非空额外字段数量，展开后可增删改；非模板模块沿用原「条目 N + `[key][value]`」渲染
  - Verify: `cd frontend && npx tsc --noEmit`、`npm run lint`；浏览器展开「其他字段」修改 `@[logo]` 并切源码/预览核对，切到「专业技能」模块仍见 key/值编辑

## 3. 集成回归与构建

- [x] 3.1 端到端对照验收条件与构建检查
  - Files: `.viberigor/changes/resume-form-semantic-fields/verification.md`
  - Steps: 浏览器逐条走查 AC1–AC5（含只读快照、源码↔表单双向同步、快捷插入、参考案例、样式与预览）；运行 `cd frontend && npm run build` 后按前端目录规则还原 `frontend/dist`
  - Verify: 验收条件逐条有证据；`tsc`、`lint`、`build` 均通过，`frontend/dist` 0 行改动
