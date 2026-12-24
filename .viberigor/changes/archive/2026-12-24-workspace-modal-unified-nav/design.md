# Design

## Context

- **项目写法**：`.viberigor/rules/scopes/frontend.md` 要求基础组件用 shadcn/ui（`src/components/ui/`）、图标用 `lucide-react`、静态导出 `output: 'export'`、build 后还原 `frontend/dist`；`.viberigor/rules/project.md:80` 指定界面改动按 `vr-frontend`；项目无前端工程专题与独立设计 token 文件，样式沿用 Tailwind 类与 `ui/` 组件现有色板。
- **样板**：`frontend/src/components/model-config-modal.tsx:327-633`（受控 `Dialog`、`sm:max-w-[600px] max-h-[90vh] overflow-y-auto`），`frontend/src/components/ui/dialog.tsx:1-122`（Radix `@radix-ui/react-dialog@1.1.15`，导出 `Dialog`/`DialogPortal`/`DialogTitle`/`DialogClose` 等；`DialogContent` 内含 `<DialogPortal>` 未透传 `forceMount`、`DialogOverlay` 在 `modal={false}` 下为 `null`）；`frontend/src/app/workspace/page.tsx:433-631` 为本次被替换的自研抽屉。
- **归档经验**：
  - `archive/2026-12-19-workspace-editor-first/knowledge.md`：「浮层抽屉要保留面板中间状态：首次打开后保持挂载，收起用 `hidden` 隐藏；地址栏参数消失时也要收起」——本次用常驻挂载策略延续。
  - `archive/2026-12-22-unified-library-panel/knowledge.md`：dev×build 同写 `frontend/dist` 会互踩出 `-4094`，QA 期间不与 `npm run build` 并发；「把实体对象快照存进组件 state 而数据源在并发刷新」导致陈旧覆盖——本次不新增实体快照状态。
  - `archive/2026-12-24-import-progress-reset-retry/knowledge.md`：导入状态在共享 hook 里，容器切换不得卸载面板以免丢原文/进度。
- **现状事实**：`page.tsx:39-70` 的 `TabKey` 七值与 `anchorFor`、`page.tsx:266-274` 的 `tabParam` effect、`page.tsx:282-298` 的 `selectTab`、`page.tsx:334-337` 的 `closeDrawer` 是唯一导航状态源；`page.tsx:450-475` 顶部两按钮与 `page.tsx:558-627` 底部 `Tabs` 并存构成两层导航；`library-panel.tsx:112-121` 用 `anchor`/`anchorNonce` 滚动定位；`ui/dialog.tsx:36-37` 的 `DialogContent` 内部已包含 `<DialogPortal><DialogOverlay /></DialogPortal>`。

## Goals / Non-Goals

**Goals:**

- 四个功能入口支承在一个居中模态框、一组一级 `Tabs` 中，消除两层并列导航与「快照/导出激活时顶部不高亮」的歧义。
- 模态框提供可见遮罩、Esc、遮罩/外部点击关闭、关闭 X，且关闭后编辑器主区完全可交互、可滚动、可被读屏访问。
- 首次打开后内容常驻挂载，关闭再打开保留全部面板中间状态与上次一级入口。

**Non-Goals:**

- 不改 `LibraryPanel`、`AiPanel`、`SnapshotPanel`、`ExportPanel` 内部逻辑与子分区；不新增导航层级。
- 不改后端、数据契约、URL 参数集合与 `?resume_id=` 解析；不引入新依赖或新状态管理库。
- 不修复范围外缺陷 `I-022`（375px 窄屏编辑器主区溢出）。
- 打开态焦点陷阱非本变更目标（见已知限制）。

## Impact Analysis

- **Direct changes**：`frontend/src/app/workspace/page.tsx`（容器、导航、状态与 URL 联动）、`README.md`、`项目说明文档.md`（措辞同步）。
- **Upstream / downstream and interfaces**：`ResumeEditor` 的 `headerActions`（`page.tsx:413-429`）只改按钮点击回调的命名，传参形态不变；`LibraryPanel`、`AiPanel`、`SnapshotPanel`、`ExportPanel` 与 `useResumeImport` 的参数与回调契约不变，仅挂载父容器由 `<aside>` 变为 `DialogContent`；`?tab=` 七值与 `?resume_id=` 地址契约不变。
- **Existing data and state**：无服务端数据、本地存储或文件变动；`drawerMounted`/`drawerOpen`/`activeTab`/`anchorNonce`/`aiSection`/`importState` 等前端状态留在 `page.tsx`，`activeTab` 保持七值（见决定 3）。

## Decisions

### 决定 1：复用 `@radix-ui/react-dialog` 的 `Dialog` + `DialogPortal forceMount`，恒定 `modal={false}` + 自绘遮罩
- **做法**：`<Dialog modal={false} open={modalOpen} onOpenChange={(open) => { if (!open) closeModal(); }}>`（从 `@/components/ui/dialog` 引入 `Dialog`、`DialogPortal`、`DialogTitle`、`DialogClose`），使用 `<DialogPortal forceMount>` + 自绘遮罩 `<div className="fixed inset-0 z-40 bg-slate-900/30" onClick={closeModal} aria-hidden />` + `<DialogPrimitive.Content forceMount className="fixed left-1/2 top-1/2 z-50 ... max-w-[960px] max-h-[90vh] overflow-y-auto">`（`@radix-ui/react-dialog` 的 `Content`，含 `role="dialog"`、aria 属性与 `DialogTitle`、关闭 X 用 `DialogClose asChild` 或 `DialogPrimitive.Close`；显式 `aria-describedby={undefined}` 消除 Radix 1.1.15 未门控的 `Missing Description` 控制台 warning）。首次打开后 `modalMounted=true`，关闭时仅 `modalOpen=false` 并在外层容器加 `hidden`（`DialogPortal forceMount` 保证 `PortalPrimitive` 与 `DialogPrimitive.Content` 常驻，DOM 与面板状态均不丢）。
- **为何不直接用 `ui/dialog.tsx` 的 `DialogContent`**：`ui/dialog.tsx:36-37` 的 `DialogContent` 内部 `<DialogPortal>` 未透传 `forceMount`，`open=false` 时 `Presence` 会卸载整个 Portal 子树导致状态丢失；且其 `DialogOverlay` 在 `modal={false}` 下返回 `null`（无遮罩）。因此复用 `Dialog`/`DialogPortal`/`DialogTitle`/`DialogClose` 与 Radix `Content`，不修改共享组件 `ui/dialog.tsx`，避免影响其他弹窗。
- **常驻与关闭路径**：所有关闭路径统一 `closeModal`：功能按钮、Esc（`DismissableLayer` 的 `useEscapeKeydown` 按 `context.layers` 层栈只让最上层消费，内嵌弹窗打开时自动优先，外层无需全局 DOM 计数启发式）、点击自绘遮罩（`onClick` 仅在按下与抬起位移 ≤5px 时关闭，并 `onPointerDown` 阻止冒泡以免 `DismissableLayer` 的 `pointerDownOutside` 双重触发；右键与拖拽起手不关闭）、关闭 X（`DialogClose` → `onOpenChange(false)`）、`tabParam` 消失（置 `modalOpen=false` 并删 `?tab=`）。`closeModal` 内置 `setModalOpen(open => { if (open) writeUrl(...); return false; })` 守卫，关闭态常驻的 `DismissableLayer` 再触发 `onDismiss` 时不会重复改写 URL。
- **功能按钮防「关了又开」**：`DialogContentNonModal.onInteractOutside` 只对 `context.triggerRef` 豁免，未用 `DialogTrigger` 时点击「功能」按钮会先由 `pointerdown` 触发 `closeModal`，再由 `click` 触发按钮 `onClick` 重新打开。做法：显式给 `DialogPrimitive.Content` 传 `onPointerDownOutside` 与 `onInteractOutside`，命中「功能」按钮 ref 时 `event.preventDefault()`；按钮 `onClick` 为 `if (modalOpen) closeModal(); else selectTab(activeTab);`，`aria-expanded={modalOpen}`。
- **放弃**：`forceMount + modal={true}`（经核对 `@radix-ui/react-dialog@1.1.15` 源码：`DialogContentModal` 的 `hideOthers(content)` 是 mount-only effect，关闭态外部节点仍被 `aria-hidden`；`RemoveScroll` 常驻锁滚动，会让关闭后的编辑器主区不可交互/不可滚动）；动态切 `modal={modalOpen}`（`DialogContentModal` 与 `DialogContentNonModal` 是不同组件类型，切换会重挂子树丢状态）；不设 `forceMount`（关闭即卸载，丢导入原文、勾选和展开状态）；保留自研 `<aside role="dialog">`（无 Esc 关闭）；自建新 Dialog 组件（项目已有 Radix Dialog）。
- **已知限制**：`DialogContentNonModal` 的 `trapFocus=false`，打开态无 Radix 焦点陷阱；且 `forceMount` 下 `FocusScope` 不卸载，`AUTOFOCUS_ON_MOUNT` 与 `onUnmountAutoFocus` 均不触发，所以关闭后不会自动回焦「功能」按钮、重开不会自动聚焦进模态框。这与「常驻挂载保留状态」在 Radix 1.1.15 默认配置下互斥。打开态焦点陷阱记为已知限制，后续若需要交由无障碍专项；AC3 要求的 Esc、遮罩、关闭按钮与 URL 关闭路径由 `DismissableLayer` 与 `closeModal` 完整覆盖。
- **无障碍**：`DialogPrimitive.Content` 自带 `role="dialog"`、aria 属性，配合 `DialogTitle` 与关闭 X；模态框内嵌弹窗（点版本历史、公司 logo 选择）同为 Radix Dialog（各自 Portal 与 DismissableLayer 栈），QA 逐条验证焦点与层级；发现新的焦点问题交给无障碍能力。

### 决定 2：单层四入口统一用 `Tabs` 组件，四个 `TabsContent` 强制常驻 + 显式 `hidden`
- **做法**：模态框内只保留一个 `<Tabs value={navTab} onValueChange={selectTab}>`，`TabsList` 为「简历信息库」`overview`、「AI 增强」`ai`（仅 `aiAvailable`）、「快照」`snapshot`、「导出」`export`；每个入口一个 `<TabsContent forceMount hidden={navTab !== value}>`，删除顶部两按钮与底部 `LEGACY_TABS`。Radix `TabsContent` 在 `forceMount` 下 `hidden: !present` 恒为 `false`，必须由业务代码显式传 `hidden={navTab !== value}`（四个面板全部写明），否则四个面板会同屏可见。
- **放弃**：保留两层导航（S48 澄清 Q1 已否决）；按任务流重组为三块（会改变快照/导出直达路径，用户选 A）。

### 决定 3：导航值与七值深链的映射
- **做法**：引入 `navTab: "overview" | "ai" | "snapshot" | "export"`，由 `effectiveTab` 派生（`page.tsx:382` 的 `ai && !aiAvailable → overview` 降级先生效，再按 `profile`/`entry`/`select` 映射到 `overview`），保证 AI 不可用时不会出现无对应 `TabsTrigger` 的 `navTab="ai"` 导致空白面板。`selectTab(value)` 仍接受七值，写回 `activeTab` 与 `?tab=`，信息库锚点值只增加 `anchorNonce` 触发滚动，不长出新的可见 tab；`tabParam` effect 保持不变，合法七值展开并定位，无 `tab` 收起。`?tab=ai` 且 AI 不可用时保持地址栏 `tab=ai` 不改写（`resume-library/spec.md:28`），仅显示信息库面板。
- **锚点滚动时序**：`library-panel.tsx:112-121` 的 `scrollIntoView` 在 `hidden`（`display:none`）时无效；实现时需保证 `tabParam` 直接深链 `profile/entry/select`、从 `snapshot/export` 切回 `overview`、以及 `hidden` 期间 URL 变化三类路径下，`anchor` 与 `anchorNonce` 在面板可见后能触发滚动（例如在 `tabParam` effect 与 `selectTab` 中统一递增 `anchorNonce`，并在 QA 分三类路径验证）。
- **放弃**：把 `TabKey` 直接缩成四值（会破坏 `?tab=profile/entry/select` 三个既有锚点）；另建一份导航状态（与 URL 不同步）。

### 决定 4：界面状态清单与数据位置
| 状态 | 表现 |
|---|---|
| 首次加载 | `modalMounted=false`，模态框不渲染；`userId` 未就绪时四个面板仍显示原有「正在准备工作区…」占位 Card；`resolveError` 保持原有错误页与「重试」 |
| 登录态 / 会话过期 | `SessionGate` 与 `SESSION_EXPIRED_EVENT` 行为不变；未登录时不探测 `/api/ai/status`、不显示 AI 入口 |
| 没有数据 | 由各面板既有空态处理，模态框不加额外空态 |
| 出错 | 由各面板既有错误提示与重试处理；模态框关闭再打开不丢错误提示与已填内容 |
| 无权限 / AI 不可用 | `aiAvailable=false` 时不渲染「AI 增强」入口，不显示 AI 报错；`aiAvailable` 动态 false↔true 时入口与 `navTab` 同步降级/恢复；`?tab=ai` 降级为信息库且不改写地址栏 |
| 模态框打开态 | 可见遮罩、单层四入口 Tabs、内容区滚动；Esc/遮罩/关闭 X/「功能」按钮均可关闭；关闭路径统一 `closeModal`，关闭态无残留 `aria-hidden`、无 `RemoveScroll` 锁滚动 |
| 提交中 / 成功 / 失败 | 现有面板内按钮禁用、成功/失败提示与 S47 导入三行为（阶段提示+已耗时、成功重置、整体失败重试）完全保留；`window.confirm` 等内嵌阻断行为不变 |
| 内嵌弹窗 / 面板跳转 | 点版本历史、公司 logo 选择 Dialog 可正常打开与关闭；`onGoSnapshot`/`onGoSelect`/`onGoDraftReview` 正常 |
| 内容极端 | 960px 宽度下项目卡、导入预览、AI 四分区按现有 Tailwind 断点自适应；375px 窄屏全宽显示、内容区滚动（编辑器主区已知 I-022 不在本范围） |
| 关闭与重开 | 常驻挂载；关闭只隐藏，重开回到上次 `navTab`，滚动位置与面板中间状态保留 |

- **数据位置**：`modalOpen`/`modalMounted`/`activeTab`/`anchorNonce`/`aiSection` 与既有状态同在 `page.tsx`，不新增全局状态或本地存储；`?tab=` 是地址栏中的唯一可分享导航状态。

### 决定 5：样式与响应式断点
- **外观**：沿用项目 shadcn/ui 与 Tailwind 现有色板（`bg-slate-50`、`bg-slate-900/30`、`border-slate-200`），不新增规范外颜色或间距；自绘遮罩沿用抽屉的 `bg-slate-900/30`。
- **断点**：沿用项目既有 `sm:` 断点（640px）与 `max-w-[960px]` 上限；375px 全宽、768px 自适应、1280px 居中 960px 三档在 QA 走查；`TabsList` 窄屏固定用 `grid w-full grid-cols-2 sm:inline-flex`（四入口 2×2 排布、三入口末格留空、不溢出），`activationMode="manual"`（避免方向键聚焦自动触发 `selectTab` 改写 `?tab=` 与递增 `anchorNonce`），键盘方向键移动焦点后再按 Enter/Space 激活。

### 决定 6：文档措辞同步范围
- `README.md:47,93`、`项目说明文档.md:15,64,117`：把「抽屉」「侧边抽屉」「顶部两部分 / 抽屉下方保留入口」及表格行标题「工作区功能抽屉」、目录树注释改为「模态框」「单层四个一级入口」，URL 参数与功能清单保持不变；同步在阶段 4 的任务中验证。正式规格三份在阶段 6 同步（见 `proposal.md` Capabilities）。

## Compatibility

- `?tab=` 七值、`?resume_id=` 与 `history.replaceState` 行为不变；旧深链与书签继续有效。
- 登录会话、`GET /api/ai/status` 探测、`useResumeImport` 共享状态不变；无本地存储结构与对外接口变化。
- 无数据迁移与版本窗口；回退只需还原 `page.tsx`、两份文档及阶段 6 同步的三份正式规格。

## Regression Scope

- 四个入口的直达与切换、AI 显隐降级与动态变化、`?tab=profile/entry/select` 锚点滚动（首次深链/切换 tab 后深链/隐藏面板期间深链三类路径）、`?resume_id=` 并存。
- 常驻挂载下的中间状态保留：展开项目卡、录入/就地编辑未提交内容、档案表单、勾选、AI 匹配结果、快照详情、导入原文与阶段提示。
- 「功能」按钮开/关（不出现「关了又开」）、Esc / 遮罩 / 关闭 X / URL `tab` 消失四类关闭路径、关闭态编辑器主区可交互/可滚动/可读屏访问（无 `aria-hidden` 残留、无 `RemoveScroll` 锁滚动）、无遮罩误关。
- 模态框内嵌弹窗（点版本历史、公司 logo 选择）可正常打开与关闭，不被模态框遮挡或焦点卡死；「导出 .md」、既有面板跳转、S47 导入三行为均不回归。
- `tsc --noEmit`、`npm run lint`、`npm run build`；375 / 768 / 1280 三档宽度浏览器走查与控制台无异常。

## Acceptance Criteria → 决定 → 验证方式

| AC | 决定 | 验证方式 |
|---|---|---|
| AC1 单层四入口、默认信息库、无第二层导航 | 决定 2、5 | 打开模态框断言四入口与无旧按钮；375/768/1280 走查 |
| AC2 切换同步 `tab`、`aiAvailable` 显隐与 `?tab=ai` 降级 | 决定 2、3、4 | 切换入口读地址栏；`aiAvailable=false` 与 `?tab=ai` 降级断言 |
| AC3 960px/90vh、Esc/遮罩/关闭按钮/URL 关闭、状态保留、关闭态主区可用 | 决定 1、2、3、5 | 尺寸与滚动断言；四类关闭路径；关闭后主区可交互/可滚动/无 `aria-hidden`；重开保留状态 |
| AC4 七值深链与 `?resume_id=` 并存、锚点滚动 | 决定 3 | 七值逐一直达 + 三类锚点路径 + `?resume_id=` 联合断言 |
| AC5 内嵌弹窗、功能按钮开关、导出 .md、面板跳转、S47 导入不回归 | 决定 1、4 | 内嵌 Dialog 与既有流程 Playwright 回归 |
| AC6 构建检查与五处文档措辞 | 决定 6 | `tsc`/`lint`/`build` + 文档 grep 无「抽屉」 |

## Checkpoints

- **CP1（模态框容器与导航落地后）**：用户确认居中模态框外观、遮罩可见、单层四入口、功能按钮开/关及关闭/重开状态保留的真实表现，再继续深链与回归任务。
- **CP2（深链与集成回归完成后）**：用户确认深链、锚点、内嵌弹窗、关闭态主区可用与集成回归结果，再进入阶段 5。

## Rollback

无数据库、生产数据或外部系统改动；`git revert` 本次提交或还原 `frontend/src/app/workspace/page.tsx`、`README.md`、`项目说明文档.md` 与阶段 6 同步的三份正式规格即可完整回退；`frontend/dist` 按前端目录规则还原为未跟踪状态。

## Risks / Trade-offs

- **打开态焦点陷阱与回焦缺失（已知限制，用户裁决 A）**：`modal={false}` 走 `DialogContentNonModal`，不调用 `hideOthers`、不锁滚动/读屏，关闭态主区无残留 `aria-hidden` 与 `RemoveScroll`；但 `trapFocus=false`，且 `forceMount` 下 `FocusScope` 不触发挂载聚焦与卸载回焦；AC/范围不变，后续若需要打开态焦点陷阱交无障碍专项。应对：QA 专测「关闭模态框后编辑器主区可交互/可滚动/可读屏访问」与「内嵌弹窗打开与关闭不被遮挡」。
- **`modal={false}` 下 `DialogOverlay` 返回 `null` 且 `DialogContent` 不透传 `forceMount`**：必须自绘遮罩层绑定 `closeModal`，并用 `DialogPortal forceMount` + `DialogPrimitive.Content forceMount` 保证常驻，否则点击遮罩关闭落空或关闭卸载丢状态；不修改共享 `ui/dialog.tsx`。应对：CP1 实测遮罩、Portal 数量与状态保留；阶段 5 补 `aria-describedby={undefined}` 消除控制台 `Missing Description` warning 并纳入控制台断言。
- **`TabsContent` 默认卸载与 `hidden` 不自动隐藏**：四个 `TabsContent` 必须 `forceMount` + 显式 `hidden={navTab !== value}`，否则切 tab 丢状态或四面板同屏可见。应对：任务 Verify 与 QA 逐入口断言仅一个面板可见。
- **960px 宽度对 375px 窄屏的遮挡**：模态框全宽覆盖编辑器主区，但这是模态框的预期行为；关闭按钮与 Esc 始终可达。应对：375/768/1280 三档走查，确认一级入口与关闭按钮可点击、内容区可滚动。
- **`build` 与 3000 静态服务并发踩 `frontend/dist`**：应对：严格串行执行 `npm run build` 后再跑 Playwright，期间不并发 dev 服务。

## Open Questions

None（范围、容器、尺寸、导航层级、状态保留与需保留行为均已在阶段 1 澄清并获用户认可；阶段 2 工程评审 M1–M5 与 S1–S6 已落实到决定与回归范围）。
