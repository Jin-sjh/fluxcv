# Design

## Context

现状（已核对代码）：

- `ai-panel.tsx`：左侧对话 + 统一输入框 + chips，右侧「结果与功能」栏重复列四个功能；下方处理区四个面板常驻挂载、`hidden` 切换；切换功能经 `requestSection` 判断 `panelDirty` 弹 `AiSwitchConflictDialog`，覆盖离开 import 时调用 `importState.setText("")` 清空原文。
- 四个面板各自有任务输入：`jd-match-panel.tsx` 的 JD `<Textarea>`；`gap-fill-panel.tsx` 的需求 `<Input>`、JD `<Textarea>`、回答 `<Textarea>`；`resume-import-panel.tsx` 的原文 `<Textarea>` + 标题 `<Input>` 与 `import-panel.tsx`（单条模式）的原文 `<Textarea>`；`draft-review-panel.tsx` 无任务输入，只有结果的逐条编辑控件。
- `resume-import-panel.tsx` 同时被 `library-panel.tsx`（信息库内联导入）与 `ai-panel.tsx` 使用，共享 `page.tsx` 的同一个 `importState`（`resume-import`「导入入口与共用界面」）。
- `page.tsx` 的工作区模态框是 `DialogPrimitive.Content`（`max-h-[94vh] overflow-y-auto`）单一滚动容器；一级入口用 Radix `TabsContent forceMount hidden` 常驻挂载，但切换时共用同一 `scrollTop`，且 `selectTab` 每次对信息库 tab 递增 `anchorNonce` 触发 `LibraryPanel` `scrollIntoView`，覆盖已有滚动。
- 既有经验：`ai-enhancement-single-window/knowledge.md`（四面板 `hidden` 常驻、纯函数 + `node --experimental-strip-types` 测试、隔离 Playwright 用临时目录/端口、`next dev` 与 `next build` 不并行、运行时 `frontend/dist` 不入库）。

## Goals / Non-Goals

**Goals**：AI 增强同屏只有一个任务输入框；处理面板只展示结果/操作；一级入口与 AI 内四个面板切换时状态（含滚动）冻结保留；不破坏信息库入口导入与四个 AI 能力既有接口/行为。

**Non-Goals**：不改后端与 API 契约；不做跨刷新会话持久化（除既有对话消息）；不把结果编辑控件（草稿审阅/导入预览的行内编辑字段）也去掉；不实现外部截图里的文件卡片附件功能。

## Impact Analysis

- 新增 `frontend/src/app/workspace/ai-composer.ts` 与 `ai-composer.test.ts`：纯函数 `GapPhase`、`ImportMode`、`composerMaxChars`、`targetMaxChars`、`composerPlaceholder`。
- 改 `frontend/src/app/workspace/ai-panel.tsx`：两栏布局（左对话+唯一输入/chips，右处理区）；移除右侧「结果与功能」；移除冲突弹窗、`panelDirty`/`dirtyCallback`；新增 `gapPhase`、`importMode`、`singleImportPrefill` 状态；上下文提交路由、消息记录、字数限制、失败回答回填。
- 改 `frontend/src/app/workspace/jd-match-panel.tsx`：移除 JD 文本域；`JdPrefill` 增 `autoMatch?`；prefill 到达触发自动匹配（按 nonce 去重）；只读 JD 摘要。
- 改 `frontend/src/app/workspace/gap-fill-panel.tsx`：移除需求/JD/回答输入；需求与 JD 只读展示；`answerSubmit` 触发回答提交；`onPhaseChange` 上报阶段；`onAnswerFailed` 回填输入；保留既有接口调用和结果渲染。
- 改 `frontend/src/app/workspace/resume-import-panel.tsx`、`import-panel.tsx`：新增 `sourceFromComposer?`（外部模式隐藏原文/标题并显示只读摘要，信息库入口不变）、`singlePrefill?`、`onModeChange?`；`ImportPanel` 新增 `externalSource?`、`prefill?`。
- 改 `frontend/src/app/workspace/ai-intent-dialog.tsx`：删除 `AiSwitchConflictDialog` 及其 props（意图确认弹窗保留）。
- 改 `frontend/src/app/workspace/page.tsx`：滚动位置按 `TabKey` 记录/恢复（`useLayoutEffect` + `onScroll`）；`selectTab(value, { jump?: boolean })`，Tabs 手动切换、重新打开模态框传 `jump:false`，URL 深链、程序化跳转「带入选点/去选择」保留定位。
- 规格：`workspace-ai` 多需求 MODIFIED/ADDED；`resume-import`、`resume-library` 小改。

## Decisions

- **D1 布局**：`lg:grid-cols-[minmax(320px,400px)_minmax(0,1fr)]` 两栏；左栏 `lg:sticky lg:top-0` 含历史消息、未识别点选区、chips、唯一 `Textarea`、字数与发送；右栏为当前处理面板或提示性空态。移除右侧「结果与功能」栏。
- **D2 上下文路由**：
  - `section === null` 或 `draft`：走既有规则判断 → 确认弹窗 → 预填切入；未识别显示四功能点选；
  - `jd`：发送文本作为新 JD（≤10000）→ `JdPrefill{autoMatch:true}` → 面板自动匹配；场景选择可在面板改后点「匹配选点」重试；
  - `gap`：`gapPhase === "answer"` 时文本为回答（≤2000），通过 `answerSubmit` 提交；提交失败 `onAnswerFailed` 把原文放回输入框；其余阶段文本走 `gapPrefillFromInput`（>200 字截断需求、全文作可选 JD），面板显示只读需求/JD，选择项目后点「获取追问」；
  - `import`：`importMode === "single"` 时文本进 `singleImportPrefill`（≤10000）；完整模式调 `importState.setText`（≤100000）；两者都需用户再点保存/抽取按钮（写操作不隐式触发）；
  - 任何功能内提交都会追加一条用户消息，并追加一条系统/意图提示消息。
- **D3 字数上限**：`composerMaxChars(section, importMode, gapPhase)`：缺口回答 2000；完整导入 100000；其余 10000。首页固定 10000；从输入框点 chip/确认改选目标功能时用 `targetMaxChars(target, importMode)` 校验。超长在输入框下方显示中文提示，不清空、不发请求。
- **D4 状态冻结**：删除冲突弹窗和任何切换时清空（尤其不再清空 `importState`）；四个面板保持常驻挂载（`hidden`）并保留全部本地 state；切换无输入只改 `section`，有输入只预填目标面板，不触碰其他面板；返回主窗口只设 `section=null`。
- **D5 一级入口滚动冻结**：`page.tsx` 在滚动容器 `onScroll`（仅 `target === currentTarget`）按当前 `navTab` 记录 `scrollTop`；`useLayoutEffect([navTab, modalOpen])` 在模态框打开时恢复到该入口上次位置；Tabs `onValueChange` 调 `selectTab(value, { jump: false })` 不递增 `anchorNonce`；深链 URL effect 与程序化「带入选点/去选择」仍递增 `anchorNonce` 让 `LibraryPanel` `scrollIntoView` 定位（passive effect 晚于 layoutEffect，最终以定位为准）；重新打开模态框按钮使用 `jump:false` 恢复上次位置。
- **D6 面板外部模式**：`ResumeImportPanel` 加 `sourceFromComposer`，仅 AI 增强传入 true；信息库入口不传，行为与文案完全不变；外部模式隐藏原文 `Textarea` 与标题 `Input`，标题默认取文件名或空（后端默认「导入的简历」），显示只读摘要 + 文件选择 + 场景选择；`ImportPanel` 同理通过 `externalSource` 隐藏原文本域并用 `prefill` 写入 `rawInput`。
- **D7 规格**：见 Impact Analysis；阶段 6 合并进正式规格并更新 `domain-model.md`（「AI 增强」布局与统一输入描述）。

## Compatibility

- 面板 props 新增字段均为可选；`LibraryPanel` 唯一调用不变。
- 所有 AI 接口路径、请求体、响应处理、localStorage 键格式均不变；对话消息仍按既有格式持久化。
- `?tab=` 行为：普通点击切换不再强制定位信息库顶部，改为恢复滚动；深链 `?tab=profile/entry/select` 与 `?tab=ai` 定位不变；`?tab=ai` 无 AI 时回退信息库不变。

## Regression Scope

- 隔离 Playwright：首页单输入与空态；JD 意图确认/取消/改选；未识别点选；chips 切换；功能内发送（JD 自动匹配、缺口需求/回答/多轮/失败回填、完整/单条导入带入、草稿）；功能切换不弹冲突且状态保留；一级入口切换与收起展开保留状态与滚动；既有 JD 诊断/带入选点/用此要求补点/去确认、导入保存与档案建议、草稿确认、无 AI、深链、窄屏；0 pageerror/console error。
- 静态：`npx tsc --noEmit`、`npm run lint`、`npm run build` + 还原 `frontend/dist`、纯函数测试（新增 `ai-composer.test.ts` + 既有 4 个测试）。

## Rollback

纯前端源码改动 + 规格文档：`git revert` 本变更提交（或还原相关组件/页面并删除 `ai-composer.ts` 及其测试）即可回到当前单窗口+面板各自输入框版本；无数据迁移、无后端改动、无新增存储键。

## Risks / Trade-offs

- 面板去输入后，用户需要适应「先在下方输入框发送，再点按钮」；用上下文占位文案和面板内提示（如「在下方统一输入框输入」）引导，并在面板顶部保留只读摘要。
- 自动匹配在确认切换后立即发起一次后端匹配：确认弹窗已让用户确认功能，符合「粘贴 JD 即匹配」的预期；失败时错误显示在面板，可点「匹配选点」重试。
- 完整导入取消面板文本域后，>10000 字长文本需先点「导入简历」chip 再粘贴（统一输入框上限在完整导入模式提高为 100000）；在首页仍按 10000 拦截，避免误把超长文本发给 JD/缺口。
- 失败回答回填输入框只在缺口回答阶段生效，其余面板原文/结果本就保存在面板 state 中。
- 滚动恢复依赖 DOM 高度就绪：`useLayoutEffect` 在 commit 后同步恢复；若某入口内容首次尚未加载完成（如列表异步返回）导致高度不足，可能恢复到被截断位置，后续用户滚动会更新记录。

## Open Questions

无。
