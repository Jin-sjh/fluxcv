# Tasks

## 1. 数据层

- [x] 1.1 api-client 点/项目管理方法与类型补齐
  - Files: `frontend/src/lib/api-client.ts`、`frontend/src/types/index.ts`
  - Steps: 新增 `updateProject`/`deleteProject`/`deletePoint`/`getPointHistory`/`rollbackPoint`（business face，复用 `request<>`，路径与 `backend/app/routes/point_library.py` 一致）；`types` 新增 `ProjectUpdate`（字段全可选）、`PointVersion`（`version/snapshot/actor/action/at`），与 `backend/app/models/point.py:67-158` 对齐
  - Verify: `cd frontend && npx tsc --noEmit` 与 `npm run lint` 均 0 错误；`npm run build` 通过后还原 `frontend/dist`
  - No test needed: 纯契约封装、无 UI 消费方；端点行为由后端 pytest 既有覆盖，消费任务（2.x）的行为由 3.1/4.1 浏览器验证

## 2. 组件

- [x] 2.1 点行组件：勾选、就地编辑与状态操作
  - Files: `frontend/src/app/workspace/library-shared.ts`（新）、`frontend/src/app/workspace/point-row.tsx`（新）
  - Steps: `library-shared.ts` 迁入 `isSelectablePoint` 与标签逗号解析（沿用 `point-entry.tsx` 的 `parseTags`），新增按状态返回可用操作集（确认/锁定/解锁/归档）的辅助；`point-row` 渲染描述（`break-words`）、标签、量化、状态徽标与勾选框（仅 confirmed/locked 可勾，其余禁用带说明）；编辑态行内表单，保存只提交相对原值变化字段并带 `expected_version`、无变化不发 PATCH；状态操作调 `changePointStatus`（`actor=human`）；409 `VERSION_CONFLICT` 走「回调刷新+行内提示」；提交中禁用防重复
  - Verify: tsc/lint 0 错误，build 通过并还原 dist
  - Depends on: 1.1

- [x] 2.2 项目卡组件：折叠、点列表、添加点、项目编辑/删除
  - Files: `frontend/src/app/workspace/project-card.tsx`（新）
  - Steps: 头部=项目名+「组织 · 角色 · 时间」一行（空值省略）+点数+折叠态已选数+编辑/删除图标按钮（带 `aria-label`）；展开=非归档点 `PointRow` 列表（点库刷新后新点可见）+「添加点」内联表单（line 必填 ≤2000、tags、metric ≤100，POST `confirmed`，成功后回调刷新）；项目编辑=头部内联表单，PATCH 只提交变化字段，失败保留输入；删除按钮：项目存在任何点（含归档）时禁用并提示，空项目经 `window.confirm` 后 DELETE
  - Verify: tsc/lint 0 错误，build 通过并还原 dist
  - Depends on: 2.1

- [x] 2.3 版本历史 Dialog 与归档区
  - Files: `frontend/src/app/workspace/point-history.tsx`（新）、`frontend/src/app/workspace/archive-section.tsx`（新）
  - Steps: 历史 Dialog 打开时 GET history，按版本倒序渲染 version/actor/action/时间/内容预览，当前版本无回滚按钮，其余经 `window.confirm` 后 POST rollback（`version`、`actor=human`、`expected_version`），成功关 Dialog 回调刷新，409 显示错误+刷新列表；归档区=折叠头显数量，列表按项目分组归档点，每条「恢复」（POST status）与「彻底删除」（`window.confirm` 文案含"连历史版本一起删除，不可恢复"→ DELETE），成功回调刷新
  - Verify: tsc/lint 0 错误，build 通过并还原 dist
  - Depends on: 1.1, 2.1

- [x] 2.4 信息库面板容器：摘要条、档案区、粘性条与锚点
  - Files: `frontend/src/app/workspace/library-panel.tsx`（新）、`frontend/src/app/workspace/profile-section.tsx`（新）
  - Steps: 摘要条=项目数/经历点总数（含归档）/待确认/已选 一行统计 +「新建项目」（原录入面板项目表单，成功后刷新并展开新卡）+ AI 可用时「去确认」回调；档案区=折叠头（姓名/未填写+已填概况）/展开复用 `ProfilePanel`（props 不变）；项目点库区=`ProjectCard` 列表+`ArchiveSection`+无项目空态；底部 `sticky` 已选条（有效已选数、0 禁用、点击回调前往快照）；`initialSection` prop 支持 profile/points 锚点（展开+scrollIntoView）；区段展开状态存组件内
  - Verify: tsc/lint 0 错误，build 通过并还原 dist
  - Depends on: 2.2, 2.3

## 3. 整合

- [x] 3.1 工作区抽屉换装整合面板并移除旧组件
  - Files: `frontend/src/app/workspace/page.tsx`（抽屉区重写）、删除 `library-overview.tsx`/`point-entry.tsx`/`point-selector.tsx`、改 `ai-panel.tsx`/`jd-match-panel.tsx`/`snapshot-panel.tsx`（落点回调）、`README.md`、核对 `backend/API.md`
  - Steps: `page.tsx` 消费 `LibraryPanel`；`?tab=` 四键映射 `initialSection` 锚点（overview 顶部、profile 档案区、entry/select 项目区），`ai|snapshot|export` 不变；URL 同步收窄为一级入口与收起（区段操作不写 URL）；JD 带入后打开面板展开项目区（仍写 `tab=select`）、`isSelectablePoint` 引用改 `library-shared`；「去创建快照」回调 `selectTab("snapshot")`、快照面板「回到选点」同义改造；README「功能页面」表工作区抽屉描述更新；`backend/API.md` 若有提及抽屉四 tab 的措辞一并核对（预计无）；全仓 grep 确认无旧组件残留引用
  - Verify: tsc/lint 0 错误、build 通过还原 dist；浏览器冒烟（3000 在跑的服务）：打开抽屉默认摘要条、`?tab=profile` 展开档案、加 1 点、就地编辑、确认、勾选、归档、去快照带入成功；控制台无新错误

## 4. 集成检查

- [ ] 4.1 隔离环境整合面板全链路走查
  - Files: 临时脚本置于 `%TEMP%`（不入库）
  - Steps: 单脚本编排（引用 `2026-12-21-resume-library`/`2026-12-22-remove-legacy-experience-chain` knowledge 的避坑方案）：结束旧监听→全新临时 DATA_DIR seed（含 draft/suggested/confirmed/locked/archived 点与 0 点/多点项目、2000 字点、100 字项目名）→隔离后端 8100（`qa.env`，provider 指向回环地址使 `llm_available=true`，不发起真实 LLM 调用）→`next dev -p 3100` 且 `NEXT_PUBLIC_API_URL=http://127.0.0.1:8100`→Playwright（Edge headless，`networkidle`+`isEnabled` 轮询，`[role=alert]` 过滤空文本）断言：`?tab=` 七键逐键（四键锚点行为、ai 回落、未知收起）；收起再展开保留（区段状态/就地编辑未提交/档案输入）；新建项目+加点后摘要条与卡片计数；就地编辑请求体只含变化字段+`expected_version`（网络监听断言）；状态按钮矩阵（draft 无勾选框、locked 显示解锁、非法组合不出现）；归档已勾选项→已选数减一且归档区可见；恢复回原项目；版本历史倒序+当前版本无回滚+回滚 v1 后内容/版本+1/历史新记录；彻底删除取消不发 DELETE、确认后点与 history 消失；非空项目（含仅剩归档点）删除置灰、空项目删除成功计数更新；粘性条计数即时、0 禁用、点击去快照 tab=snapshot；AI 可用时「去确认」跳草稿审阅、`llm_available=false`（覆盖 provider 为非回环）时不显示；375px 与 1280px 两档布局不破版；结束进程、还原 `frontend/dist`
  - Verify: 脚本 `PASS=ALL FAIL=0`、`unexpected_console=[]`；后端 `pytest -q tests` 与基线持平（1355 passed + 1 skipped）
  - Depends on: 3.1
