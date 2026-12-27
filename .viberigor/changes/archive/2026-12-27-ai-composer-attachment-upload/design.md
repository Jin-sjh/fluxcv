# Design

## Context

现状（已核对代码）：

- `ai-panel.tsx` 左侧统一输入框（`aria-label="AI 增强输入"`）只有文本、字数与发送按钮；没有附件入口。`importMode` 状态在 `AiPanel`（默认 `full`），通过 `ResumeImportPanel` 的 `onModeChange` 回传更新。
- `resume-import-panel.tsx` 在完整导入面板内自带隐藏 `<input type="file" accept=".md,.txt,.pdf,.docx">` 与「选择文件」按钮，调用 `use-resume-import.ts` 的 `state.uploadFile(file)`：先 `validateImportFile(file)`，再 `apiClient.extractImportFile(userId, file)`（`POST /api/import/{user_id}/extract`，multipart 单文件），成功后 `setText`/`setFilename`/`setTitle(defaultTitleFromFilename(filename))`；失败写入 `state.error`。信息库内联导入与 AI 增强入口共用同一个 `ResumeImportPanel`，AI 入口传 `sourceFromComposer`。
- `ResumeImportPanel` 的 `mode` 是内部 state，完整/单条两块用三元条件渲染：切到单条会卸载完整块（完整状态在共享 `importState`，不受影响），切回完整会卸载 `ImportPanel`，导致单条导入的原文/预览丢失；与「窗口状态冻结保留」方向不一致。
- 既有经验：`archive/2026-12-27-ai-enhancement-unified-input/knowledge.md`（统一输入上下文路由、四面板 `hidden` 常驻、隔离 Playwright 用临时数据目录/端口、stub 后端 Python 布尔值、502 预期日志过滤）；`archive/2026-12-26-resume-import*/knowledge.md` 中上传校验与提取接口约束。本次沿用：复用既有 `validateImportFile` 与 `extractImportFile`，不新增后端；上传成功只写共享 `importState`，不隐式保存/抽取；保持四面板与模式面板常驻。

## Goals / Non-Goals

**Goals**：统一输入框可提交简历附件（`.md`/`.txt`/`.pdf`/`.docx` ≤5 MB），选中后立即提取并进入「完整简历导入」载入原文与默认标题；错误显示在输入框下方且不改动现有导入状态；AI 增强入口完整导入面板移除「选择文件」，信息库内联导入保持不变；切换导入模式保留单条面板状态。

**Non-Goals**：不做多文件/附件卡片/待发送队列（选文件即处理）；不支持图片、`.doc`、JD 附件等非简历文件；不改后端提取接口、校验与错误码；不改信息库内联导入的原文/标题/选择文件；不自动触发保存原文/抽取经历。

## Impact Analysis

- `frontend/src/app/workspace/ai-panel.tsx`：
  - 引入 `apiClient`（`extractImportFile`）、`validateImportFile`/`defaultTitleFromFilename`（`use-resume-import.ts`）、`errorMessage`（`errors.ts`）、`Paperclip`/`Loader2` 图标。
  - 新增 `fileInputRef`、`attachmentBusy`、`attachmentError` 状态；新增 `handleAttachment(file)` 与文件 input `onChange`。
  - 统一输入框底部操作行加「添加附件」按钮与隐藏 `<input type="file" accept=".md,.txt,.pdf,.docx" aria-label="添加简历附件">`；读取中按钮禁用并显示「读取中…」；错误在输入框下方 `role="alert"` 显示。
  - `ResumeImportPanel` 传 `mode={importMode}`，使附件成功时可强制切回完整模式。
- `frontend/src/app/workspace/resume-import-panel.tsx`：
  - `mode` 支持受控：新增可选 `mode?: "full" | "single"`；未传时沿用内部 `localMode`（信息库入口不变）；`changeMode` 在受控时只回调 `onModeChange`。
  - 完整块与单条块同时常驻，用 `hidden` 切换，保留单条导入本地状态。
  - `sourceFromComposer` 为真时不渲染隐藏 file input 与「选择文件」按钮，仅保留字数；文案改为引导统一输入框粘贴或点击回形针「添加附件」；信息库入口原样保留文件选择。
- `frontend/src/app/workspace/ai-composer.ts`（文案微调）：完整导入占位文案补「或点击回形针添加附件」；`ai-composer.test.ts` 仍以 `/简历原文/` 断言，不受影响。
- 规格：`workspace-ai`、`resume-import` 各 1 条 MODIFIED 需求。

## Decisions

- **D1 附件入口**：左侧输入区底部操作行左侧放 `Button variant="outline" size="sm"`，`Paperclip` 图标 + 文案「添加附件」，`aria-label="添加附件"`；隐藏 `<input type="file" accept=".md,.txt,.pdf,.docx" aria-label="添加简历附件">`。选择文件后先清空 `e.target.value` 允许重选同一文件。读取中按钮 `disabled` 且文案「读取中…」；不改发送按钮。
- **D2 选文件即提取并进入完整导入**：`handleAttachment(file)`：
  1. `validateImportFile(file)` 失败 → `setAttachmentError(problem)`，不切换、不改 `importState`；
  2. `apiClient.extractImportFile(userId, file)`；失败 → `setAttachmentError(errorMessage(err))`；
  3. 成功 → `importState.setText(result.text)`、`importState.setFilename(result.filename)`、`importState.setTitle(defaultTitleFromFilename(result.filename))`、`setImportMode("full")`、`onSectionChange("import")`；追加用户消息 `上传简历附件：${result.filename}`（`kind="input"`, target `"import"`）与系统消息 `已载入简历原文（${result.filename}），点击「保存原文并抽取经历」继续。`；清空 `attachmentError`。
  - 不调用 `saveImportSource`/`extractImportExperience`；写操作仍由用户在面板点击按钮触发。
  - 不覆盖统一输入框已有文本与 `inputError`；不清空其他面板状态。
- **D3 失败提示**：附件错误单独存 `attachmentError`，显示在输入框下方（与 `inputError` 并列，均为 `role="alert"`），用户再次选择文件或发送文本时清空。文案沿用 `validateImportFile` 与 `errorMessage` 既有中文口径。
- **D4 面板去文件选择**：`ResumeImportPanel` 中 `sourceFromComposer` 为真时完全不渲染文件 input 与「选择文件」按钮；只读摘要/说明文案提示统一输入框与回形针。信息库入口（`sourceFromComposer=false`）保持原 input、按钮、文本域与标题输入不变。
- **D5 模式受控与状态冻结**：`ResumeImportPanel` 受控 `mode` 由 `AiPanel.importMode` 提供；两块内容都常驻并用 `hidden` 切换，避免单条导入在模式切换/附件切入完整模式时丢失原文与预览。信息库入口不传 `mode`，使用内部 `localMode`，默认 `full`。
- **D6 规格**：见 Impact Analysis；阶段 6 合并进正式规格。

## Compatibility

- 后端接口、请求体、错误码、`use-resume-import.ts` 的 `uploadFile`/`saveSource`/`extractImportExperience` 行为均不变；`ResumeImportPanel` 新增 props 可选，`LibraryPanel` 调用不变。
- `importState` 仍由 `page.tsx` 单一持有并在信息库/AI 两个入口共享；附件写入后切到信息库导入面板能看到同一原文与标题。
- 统一输入文本发送、字数上限、意图确认、四面板状态冻结、一级入口滚动冻结不变。

## Regression Scope

- 隔离 Playwright（stub LLM + 隔离数据目录 + next dev）：附件按钮与 `accept`；首页选合法 `.md`/`.txt` 附件后自动进入完整导入、原文与标题载入、对话出现附件消息与提示、未自动调用保存/抽取；随后点击保存/抽取成功；在单条模式/其他面板选附件后切入完整导入且其他面板状态保留；非法扩展名、>5 MB、空文件、后端 4xx/5xx 提取失败时留在原面板、不改导入原文、不建快照、输入框下方显示固定中文错误；AI 入口完整导入无「选择文件」/file input，信息库入口仍有原文本域/标题/选择文件；文本发送、无 AI、窄屏回归；0 非预期 pageerror/console error。
- 静态：`npx tsc --noEmit`、`npm run lint`、`npm run build` + 还原 `frontend/dist`、`node --experimental-strip-types` 纯函数测试。

## Rollback

纯前端源码 + 规格文档改动：`git revert` 本变更提交即可回到无附件入口、面板内保留「选择文件」的版本；无后端改动、无数据迁移、无新增存储键。

## Risks / Trade-offs

- 选中文件即发提取请求（非先展示附件条再发送）：符合用户确认的「选文件即载入完整导入」，也避免待发送附件与面板状态双份；代价是选错文件需重新选择，且上传失败只在输入框下方提示、不保留文件对象。
- 附件读取中用户仍可发送文本；两者独立，不会互相清空；读取成功后若用户已切到别的面板会被带到完整导入（与「选文件即载入」一致）。
- 完整导入已有抽取预览时再选附件会替换 `importState.text`/标题但保留旧预览（沿用既有 `uploadFile` 语义），用户点「保存原文并抽取经历」后新原文保存并重新抽取覆盖预览。
- 提取失败沿用 `errorMessage(err)`，后端返回的中文固定错误直接显示；不新增前端映射。

## Open Questions

无。
