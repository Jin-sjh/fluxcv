# 验证记录：unified-library-panel

任务起点提交：14ca91c

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `cd frontend; npx tsc --noEmit` → `TSC_OK`；`npm run lint` → `No ESLint warnings or errors`；`npm run build` → 静态导出成功 | 通过 | 无测试任务（No test needed）：新增 `updateProject/deleteProject/deletePoint/getPointHistory/rollbackPoint`（business face）与 `ProjectUpdate/PointVersion/PointRollback` 类型，与 `backend/app/models/point.py:67-158` 逐字段对照（PointVersion=version/snapshot/actor/action/at；rollback body=version/actor/expected_version）。dev 服务在跑，`frontend/dist` 残留随任务收尾统一还原，不入库 |
