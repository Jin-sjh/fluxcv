---
modules: [workspace-ai, frontend-workspace]
tags: [ai-enhancement, unified-input, state-freeze, scroll-restoration, radix-dialog, playwright]
problem_type: 交互设计
---

# 经验记录：ai-enhancement-unified-input

## 现象

- AI 增强主窗口同时存在统一输入框与四个处理面板各自的输入框，进入功能后同屏 2–4 个输入位置；右侧功能栏与底部 chips 重复。
- 在功能间切换弹「保留当前/覆盖并切换」，离开完整简历导入还会清空原文；工作区一级入口切换与收起展开后滚动位置不保留。

## 根因

- 单窗口改版只把输入路由放在首页，面板内部仍保留原表单；冲突弹窗是过渡设计，实际各面板本就常驻挂载，状态无需也不应丢弃。
- 模态框单一滚动容器被四个 `TabsContent` 共用，且 `selectTab` 每次给信息库 tab 递增 `anchorNonce`，`LibraryPanel` 的 `useEffect([anchor, anchorNonce])` 在 `anchor` 从 `null` 变 `"overview"` 时也会执行 `scrollIntoView`。
- Next.js `useSearchParams` 会同步 `history.replaceState` 写回的 `tab`，`tabParam` effect 把自身写回当成新深链再次递增 `anchorNonce`。
- 重新展开 Radix Dialog（`forceMount` `modal={false}`）时，FocusScope 自动聚焦首个可聚焦元素（Tabs 附近）会把滚动容器拉回约 116px。

## 有效的方案

- **唯一输入**：统一输入框状态留 `ai-panel.tsx`，新增 `ai-composer.ts` 纯函数集中管理 `composerMaxChars`/`targetMaxChars`/`composerPlaceholder`（完整导入 100000、缺口回答 2000、其余 10000；占位随功能/阶段变化）。
- **只读面板 + 外部输入**：JD 面板用 `JdPrefill{autoMatch}` + `lastPrefillNonce` 自动匹配；缺口面板去需求/JD/回答输入，新增 `answerSubmit`/`onPhaseChange`/`onAnswerFailed`，失败把原文回填输入框；`ResumeImportPanel`/`ImportPanel` 用 `sourceFromComposer`/`externalSource` 条件隐藏任务输入框，信息库入口不传即保持原样，共享同一 `importState`。
- **状态冻结**：删除 `AiSwitchConflictDialog` 与清空逻辑；四面板始终渲染在 `<div hidden>` 中；切换只改目标面板的 prefill，不触碰其他面板。
- **滚动冻结**：`page.tsx` 用 `tabScrollRef` 按 `navTab` 记录 `scrollTop`（`onScroll` 只认 `target===currentTarget`），`useLayoutEffect([navTab, modalOpen])` 恢复；手动点击 Tabs/重新打开传 `selectTab(value,{jump:false})`，仅深链、程序化「带入选点/去选择」保留 `anchorNonce++`。
- **锚点副作用收敛**：`LibraryPanel` 的定位只在 `anchorNonce` 变化时执行（`anchorRef` + `handledAnchorNonce`）；`tabParam` effect 用 `activeTabRef`/`modalOpenRef` 判断 `alreadyShowing` 跳过自身写回；Dialog `onOpenAutoFocus` 阻止默认并 `focus({preventScroll:true})`。
- **QA 细节**：Playwright 点击滚出视口的 Tabs 会自动把模态框滚回可见位置（实测滚到 116），测试滚动冻结需用 DOM `click()` 或先让 tab 可见；故意注入 502 会在 console 产生一条「Failed to load resource」，过滤该预期项。

## 失败的尝试

- 以为只改 `LibraryPanel` 的 effect 依赖就能恢复滚动：仍被 `tabParam` 自同步与 Radix 自动聚焦把滚动拉回 116，三处都修后才稳定。
- 在 `qa_backend.py` 的 Python dict 里沿用 JSON 写法 `false`/`true`，导致 stub 抛 `NameError`、缺口回答走 502 重试失败；stub 布尔必须写 `False`/`True`。
- 用种子项目名「校园二手交易平台」测试导入 commit，后端去重命中已有项目默认 `skip`，产生 0 条新草稿点；测「去确认」需额外用 API 造一条 `draft` 点。

## 验证证据

- 纯函数：`ai-composer.test.ts` 5、`ai-intent.test.ts` 13、`ai-conversation.test.ts` 11、`gap-prefill.test.ts` 4、`import-profile-merge.test.ts` 6，共 39 passed。
- 隔离 Playwright：`qa.py` 84 checks passed, 0 failed（0 非预期 pageerror/console.error；`s55-qa` 临时目录）。
- 静态：`npx tsc --noEmit` 0 错、`npm run lint` 0 错 0 警告、`npm run build` 退出码 0、`frontend/dist` 恢复 0 改动。

## 预防

- 任何「按入口/面板保留状态」的需求，同时检查：组件是否常驻挂载、滚动容器是否共用、是否存在因 prop 变化触发的 `scrollIntoView`、URL 参数自同步与 Dialog 焦点管理。
- 把「同屏只允许一个任务输入框」写成可计数的走查断言（统计 `textarea:visible` 与面板内非结果编辑输入），避免以后又加回面板输入框。
