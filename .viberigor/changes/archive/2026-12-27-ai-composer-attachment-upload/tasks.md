# Tasks

## 1. 导入面板受控模式与去文件选择

- [x] 1.1 `ResumeImportPanel` 支持受控模式、模式面板常驻与 AI 入口隐藏文件选择
  - Files: `frontend/src/app/workspace/resume-import-panel.tsx`
  - Steps: 新增可选 `mode?: "full" | "single"`，未传时用内部 `localMode`；`changeMode` 受控时只回调 `onModeChange`；完整块与单条块都常驻并用 `hidden` 切换以保留单条导入状态；`sourceFromComposer` 为真时不渲染隐藏 file input 与「选择文件」按钮，文案改为引导统一输入框粘贴或点击回形针「添加附件」；信息库入口保持原文件选择/文本域/标题输入不变
  - Verify: `npx tsc --noEmit`、`npm run lint` 0 错误
  - Depends: 无

## 2. 统一输入框附件入口

- [x] 2.1 统一输入框占位文案补充附件提示
  - Files: `frontend/src/app/workspace/ai-composer.ts`, `frontend/src/app/workspace/ai-composer.test.ts`
  - Steps: 完整导入占位文案补「或点击回形针添加附件」；测试断言仍通过（必要时补断言）
  - Verify: `node --experimental-strip-types src/app/workspace/ai-composer.test.ts` 全部通过
  - Depends: 无

- [x] 2.2 `AiPanel` 增加「添加附件」并选文件即提取载入完整导入
  - Files: `frontend/src/app/workspace/ai-panel.tsx`
  - Steps: 新增 `fileInputRef`/`attachmentBusy`/`attachmentError`；输入框底部操作行加回形针「添加附件」按钮与隐藏 `<input type="file" accept=".md,.txt,.pdf,.docx" aria-label="添加简历附件">`；`handleAttachment` 先 `validateImportFile` 再 `apiClient.extractImportFile`，成功写入 `importState` 的 text/filename/title、`setImportMode("full")`、`onSectionChange("import")` 并追加用户附件消息与系统提示，失败只在输入框下方显示固定中文错误且不改导入状态；读取中禁用按钮并显示「读取中…」；`ResumeImportPanel` 传 `mode={importMode}`；保留文本发送与四面板状态冻结
  - Verify: `npx tsc --noEmit`、`npm run lint` 0 错误
  - Depends: 1.1, 2.1

## 3. 集成验证与收尾

- [x] 3.1 隔离浏览器走查（Playwright + stub LLM + 临时数据目录）
  - Files: `%TEMP%\opencode\s58-qa\`（临时脚本，不入库）
  - Steps: 覆盖 AC1–AC5：附件按钮与 accept；首页/单条模式选合法附件后读取中、进入完整导入、原文与默认标题、对话消息、未自动保存/抽取、随后保存抽取成功；非法扩展名/>5 MB/空文件/后端提取失败留在当前面板、不改原文、不建快照、错误显示输入框下方；AI 入口完整导入无选择文件按钮/file input，信息库入口仍保留；文本发送、状态冻结、无 AI、窄屏回归；0 非预期 pageerror/console error
  - Verify: 走查断言全部通过；`tsc`/`lint`/`build` 0 错且 `frontend/dist` 还原 0 改动；纯函数测试通过
  - Depends: 2.2

- [x] 3.2 规格同步、记录、审查与归档
  - Files: `.viberigor/changes/ai-composer-attachment-upload/verification.md`, `.viberigor/specs/workspace-ai/spec.md`, `.viberigor/specs/resume-import/spec.md`
  - Steps: 补写 verification（任务验证/规格一致性/回归/审查/QA/验收证据）；阶段 6 同步两份正式规格；阶段 7 写 `knowledge.md`、更新 `baseline.md`、归档需求目录、更新执行记录并提交
  - Verify: `sh tools/check-commit-msg.sh --range <任务起点>..HEAD` 通过；`git status` 无新增未提交源码/规划文件
  - Depends: 3.1

