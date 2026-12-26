# Proposal

## Why

P0 已把编辑模式改为「大纲导航 + 可折叠模块卡片 + 模板化条目编辑 + 要点自动项目符号 + 悬停操作」，剩余 P1 可选增强中成本低、收益高的两项：

1. 右侧固定 A4 实时预览：编辑即所见，当前预览在底部随页面滚动，桌面端长页面下预览与编辑视野分离，用户需反复滚动核对效果。现有 `ResumePreview` 已支持 A4 白底单栏渲染，只需把布局改为左右分栏（左编辑、右预览），移动端保持预览页切换。
2. 粘贴大段文字自动拆分为要点：用户常从文档/网页粘贴长文，目前需逐条手动拆分为要点，录入繁琐。前端已有 `convertPlainTextToResumeSource` 可识别 `·`/`•`/`-` 等要点前缀，可在粘贴时自动拆分成多条 `bullet` 要点写入条目。

## Classification

- **Type**: feature
- **Level**: L2（C2：涉及 `resume-editor.tsx` 布局与 `resume-form-editor.tsx` 粘贴处理，两个前端模块；R2：仅前端 UI，后端契约与鉴权不变，改动可回退）

## What Changes

P1 项 1：右侧固定 A4 实时预览
- `resume-editor.tsx` 桌面端（xl 及以上）将编辑区与预览区改为左右分栏：左侧为大纲 + 表单编辑，右侧固定 `ResumePreview`（A4 白底，随 `doc` 即时更新）；移动端保持底部预览页/切换行为不变。
- 预览区容器固定高度、内部可滚动，避免长页面导致预览超出视口。
- 样式工具栏保持在编辑区或预览区上方，不改变其行为。

P1 项 2：粘贴大段文字自动拆分为要点
- 在 `EntryCard` / `BulletListEditor` 的要点文本区监听 `paste` 事件：若粘贴内容包含换行，按 `convertPlainTextToResumeSource` 的要点前缀规则（`·`/`•`/`-`/数字.` 等）拆分为多条 `bullet` 要点，替换当前行或插入当前行之后；若无可识别前缀，按段落拆分为多条要点。
- 仅在编辑状态（`readOnly=false`）生效；粘贴后光标定位到最后一条新增要点。
- 不改变源码语法与 `serializeResumeDocument`，粘贴拆分后的结果经正常序列化写回。

## Existing Behavior To Preserve

- 源码语法与 `serializeResumeDocument` / `parseResumeSource` 不变；粘贴拆分后的结果走现有序列化路径，旧数据往返不丢内容。
- 只读快照（`submitted`/`archived`）禁用编辑与粘贴拆分；快捷插入、参考案例、样式工具栏、模块折叠、大纲导航、保存/导出状态提示不变。
- 移动端预览与源码/表单切换行为不变。
- `ResumeFormEditorProps` 契约不变。

## Acceptance Criteria

1. 桌面端（xl 及以上）打开编辑页时，预览固定在右侧，与编辑区并排显示，滚动编辑区不影响预览可见性；预览随表单修改即时更新。
2. 移动端预览行为与 P0 保持一致（底部预览页/切换）。
3. 在要点文本区粘贴含要点前缀（`·`/`•`/`-`/数字.`）的多行文本，自动拆分为多条 `bullet` 要点，每条独立一行；粘贴无前缀的多段文本，按段落拆分为多条要点。
4. 粘贴拆分后光标定位到最后一条新增要点；`readOnly` 时粘贴不触发拆分。
5. `npx tsc --noEmit`、`npm run lint` 均通过（0 错误，Lint 0 警告）；`npm run build` 通过并还原 `frontend/dist`。
6. 旧数据加载、编辑、保存不丢内容（与 P0 一致，无新增字段）。

## Capabilities

### New Capabilities

None

### Modified Capabilities

- `resume-editor`: 加入「右侧固定 A4 实时预览」布局与「粘贴大段文字自动拆分为要点」交互。

## Impact

- 直接改动：
  - `frontend/src/app/workspace/resume-editor.tsx`：左右分栏布局、预览固定。
  - `frontend/src/components/resume-form-editor.tsx`：`BulletListEditor` 粘贴事件拆分要点。
- 调用方：`frontend/src/app/workspace/page.tsx`（挂载 `ResumeEditor`，契约不变）。
- 存量数据：无新增字段，无迁移。
- 后端契约：不变，不涉及接口、鉴权、数据结构。
