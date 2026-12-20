# 验证记录：resume-library

任务起点提交：`5e0e954`

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `cd frontend && npm run lint`、`cd frontend && npx tsc --noEmit`、`cd frontend && npm run build`（之后还原 `frontend/dist`） | lint 0 错误 0 警告、tsc 退出码 0、build 通过（静态路由 `/`、`/_not-found`、`/resumes`、`/workspace`） | 标 `No test needed`（只补类型与接口调用，界面行为不变）；`types/index.ts` 新增 `BasicInfo`/`Education`/`Certificate`/`JobIntention`/`StarExperience`/`Experience`/`UserProfile`/`UserProfileUpdate` 并替换 `UserProfileScenario`；`api-client.ts` 的 `getProfile` 返回 `UserProfile`，新增 `updateProfile`；`resume-meta.defaultScenario` 仍可编译 |
| 1.2 | `cd frontend && npm run lint`、`cd frontend && npx tsc --noEmit`、`cd frontend && npm run build`（之后还原 `frontend/dist`） | lint 0 错误 0 警告、tsc 退出码 0、build 通过（静态路由 `/`、`/_not-found`、`/resumes`、`/workspace`） | 新增 `frontend/src/app/workspace/profile-panel.tsx`：加载「正在加载档案…」/失败红框与「重试」/完整表单（基本信息、教育可增删、技能与荣誉、证书可增删、求职意向、自我评价、默认场景 Select 哨兵 `none` 映射 `null`）；保存解析中英文逗号列表并去空白去重、忽略空名称证书与全空教育条目、GPA 空发 `null`、载荷含 `user_id` 与可编辑顶层字段且不含 `experiences`/`created_at`/`updated_at`；保存中禁用输入与增删并显示「保存中…」，展示 `role="alert"` 错误与 `role="status"` 成功提示；交互由 2.1 浏览器 QA 覆盖 |
| 1.3 | `cd frontend && npm run lint`、`cd frontend && npx tsc --noEmit`、`cd frontend && npm run build`（之后还原 `frontend/dist`） | lint 0 错误 0 警告、tsc 退出码 0、build 通过（静态路由 `/`、`/_not-found`、`/resumes`、`/workspace`） | 新增 `frontend/src/app/workspace/library-overview.tsx`：档案摘要（加载/失败重试/「档案还没有内容」+「编辑档案」/姓名或「未填写」与各档案项已填情况、旧经历数量）、点库摘要（加载/失败重试/「点库还没有经历点」+「去录入」/项目数、经历点总数、待确认、可选用、已归档与按项目经历点数量）、待确认提醒（`aiAvailable` 时才渲染「去确认」）；长文本 `break-words`；交互由 2.1 浏览器 QA 覆盖 |
| 1.4 | `cd frontend && npm run lint`、`cd frontend && npx tsc --noEmit`、`cd frontend && npm run build`（之后还原 `frontend/dist`）；`Grep` 检查 `ai-panel.tsx` 的折叠状态 | lint 0 错误 0 警告、tsc 退出码 0、build 通过且静态路由仍为 `/`、`/_not-found`、`/resumes`、`/workspace`；`ai-panel.tsx` 无 `expanded`/`收起`/`展开` 残留 | `ai-panel.tsx` 移除折叠卡片外壳与 `expanded`，导出 `AiSection`，`section` 改为受控 props（未覆盖要求「补点」设置预填并 `onSectionChange("gap")`）；`page.tsx` 把 `TabKey` 扩展为 7 个键并默认 `overview`，顶部加「AI 增强 / 简历信息库」分段按钮（AI 不可用不渲染 AI 按钮、保留入口激活时都不高亮），简历信息库下用 Tabs 提供总览/档案/录入，下方用分隔线保留手动选点/快照/导出；新增档案加载（请求序号）、保存后重读刷新与提示/错误、`aiSection` 状态与总览「去确认」跳转、`?tab=ai` 在 AI 不可用时按总览显示且不改地址栏；界面交互由 2.1 浏览器 QA 覆盖 |
| 1.5 | `Grep` 检查 `README.md`、`项目说明文档.md` 的 `tab=overview`、`简历信息库` 与旧描述 | 两个文档均包含新入口与 `?tab=overview\|profile\|entry\|ai\|select\|snapshot\|export` 说明及目录注释；不再出现「AI 增强区域」等旧抽屉描述 | 标 `No test needed`（只改文档）；更新工作区抽屉表行、AI 能力描述与 `workspace/` 目录说明 |
| 2.1 | 隔离副本浏览器 QA（临时目录 `%TEMP%\fluxcv-qa-run2`，隔离后端 `127.0.0.1:8100` + 静态服务 `127.0.0.1:3100`，Playwright 脚本 86 项检查）；`cd backend && ./venv/Scripts/python -m pytest -q tests`；`git status --short -- backend/data frontend/dist` | 浏览器 QA `TOTAL=86 PASS=86 FAIL=0`、`unexpected_console=[]`；pytest `1296 passed, 1 skipped`；`frontend/dist` 已还原，`backend/data` 仅剩任务开始前已存在的未跟踪运行时目录 `backend/data/resumes/`（3 个 `user_*.json`，非本任务产生） | 发现并修复：总览未计入已归档经历点，改为并行请求 `listPoints(uid, "archived")` 并计入经历点总数与按项目数量（提交 `13d54d3`）；修复后重新构建静态产物并重跑 QA 全部通过；任务开始前遗留的未跟踪 QA 快照 `backend/data/resumes/qa_ref_readonly.json` 已删除；结束时已停止 8100/3100 隔离服务 |

## 规格一致性

<待阶段 5 填写>

## 回归验证

失败项逐个对照测试基线，标明是新增还是历史遗留。

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|
| 静态检查 | | | | |
| 单元 | | | | |
| 集成 | | | | |
| 兼容性回归 | | | | |
| 端到端 | | | | |
| 性能与安全 | | | | |
| 提交信息 | | | | |

没有运行的类别写明原因。

## 审查

| 意见 | 来源 | 处理 |
|---|---|---|

## QA

环境：复制 `backend/data/` 到临时目录 `%TEMP%\fluxcv-qa-run2\data`；用临时 `qa.env`（`FLUXCV_ADMIN_TOKEN=qa-token`、`CORS_ORIGINS=http://127.0.0.1:3100`、`FLUXCV_API_KEY=qa-dummy-key`）启动隔离后端 `127.0.0.1:8100`；前端以 `NEXT_PUBLIC_API_URL=http://127.0.0.1:8100` 构建后由临时静态服务 `127.0.0.1:3100` 提供；Playwright（Chromium headless）脚本共 86 项检查，结果 `TOTAL=86 PASS=86 FAIL=0`、`unexpected_console=[]`。种子数据：`qa_library`（档案含 1 条教育、1 条旧经历、技能/求职意向/自我评价/默认场景，点库 2 个项目 3 个点：已确认、建议、已归档）；`qa_empty`（空档案与空点库）。

观察结果：

- Phase 1（`qa_library`，AI 可用）：不带 `tab` 抽屉收起；打开抽屉默认选中「简历信息库 → 总览」，顶部两个一级标签与 `aria-pressed` 正确；`?tab=overview|profile|entry|ai|select|snapshot|export` 均能展开并定位，未知 `tab` 与不带 `tab` 抽屉收起，切换一级标签/子入口/保留入口与收起时地址栏 `tab` 同步更新；总览显示姓名、基本信息/教育/技能/荣誉/证书/求职意向/自我评价/旧经历已填情况，点库摘要显示项目 2、经历点 3、待确认 1、可选用 1、已归档 1 及按项目数量，待确认提醒可跳转 AI 草稿审阅；手动选点仅已确认点可勾选（建议点禁用、已归档点不显示）；档案表单带出当前值（默认场景「实习」），教育/证书可增删；保存时按钮显示「保存中…」且输入与增删禁用，POST 载荷含 `user_id` 与可编辑顶层字段、不含 `experiences`/`created_at`/`updated_at`，列表去空白去重、空名称证书与全空教育被忽略、GPA 空发 `null`；保存成功显示「档案已保存」、表单刷新为新值、总览摘要刷新，再次进入档案清空上次提示；保存失败显示可读错误并保留输入、总览不变、重进清空错误；保存前快照冻结旧档案，保存后新快照含更新后的档案（姓名「测试用户改」、2 条教育、荣誉与证书），已有快照内容不变；录入写入点库（已确认）与旧档案迁移后总览统计更新为项目 3、经历点 5、可选用 3、待确认 1、已归档 1；收起再展开保留档案表单未保存输入与 AI 子功能；编辑页主区与「我的简历」入口存在且跳转 `/resumes`；375px 总览与档案表单无横向溢出、顶部一级标签在视口内、教育字段单列；桌面 1280px 正常。
- Phase 2（`qa_empty`，AI 可用）：总览显示「档案还没有内容」与「编辑档案」、「点库还没有经历点」与「去录入」；点击「编辑档案」进入空表单且默认场景为「不指定」；点击「去录入」打开录入面板。
- Phase 3（读取失败与重试）：拦截档案与点库列表请求返回 500 时，总览分别显示 `role="alert"` 错误与「重试」，不显示空状态；恢复后点「重试」分别显示档案摘要与点库摘要（项目 3、经历点 5）。
- Phase 4（AI 不可用）：`llm_available=false` 时不渲染「AI 增强」标签与文字，无 `role="alert"` 报错；`?tab=ai` 按「简历信息库 → 总览」显示且地址栏保留 `tab=ai`；待确认只显示数量不显示「去确认」；切到档案可更新地址栏为 `profile` 且仍无 AI 标签。
- 修复复测：首轮 QA 发现总览「已归档」始终为 0、经历点总数与按项目数量未计入归档点（`listPoints` 默认排除归档点）；修复为并行请求 `listPoints(uid, "archived")` 并计入总览（提交 `13d54d3`），重新构建静态产物后重跑全部 86 项检查通过。
- 清理：任务开始前遗留的未跟踪 QA 快照 `backend/data/resumes/qa_ref_readonly.json` 已删除；`backend/data/resumes/` 下其余 3 个 `user_*.json` 为任务开始前已有的运行时数据，未改动。隔离后端与静态服务均已停止，`frontend/dist` 已按前端目录规则还原。

## 验收条件

对应 `proposal.md` 的验收条件，逐条给出证据。

| 验收条件 | 证据（测试名、命令输出或可观察结果） | 结论 |
|---|---|---|
| 1. 顶部两个一级标签、默认简历信息库、`?tab=` 定位与兼容、地址栏同步 | QA：初始不带 tab 抽屉收起、顶部有 AI 增强与简历信息库两个一级标签、默认选中简历信息库、默认选中总览、打开抽屉写入 `tab=overview`、`?tab=overview\|profile\|entry\|ai\|select\|snapshot\|export` 定位、`?tab=unknown` 与不带 tab 抽屉收起、点击一级标签/保留入口同步地址栏、收起删除 tab 参数 | 通过 |
| 2. 总览/档案/录入三个子入口；总览档案摘要与点库摘要；空状态 | QA：总览显示姓名、档案摘要已填情况、点库摘要统计（2/3/1/1/1）、按项目列出经历点数量、待确认提醒；Phase 2 空档案与空点库提示及快捷入口 | 通过 |
| 3. 档案表单可编辑全部字段，教育与证书可增删 | QA：档案表单带出当前档案、默认场景带出当前值（实习）、教育条目可删除、证书条目可删除、保存请求体基本信息与列表解析正确、教育条目忽略全空且 GPA 空发 `null`、忽略空名称证书 | 通过 |
| 4. 保存调用 `POST /api/profile/{user_id}`，成功刷新、失败保留输入 | QA：保存请求体含 `user_id` 与可编辑顶层字段、不含 `experiences`/`created_at`/`updated_at`；保存中按钮显示「保存中…」且输入禁用；保存成功显示「档案已保存」、表单刷新为新值、总览摘要刷新、重新读取档案与提交内容一致；保存失败显示可读错误、保留输入、总览不变、重进清空错误 | 通过 |
| 5. 保存后新快照含新档案，旧快照不变 | QA：保存前快照冻结旧档案（「测试用户」）、保存后新快照包含更新后的档案（「测试用户改」、2 条教育、新荣誉/证书）、已有快照内容保持不变 | 通过 |
| 6. 录入写入点库（`confirmed`）与旧档案迁移，总览统计更新 | QA：录入提交成功提示、录入后总览统计更新（经历点 4、可选用 2、按项目 A 3 个点）、旧档案迁移完成提示、迁移后总览统计更新（项目 3、经历点 5、可选用 3）、迁移后总览显示迁移项目 | 通过 |
| 7. AI 可用四子功能与跳转；AI 不可用不显示 AI 标签/报错、信息库可用、总览无 AI 入口 | QA：AI 增强显示四个子功能按钮、默认 JD 匹配选点、子功能可切换、再次进入保留上次子功能、无折叠外壳；总览「去确认」跳转 AI 草稿审阅；Phase 4 AI 不可用 5 项检查（无 AI 标签、`?tab=ai` 按总览且不改地址栏、无报错、待确认不显示去确认、切换档案更新地址栏） | 通过 |
| 8. 手动选点/快照/导出可用不变；编辑页主区与我的简历入口不变 | QA：手动选点只允许已确认/已锁定（1 个可勾选、建议点禁用、归档点不显示）、保留入口快照仍可用、保留入口导出仍可用、编辑页主区与我的简历入口存在、我的简历入口跳转 `/resumes` | 通过 |
| 9. 收起再展开保留一级标签、子入口、表单内容与 AI 状态 | QA：收起抽屉隐藏并删除 tab 参数、重新展开仍在档案且表单内容保留、重新展开仍在 AI 增强且子功能保留 | 通过 |
| 10. 文档与新结构一致 | 任务 1.5 已更新 `README.md` 与 `项目说明文档.md` 并提交 `6b6fed7`；`Grep` 检查通过 | 通过 |
| 11. 前端 lint/tsc/build 与后端 pytest | 任务 1.1–1.4 lint 0 错误 0 警告、tsc 0 错误、build 通过并还原 dist；修复后 `npm run lint` 0 错误 0 警告、`npx tsc --noEmit` 退出码 0，build 产物用于 QA；后端 `pytest -q tests` `1296 passed, 1 skipped` | 通过 |
| 12. 隔离数据副本浏览器实测验收条件 1–9 | 见「QA」节：隔离副本环境、86 项检查全部通过（`TOTAL=86 PASS=86 FAIL=0`、`unexpected_console=[]`） | 通过 |

## 未覆盖的范围

<待阶段 5 填写>

## 交付

变更说明：<待阶段 6 填写>

| 步骤 | 状态 | 链接或说明 |
|---|---|---|
| 正式规格已同步 | | |
| PR | | |
| 合并 | | |
| 发布 | | |
| 发布后验证 | | |

本任务记下的范围外问题：无。
