# 验证记录：workspace-modal-unified-nav

任务起点提交：587ae58

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 1.1 | `npx tsc --noEmit` → 0 错误；`npm run lint` → No ESLint warnings or errors；`npm run build` → 9/9 静态页成功；Playwright（msedge headless，3000 生产构建）`test_task_1_1.py` | 通过 | 实现前断言「宽 960 居中/高 ≤90vh/Esc 关闭」失败（旧实现 box `{x:640,y:0,width:640,height:900}`，Esc 不关闭）；实现后 12/12 通过：box `{x:160,y:45,width:960,height:810}`、遮罩可见、功能按钮/Esc/遮罩/关闭 X 四类关闭均删 `tab=`、关闭态 `aria-hidden` 0 且 `body.overflow=''`、无页面异常。`page.tsx` 用 Radix `Dialog modal={false}` + `DialogPortal forceMount` + `DialogPrimitive.Content forceMount` + 自绘遮罩（pointerdown 关闭）常驻挂载，功能按钮 ref 豁免外部点击，内嵌弹窗打开时 Esc 由最上层消费（项目无前端测试设施，沿用浏览器走查取证口径） |
