# Design

## Context

现状（已核实）：

- 抽屉结构：`frontend/src/app/workspace/page.tsx:408-651`，`drawerMounted` 后收起只是 `hidden` 不卸载（`page.tsx:409`），面板内 React 状态天然跨收起保留。
- 数据全在页面层：`projects/points/archivedPoints` 由 `refreshLibrary` 三请求并行拉取（`page.tsx:146-163`，归档点显式 `?status=archived`，见归档 knowledge `2026-12-21-resume-library`）；`selectedPointIds` 仅内存（`page.tsx:130`），已选集合渲染前过滤非可选点（`page.tsx:327-331`）。
- `selectTab` 统一处理入口切换与 URL 同步（`page.tsx:282-295`）；JD 带入落 `selectTab("select")`（`page.tsx:353`）；AI 不可用回落 `effectiveTab`（`page.tsx:357`）。
- 组件库：shadcn new-york，现有 `ui/` 只有 badge/button/card/dialog/input/secret-input/select/tabs/textarea——**无 accordion**，依赖表无 `@radix-ui/react-accordion`。
- 后端契约（`backend/app/routes/point_library.py`、`backend/app/models/point.py:67-158`）：`PATCH/DELETE /projects/{project_id}`（非空删除 409 `PROJECT_NOT_EMPTY`）、`DELETE /{point_id}`（human only，连历史删）、`POST /{point_id}/status`（`action: confirm|lock|unlock|archive|restore`，`expected_version` 可选）、`GET /{point_id}/history`（`List[PointVersion]`：version/snapshot/actor/action/at）、`POST /{point_id}/rollback`（`{version, actor, expected_version?}`）。点 `line` 上限 2000 字、`metric` 100、项目名非空 ≤100。
- 前端缺口：`api-client.ts` 只有 `updatePoint/changePointStatus`，**无** `updateProject/deleteProject/deletePoint/getPointHistory/rollbackPoint`；`types/index.ts` 无 `ProjectUpdate/PointVersion`。
- 草稿审阅已有"只提交实际变化字段 + 不带 `expected_version` 变化不 PATCH + 冲突提示刷新"的成熟模式（`workspace-ai` spec:128、`draft-review-panel.tsx:220`），点就地编辑沿用。

要避开的已记录坑（引用归档 `knowledge.md`）：

- `2026-12-21-resume-library`：隔离 QA 用全新临时数据目录 + `NEXT_PUBLIC_API_URL` 显式指向隔离端口 + 单脚本编排（杀旧进程→seed→起服→QA→停服→还原 dist）；宽松输入不用 `type="email"` 类原生约束。
- `2026-12-22-remove-legacy-experience-chain`：QA 里 `goto` 用 `networkidle`、`fill` 后轮询 `isEnabled`（水合竞态）；错误断言过滤非空 `[role=alert]`（避开路由播报器）；MODIFIED 规格变更整块复制含全部保留场景。
- `2026-12-19-workspace-editor-first`/`2026-12-22-user-auth`：会话身份统一 `getUser()?.userId`，新接口调用一律走 `apiClient.request` 的 business face，不拼 `localhost`。

## Goals / Non-Goals

Goals：抽屉内"档案→录点→修点→勾选→去快照"在单一折叠面板完成；点/项目管理前端补齐（全用现成接口）。

Non-Goals：不做常驻侧栏；不动快照/导出/AI 面板内部；不做标签归一/待归位界面；不做点虚拟滚动；不加后端；不引入新依赖。

## Impact Analysis

- 重写：`app/workspace/page.tsx` 抽屉区（结构 + tab 语义映射）。
- 新增组件（全部在 `app/workspace/`）：`library-panel.tsx`（容器+摘要条+底部已选条）、`profile-section.tsx`（包现有 `ProfilePanel`）、`project-card.tsx`（头/折叠/编辑/删除/加点）、`point-row.tsx`（勾选+就地编辑+状态操作）、`point-history.tsx`（历史 Dialog+回滚）、`archive-section.tsx`（归档区）。
- 吸收删除：`library-overview.tsx`（摘要与统计并入 `library-panel`）、`point-entry.tsx`（建项目保留、加点并入项目卡）、`point-selector.tsx`（勾选并入 `point-row`；`isSelectablePoint` 迁移为共享辅助，`page.tsx`/带入逻辑引用处同步）。
- `lib/api-client.ts`：新增 `updateProject/deleteProject/deletePoint/getPointHistory/rollbackPoint`（business face）。`types/index.ts`：新增 `ProjectUpdate/PointVersion`。
- 传参改动：`ai-panel.tsx`/`jd-match-panel.tsx`/`gap-fill-panel.tsx` 的 `onSelectTab("select")` 落点（函数名不变，语义改为"打开面板并展开项目区"）；`snapshot-panel.tsx` 的 `onGoSelect` 同。
- 文档：`README.md`「功能页面」工作区行、`backend/API.md` 若提及抽屉 tab（核对为主，预计无）。
- 不动：后端全部、`/resumes`、`/login`、编辑器、`lib/session.ts`、`components/ui/*`。

## Decisions

1. **折叠控件自研，不引入 accordion 依赖**。按钮 + `aria-expanded` + 条件渲染，样式沿用现有 Card/Button 类（同"功能"按钮的 aria 模式 `page.tsx:396-398`）。放弃：装 `@radix-ui/react-accordion`（新依赖+新组件文件，收益仅是动画）。
2. **区段展开状态放 `LibraryPanel` 内部 state**（`profileOpen: boolean`、`expandedProjectIds: Set<string>`、`archiveOpen: boolean`），不落 URL/localStorage——只在同一面板共用（数据分层顺序 5），抽屉不卸载机制保证收起再展开保留。放弃：放进页面层（无其他消费者）；放进 URL（键爆炸、与"区段不算入口"语义冲突）。
3. **tab 语义映射**：`overview`→面板顶部（不强制展开）；`profile`→展开档案区并滚动定位；`entry`/`select`→展开项目点库区并滚动定位（多区同请求时后者覆盖）。URL 同步收窄为：一级入口切换（信息库/AI/快照/导出）与收起删参同步；面板内区段展开/收起 MUST NOT 改写 URL（无新键）。放弃：区段操作也写 URL（四键退化为锚点标记，噪声大）。→ 阶段 3 落 `core-workspace`/`resume-library` MODIFIED。
4. **摘要条**替代总览：一行统计（项目 N · 点 M · 待确认 K · 已选 S）+ AI 可用时「去确认」（沿用切 AI+draft，`page.tsx:485-488` 逻辑）+ 「+ 新建项目」；空态/错误/重试语义沿用「信息库总览」需求（不引入新文案规则）。放弃：保留独立总览卡片区（与面板重复）。
5. **项目卡**：头部=名称+组织/角色/时间一行+「已选 x/y」+编辑/删除图标；展开=点列表（新点在上）+「+ 添加点」内联表单（line 必填、tags 逗号分隔、metric 可选，提交 `confirmed`，沿用 `point-entry.tsx` 逻辑）。编辑态头部换内联表单（只提交变化字段）；删除按钮：有未归档点时禁用并提示"先归档或删除全部点"，空项目点击即 `DELETE`（`window.confirm`，沿用项目既有确认方式）。归档点不出现在正常列表，只在归档区。
6. **点行**（`point-row.tsx`）：勾选框（仅 confirmed/locked 可勾，其余禁用+「仅已确认或已锁定的点可选」）、line（`break-words`）、状态徽标、tags/metric 摘要、操作按钮集按状态机显示——draft/suggested：编辑、确认、归档、历史；confirmed：编辑、锁定、归档、历史、勾选；locked：编辑、解锁、归档、历史、勾选；archived（归档区内）：恢复、彻底删除。编辑=行内换表单（line/tags/metric），保存只提交变化字段并带 `expected_version`；成功刷新点库；409 `VERSION_CONFLICT` → 自动 `refreshLibrary` + 行内提示"该点已有新变化，已重新载入，请重试"。彻底删除用 `window.confirm`，文案明示"连历史版本一起删除，不可恢复"。
7. **版本历史**：行上「历史」打开 Dialog——列表每版 `version/actor/action/at` + 该版内容预览（line 前 80 字），非当前版给「回滚到此版本」（`window.confirm` 后 POST rollback，带 `expected_version`）；成功关 Dialog 并刷新点库、行上闪现"已回滚至 v<n>"。
8. **底部粘性条**：`已选 N 个点` +「去创建快照」（N=0 禁用），点击 `selectTab("snapshot")`；位置 `sticky bottom-0` 于滚动容器内。已选集合仍只存内存（保留行为）。
9. **抽屉加宽** `max-w-[560px]→max-w-[640px]`：面板含就地编辑表单后 560px 过挤；仍单一断点、不改小屏行为（<640px 时本就全宽）。放弃：拖拽调宽（新功能非必需）。
10. **响应式与极端内容**：375px 全宽覆盖层沿用；点 2000 字换行不破版、tags 多行 wrap、项目名 100 字截断换行；数百点不分页不虚拟滚（抽屉原生滚动；超 300 点时逐项目折叠天然限量渲染展开体）。
11. **`isSelectablePoint` 迁到 `library-panel.tsx` 导出**（或保留 point-selector 文件仅导出辅助）——取前者：point-selector 整体删除，`page.tsx:327`、带入过滤、测试引用同步。

## Compatibility

- `?tab=` 七键全部继续可开（四键语义变锚点，旧链接不 404 不落空白）；localStorage 无新增/结构变化；点库/档案数据形状不变（后端零改动）；无会话/凭据变化。
- 旧版浏览器缓存的 `fluxcv_current_user` 等键不受影响（本次不碰）。

## Regression Scope

- 浏览器走查（隔离环境 QA 编排，S40/S42 有效方案）：AC2–AC11 全链路 + 极端数据（2000 字点、100 字项目名、50+ 点、49 点演示数据）+ 375px 与 1280px 两档宽度。
- 既有能力回归：档案保存六场景（resume-library）不受结构改动影响；快照/导出/AI 面板功能路径；`?tab=` 逐键；收起保留；AI 不可用回落；会话门/管理令牌门不受影响。
- 后端：全量 pytest 应与基线持平（1355 passed + 1 skipped，预期零 diff）。
- 前端：`npm run lint`、`npx tsc --noEmit`、`npm run build`（构建后还原 `frontend/dist`）。

## Rollback

纯前端提交链，`git revert` 本任务全部提交即回退；无数据/接口/配置迁移，回退后 `?tab=` 恢复四 tab 语义。验证：revert 后 lint/tsc/build + 走查信息库默认路径。

## Risks / Trade-offs

- `page.tsx` 抽屉区重写牵连 6 个面板的 props → 面板组件内部零改动、只改容器与回调名；每个任务完成即浏览器冒烟，不留到最后。
- 就地编辑与 AI 面板并发写同一点 → `expected_version` + 冲突自动刷新（Decision 6），不用乐观合并。
- 单面板滚动区内再叠 Dialog/行内表单，焦点与滚动位置易乱 → 编辑/历史期间保持区段展开态，Dialog 关闭后焦点回到触发按钮（沿用 shadcn Dialog 默认行为）。
- 无前端测试框架，行为主要靠 QA 脚本兜底 → 走查断言按规格场景逐条写（阶段 3 场景即 QA 清单），沿用 S40 单脚本编排。
