# Tasks

## 1. 前端实现

- [ ] 1.1 补齐档案类型与接口调用
  - Files: `frontend/src/types/index.ts`、`frontend/src/lib/api-client.ts`
  - Steps: `types/index.ts` 新增 `BasicInfo`、`Education`、`Certificate`、`JobIntention`、`UserProfile`（含 `user_id`、`basic_info`、`education`、`experiences`、`honors`、`skills`、`job_intention`、`certificates`、`self_evaluation`、`default_scenario`、`created_at`、`updated_at`）与 `UserProfileUpdate`（`user_id` + 可编辑顶层字段），替换仅含默认场景的 `UserProfileScenario`；`api-client.ts` 的 `getProfile` 改为返回 `UserProfile`，新增 `updateProfile(userId, data: UserProfileUpdate)` 调用 `POST /api/profile/{encodeURIComponent(userId)}`；确认 `resume-meta.ts` 的 `defaultScenario` 仍可编译
  - Verify: `cd frontend && npm run lint` 0 错误 0 警告、`cd frontend && npx tsc --noEmit` 0 错误、`cd frontend && npm run build` 通过；之后按前端目录规则还原 `frontend/dist`（`git restore --source=HEAD --worktree -- frontend/dist`、`git clean -fd -- frontend/dist`）
  - No test needed: 只补类型声明与接口调用方法，不改变界面行为

- [ ] 1.2 新增档案编辑表单组件
  - Files: `frontend/src/app/workspace/profile-panel.tsx`（新建）
  - Steps: 实现 `ProfilePanel`（props：`profile: UserProfile | null`、`loading`、`error`、`onRetry`、`saving`、`saveError`、`saveMessage`、`onSave(data: UserProfileUpdate)`）：加载中显示「正在加载档案…」、加载失败显示红框 `role="alert"` 与「重试」；表单字段覆盖基本信息（name/phone/email）、教育经历列表（school/major/degree/time/gpa/ranking/courses，可增删）、技能与荣誉（逗号分隔文本）、证书与语言列表（name/detail，可增删）、求职意向（positions/cities 逗号分隔）、自我评价（Textarea）、默认场景 Select（哨兵值 `none` 映射 `null`，选项不指定/校招/实习/社招）；组件内部 state 由 `profile` 初始化；保存时解析列表（中英文逗号分隔、去空白、去空项、保序去重），忽略空名称证书与全空教育条目，GPA 空发 `null`，构造含 `user_id` 与可编辑顶层字段（不含 `experiences`/`created_at`/`updated_at`）的载荷调用 `onSave`；保存中禁用全部输入与增删按钮、按钮显示「保存中…」；展示 `saveError`（`role="alert"`）与 `saveMessage`（`role="status"`）；输入用 `label htmlFor` + `id`，增删按钮 `type="button"`；样式沿用 Card/Input/Textarea/Select/Button 与 `grid gap-3 sm:grid-cols-2`
  - Verify: `cd frontend && npm run lint` 0 错误 0 警告、`cd frontend && npx tsc --noEmit` 0 错误、`cd frontend && npm run build` 通过；之后还原 `frontend/dist`。前端无自动化测试框架，界面交互由 2.1 浏览器 QA 覆盖
  - Depends on: 1.1

- [ ] 1.3 新增信息库总览组件
  - Files: `frontend/src/app/workspace/library-overview.tsx`（新建）
  - Steps: 实现 `LibraryOverview`（props：`profile`、`profileLoading`、`profileError`、`onRetryProfile`、`projects`、`points`、`libraryLoading`、`libraryError`、`onRetryLibrary`、`aiAvailable`、`onEditProfile`、`onGoEntry`、`onGoDraftReview`）：档案区加载/失败/空/摘要（姓名或「未填写」，基本信息已填项数、教育/技能/荣誉/证书数量、求职意向、自我评价、旧经历数量）与「编辑档案」；点库区加载/失败/空（「点库还没有经历点」+「去录入」）/摘要（项目数、经历点总数、待确认 `draft`+`suggested`、可选用 `confirmed`+`locked`、已归档 `archived`，按项目列出名称与经历点数量）；有待确认点时显示数量，`aiAvailable` 时显示「去确认」调用 `onGoDraftReview`；加载失败显示 `role="alert"` 与「重试」；长文本 `break-words`；样式沿用 Card/Badge/Button
  - Verify: `cd frontend && npm run lint` 0 错误 0 警告、`cd frontend && npx tsc --noEmit` 0 错误、`cd frontend && npm run build` 通过；之后还原 `frontend/dist`。界面交互由 2.1 浏览器 QA 覆盖
  - Depends on: 1.1

- [ ] 1.4 重构抽屉导航并接入简历信息库与 AI 受控面板
  - Files: `frontend/src/app/workspace/page.tsx`、`frontend/src/app/workspace/ai-panel.tsx`
  - Steps: `ai-panel.tsx` 移除 `expanded` 折叠状态与卡片折叠外壳，导出 `AiSection` 类型，`section` 改为受控 props（`section`、`onSectionChange`），未覆盖要求「补点」改为设置预填并调用 `onSectionChange("gap")`，其余子面板与 props 不变；`page.tsx` 把 `TabKey` 扩展为 `overview | profile | entry | ai | select | snapshot | export` 且默认 `overview`，`isTabKey` 与 `tabParam` effect 支持新键；新增 `aiSection` 状态（默认 `jd`）；抽屉顶部加「简历信息库」「AI 增强」两个分段按钮（`variant` + `aria-pressed`，AI 不可用时不渲染 AI 按钮，保留入口激活时都不高亮，点击简历信息库回总览、点击 AI 增强切 `ai`）；简历信息库下用 Tabs 提供「总览 / 档案 / 录入」（总览接 `LibraryOverview`，档案接 `ProfilePanel`，录入接 `PointEntry`）；下方保留「手动选点 / 快照 / 导出」Tabs 与原面板（props 不变），用分隔线隔开；新增档案状态 `profile`/`profileLoading`/`profileError`/`profileRevision`/`profileSaving`/`profileSaveError`/`profileSaveMessage`，挂载时并行调用 `refreshProfile`（请求序号防过期），保存时调用 `updateProfile` 成功后 `getProfile` 刷新并更新 `profileRevision`、显示「档案已保存」，失败显示错误并保留输入；进入档案入口时清空上次保存提示与错误；`aiAvailable` 为 false 时 `activeTab==="ai"` 按 `overview` 显示（不改地址栏），总览「去确认」设置 `aiSection="draft"` 并 `selectTab("ai")`；`selectTab`/`closeDrawer`/`writeUrl` 行为沿用
  - Verify: `cd frontend && npm run lint` 0 错误 0 警告、`cd frontend && npx tsc --noEmit` 0 错误、`cd frontend && npm run build` 通过且静态路由仍为 `/`、`/_not-found`、`/resumes`、`/workspace`；之后还原 `frontend/dist`；`Grep` 确认 `ai-panel.tsx` 不再有 `expanded`/`收起`/`展开` 折叠状态
  - Depends on: 1.2、1.3

- [ ] 1.5 同步项目说明文档
  - Files: `README.md`、`项目说明文档.md`
  - Steps: 更新工作区抽屉说明：顶部为「AI 增强 / 简历信息库」两部分，简历信息库含总览（档案+点库摘要）、档案编辑与录入，AI 增强保留四个子功能，手动选点/快照/导出暂留抽屉下方；更新 `?tab=overview|profile|entry|ai|select|snapshot|export` 与目录说明
  - Verify: `Grep` 确认 `README.md`、`项目说明文档.md` 包含新入口与 `?tab=` 键说明，且不再把抽屉描述为「AI 增强卡片 + 四个平铺标签」
  - No test needed: 只改文档
  - Depends on: 1.4

## 2. 集成检查

- [ ] 2.1 隔离数据副本上用浏览器走通验收条件 1–9
  - Files: `verification.md`
  - Steps: 复制 `backend/data/` 到被忽略的缓存目录，用临时 `FLUXCV_ENV_FILE`（临时管理令牌、副本 `DATA_DIR`、`CORS_ORIGINS`）启动隔离后端（端口避开 8000）；前端静态导出或开发服务指向隔离后端；浏览器依次验证：抽屉一级切换与默认总览、`?tab=overview|profile|entry|ai|select|snapshot|export` 定位与地址栏同步、总览摘要与空/错/重试状态、档案加载/编辑/增删条目/保存成功与失败/保存后新建快照含新档案且旧快照不变、录入写入点库与旧档案迁移后总览统计更新、手动选点/快照/导出行为不变、AI 可用时四子功能与总览待确认跳转、AI 不可用时无 AI 标签与 `?tab=ai` 降级、收起展开保留状态、编辑页主区与「我的简历」入口、约 375px 与桌面宽度；结束后停止服务并还原 `frontend/dist`
  - Verify: 浏览器观察结果逐条记进 `verification.md` 的验收条件证据，且 `git status --short -- backend/data frontend/dist` 为空；后端 `cd backend && ./venv/Scripts/python -m pytest -q tests` 全部通过
  - Depends on: 1.4、1.5
