# Design

## Context

- 现在 `/workspace`（`frontend/src/app/workspace/page.tsx`）是四个 tab 的「核心工作区」，简历编辑页是独立路由 `/workspace/resume?resume_id=…`（`frontend/src/app/workspace/resume/page.tsx`，提交 `f6bfd3f` 重排过布局）。本次把编辑页搬成 `/workspace` 主体，四个功能与 AI 增强搬进侧边抽屉。
- 创建快照的请求模型要求 `selection` 至少 1 项、每项 `point_ids` 至少 1 个（`backend/app/models/resume_snapshot.py`）；冻结函数对空选择不需要改动——`freeze_selection` 在空选择时只保留档案模块（`backend/app/modules/resume_snapshot/freeze.py`）。
- 场景由 `build_structure` 决定：请求给场景就用请求的，否则用档案 `default_scenario`，都没有时返回 400 `SCENARIO_REQUIRED`（`backend/app/modules/resume_structure/service.py`）；档案的默认场景可从 `GET /api/profile/{user_id}` 读到（`backend/app/models/base.py` 的 `default_scenario`），没有档案时该接口返回 404。
- 场景模板（模块顺序）由后端 `backend/app/modules/resume_structure/scenarios.json` 提供，公开接口 `GET /api/scenarios` 不需要管理令牌。
- 编辑页与预览目前不读场景；`QUICK_MODULES` 是固定 10 项（`frontend/src/lib/resume-source.ts`）。
- 静态导出下 `useSearchParams()` 必须包在 `<Suspense>` 里（现有 `resume/page.tsx` 的做法）；当前编辑页只在 `resume_id` 变化时加载，换简历时不清空上一份的文档状态。
- 前端没有同步点库的入口，也没有档案接口；`PATCH /api/resumes` 前端未调用。
- 归档经验：`2026-12-17-resume-editor`（快捷插入按钮用 `onMouseDown` 的 `preventDefault()` 保住光标、隔离数据副本上做浏览器 QA、验证记录不写令牌与本机路径）、`2026-12-16-core-workspace`（改请求契约要读完模型到服务的校验链、没有前端测试框架时在验证记录里写明缺口）、`2026-12-14-resume-snapshot`（写文件的操作在 `await` 之后用同一段同步代码完成）。本次沿用：只改 `selection` 的下限声明、`update` 的判断放在既有 `_transition` 的同步段里、QA 在隔离数据副本上做。

## Goals / Non-Goals

**Goals:**

- 进入 `/workspace` 就能编辑简历，功能抽屉随用随开，地址栏参数能定位功能。
- 空白草稿的创建与改场景走现有接口，不新增端点。

**Non-Goals:**

- 不给已有快照追加选点，不新增「把点库内容并入当前简历」的接口。
- 不改点库、档案、AI 能力、快照状态机、源码语法与预览渲染。
- 不做抽屉里新建快照后自动切换主区、拖拽排序、抽屉宽度记忆等扩展。

## Impact Analysis

- **Direct changes**:
  - 前端：`frontend/src/app/workspace/page.tsx`（重写为编辑页主体 + 抽屉）、新增 `frontend/src/app/workspace/resume-editor.tsx`（由 `resume/page.tsx` 抽出）、删除 `frontend/src/app/workspace/resume/page.tsx`、`frontend/src/app/workspace/snapshot-panel.tsx`（「预览/编辑」链接与切换前确认）、`frontend/src/lib/api-client.ts`（`listScenarios`、`updateResumeSnapshot`、`getProfile`）、`frontend/src/types/index.ts`（`ResumeUpdateRequest`、`ScenarioTemplate`、`UserProfile` 的 `default_scenario`）。
  - 后端：`backend/app/models/resume_snapshot.py`（`selection` 下限、`ResumeUpdateRequest.scenario`）、`backend/app/modules/resume_snapshot/service.py`（`update` 的场景分支）、`backend/tests/test_resume_snapshot.py`。
  - 文档：`README.md`、`项目说明文档.md`、`backend/API.md`。
- **Upstream / downstream and interfaces**:
  - `POST /api/resumes/{user_id}`：`selection` 允许空数组（放宽），其余校验不变。
  - `PATCH /api/resumes/{user_id}/{resume_id}`：新增可选 `scenario`；只有空白草稿可改，其余返回 409。
  - `GET /api/scenarios`、`GET /api/profile/{user_id}`：前端新增调用，都只读。
  - 前端路由：`/workspace/resume` 删除；`/workspace?resume_id=<id>` 成为编辑入口。
- **Existing data and state**:
  - 快照文件结构不变（`scenario` 字段早已存在），旧快照照常读取，不需要迁移。
  - 空白草稿是普通草稿；回滚后仍可读、可删。
  - 同步点库（`POST /sync`）对空白草稿沿用既有规则：仍不含经历模块、`markup` 被清空；前端没有同步入口。

## Decisions

1. **编辑页抽成组件，页面负责决定打开哪份简历。** `resume-editor.tsx` 接收 `resumeId`（`null` 表示页面还在决定）、`onOpenSnapshotList`、`onDirtyChange` 与 `headerActions`；`page.tsx` 负责用户 id、点库、快照列表、抽屉与地址栏参数。
   - 放弃：把编辑逻辑整段留在 `page.tsx`（单文件会超过 700 行，抽屉和编辑器互相牵连）。
2. **地址栏参数用 `useSearchParams()` 读（包 `<Suspense>`），用户操作写回用 `history.replaceState`，同时维护本地 state。** 抽屉里的「预览/编辑」和错误页的「我的简历」是同路由跳转，靠 hook 更新触发重新解析；自动创建空白草稿后写回 `resume_id`，刷新仍是同一份。
   - 放弃：只在挂载时读 `window.location`（同路由跳转会停在旧简历）。
3. **换简历时重置编辑器状态，未保存的修改先确认。** `resumeId` 变化即清空 `snapshot`、文档与源码并回到加载态；页面用 `onDirtyChange` 知道当前是否有未保存修改，抽屉里的「预览/编辑」在有未保存修改时先 `confirm`，取消则不跳转。
4. **没有 `resume_id` 时的解析顺序：最近草稿 → 创建空白草稿。** 用 `listResumeSnapshots` 的顺序取第一个 `status === "draft"`；列表请求成功且没有草稿时才创建（列表失败只显示错误与「重试」，不在无令牌或网络故障时反复创建）。创建成功后写回 `resume_id` 并刷新抽屉里的快照列表。
5. **空白草稿的场景先读档案默认，没有再用「校招」。** `GET /api/profile/{user_id}` 的 `default_scenario` 为空或档案不存在（404）时用 `campus_recruit`。
   - 放弃：不传 `scenario`、等 400 `SCENARIO_REQUIRED` 再重试（每个新用户都会先产生一次失败请求和一条错误日志）；放弃在前端写死默认场景（会盖掉档案默认）。
6. **防重复创建用按用户 id 区分的模块级 in-flight promise，覆盖「读列表 → 取最近草稿或创建空白草稿」整段解析**，结束（成功或失败）即清除。React StrictMode 下 effect 会跑两次，两个 effect 共用同一个解析。
   - 放弃：`useRef` 标志（StrictMode 的清理会让第二个 effect 跳过，结果没有 `resumeId`）；放弃只包住创建请求（两次解析交错时仍会建出第二份）。
7. **抽屉是右侧固定面板 + 半透明遮罩。** 顶栏放开关按钮，点遮罩或「收起」关闭。抽屉开合与 `tab` 分开：带 `?tab=<入口>` 进入时展开并定位；切换入口时写 `tab`（四个入口都写，包括 `entry`）；收起时删除 `tab`；地址栏 `tab` 消失（如同路由跳转到 `?resume_id=`）时也收起。抽屉第一次打开后保持挂载，收起时用 `hidden` 隐藏，保留面板里的录入、AI 匹配与快照详情状态。
   - 放弃：把抽屉做成挤压主区的第三栏（预览宽度会被挤到不可用）；放弃沿用现有「entry 时删除 tab」的写法（`?tab=entry` 就不会展开抽屉）；放弃每次关闭都卸载面板（会丢掉面板里的中间结果）。
8. **顶栏「我的简历」改成打开抽屉的快照列表**，不再跳转（跳转会把主区换成另一份简历）。加载失败时的「我的简历」仍是链接，用来丢掉无效的 `resume_id`。
9. **删除当前打开的快照后重新解析**：页面收到删除回调时用 `router.replace` 去掉地址栏的 `resume_id`（保留当前 `tab`），让第 4 条重新打开最近草稿或新建空白草稿；地址栏参数随之由 `useSearchParams()` 更新。删除的若是当前正在编辑且有未保存修改的简历，删除前再确认一次。
10. **快捷插入顺序取自 `GET /api/scenarios`。** 按模板 `modules` 的 key 顺序排 `QUICK_MODULES`，模板里没有的（`custom`，以及校招/实习模板里的 `work_experience`、社招模板里的 `internship_experience`）保持原相对顺序排在后面；接口失败时用原顺序。
    - 放弃：在前端写死三份顺序（与 `scenarios.json` 重复，会漂移）。
11. **「空白草稿」的定义：状态是 `draft` 且 `modules` 里没有 key 属于经历模块（后端 `EXPERIENCE_MODULES`）的模块。** 后端 `update` 用它判断，前端用同一个条件决定是否显示场景选择器。保存过源码的空白草稿仍算空白：改场景只动 `scenario` 与 `updated_at`，不重算 `modules`、不清空 `markup`。
12. **改场景被拒绝时整次 `PATCH` 不写。** 含经历模块的草稿返回 409 `SCENARIO_NOT_CHANGEABLE`，`details` 为 `{"status": 当前状态, "action": "scenario", "reason": "has_selection"}`（与既有 `RESUME_STATUS_CONFLICT` 的 `{"status", "action"}` 形状一致）；非草稿沿用 `_transition` 已有的 409 `RESUME_STATUS_CONFLICT`。
    - 放弃：改场景时重跑 `build_structure` 重算档案模块（会把档案后来改的内容写进快照，破坏「保存即冻结」）。
13. **场景选择器放在左栏顶部卡片（模式切换与快捷插入所在的那张卡）**，只在空白草稿显示；选项取自 `GET /api/scenarios` 的模板（取不到时退回内置三项）；改完立即更新按钮顺序，并通知页面刷新抽屉里的快照列表。
14. **`selection` 仍必填，只把下限从 1 改为 0。** `point_ids` 仍至少 1 个。
    - 放弃：把 `selection` 改成可省略（现有 `POST` 请求体校验测试按「缺字段 422」写，改动面更大）。

## Compatibility

- `POST /api/resumes`：传非空 `selection` 的调用方行为不变；空 `selection` 由 422 变为 201（放宽）。
- `PATCH /api/resumes`：不带 `scenario` 时行为不变；带 `scenario` 且值与当前相同时不写文件。
- 前端：`/workspace/resume` 旧链接失效（提案已标 BREAKING）；`/workspace?tab=` 保留。
- 存量快照数据不需要迁移。

## Regression Scope

- 后端：`tests/test_resume_snapshot.py`（模型校验、创建、更新、状态机、错误码、并发写入）、`tests/test_resume_source.py`、`tests/test_resume_source_api.py`、`tests/test_resume_export.py`、`tests/test_workspace_ai_flow.py`、`tests/test_admin_auth.py`。
- 前端：编辑页全部交互（模式切换、快捷插入位置、样式工具栏、保存、只读、导出 .md、换简历后重新加载）、抽屉四个功能与 AI 面板、`npm run build` 的静态路由清单（`/workspace/resume` 消失）。

## Rollback

- 前端还原到 `f6bfd3f` 的 `resume/page.tsx` 与 `page.tsx`，删除 `resume-editor.tsx`。
- 后端还原 `resume_snapshot.py` 与 `service.py` 的两处改动。空白草稿是普通草稿，回滚后仍能读取、修改、删除，不需要数据清理。

## Checkpoints

- CP1（后端）：模型、服务与 `test_resume_snapshot.py` 完成，`pytest -q tests` 全通过 → 提交。
- CP2（前端）：`resume-editor.tsx`、`page.tsx`、删除旧路由、api-client 与类型完成，`npm run lint` 0 错误 0 警告、`npx tsc --noEmit` 0 错误、`npm run build` 通过并还原 `frontend/dist` → 提交。

用户已在本会话确认「按这个方案修改」，两段之间不额外停顿；每段结束留一次提交作为恢复点。

## Risks / Trade-offs

- StrictMode 或快速刷新导致重复创建空白草稿 → 按用户 id 区分的 in-flight promise + 创建后把 `resume_id` 写进地址栏。
- 列表请求失败时误建草稿 → 只在列表成功且没有草稿时创建，否则显示错误与「重试」。
- 换简历丢掉未保存修改 → `resumeId` 变化重置编辑器，抽屉入口在有未保存修改时先确认。
- 抽屉遮罩挡住预览 → 抽屉只在用户主动打开或带 `tab` 进入时出现，收起后主区恢复。
- `GET /api/scenarios` 失败导致按钮顺序不确定 → 失败时保持 `QUICK_MODULES` 原顺序，不阻塞编辑。
- 自动创建的空白草稿占用当天标题序号 → 标题沿用 `defaultSnapshotTitle` 的当天计数，抽屉列表里能看到并可删。
- 仓库里已提交的 `frontend/dist` 仍含旧的 `/workspace/resume` 页面 → 按前端目录规则不提交构建产物；验收只在临时构建里核对路由清单。

## Open Questions

None
