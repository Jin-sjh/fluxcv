# Tasks

## 1. 前端实现

- [x] 1.1 补齐接口调用、类型与共享辅助
  - Files: `frontend/src/types/index.ts`、`frontend/src/lib/api-client.ts`、`frontend/src/lib/storage.ts`、`frontend/src/lib/resume-meta.ts`（新建）、`frontend/src/app/workspace/snapshot-panel.tsx`、`frontend/src/app/workspace/page.tsx`
  - Steps: `types/index.ts` 加 `ResumeSubmitRequest`（`company?`、`position?`、`applied_at?`、`channel?`）；`api-client.ts` 加 `submitResumeSnapshot`（`POST /api/resumes/{user_id}/{resume_id}/submit`，可带请求体）、`archiveResumeSnapshot`（`POST .../archive`）、`copyResumeSnapshot`（`POST .../copy`）；`storage.ts` 加 `ensureCurrentUserId()`（读不到时生成 `user_<时间戳>_<随机串>` 并写入）；新建 `resume-meta.ts` 放 `STATUS_LABELS`、`SCENARIO_LABELS`、`localDateKey`、`formatDateTime`、`defaultSnapshotTitle`、`defaultScenario`（从 `workspace/page.tsx` 与 `snapshot-panel.tsx` 移入），两个文件改为导入；`workspace/page.tsx` 改用 `ensureCurrentUserId`。保持现有界面行为不变
  - Verify: `cd frontend && npm run lint` 0 错误 0 警告、`cd frontend && npx tsc --noEmit` 0 错误、`cd frontend && npm run build` 通过；之后按前端目录规则还原 `frontend/dist`（`git restore --source=HEAD --worktree -- frontend/dist`、`git clean -fd -- frontend/dist`）
  - No test needed: 只补齐既有接口调用、类型声明与共享辅助抽取，不改变界面行为

- [x] 1.2 新建 `/resumes` 管理页的列表、新建与打开入口
  - Files: `frontend/src/app/resumes/page.tsx`（新建）
  - Steps: 客户端组件；用 `ensureCurrentUserId` 取用户 id，`listResumeSnapshots` 读全部简历并用请求序号只应用最新响应；页面底色与顶栏沿用编辑页（`bg-[#f3f5f9]`、白色 `h-14` 顶栏），顶栏左「返回编辑」链接 `/workspace`、标题「我的简历」与数量，右「新建简历」按钮（调用 `createResumeSnapshot`，`selection: []`、标题 `defaultSnapshotTitle(snapshots)`、场景 `defaultScenario(userId)`，创建中禁用并显示「创建中…」，成功后 `router.push("/workspace?resume_id=<新 id>")`，失败显示错误）；列表每行显示标题、状态徽标、场景徽标、JD 公司与岗位（都为空显示「无 JD / 岗位」）、创建与更新时间，已投递行显示投递公司、岗位、渠道、投递时间；草稿行提供「编辑」、已投递与已淘汰行提供「查看」链接到 `/workspace?resume_id=<id>`；加载中显示「正在加载简历…」、空列表显示「还没有简历。」与「新建简历」、失败显示 `role="alert"` 错误与「重试」；行布局 `flex flex-wrap items-start justify-between gap-3`
  - Verify: `cd frontend && npm run lint` 0 错误 0 警告、`cd frontend && npx tsc --noEmit` 0 错误、`cd frontend && npm run build` 通过且输出路由包含 `/resumes`；之后还原 `frontend/dist`。前端无自动化测试框架，交互由 2.1 浏览器 QA 覆盖
  - Depends on: 1.1

- [x] 1.3 管理页行操作与对话框
  - Files: `frontend/src/app/resumes/page.tsx`、`frontend/src/app/resumes/resume-dialogs.tsx`（新建）
  - Steps: `resume-dialogs.tsx` 实现 `RenameResumeDialog`（输入标题 `maxLength=100`，空标题前端提示不提交，确认调用 `PATCH` 只传 `title`，失败在弹窗内显示并保留输入）与 `SubmitResumeDialog`（公司、岗位默认取 JD，投递时间 `datetime-local` 默认当前本地时间，渠道默认空；公司/岗位/时间必填校验；确认调用 `submitResumeSnapshot`，`applied_at` 传 `new Date(appliedAt).toISOString()`；失败在弹窗内显示并保留输入）；两个弹窗 `w-[calc(100vw-2rem)] max-w-md`，提交中禁用确认按钮；`page.tsx` 按状态渲染行操作：草稿 [编辑、重命名、标记已投递、复制、删除]，已投递 [查看、标记已淘汰、复制、删除]，已淘汰 [查看、复制、删除]；删除与淘汰用 `window.confirm` 确认，复制直接调用；用统一 `pending` 状态禁用按钮并显示处理中文案；每次写操作成功后刷新列表并显示 `role="status"` 提示，失败显示 `role="alert"` 错误且列表不变；操作按钮组 `flex flex-wrap gap-2`
  - Verify: `cd frontend && npm run lint` 0 错误 0 警告、`cd frontend && npx tsc --noEmit` 0 错误、`cd frontend && npm run build` 通过；之后还原 `frontend/dist`。交互由 2.1 浏览器 QA 覆盖
  - Depends on: 1.2

- [x] 1.4 首页与编辑页入口调整、抽屉快照标签瘦身
  - Files: `frontend/src/app/page.tsx`、`frontend/src/app/workspace/resume-editor.tsx`、`frontend/src/app/workspace/page.tsx`、`frontend/src/app/workspace/snapshot-panel.tsx`
  - Steps: 首页 header 导航在「进入工作区」前加 `Link href="/resumes"` 的「我的简历」ghost 按钮；`resume-editor.tsx` 顶栏「我的简历」改为 `Link href="/resumes"`，`onClick` 在 `dirty && !readOnly` 且用户取消确认时 `preventDefault()`，移除 `onOpenSnapshotList` 属性，加载失败页「我的简历」链接改 `/resumes`；`workspace/page.tsx` 移除 `openSnapshotList`、`handleSnapshotDeleted` 与传给 `SnapshotPanel` 的列表/删除/切换确认属性，保留 `snapshots` 供默认标题与导出标签使用，给 `SnapshotPanel` 传 `onBeforeManage`（`editorDirty` 时确认）；`snapshot-panel.tsx` 只保留创建快照卡片与「前往简历管理」链接（`/resumes`，有 `onBeforeManage` 且返回 false 时 `preventDefault()`），移除列表、查看详情、删除及相关状态
  - Verify: `cd frontend && npm run lint` 0 错误 0 警告、`cd frontend && npx tsc --noEmit` 0 错误、`cd frontend && npm run build` 通过且路由包含 `/resumes`、不含 `/workspace/resume`；之后还原 `frontend/dist`；`Grep` 确认 `frontend/src` 中不再有 `onOpenSnapshotList`、`onBeforeDelete`、`onSnapshotDeleted` 引用
  - Depends on: 1.2

- [x] 1.5 同步项目说明文档
  - Files: `README.md`、`项目说明文档.md`
  - Steps: 补充 `/resumes` 简历管理页的路由、入口与操作说明；把原先「抽屉快照列表」的描述改为抽屉只负责用选点创建快照、列表与管理在 `/resumes`
  - Verify: `Grep` 确认 `README.md`、`项目说明文档.md` 含 `/resumes` 说明且不再把快照列表/删除写在抽屉里
  - No test needed: 只改文档
  - Depends on: 1.4

- [x] 1.6 修正抽屉快照标签加载态文案
  - Files: `frontend/src/app/workspace/page.tsx`
  - Steps: 把抽屉快照标签在 `userId` 未就绪时显示的旧说明「用已选的点创建快照，查看和删除已保存的快照。」改为「用已选的点创建快照，在「我的简历」管理页查看和管理全部简历。」（2.1 走查发现与新的抽屉行为不一致）
  - Verify: `cd frontend && npm run lint` 0 错误 0 警告、`cd frontend && npx tsc --noEmit` 0 错误、`cd frontend && npm run build` 通过；之后还原 `frontend/dist`；`Grep` 确认不再有「查看和删除已保存的快照」
  - Depends on: 1.4

## 2. 集成检查

- [ ] 2.1 隔离数据副本上用浏览器走通验收条件 1–9
  - Files: `verification.md`
  - Steps: 复制 `backend/data/` 到被忽略的缓存目录，用临时 `FLUXCV_ENV_FILE`（只放临时管理令牌、副本 `DATA_DIR`、`CORS_ORIGINS`）启动隔离后端（端口避开 8000）；前端静态导出或开发服务指向隔离后端；浏览器依次验证：`/resumes` 列表与字段、空列表、读取失败与重试、新建简历跳转编辑页、草稿行编辑/重命名/投递弹窗默认值与必填校验/复制/删除、已投递行查看只读/淘汰/复制/删除、已淘汰行只显示查看/复制/删除、编辑页「我的简历」跳转与未保存确认、抽屉「快照」标签只显示创建与前往管理入口、抽屉「导出」仍可用、首页「我的简历」入口、约 375px 与桌面宽度；结束后停止服务并还原 `frontend/dist`
  - Verify: 浏览器观察结果逐条记进 `verification.md` 的验收条件证据，且 `git status --short -- backend/data frontend/dist` 为空
  - Depends on: 1.2、1.3、1.4、1.5
