# 验证记录：import-progress-reset-retry

任务起点提交：0e5cfb1

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 1.1 | `npx tsc --noEmit` → 0 错误；`npm run lint` → No ESLint warnings or errors；`npm run build` → 9/9 静态页成功；Playwright（msedge headless，3000 生产构建）`test_task_1_1.py` | 通过 | 实现前测试断言「正在保存原文／AI 正在抽取经历／已耗时」存在，失败（三项均 False）；实现后先见「正在保存原文…」，挂起 extract-experience 后见「AI 正在抽取经历… 已耗时 2 秒（通常需要几十秒到几分钟）」，无 `[role="progressbar"]`、无页面异常。改动仅 `resume-import-panel.tsx`：effect 时间戳差值计时（1s 刷新、结束/卸载清理）+ 由 saving/extracting 派生阶段文案（项目无前端测试设施，沿用 S40–S45 浏览器走查取证口径） |
