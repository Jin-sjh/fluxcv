# 验证记录：unified-library-panel

任务起点提交：14ca91c

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `cd frontend; npx tsc --noEmit` → `TSC_OK`；`npm run lint` → `No ESLint warnings or errors`；`npm run build` → 静态导出成功 | 通过 | 无测试任务（No test needed）：新增 `updateProject/deleteProject/deletePoint/getPointHistory/rollbackPoint`（business face）与 `ProjectUpdate/PointVersion/PointRollback` 类型，与 `backend/app/models/point.py:67-158` 逐字段对照（PointVersion=version/snapshot/actor/action/at；rollback body=version/actor/expected_version）。dev 服务在跑，`frontend/dist` 残留随任务收尾统一还原，不入库 |
| 2.1 | `npx tsc --noEmit` 0 错误；`npm run lint` 0 警告 0 错误；`npm run build` 成功 | 通过 | 新增 `library-shared.ts`（isSelectablePoint/STATUS_LABELS/parseTags/statusActionsFor 状态机矩阵/pointErrorMessage/shouldRefreshLibrary）与 `point-row.tsx`（勾选仅 confirmed/locked、行内编辑只提交变化字段+`expected_version`、无变化直接退出不发 PATCH、409/404 自动刷新+行内提示、操作按钮按状态显示、提交中禁用）。请求体断言与交互路径由 4.1 浏览器走查验证（项目无前端测试设施，沿用 S40/S41 做法） |
| 2.2 | `npx tsc --noEmit` 0 错误；`npm run lint` 0 警告 0 错误；`npm run build` 成功 | 通过 | 新增 `project-card.tsx`：折叠头（aria-expanded、组织·角色·时间一行、点数、折叠态「已选 x」、编辑/删除图标带 aria-label）；展开=非归档点 PointRow 列表+空态「该项目还没有经历点」+「添加点」内联表单（line 必填 ≤2000、POST confirmed、成功刷新）；项目编辑=内联表单只 PATCH 变化字段、无变化直接退出；删除=`points+archivedCount>0` 时 disabled+title 提示、空项目 window.confirm 后 DELETE |
| 2.3 | `npx tsc --noEmit` 0 错误；`npm run lint` 0 警告 0 错误；`npm run build` 成功 | 通过 | 新增 `point-history.tsx`（open 时 GET history、倒序、当前版本无回滚按钮、回滚 window.confirm→POST rollback 带 `expected_version`、成功关 Dialog+刷新、409 报错+reload 列表+刷新点库）与 `archive-section.tsx`（折叠头计数、按项目名+归档前状态展示、恢复=POST status restore、彻底删除=confirm 文案含"连历史版本一起删除，不可恢复"→DELETE）。Dialog 用法沿用 `reference-resume-dialog.tsx` 受控模式 |
| 2.4 | `npx tsc --noEmit` 0 错误；`npm run lint` 0 警告 0 错误；`npm run build` 成功 | 通过 | 新增 `library-panel.tsx`（摘要条统计 项目/经历点含归档/待确认/已选+新建项目表单+AI 可用「去确认」；档案区/项目卡/归档区组合；粘性条 0 禁用；`anchor` prop→profile 展开档案区并 scrollIntoView、points 滚动到项目区、overview 顶部；历史 Dialog 状态在面板内）与 `profile-section.tsx`（折叠头=姓名/未填写+已填概况 chips/空态提示；展开复用 `ProfilePanel` props 不变、key=revision）。无未归档孤儿点的兜底列表（PointRow 直挂） |
| 3.1 | `npx tsc --noEmit` 0 错误；`npm run lint` 0 警告 0 错误；`npm run build` 成功；Python Playwright（msedge headless）冒烟 `TOTAL=17 PASS=17 FAIL=0`、无控制台错误 | 通过 | `page.tsx` 抽屉换装 `LibraryPanel`（anchor=overview/profile/points 映射四键，`anchorNonce` 使同键重复进入也能滚动定位）、下排 tab 收窄为 快照/导出；删 `library-overview/point-entry/point-selector`；`isSelectablePoint` 改引 `library-shared`；快照/ JD/草稿审阅面板「手动选点」文案改「信息库面板」；README 核心功能与功能页面表更新。全仓 grep 无旧组件残留。冒烟覆盖：默认面板无四 tab、空态、新建项目、加点、摘要计数、勾选即时、0 禁用、就地编辑、收起再展开保留、`?tab=profile/select` 深链锚点、控制台干净。测试账号与数据文件已清理（6 个）。备注 1：首轮 FAIL 是脚本问题——深链是整页导航会重置内存勾选（规格既定「选择结果不保存」），已调整断言顺序；备注 2：dev 服务与同目录 `npm run build` 互踩 `frontend/dist` 导致 500，属环境竞态非代码缺陷，重启 dev 恢复（I-021 另记 README 旧迁移文案滞后） |
