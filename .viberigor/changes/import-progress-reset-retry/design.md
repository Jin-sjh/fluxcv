# Design

## Context

- 导入面板状态机在 `frontend/src/app/workspace/use-resume-import.ts`：`saving`（保存原文窗口，`saveSource` L201–228 内含 `runExtract`）→ `extracting`（AI 抽取中）→ 预览编辑 → `committing`（`doCommit` L333–369）。`committing` 内部：成功分支清空预览并显示成功消息（L352–358）；部分失败显示 `commitResult.failed_items` +「重试保存剩余项」（`retryCommit = doCommit(true)`）；**整体失败走 `catch → setError`（L362–364），无任何重试入口**——这是本方案的第 3 个改动点。
- 阶段展示现状：按钮「保存中…」（`state.saving`，L206–212）+ 一行「正在抽取经历…」（`state.extracting`，L257）。问题：两阶段都显示「保存中…」，且无耗时。
- 调用方：`workspace/page.tsx` L348 持有 `importState` 对象，整对象传给两个入口（L512、L541），hook 返回对象只增字段不破坏调用方。
- 归档经验（`archive/2026-12-23-full-resume-import/knowledge.md`）：①「部分失败重试」的分类逻辑（`buildCommitRequest` L230–331）是 S45 踩坑修过的，**本方案不碰它**，新增的「整体失败重试」是独立按钮、直接重发 `commit(false)`，不进入重试分类链路；②QA 断言要精确文案 + 捕获真实请求体（`page.on("request")`），不凭宽泛文案匹配——本方案 AC4 的验收照此执行。
- 前端无测试设施（沿用 S40–S45 口径）：每任务 tsc/lint/build + 浏览器走查取证。

## Goals / Non-Goals

**Goals:**

- 用户在任何等待阶段都能判断「系统在哪一步、等了多久、还能不能等」。
- 三个失败出口（抽取失败 / 部分失败 / 整体失败）都有明确重试入口，行为一致可预期。

**Non-Goals:**

- 不做百分比进度条或任何假进度（后端单次长请求无真实进度，用户已确认取舍）。
- 不改单条经历导入（`import-panel.tsx`）的成功路径与保存流程（其成功重置行为已符合口径）。
- 不改后端接口、错误码、点库/快照数据行为。
- 不动「打开简历编辑器」按钮、两个入口的共用状态机制。

## Impact Analysis

- **Direct changes**: `frontend/src/app/workspace/use-resume-import.ts`（新增 `commitFailed` 状态与成功重置；`retryCommit`/`buildCommitRequest` 不动）；`frontend/src/app/workspace/resume-import-panel.tsx`（阶段文案区、耗时计时器、「重试保存」按钮）。
- **Upstream / downstream and interfaces**: `workspace/page.tsx` 只消费 `importState` 对象，字段只增不改，无需改动；两个入口（信息库摘要条 / AI 增强）共享同一 hook 实例，行为自动一致，无契约变化。
- **Existing data and state**: 无。不读写点库、快照、档案；不落 localStorage。

## Decisions

1. **阶段文案由既有布尔状态派生，不新增 phase 枚举状态。** `saving && !extracting` → 「正在保存原文…」；`extracting` → 抽取阶段文案 + 耗时。派生逻辑写在面板渲染层。放弃「在 hook 里加 `phase: "save" | "extract" | ...` 字符串状态」：与既有布尔状态重复同一信息，两处状态可能漂移（S45 的经验就是状态口径不一致出 bug），且面板是唯一的展示消费方。
2. **耗时计时器放面板组件，不进 hook。** `useEffect` 监听 `state.extracting`：变 true 时记录起始时间戳、起 1s 间隔更新本地秒数 state；变 false 时清理。放弃 hook 内计时：耗时是纯展示细节，进 hook 会扩大 `useResumeImport` 的对外契约面，且 StrictMode 双挂载下 hook 内 timer 更容易漏清理。计时器用「起始时间戳 + now 差值」而非每秒 +1 累加，避免漂移。
3. **整体失败用独立布尔 `commitFailed` 标记，不复用 `error` 文本判断。** `doCommit` 的 `catch` 里置 true，`doCommit` 开头与成功/部分失败分支置 false；面板在 `commitFailed` 时于错误提示旁渲染「重试保存」按钮，点击调用既有 `state.commit()`（即 `doCommit(false)`）。放弃「在 `error` 文案里判断是否整体失败」：文案是给人看的，拿它做分支会因文案改动而悄悄失效。放弃「复用『重试保存剩余项』按钮」：部分失败（有 `commitResult`）与整体失败（无 `commitResult`）是两条互斥路径，混用会让 S45 修好的部分失败重试分类链路暴露在新代码路径上。
4. **成功重置只加在 `doCommit` 成功分支（`setText(""); setTitle("")`）和无 AI 的 `saveSource` 完成路径；AI 可用分支与 `aiError` 路径不清空。** 理由：AI 可用时保存原文后还有预览/重试环节，`retryExtract` 依赖 `text`（L400）；`aiError` 时清空原文会让「重新抽取」无源可用。无 AI 路径保存即完成，清空与「导入成功」语义一致。放弃「所有路径统一清空」：会破坏重试能力，且超出已确认的验收口径。
5. **不改 `import-panel.tsx`。** 其成功路径已清空输入（L284–287）、部分失败已有重试（L445「重试保存剩余点」）；其整体失败路径存在同样缺口，但按澄清口径（假设 2）本次不动，保持改动面最小。

## Compatibility

- `useResumeImport` 返回对象只增 `commitFailed`，不改任何既有字段语义；`page.tsx` 与两个入口零改动。
- 规格里「重新抽取」「重试保存剩余项」「两个入口共用状态」「无 AI 保存原文」等既有场景的行为全部保持（对应 AC5 回归检查）。
- 无版本或迁移窗口（纯前端展示层）。

## Regression Scope

- 完整简历导入：AI 可用全流程（保存→抽取→预览→确认保存→成功重置）、无 AI 分支（保存→完成提示）、抽取失败「重新抽取」、部分失败「重试保存剩余项」、整体失败「重试保存」（新）。
- 两个入口（信息库摘要条「导入简历」/ AI 增强「完整简历导入」）切换后阶段文案与按钮行为一致。
- 「打开简历编辑器」按钮（`onGoSnapshot`）在成功重置后仍可点、仍跳对快照。
- 单条经历导入 tab 全流程不回归（代码未改，走查确认即可）。

## Rollback

两个前端文件还原（`git revert` 或 `git restore`），无数据、无接口影响，还原后行为即回到执行段 47 之前。无数据库、生产数据或外部系统牵连。

## Risks / Trade-offs

- StrictMode 双挂载导致计时器重复启动 → 计时器清理逻辑写在 effect cleanup 里，挂载两次则前一次被正确清理；走查时观察耗时数字不翻倍跳变。
- 计时器泄漏（面板卸载时未清）→ effect 依赖 `state.extracting`，组件卸载必走 cleanup；走查时切换 tab 后无残留 interval（用 `console` 或行为观察）。
- 「重试保存」按钮在意外路径出现（如 `error` 同时被其它校验错误触发）→ 按钮渲染条件只绑 `commitFailed`，不绑 `error`；QA 覆盖「校验类错误（如未选场景）不出现重试按钮」。
- 成功重置后用户想回看原文 → 原文已逐字存在快照 `markup` 里（规格「原文逐字保存为草稿快照」），走「打开简历编辑器」可回看，不丢数据。
- dev 构建产物污染 `frontend/dist`（S45 已踩）→ QA 用当前 3000 生产静态服务或 `npm run build` 后服务，跑 `npm run dev` 前按前端目录规则还原 dist。

## Open Questions

None。
