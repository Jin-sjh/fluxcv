# Tasks

## 1 保存阶段状态与已耗时

- [x] 1.1 导入面板显示阶段状态文案与抽取耗时（时间戳差值计时，1s 刷新，抽取结束停止，无 AI 不显示抽取阶段）
  - Files: `frontend/src/app/workspace/resume-import-panel.tsx`
  - Steps: 渲染层由既有 `state.saving`/`state.extracting` 派生阶段（`saving && !extracting` →「正在保存原文…」；`extracting` →「AI 正在抽取经历… 已耗时 N 秒（通常需要几十秒到几分钟）」）；加 `useEffect` 监听 `state.extracting`：变 true 时记录 `Date.now()` 起始值并起 1s 间隔，用「now 与起始值差值」更新本地秒数 state（不累加），变 false 与组件卸载时清理 interval；不新增依赖，不引入进度条组件；不引入新状态到 `use-resume-import.ts`
  - Verify: `npx tsc --noEmit`、`npm run lint`、`npm run build` 均 0 错误；3000 端口生产构建实测：AI 可用流程先见「正在保存原文…」后见抽取阶段文案且耗时递增、抽取结束后停止；无 AI 流程保存后不出现抽取阶段文案；界面无进度条
- [ ] 1.2 回归确认两入口阶段行为一致（信息库摘要条「导入简历」与 AI 增强「完整简历导入」打开同一面板，阶段文案表现相同）
  - Files: 无代码改动（走查取证）
  - Depends on: 1.1
  - Steps: 在两个入口分别触发保存流程，核对阶段文案与耗时显示一致；切换入口/折叠再展开后状态仍保留（既有共用状态机制不回归）
  - Verify: 两个入口走查记录一致；`npx tsc --noEmit`、`npm run lint`、`npm run build` 通过

## 2 导入成功后面板重置

- [ ] 2.1 `doCommit` 成功分支与无 AI 的 `saveSource` 完成路径清空原文与标题
  - Files: `frontend/src/app/workspace/use-resume-import.ts`
  - Steps: `doCommit` 成功分支（`failed_items.length === 0`，现 L352–358）在清空预览状态的同时追加 `setText("")`、`setTitle("")`；`saveSource` 中 AI 不可用路径（现 L220–222 `aiAvailable` 为 false 的分支）保存成功并显示提示后追加 `setText("")`、`setTitle("")`；AI 可用路径与 `runExtract` 的 `aiError` 分支**不**清空（`retryExtract` 依赖 `text`）
  - Verify: `npx tsc --noEmit`、`npm run lint`、`npm run build` 均 0 错误；3000 实测：AI 可用「确认保存」全部成功后原文/标题输入框为空、成功提示与「打开简历编辑器」按钮可见且面板未切换 tab；无 AI 保存成功后输入框为空、快照提示与编辑器按钮可见；AI 抽取失败后原文保留且「重新抽取」可用
- [ ] 2.2 「打开简历编辑器」按钮在重置后仍可点且跳转正确
  - Files: 无代码改动（走查取证）
  - Depends on: 2.1
  - Steps: 重置后点击「打开简历编辑器」，确认跳到本次导入的草稿快照；返回导入面板后状态正常（不残留半清空状态）
  - Verify: 走查记录：跳转目标为本快照、返回后面板可继续输入；`npx tsc --noEmit`、`npm run lint`、`npm run build` 通过

## 3 保存整体失败重试入口

- [ ] 3.1 `use-resume-import.ts` 新增 `commitFailed` 状态（`doCommit` catch 置 true；`doCommit` 开头与成功/部分失败分支置 false），对外返回对象只增字段
  - Files: `frontend/src/app/workspace/use-resume-import.ts`
  - Steps: 加 `const [commitFailed, setCommitFailed] = useState(false)`；`doCommit` 开头 `setCommitFailed(false)`，catch 里 `setCommitFailed(true)`，成功分支与部分失败分支 `setCommitFailed(false)`；返回对象追加 `commitFailed`；不改 `buildCommitRequest`、`retryCommit`、`commit` 语义
  - Verify: `npx tsc --noEmit`、`npm run lint`、`npm run build` 均 0 错误；`page.tsx` 无需改动（整对象消费，编译通过即兼容）
- [ ] 3.2 面板在 `commitFailed` 时于错误提示旁渲染「重试保存」按钮，点击调用 `state.commit()`
  - Files: `frontend/src/app/workspace/resume-import-panel.tsx`
  - Depends on: 3.1
  - Steps: 在 `state.error` 提示块内，当 `state.commitFailed` 为 true 时追加「重试保存」按钮（`variant="outline" size="sm"`，样式对齐「重试保存剩余项」），`onClick` 调 `state.commit()`，`disabled={busy}`；渲染条件只绑 `commitFailed`，不解析 `error` 文案；部分失败路径（`commitResult.failed_items`）不出现此按钮
  - Verify: `npx tsc --noEmit`、`npm run lint`、`npm run build` 均 0 错误；3000 实测：后端返回 5xx 或断网时错误提示旁出现「重试保存」且可点，点击后 Network 面板出现一次新的 `POST /api/import/{uid}/commit` 相同请求体；部分失败场景只见「重试保存剩余项」不见「重试保存」；保存前校验类错误（如未选场景）不出现「重试保存」

## 4 集成检查

- [ ] 4.1 三失败出口 + 两主流程端到端回归（AI 可用全流程、无 AI 全流程、抽取失败/部分失败/整体失败三出口、两入口、单条经历导入 tab 不回归）
  - Files: 无代码改动（走查取证）
  - Depends on: 1.2, 2.2, 3.2
  - Steps: 按 design.md「Regression Scope」逐项走查并记录：AI 可用保存→抽取（阶段文案+耗时）→预览→确认保存→成功重置→打开编辑器；无 AI 保存→完成重置；抽取失败「重新抽取」；部分失败「重试保存剩余项」且只补未完成项；整体失败「重试保存」重发请求；两入口一致；单条经历导入 tab 全流程行为与改前一致
  - Verify: 走查记录全部符合 `specs/resume-import/spec.md` delta 三组新增场景 + 既有「失败保留快照并可重试」「部分失败与重试对账」场景；`npx tsc --noEmit`、`npm run lint`、`npm run build` 通过
