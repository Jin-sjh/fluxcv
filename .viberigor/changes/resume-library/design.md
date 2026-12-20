# Design

## Context

- 现状：`/workspace` 是简历编辑页（`frontend/src/app/workspace/page.tsx`），右侧抽屉标题「工作区功能」，内容为 `AiPanel` 卡片（默认折叠，四个子功能 `jd/gap/import/draft`）加一组 `Tabs`（`entry` 录入、`select` 手动选点、`snapshot` 快照、`export` 导出）。`activeTab` 默认 `entry`；`tabParam` 的 effect 校验 `tab` 后展开抽屉并定位；`selectTab` 写本地 state 并用 `history.replaceState` 写 `tab` 参数；抽屉用 `hidden` 类保持挂载，所以收起再展开保留状态，切换标签则卸载非当前面板。
- `AiPanel`（`ai-panel.tsx`）内部维护 `expanded`（默认 `false`）、`section`（默认 `jd`）与 `gapPrefill`（带 nonce 的预填请求）；JD 未覆盖要求的「补点」把需求与 JD 预填到缺口追问并切到 `gap`；JD 带入选点由 `page.tsx` 的 `bringInRecommendedPoints` 合并选中并 `selectTab("select")`。
- 档案接口：`GET /api/profile/{user_id}` 用户不存在时返回 200 与空档案；`POST /api/profile/{user_id}` 只更新请求体里出现的顶层字段，教育条目缺 `courses`/`ranking` 时按 school/major/degree 匹配旧条目保留，`default_scenario` 非法返回 422（`backend/app/routes/data_entry/profile.py:17-34`、`backend/app/modules/data_entry/profile_service.py:49-131`、`backend/app/models/base.py:32-93`）。
- 前端现状：`types/index.ts` 只有 `UserProfileScenario`（仅 `default_scenario`）；`api-client.getProfile` 只被 `resume-meta.defaultScenario` 用于读取默认场景；没有 `updateProfile`；`listProjects`/`listPoints` 已存在并供 `page.tsx` 的 `refreshLibrary` 使用。
- 快照：新建快照把当时的档案与选点冻结进 `modules`；已有快照不随档案变化，前端没有同步入口（`backend/app/modules/resume_snapshot/freeze.py:136-145`、`service.py:195-215`）。因此编辑档案只影响之后新建的快照。
- 前端约定与样板：`frontend/` 目录规则；shadcn/ui（`card`、`input`、`textarea`、`select`、`button`、`badge`、`tabs`）、`lucide-react`、Tailwind；表单样板 `point-entry.tsx`（`label htmlFor` + `Input/Select`、`grid gap-3 sm:grid-cols-2`、`role="alert"` 红框、`role="status"` emerald、提交中禁用并改文案「…中」）；错误文案统一走 `errorMessage`；页面在 `<Suspense>` 内使用 `useSearchParams`，写地址栏用 `history.replaceState`；静态导出 `output: 'export'`。
- 归档经验：`2026-12-19-workspace-editor-first`（`useSearchParams` 必须包 `Suspense`；写回地址栏同时维护本地 state；换数据源用 `key` 重挂载）；`2026-12-20-resume-management`（多个写入口用统一互斥状态；规格场景变更要同步 QA 检查与验证记录计数）；`2026-12-17-resume-editor`（验证后还原 `frontend/dist`；QA 用隔离 `DATA_DIR` 与临时 env）；`2026-12-16-core-workspace`（新能力规格变更写 Purpose）。
- 项目没有前端自动化测试框架（`.viberigor/artifacts/project/context/baseline.md` 覆盖缺口），前端验证靠 `lint`、`tsc --noEmit`、`npm run build`（之后还原 `frontend/dist`）与隔离数据副本上的浏览器 QA。

## Goals / Non-Goals

**Goals:**

- 抽屉顶部改为「AI 增强 / 简历信息库」两个一级标签，默认简历信息库。
- 本次构建「简历信息库」部分：总览（档案 + 点库摘要）、档案编辑表单、录入入口；总览数据由现有档案与点库数据实时计算。
- 「AI 增强」保留现有四个子功能及交互；手动选点、快照、导出保持原入口与行为。
- 复用既有后端接口与 shadcn/ui 组件，不改后端、不改数据结构。

**Non-Goals:**

- 不把手动选点、快照、导出迁入简历信息库（后续任务）。
- 不接入标签待归位、归档点恢复、点历史回滚；不改点确认流程。
- 不改 AI 四个子功能的请求、校验、展示逻辑与接口契约。
- 不改编辑页主区、`/resumes` 管理页、首页导航。
- 不引入新的状态管理库、组件库或前端测试框架；不改 `?tab=` 之外的路由与本地存储结构。

## Impact Analysis

- **Direct changes**:
  - `frontend/src/app/workspace/page.tsx`：顶部一级切换；简历信息库子入口（总览 / 档案 / 录入）；保留下方「手动选点 / 快照 / 导出」Tabs；`activeTab` 扩展为 7 个键并默认 `overview`；`?tab=` 校验与同步；新增档案状态与 `refreshProfile`、保存档案流程；新增 `aiSection` 状态；总览「去确认」跳转 AI 草稿审阅；AI 不可用降级。
  - `frontend/src/app/workspace/ai-panel.tsx`：去掉外层折叠卡片与 `expanded`；`section` 改为受控 props（`section`、`onSectionChange`）；其余子功能与 props 不变。
  - 新增 `frontend/src/app/workspace/library-overview.tsx`：信息库总览展示组件（档案摘要、点库摘要、待确认提醒、快捷入口、加载/空/错误状态）。
  - 新增 `frontend/src/app/workspace/profile-panel.tsx`：档案编辑表单（加载/错误/空表单/表单/保存中状态与增删条目）。
  - `frontend/src/lib/api-client.ts`：`getProfile` 返回完整 `UserProfile`；新增 `updateProfile(userId, data)` 调用 `POST /api/profile/{user_id}`。
  - `frontend/src/types/index.ts`：新增 `BasicInfo`、`Education`、`Certificate`、`JobIntention`、`UserProfile`、`UserProfileUpdate`（替换仅含默认场景的 `UserProfileScenario`）。
  - `frontend/src/app/workspace/point-entry.tsx`：内部不改，仅挂载位置移到简历信息库「录入」。
  - 文档 `README.md`、`项目说明文档.md`。
- **Upstream / downstream and interfaces**:
  - 后端接口无新增或修改；`POST /api/profile/{user_id}` 请求体必须含 `user_id`（模型必填），只提交可编辑顶层字段，响应 `{success, user_id}`；`GET` 返回完整档案（不存在返回空档案 200）。
  - `?tab=` 新增 `overview`、`profile`、`ai`；原有 `entry`、`select`、`snapshot`、`export` 保留可用。
  - `AiPanel` 的 props 变化只影响调用方 `workspace/page.tsx`；`PointEntry`、`PointSelector`、`SnapshotPanel`、`ExportPanel` 的 props 与内部行为不变。
  - `resume-meta.defaultScenario` 读取 `getProfile().default_scenario`，返回类型扩展后仍兼容。
- **Existing data and state**:
  - 档案文件、点库文件、简历快照文件均不改结构、无迁移。
  - 浏览器 localStorage 的 `fluxcv_current_user` 键与格式不变；无新增缓存或全局状态。

## Decisions

1. **用单一 `activeTab` 状态统一三层导航。** 联合类型 `overview | profile | entry | ai | select | snapshot | export`，默认 `overview`；`?tab=` 校验、`selectTab` 与 `writeUrl` 沿用现有写法；不带 `tab` 或未知值时抽屉收起。点击「功能」按钮打开抽屉时显示当前 `activeTab` 对应入口（首次为总览）。
   - 放弃：为一级标签、子入口、保留入口各维护一份 state（收起/展开、URL 同步与默认值容易互相矛盾）。
2. **顶部一级切换用两个分段按钮，简历信息库子入口与保留入口用受控 Tabs。** 一级按钮用 `Button` 的 `default`/`outline` 变体与 `aria-pressed`（沿用 `AiPanel` 现有子功能按钮写法）；当激活的是保留入口（手动选点/快照/导出）时两个一级按钮都不高亮，内容区只显示对应保留面板；点击「简历信息库」回到总览，点击「AI 增强」进入 `ai`（保留上次的 `aiSection`）。AI 不可用时不渲染「AI 增强」按钮。
   - 放弃：用 Radix Tabs 做一级切换（无选中态需要额外处理，三层嵌套 Tabs 增加复杂度）。
3. **保留入口放在抽屉下方独立 Tabs 区。** 手动选点、快照、导出沿用原 `Tabs` 与面板（props 不变），位于一级内容区下方并用 `border-t border-slate-200 pt-4` 分隔；录入从原 Tabs 移入简历信息库子入口。后续任务再把三者迁入简历信息库。
   - 放弃：本次直接迁入（提案已确认后续再迁入，避免扩大范围）。
4. **AI 增强去掉折叠外壳，`section` 由页面控制。** `AiPanel` 删除 `expanded` 与展开/收起按钮，保留四个子功能按钮与各面板；`section` 由 `page.tsx` 的 `aiSection`（默认 `jd`）控制；未覆盖要求的「补点」改为 `onSectionChange("gap")` 并设置预填；总览「去确认」设置 `aiSection="draft"` 后 `selectTab("ai")`。其余 AI 子面板不变。
   - 放弃：一级标签下再保留一层折叠（冗余）；放弃把 AI 子功能写进 URL（现有行为未进 URL，保持现状）。
5. **AI 不可用时的降级。** `aiAvailable` 为 `false` 时：不渲染「AI 增强」按钮；若 `activeTab === "ai"`（如直接打开 `?tab=ai` 或清除令牌后），按 `overview` 显示简历信息库总览，不显示 AI 入口或报错，不主动改写地址栏 `tab`；总览的待确认提醒只在 `aiAvailable` 时渲染跳转按钮。
   - 放弃：显示禁用态 AI 标签或占位文案（规格要求无 Key 时不显示 AI 入口或 AI 相关报错）。
6. **总览为纯展示组件，数据来自页面级 `projects` / `points` / `profile`。** 页面挂载时并行加载点库（现有 `refreshLibrary`）与档案（新增 `refreshProfile`，用请求序号只应用最新响应）；总览在渲染时计算：项目数、经历点总数、待确认（`draft`+`suggested`）、可选用（`confirmed`+`locked`）、已归档（`archived`）、每个项目的经历点数量，以及档案各项已填情况。录入/迁移/档案保存成功后刷新对应数据，总览自动更新；不另存汇总状态。
   - 放弃：新增后端汇总接口或在前端缓存统计（均可从现有数据算出）。
7. **档案编辑表单字段与保存载荷。** 字段：基本信息（name、phone、email）；教育经历列表（school、major、degree、time、gpa、ranking、courses）；技能与荣誉（逗号分隔）；证书与语言列表（name、detail）；求职意向（positions、cities 逗号分隔）；自我评价文本域；默认场景下拉（不指定 → `null`，校招/实习/社招；Radix Select 用哨兵值 `none` 避免空字符串）。解析规则：列表按中英文逗号分隔、去空白、去空项、保序去重；证书 name 去空白后为空的行忽略；教育条目各字段去空白，全部为空的行忽略；gpa 去空白为空时发 `null`。保存载荷只含 `user_id` 与上述顶层字段，不发送 `experiences`、`created_at`、`updated_at`。`POST` 成功后调用 `getProfile` 重新读取，更新页面 `profile` 与表单基线并显示「档案已保存」；`POST` 或重读失败显示 `errorMessage` 并保留表单输入。
   - 放弃：把表单字段拆成多次请求（后端已支持按顶层字段部分更新）；放弃在前端校验邮箱/电话格式（后端未校验，保持宽松）。
8. **档案表单状态与组件拆分。** 页面持有数据与保存流程状态（`profile`、`profileLoading`、`profileError`、`profileSaving`、`profileSaveError`、`profileSaveMessage`、`profileRevision`）；`ProfilePanel` 通过 props 接收数据与回调，展示加载/错误/空表单/表单/提交中状态；表单字段是组件内部 state，页面用 `key={profileRevision}` 在加载或保存刷新后重挂载初始化；保存中禁用全部输入与增删按钮，保存按钮显示「保存中…」。
   - 放弃：页面持有每个输入字段（字段多、增删列表逻辑属于表单）；放弃用 effect 逐字段同步 `profile` 到 state（`key` 重挂载更可靠，沿用归档经验）。
9. **界面状态清单与文案。**
   - 一级切换：AI 可用显示「AI 增强」「简历信息库」两个按钮；AI 不可用只显示「简历信息库」；保留入口激活时两个按钮均不高亮。
   - 总览：档案加载中显示「正在加载档案…」；点库加载中沿用「正在加载点库…」；档案全空显示「档案还没有内容」与「编辑档案」；无项目/点时显示「点库还没有经历点」与「去录入」；档案加载失败显示红框 `role="alert"` 与「重试」；点库加载失败沿用现有错误与「重试」；有待确认点时显示数量，AI 可用时附「去确认」按钮；长姓名/项目名 `break-words` 不撑破。
   - 档案表单：加载中「正在加载档案…」；加载失败红框与「重试」；空档案显示空表单（默认场景不指定）；保存中字段与增删按钮禁用、按钮「保存中…」；保存成功 `role="status"`「档案已保存」；保存失败 `role="alert"` 并保留输入；多条教育与证书正常增删；超长文本正常输入与换行；窄屏字段单列堆叠。
   - 录入、手动选点、快照、导出、AI 四个子功能：沿用现有状态与文案不变。
   - 401/503：沿用 `AdminTokenGate` 弹窗与错误展示。
   - 抽屉收起再展开保留当前入口与面板状态（沿用 `hidden` 容器）；切换入口卸载非当前面板（与现有标签切换一致）。
10. **样式与响应式沿用现有规范。** 只用现有 shadcn 组件（Card、Button、Input、Textarea、Select、Tabs、Badge）与 Tailwind 色值（slate/red/emerald 与主按钮默认样式）；不新增设计变量；档案表单 `grid gap-3 sm:grid-cols-2`，教育/证书条目 `rounded-lg border border-slate-200 p-3 space-y-3`，操作按钮组 `flex flex-wrap gap-2`；在约 375px 与桌面宽度检查。
    - 放弃：引入新表单库或新视觉方向。
11. **无障碍与验证。** 表单输入使用 `label htmlFor` 与 `id`，增删按钮 `type="button"` 且有可读文本；错误 `role="alert"`、成功 `role="status"`；Tabs 使用 shadcn/Radix 自带键盘行为。阶段 5 按需做无障碍检查。前端不新增测试框架，用 lint、tsc、build（后还原 `frontend/dist`）与隔离数据副本浏览器 QA；后端跑全量 pytest 回归。

## Compatibility

- 后端接口与数据文件不变；`POST /api/profile/{user_id}` 只更新发来顶层字段的语义不变；`getProfile` 返回完整档案类型，`defaultScenario` 仍读取 `default_scenario`。
- `?tab=`：`entry|select|snapshot|export` 保持可用；新增 `overview|profile|ai`；不带或未知值抽屉收起；参数名与写回方式不变。
- 本地存储键 `fluxcv_current_user` 与格式不变；无存量数据迁移。
- 已有简历快照冻结规则不变；档案编辑只影响之后新建的快照（前端无同步入口，本次不新增）。
- 编辑页主区、`/resumes` 管理页、首页导航不受影响。

## Regression Scope

- 后端：`cd backend && ./venv/Scripts/python -m pytest -q tests`（重点档案、简历结构与快照相关测试）。
- 前端静态检查：`cd frontend && npm run lint`、`cd frontend && npx tsc --noEmit`；`cd frontend && npm run build` 后确认静态路由仍为 `/`、`/_not-found`、`/resumes`、`/workspace`，再还原 `frontend/dist`。
- 浏览器回归（隔离数据副本）：抽屉一级切换与默认总览；`?tab=overview|profile|entry|ai|select|snapshot|export`；总览统计与空/错状态；档案加载、保存、失败、重试与增删条目；录入写入点库与迁移后总览更新；手动选点、创建快照、导出；AI 可用时四个子功能与总览待确认跳转；无 Key 时 AI 入口隐藏与 `?tab=ai` 降级；收起展开保留状态；编辑页主区保存与导出；`/resumes` 入口；约 375px 与桌面宽度。

## Rollback

- 还原 `frontend/src/app/workspace/{page,ai-panel}.tsx`、`frontend/src/lib/api-client.ts`、`frontend/src/types/index.ts` 与文档；删除 `frontend/src/app/workspace/library-overview.tsx`、`profile-panel.tsx`。无后端与存量数据改动，回滚不影响档案、点库与快照文件。

## Risks / Trade-offs

- 过渡期两套导航（一级切换 + 下方保留 Tabs）可能让用户疑惑 → 保留入口区用分隔线隔开，保留入口激活时一级按钮不高亮；后续任务迁入后收敛。
- 档案保存后重新读取失败导致界面与服务器不同步 → 显示错误并保留输入，允许重试；成功时以 `GET` 结果为准。
- 档案 `POST` 误带 `experiences` 或多余字段 → 载荷显式构造，只含可编辑顶层字段，QA 核对 `experiences` 不变。
- Radix Select 不支持空字符串值 → 用 `none` 哨兵映射 `null`。
- `?tab=ai` 在 AI 不可用时显示总览但地址栏仍为 `ai` → 不报错、不显示 AI 入口，切换入口即更新；规格中写明该行为。
- 列表字段用逗号分隔时值本身含逗号无法表达 → 与项目现有标签输入约定一致，本次不引入标签编辑器。
- 无前端自动化测试 → 靠 lint/tsc/build 与隔离数据浏览器 QA 覆盖验收条件；规格场景与 QA 检查同步维护（沿用 `resume-management` 经验）。
