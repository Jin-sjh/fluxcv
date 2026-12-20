# Design

## Context

- 现状：`/workspace` 是简历编辑页主体（`frontend/src/app/workspace/page.tsx`），左侧编辑、右侧 A4 预览；顶栏左上角「我的简历」调用 `ResumeEditor` 的 `onOpenSnapshotList`（`frontend/src/app/workspace/resume-editor.tsx:394-401`），页面把它实现为 `selectTab("snapshot")`（`page.tsx:249-251`），即打开右侧抽屉并定位到「快照」标签。
- 抽屉的 `SnapshotPanel`（`frontend/src/app/workspace/snapshot-panel.tsx`）同时有「用当前手动选中的点创建快照」卡片和「快照列表 / 查看详情 / 删除」。`workspace/page.tsx` 维护 `snapshots` 状态，同时供 `SnapshotPanel`、`ExportPanel` 和 `defaultSnapshotTitle` 使用；删除当前打开快照时用 `handleSnapshotDeleted` 去掉 `resume_id` 重新解析。
- 后端已有 `POST /api/resumes/{user_id}/{resume_id}/submit`（可带 `company`、`position`、`applied_at`、`channel`）、`POST .../archive`、`POST .../copy`、`PATCH ...`（`title`/`jd`/`scenario`）、`DELETE ...`、`GET /api/resumes/{user_id}`（摘要列表，最新在前）。前端 `frontend/src/lib/api-client.ts` 只有创建、修改、列表、读取、删除、源码与导出方法，没有 submit/archive/copy；`frontend/src/types/index.ts` 已有 `ResumeSummary`、`AppliedRecord`、`ResumeUpdateRequest`，没有投递请求类型。
- 共享辅助：`defaultSnapshotTitle` 在 `snapshot-panel.tsx` 导出，`workspace/page.tsx` 用它给自动创建的空白草稿命名；`defaultScenario`（读档案默认场景，404 退回 `campus_recruit`）与 `ensureWorkspaceUserId`（读/生成并写入 localStorage 的当前用户 id）是 `workspace/page.tsx` 的局部函数（`page.tsx:41-47,83-91`）。`getCurrentUserId` / `setCurrentUserId` 在 `frontend/src/lib/storage.ts`。
- 前端约定（`.viberigor/rules/scopes/frontend.md`、现有页面）：shadcn/ui（new-york，`src/components/ui/`，已有 `dialog`、`input`、`button`、`badge`、`card`、`select`、`tabs`）、图标 `lucide-react`、Tailwind；编辑页用 `bg-[#f3f5f9]` 底色、白色 `h-14 border-b border-slate-200` 顶栏、`max-w-5xl` 容器、主按钮 `bg-[#3b66f5] text-white hover:bg-[#2c55e0]`；错误用 `role="alert"` 红框（`border-red-200 bg-red-50 text-red-700`）、状态提示用 `role="status"`；确认弹窗用 `window.confirm`（`snapshot-panel.tsx:161,438-449`）；错误消息统一走 `errorMessage`（`frontend/src/app/workspace/errors.ts`）。静态导出 `output: 'export'`，页面不依赖服务端渲染，新页面为客户端组件且不需要 `useSearchParams`。
- 项目没有前端自动化测试框架（`.viberigor/artifacts/project/context/baseline.md` 覆盖缺口），前端验证靠 `lint`、`tsc --noEmit`、`npm run build`（之后还原 `frontend/dist`）与隔离数据副本上的浏览器 QA。
- 归档经验：`2026-12-19-workspace-editor-first`（换数据源用 `key` 重挂载；未保存修改先确认；并发刷新用请求序号；隔离数据 QA 端口避开 8000、结束后停服务并还原 `frontend/dist`）、`2026-12-16-core-workspace`（新能力规格变更要写 Purpose；验证记录不写临时令牌与本机路径）、`2026-12-17-resume-editor`（验证后还原 `frontend/dist`；QA 用隔离 `DATA_DIR` 与临时 `FLUXCV_ENV_FILE`，不加载真实 `.env`）。

## Goals / Non-Goals

**Goals:**

- 提供独立路由 `/resumes` 的「我的简历」管理页，集中完成全部简历的查看、新建、编辑入口、重命名、标记已投递、标记已淘汰、复制与删除。
- 编辑页「我的简历」、首页导航都能到达管理页；抽屉「快照」标签只保留用选点创建快照与前往管理入口。
- 复用既有后端接口与现有 shadcn/ui 组件，不新增后端端点、不改快照数据结构。

**Non-Goals:**

- 不做列表筛选、分页、搜索、排序切换或批量操作。
- 不做删除/淘汰撤销、回收站。
- 不改编辑页的源码语法、预览、样式工具栏、保存与导出逻辑。
- 不改抽屉的录入、手动选点、导出与 AI 增强功能。
- 不引入新的状态管理库、组件库或前端测试框架。
- 不改首页除导航链接外的文案与区块。

## Impact Analysis

- **Direct changes**:
  - 新增 `frontend/src/app/resumes/page.tsx`：管理页（列表、顶部返回/新建、行操作、加载/空/错误状态）。
  - 新增 `frontend/src/app/resumes/resume-dialogs.tsx`：重命名与标记已投递两个受控对话框。
  - 新增 `frontend/src/lib/resume-meta.ts`：`STATUS_LABELS`、`SCENARIO_LABELS`、`localDateKey`、`formatDateTime`、`defaultSnapshotTitle`、`defaultScenario`。
  - `frontend/src/lib/storage.ts`：新增 `ensureCurrentUserId()`。
  - `frontend/src/lib/api-client.ts`：新增 `submitResumeSnapshot`、`archiveResumeSnapshot`、`copyResumeSnapshot`。
  - `frontend/src/types/index.ts`：新增 `ResumeSubmitRequest`。
  - `frontend/src/app/workspace/resume-editor.tsx`：顶栏「我的简历」改为 `Link href="/resumes"` 并在未保存时确认；移除 `onOpenSnapshotList` 属性；加载失败页「我的简历」链接改 `/resumes`。
  - `frontend/src/app/workspace/page.tsx`：移除 `openSnapshotList` 与 `handleSnapshotDeleted`；改用 `ensureCurrentUserId`、`defaultScenario`、`defaultSnapshotTitle` 的共享实现；`SnapshotPanel` 只传创建所需属性；传给抽屉「前往简历管理」链接未保存确认回调。
  - `frontend/src/app/workspace/snapshot-panel.tsx`：只保留创建快照卡片与「前往简历管理」入口，移除列表、查看详情、删除及相关状态。
  - `frontend/src/app/page.tsx`：导航栏新增「我的简历」链接。
  - `项目说明文档.md`、`README.md`：补充 `/resumes` 入口与抽屉快照标签说明。
- **Upstream / downstream and interfaces**:
  - 后端接口全部沿用，无新增或修改；`submit` 请求体字段 `company`、`position`、`applied_at`、`channel` 与 `SubmitRequest`（`backend/app/models/resume_snapshot.py:134-152`）一致，`applied_at` 传 ISO 字符串带时区（`toISOString()`）。
  - 前端路由新增 `/resumes`；`/workspace?resume_id=<id>`、`/workspace?tab=snapshot` 保持可用；首页与编辑页入口更新。
  - 抽屉 `SnapshotPanel` 的 props 收缩为 `userId`、`selection`、`selectedPoints`、`snapshots`、`onRefreshSnapshots`、`onGoSelect`、`onBeforeManage`，调用方只有 `workspace/page.tsx`。
- **Existing data and state**:
  - 简历快照 JSON 与点库、档案文件不变，无需迁移。
  - 浏览器 localStorage 的 `fluxcv_current_user` 键与生成格式不变；管理页与工作区共用同一用户 id。
  - 无新增缓存或全局状态。

## Decisions

1. **独立路由 `/resumes` 作为管理页。** 页面为客户端组件，不使用 `useSearchParams`，静态导出自动生成 `/resumes` 路由。沿用 `bg-[#f3f5f9]` 底色、白色 `h-14` 顶栏（左：返回编辑 + 标题 + 数量，右：新建简历）、`max-w-5xl px-4 py-6` 容器。
   - 放弃：在 `/workspace` 内用全屏列表视图切换（用户已选择独立页面，也避免编辑页状态与列表互相牵连）。
2. **管理页自己持有列表数据，不引入全局状态。** 挂载时用 `ensureCurrentUserId()` 得到用户 id，调用 `listResumeSnapshots` 读取全部简历；刷新用请求序号只应用最新响应（沿用 `workspace/page.tsx` 的 `snapshotsSeq` 写法）。所有写操作成功后调用一次列表刷新，让服务端返回的状态、标题、投递信息成为唯一来源，不在本地乐观修改。
   - 放弃：操作成功后本地改列表项（投递/复制/删除的派生字段与排序容易和服务端不一致）。
3. **写操作统一用 `creating` 与 `pending` 状态防重复。** `creating` 管「新建简历」，`pending` 为 `null` 或 `{ id, action }` 管行操作；任一写操作进行中时禁用所有行操作按钮与对应对话框确认按钮，新建在列表读取中或读取失败时也禁用，按钮文案显示「创建中… / 保存中… / 投递中… / 淘汰中… / 复制中… / 删除中…」。操作失败显示 `role="alert"` 错误（对话框内失败显示在对话框里并保持打开），列表不变。
   - 放弃：每类操作各自一个 loading 布尔（组合状态多且容易漏禁用）。
4. **行操作按状态提供。**
   - 草稿：编辑（`/workspace?resume_id=<id>`）、重命名、标记已投递、复制、删除。
   - 已投递：查看（`/workspace?resume_id=<id>`，编辑页自动只读）、标记已淘汰、复制、删除。
   - 已淘汰：查看、复制、删除。
   - 删除与淘汰用 `window.confirm` 二次确认；复制直接执行；重命名与投递用对话框。重命名对话框输入标题（`maxLength=100`），去首尾空白后为空时前端提示并阻止提交，成功后 `PATCH` 只传 `title`。
   - 放弃：重命名用 `window.prompt`（样式与校验不统一）；放弃给已投递行显示重命名（后端 PATCH 只允许草稿）。
5. **投递对话框字段：公司、岗位、投递时间、渠道。** 打开时默认填目标快照的 `jd.company`、`jd.position`、当前本地时间（`datetime-local`，格式 `YYYY-MM-DDTHH:mm`）与空渠道；公司、岗位去空白后必填，投递时间必填且可解析；渠道选填（`maxLength=100`）。确认时调用 `submitResumeSnapshot(userId, id, { company, position, applied_at: new Date(appliedAt).toISOString(), channel })`；后端 `applied_at` 带时区按该时刻保存，列表用 `formatDateTime` 按本地时间显示。后端返回 422/409 时在对话框内展示错误并保留输入。
   - 放弃：不带请求体直接投递（JD 公司/岗位为空时会 422，且用户已选择填完整投递信息）；放弃在前端计算 UTC 字符串（`datetime-local` 无时区，转 `Date` 再 `toISOString()` 更可靠）。
6. **共享辅助抽到 `frontend/src/lib/resume-meta.ts` 与 `lib/storage.ts`。** 管理页、`snapshot-panel.tsx`、`workspace/page.tsx` 都要用 `defaultSnapshotTitle` 与 `defaultScenario`；两个页面都要用当前用户 id 的读取/生成。把 `localDateKey`、`formatDateTime`、`defaultSnapshotTitle`、`defaultScenario`、`STATUS_LABELS`、`SCENARIO_LABELS` 移到 `resume-meta.ts`，把 `ensureCurrentUserId` 移到 `storage.ts`，原文件改为导入。`resume-editor.tsx`、`export-panel.tsx` 里各自已有的状态文案与时间格式不在本次触碰范围，保持不动。
   - 放弃：把辅助复制一份到管理页（同一套标题/标签规则以后会漂移）；放弃顺手重构 `resume-editor.tsx` 与 `export-panel.tsx` 的局部文案（扩大改动面，与本需求无关）。
7. **编辑页「我的简历」改为跳转 `/resumes`，有未保存修改先确认。** `ResumeEditor` 内已有 `dirty`（`sourceText !== savedContent`），按钮改为 `Link`，`onClick` 中当 `dirty && !readOnly` 且用户取消确认时 `event.preventDefault()`；移除 `onOpenSnapshotList` 属性。加载失败页的「我的简历」链接同样改指 `/resumes`。抽屉「快照」标签里的「前往简历管理」链接由 `workspace/page.tsx` 传入 `onBeforeManage` 回调，在 `editorDirty` 时同样确认，取消则 `preventDefault()`。
   - 放弃：保留按钮由页面决定（「我的简历」语义已明确是去管理页）；放弃直接跳转不确认（会丢未保存源码修改）。
8. **抽屉「快照」标签只保留创建与入口。** `SnapshotPanel` 删除列表、查看详情、删除、`onBeforeOpen`、`onBeforeDelete`、`onSnapshotDeleted` 与相关状态；保留创建卡片（选点校验、标题输入与默认标题提示、场景选择、创建按钮、成功/错误提示），在创建卡片下方或列表位置放「前往简历管理」入口（链接 `/resumes`）。`workspace/page.tsx` 的 `snapshots` 状态仍保留（创建默认标题与导出标签需要），删除 `handleSnapshotDeleted` 与 `onBeforeOpen`/`onBeforeDelete` 传参。
   - 放弃：在抽屉里保留一个「查看全部」跳转列表（重复入口）；放弃移除创建卡片（选点创建快照仍依赖手动选点的当前选择）。
9. **首页导航新增「我的简历」链接。** 在首页 header 导航的「进入工作区」前加 `Link href="/resumes"` 的 ghost 按钮，与现有导航按钮样式一致；首页其余内容不变。
10. **界面状态清单与文案（用于阶段 3 场景与阶段 5 浏览器测试）。**
    - 管理页首次加载：显示「正在加载简历…」；已有列表时刷新保留旧列表。
    - 空列表：显示「还没有简历。」与「新建简历」按钮。
    - 加载失败：红色 `role="alert"` 错误与「重试」按钮，不显示空状态。
    - 无权限（401/503）：沿用 `AdminTokenGate` 弹窗/顶部提示；页面保留错误与重试。
    - 新建中：按钮禁用显示「创建中…」；失败显示错误且不跳转。
    - 行操作进行中：该行按钮禁用，对应按钮显示处理中文案。
    - 操作成功：刷新列表并显示 `role="status"` 提示（如「已复制为「原标题（副本）」」）。
    - 操作失败：`role="alert"` 错误；对话框内失败保留输入并显示错误。
    - 内容极端：超长标题换行或截断不撑破行；无 JD 显示「无 JD / 岗位」；无投递信息不显示投递行；长列表正常滚动；窄屏下按钮自动换行。
    - 编辑页「我的简历」：未保存修改确认取消后停留；加载失败页链接到 `/resumes`。
    - 抽屉「快照」：无选点空状态、创建中、成功/错误提示、前往简历管理入口。
    - 首页：新增「我的简历」链接。
11. **响应式沿用 Tailwind 默认断点（sm/md/lg）。** 列表行使用 `flex flex-wrap items-start justify-between gap-3`，操作按钮组 `flex flex-wrap gap-2`；对话框加 `w-[calc(100vw-2rem)] max-w-md` 保证窄屏留边；在约 375px 与桌面宽度检查。
    - 放弃：自定义新断点或新设计变量（项目没有专属设计变量表，沿用现有 Tailwind 与页面内既有色值）。

## Compatibility

- 后端接口与快照数据不变，现有调用方与旧简历文件不受影响。
- `/workspace?resume_id=<id>` 与 `/workspace?tab=entry|select|snapshot|export` 保持可用；`?tab=snapshot` 打开后只剩创建卡片与前往管理入口（抽屉列表能力按提案迁移）。
- 编辑页「我的简历」不再打开抽屉，改为跳转 `/resumes`（提案已确认）。
- 首页原有链接不变，仅新增导航项；新增路由 `/resumes` 为纯新增。
- 本地存储键 `fluxcv_current_user` 与生成格式不变。

## Regression Scope

- 后端：`cd backend && ./venv/Scripts/python -m pytest -q tests` 全量（重点 `test_resume_snapshot.py`、`test_resume_source_api.py`、`test_admin_auth.py`）。
- 前端静态检查：`cd frontend && npm run lint`、`cd frontend && npx tsc --noEmit`；`cd frontend && npm run build` 后检查静态路由包含 `/resumes`，再还原 `frontend/dist`。
- 浏览器回归：首页导航与「进入工作区」；`/workspace` 自动打开草稿、保存、导出 `.md`、只读快照、场景选择、抽屉四个标签（录入、选点、快照创建、导出）、AI 面板在无 Key 时不显示；编辑页「我的简历」跳转与未保存确认；抽屉「前往简历管理」未保存确认；管理页全部验收条件（新建、打开、重命名、投递、淘汰、复制、删除、空/错状态）；窄屏（约 375px）与桌面宽度。

## Rollback

- 删除 `frontend/src/app/resumes/`、`frontend/src/lib/resume-meta.ts`，还原 `frontend/src/lib/storage.ts`、`api-client.ts`、`types/index.ts`、`frontend/src/app/page.tsx`、`frontend/src/app/workspace/{page,resume-editor,snapshot-panel}.tsx` 与文档。
- 无后端、数据库或存量数据改动，回滚不影响已有简历文件。

## Risks / Trade-offs

- 投递时间时区处理错误 → `datetime-local` 本地时间转 `toISOString()` 发送，列表按本地时间显示；浏览器 QA 核对填写时间与显示一致。
- 删除与淘汰不可恢复 → 执行前 `window.confirm` 二次确认。
- 未保存修改跳转丢失 → 编辑页「我的简历」与抽屉「前往简历管理」在 `dirty` 时确认，取消则停留。
- 后端 422/409 错误（如投递信息不完整、状态冲突）→ 用 `errorMessage` 在对话框或页面 `role="alert"` 展示，保持输入与列表不变。
- 管理页与工作区用户 id 生成不一致 → 抽 `ensureCurrentUserId` 到 `lib/storage.ts` 两处共用。
- 窄屏操作按钮换行拥挤 → 操作组 `flex-wrap`，对话框留边；QA 在窄屏宽度检查。
- 无前端自动化测试 → 按基线覆盖缺口，用 lint/tsc/build 与隔离数据浏览器 QA 覆盖验收条件。
