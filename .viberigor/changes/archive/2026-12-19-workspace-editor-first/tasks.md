# Tasks

## 1. 后端：空白草稿与改场景（CP1）

- [x] 1.1 放宽 `selection` 下限到 0 项，空白草稿可以创建
  - Files: `backend/app/models/resume_snapshot.py`、`backend/tests/test_resume_snapshot.py`
  - Steps: 先写会失败的测试（`selection: []` 返回 201 且 `modules` 只含档案模块；缺 `selection` 仍 422；某项 `point_ids` 为空仍 422）→ 去掉 `ResumeCreateRequest.selection` 的 `min_length=1` → 把 `test_model_create_rejects_invalid` 里的 `_create(selection=[])` 移出参数表 → 运行 Verify
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_snapshot.py`
- [x] 1.2 `PATCH` 新增 `scenario`，只有空白草稿可改
  - Files: `backend/app/models/resume_snapshot.py`、`backend/app/modules/resume_snapshot/service.py`、`backend/tests/test_resume_snapshot.py`
  - Steps: 先写会失败的测试（空白草稿改场景返回 200 且 `modules`、`markup`、`jd`、标题不变、`updated_at` 更新；含经历模块的草稿返回 409 `SCENARIO_NOT_CHANGEABLE` 且文件不变；值与当前相同时不写文件；非草稿返回 409 `RESUME_STATUS_CONFLICT`；`scenario` 取值非法返回 422）→ `ResumeUpdateRequest` 加可选 `scenario` → `service.update` 在 `change` 里判断空白草稿并抛 409 → 运行 Verify
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_snapshot.py`，再跑全量 `cd backend && ./venv/Scripts/python -m pytest -q tests`
  - Depends on: 1.1

## 2. 前端：编辑页主体与抽屉（CP2）

- [x] 2.1 补齐 api-client 与类型
  - Files: `frontend/src/lib/api-client.ts`、`frontend/src/types/index.ts`
  - Steps: 加 `listScenarios()`（`GET /api/scenarios`）、`updateResumeSnapshot()`（`PATCH /api/resumes/{user_id}/{resume_id}`）、`getProfile()`（`GET /api/profile/{user_id}`）；类型加 `ResumeUpdateRequest`、`ScenarioTemplate`、`UserProfile`（只声明用到的 `default_scenario`）
  - Verify: `cd frontend && npm run lint`、`cd frontend && npx tsc --noEmit`
  - No test needed: 只补齐已有接口的调用方法与类型声明，不改变行为
- [x] 2.2 抽出 `resume-editor.tsx`，加场景选择器与按场景排序的快捷插入，删除旧路由
  - Files: `frontend/src/app/workspace/resume-editor.tsx`（新建）、`frontend/src/app/workspace/resume/page.tsx`（删除）
  - Steps: 把 `ResumeEditorContent` 抽成组件，props 为 `resumeId`（`null` 时保持加载态）、`onOpenSnapshotList`、`onDirtyChange`、`headerActions`；`resumeId` 变化时重置快照、文档与源码；顶栏「我的简历」改成调用 `onOpenSnapshotList`；加场景选择器（只在空白草稿显示，改后 `PATCH` 并更新快照）与 `GET /api/scenarios` 驱动的快捷插入顺序（接口失败用原顺序）；删除 `resume/page.tsx`
  - Verify: `cd frontend && npm run lint` 0 错误 0 警告、`cd frontend && npx tsc --noEmit` 0 错误、`cd frontend && npm run build` 通过且静态路由里没有 `/workspace/resume`，之后按前端目录规则还原 `frontend/dist`
  - Depends on: 2.1
- [x] 2.3 `/workspace` 改为编辑页主体，功能收进侧边抽屉
  - Files: `frontend/src/app/workspace/page.tsx`、`frontend/src/app/workspace/snapshot-panel.tsx`
  - Steps: 用 `useSearchParams()` 读 `resume_id` 与 `tab`（包 `<Suspense>`），用户操作用 `replaceState` 写回并维护本地 state；不带 `resume_id` 时取最近一份草稿，列表成功且没有草稿才创建空白草稿（按用户 id 的 in-flight promise 防重复、场景取档案默认或「校招」、创建后写回 `resume_id` 并刷新快照列表）；列表或创建失败显示错误与「重试」；抽屉开合与 `tab` 分开，带 `tab` 进入时展开，切换写 `tab`、收起删 `tab`；抽屉里的「预览/编辑」在有未保存修改时先确认；删除当前打开的快照后清掉 `resume_id` 重新解析；快照列表链接改指 `/workspace?resume_id=<id>`
  - Verify: `cd frontend && npm run lint` 0 错误 0 警告、`cd frontend && npx tsc --noEmit` 0 错误、`cd frontend && npm run build` 通过，之后还原 `frontend/dist`
  - Depends on: 2.2

## 3. 文档

- [x] 3.1 同步接口文档与项目说明
  - Files: `backend/API.md`、`README.md`、`项目说明文档.md`
  - Steps: `API.md` 写明 `POST /api/resumes` 的 `selection` 可为空数组、`PATCH` 新增 `scenario` 及其 409 规则；`README.md` 与 `项目说明文档.md` 把简历编辑入口从 `/workspace/resume?resume_id=...` 改为 `/workspace`（快照列表入口 `/workspace?resume_id=...`）
  - Verify: `Grep` `frontend/src`、`README.md`、`项目说明文档.md`、`backend/API.md` 中不再有指向 `/workspace/resume` 的说明
  - No test needed: 只改文档
  - Depends on: 1.2、2.3

## 4. 集成检查

- [x] 4.1 隔离数据副本上用浏览器走通主路径
  - Files: `verification.md`
  - Steps: 用隔离 `DATA_DIR` 起后端、静态导出前端指向它；浏览器依次验证：进入 `/workspace` 自动创建空白草稿并显示编辑页、刷新仍是同一份、`?tab=` 展开抽屉、抽屉里录入/选点/创建快照、列表「预览/编辑」打开 `/workspace?resume_id=<id>`、空白草稿改场景后快捷插入顺序变化、`submitted` 快照只读、`/workspace/resume` 不再是页面；结束后停止服务
  - Verify: 浏览器观察结果逐条记进 `verification.md`，且 `git status --short -- backend/data frontend/dist` 为空
  - Depends on: 2.3、3.1
