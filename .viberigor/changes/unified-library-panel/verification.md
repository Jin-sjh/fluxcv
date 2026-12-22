# 验证记录：unified-library-panel

任务起点提交：14ca91c

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `cd frontend; npx tsc --noEmit` → `TSC_OK`；`npm run lint` → `No ESLint warnings or errors`；`npm run build` → 静态导出成功 | 通过 | 无测试任务（No test needed）：新增 `updateProject/deleteProject/deletePoint/getPointHistory/rollbackPoint`（business face）与 `ProjectUpdate/PointVersion/PointRollback` 类型，与 `backend/app/models/point.py:67-158` 逐字段对照（PointVersion=version/snapshot/actor/action/at；rollback body=version/actor/expected_version）。dev 服务在跑，`frontend/dist` 残留随任务收尾统一还原，不入库 |
| 2.1 | `npx tsc --noEmit` 0 错误；`npm run lint` 0 警告 0 错误；`npm run build` 成功 | 通过 | 新增 `library-shared.ts`（isSelectablePoint/STATUS_LABELS/parseTags/statusActionsFor 状态机矩阵/pointErrorMessage/shouldRefreshLibrary）与 `point-row.tsx`（勾选仅 confirmed/locked、行内编辑只提交变化字段+`expected_version`、无变化直接退出不发 PATCH、409/404 自动刷新+行内提示、操作按钮按状态显示、提交中禁用）。请求体断言与交互路径由 4.1 浏览器走查验证（项目无前端测试设施，沿用 S40/S41 做法） |
