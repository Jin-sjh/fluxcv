---
modules: [workspace-ai, resume-import, frontend-workspace]
tags: [ai-enhancement, composer, attachment-upload, import-panel, controlled-component, playwright]
problem_type: 交互设计
---

# 经验记录：ai-composer-attachment-upload

## 现象

- 「AI 增强」统一输入框只能输入文本，不能提交简历附件；用户反馈「当前这个输入框不能提交简历等附件」。
- AI 增强入口的「完整简历导入」面板内仍保留「选择文件」按钮与隐藏 file input，与「任务输入全走统一输入框、处理面板只读」的方向不一致。
- `ResumeImportPanel` 的 `mode` 是内部 state 且完整/单条两块用三元条件渲染，切换模式会卸载单条 `ImportPanel`，导致单条导入原文/预览丢失；且 `AiPanel` 无法从外部把模式强制切回完整。

## 根因

- 统一输入框改版只路由了文本，附件上传仍留在旧面板表单里；上传提取逻辑（`validateImportFile` + `apiClient.extractImportFile` + 写 `importState`）已在 `useResumeImport.uploadFile` 里，但没有在 `AiPanel` 复用。
- 模式状态未提升为可受控，且条件渲染卸载面板与「窗口状态冻结保留」原则冲突。

## 有效的方案

- **选文件即提取，写操作仍由按钮触发**：`AiPanel` 内 `handleAttachmentFile(file)` 复用 `validateImportFile`（先校验，失败不请求）与 `apiClient.extractImportFile`；成功后只写共享 `importState.setText/setFilename/setTitle(defaultTitleFromFilename(filename))`、`setImportMode("full")`、`onSectionChange("import")` 并追加用户附件消息与系统提示；MUST NOT 调用保存/抽取接口。失败只写独立的 `attachmentError`，渲染在输入框下方 `role="alert"`，不切面板、不改 `importState`。用户输入文本与已有面板状态保留。
- **附件按钮放输入框操作行**：`Paperclip` + 文案「添加附件」，`aria-label="添加附件"`；隐藏 `<input type="file" accept=".md,.txt,.pdf,.docx" className="hidden" aria-label="添加简历附件">`；`onChange` 先取 file 再 `e.target.value = ""` 允许重选同一文件；`attachmentBusy` 时禁用并显示 `Loader2` + 「读取中…」。
- **面板去选择文件**：`ResumeImportPanel` 的 `sourceFromComposer` 为真时不渲染隐藏 file input 与「选择文件」按钮，只读摘要/说明文案改为引导粘贴或点击回形针「添加附件」；信息库入口不传 `sourceFromComposer`，原文本域/标题/选择文件一行不改。
- **模式受控 + 双块常驻**：`ResumeImportPanel` 新增可选 `mode?: "full" | "single"`，未传用内部 `localMode`（信息库入口不变），受控时 `changeMode` 只回调 `onModeChange`；完整块与单条块都常驻、用外层 `div hidden` 切换，保留单条 `ImportPanel` 本地原文与预览，也让附件成功时 `setImportMode("full")` 立即生效。`ImportPanel` 无挂载期请求，隐藏挂载安全。
- **占位文案与测试同步**：`ai-composer.ts` 完整导入占位加「或点击回形针添加附件」；`ai-composer.test.ts` 增 `/附件/` 断言。

## 验证与 QA 经验

- 静态：`cd frontend && npx tsc --noEmit`、`npm run lint`；纯函数 `node --experimental-strip-types src/app/workspace/{ai-composer,ai-intent,ai-conversation,gap-prefill,import-profile-merge}.test.ts`（39 passed）；`npm run build` 前先停 `next dev`（本次测试端口 3100），完成后 `git restore -- frontend/dist; git clean -fdq -- frontend/dist` 还原。
- 隔离 QA：复用 `s55-qa` 的 stub LLM（19001）+ 临时数据目录后端（18000）+ `next dev -p 3100`；`s58-qa/qa_backend.py` 给 `/api/import/.../extract` 加约 1.2s 延迟中间件，才能稳定观察到「读取中…」禁用态。本次 `qa.py` 54/54、上一任务 `s55-qa` 全量回归 84/84。
- 前端 QA 脚本坑（非产品问题）：
  - Playwright Python `wait_for_function` 传参须用关键字 `arg=`，不能位置传参。
  - 自定义 `js_tab` 合成事件可能被 React 忽略或触发意外滚动，切一级入口用真实 locator click。
  - 点功能 chip 会按设计把输入 prefill 进统一输入框，测试「文本输入不被附件失败清空」前要先清空/记录基线，避免误判。
  - `AiPanel` 在无 AI 时仍被 `page.tsx` force-mount 隐藏，检查无 AI 下按钮不可见须用可见性（`:visible`/`is_visible()`），且信息库入口的 file input 要限定在可见面板内定位（AI 隐藏面板里也有一个同名 file input）。
  - 422/400 后端失败会产生浏览器 console resource error，按预期失败清单过滤，只对非预期 pageerror/console error 断言为 0。

## 可复用结论

- 复用既有上传校验/提取接口时，把「会写 `importState` 的成功路径」与「只报错的失败路径」严格分开，错误状态放发起组件局部 state，避免污染共享导入状态。
- 需要外部强制切换受控组件模式时，把模式提升为可选受控 prop 并把模式内容常驻 + `hidden` 切换，既保持旧调用方行为又保留各模式内部状态。
- 改一处入口文案/占位时同步更新对应纯函数测试断言，防止文案回归。
