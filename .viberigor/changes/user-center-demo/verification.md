# 验证记录：user-center-demo

任务起点提交：2ba6ec2

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `node --experimental-strip-types src/lib/resume-export.test.ts`；`npx tsc --noEmit`；`npm run lint` | 9 tests passed；tsc 0 错误；eslint 0 错误 | 覆盖 safeFilename/exportFilename/MIME/computePixelRatio/normalizePngError；下载辅助仅调用时访问 DOM |
| 1.2 | `npm install --save-exact html-to-image`；`npm ls html-to-image`；`npm audit --omit=dev --audit-level=high`；`node --experimental-strip-types src/lib/resume-export.test.ts`；`npx tsc --noEmit`；`npm run lint`；`npm run build` | `html-to-image@2.3.86` 已锁定；10 tests passed；tsc/eslint/build 通过（7 条静态路由）；audit 因 npmmirror 镜像 `NOT_IMPLEMENTED` 无法执行 | 新增 `captureResumePng`（动态 import、等字体/图片/两帧、自适应像素比、toBlob、错误归一）；无 DOM 环境错误归一用例通过 |
| 2.1 | `npx tsc --noEmit`；`npm run lint`；`npm run build` | tsc/eslint/build 通过 | `/resumes` 标题「用户中心」、账号信息卡（用户名/CreditsBalance/修改密码/登出）与演示使用卡（`/demo`），header 登出移除；浏览器走查见 QA 5.2 |
| 2.2 | `npx tsc --noEmit`；`npm run lint`；`npm run build` | tsc/eslint/build 通过；grep 确认 login/register 默认 `/resumes`、互跳条件 `next === "/resumes"` | 深链与非法 next 行为由浏览器走查在 5.2 记录 |
| 3.1 | `npx tsc --noEmit`；`npm run lint`；`npm run build`；`node --experimental-strip-types src/lib/resume-export.test.ts` | tsc/eslint/build 通过；10 tests passed | 新增 `ExportMenu`（Radix Popover 四项固定标签）、编辑页四格式导出与离屏 `.fluxcv-print-root`/`.fluxcv-png-root`、`globals.css` 离屏/打印/PNG 白底去阴影样式、`captureResumePng` 静态定位与图片占位兜底；浏览器四格式走查见 5.2 |
| 3.2 | `npx tsc --noEmit`；`npm run lint`；`npm run build`；grep `export-panel|ExportPanel|tab=export` | tsc/eslint/build 通过；grep 0 匹配；`export-panel.tsx` 已删除 | 移除 `TabKey`/`TAB_KEYS`/`LEGACY_TABS` 的 export、导出页签、`ExportPanel` 引入、`printDoc`/`printTitle` 与模态框内打印根；顺带移除仅服务导出面板的 `snapshotsLoading`/`snapshotsError` 状态；`?tab=export` 浏览器行为见 5.2 |
| 4.1 | `node --experimental-strip-types src/app/demo/demo-steps.test.ts`；`npx tsc --noEmit`；`npm run lint` | 17 tests passed；tsc 0 错误；eslint 0 错误 | 新建 `demo-data.ts`（张明档案、6 项目、18 点、3 简历完整源码、JD/追问/导入预览/草稿审阅，固定 id 与时间戳）、`demo-steps.ts`（18 步定义、`deriveDemoView` 0..18、`prevStepIndex`/`nextStepIndex`）、`demo-steps.test.ts`；不引入 `apiClient` 或存储 |
| 4.2 | `npx tsc --noEmit`；`npm run lint`；`npm run build`；grep demo 目录 `apiClient|localStorage|sessionStorage|window.print|createObjectURL|download` | tsc/eslint/build 通过，静态导出 8 条路由含 `/demo`；grep 仅注释与 `Download` 图标名，无调用 | 新建 `demo-guide.tsx`（进度/说明/错误提示/上一步/重新开始/退出 `/resumes`）、`demo-stage.tsx`（18 步仿真实界面、唯一高亮 `data-demo-active` + 「点这里」、禁用表单/编辑/删除/选择文件、非高亮只提示不推进、完成态摘要）、`page.tsx`（`SessionGate`、仅 `stepIndex`/`hint`、目标滚入可视区不抢焦点）；`globals.css` 演示高亮脉冲与徽标样式；浏览器端到端走查见 5.2 |
| 5.1 | `cd frontend && npm run lint`；`npx tsc --noEmit`；`npm run build`；逐一运行 `node --experimental-strip-types` 测试（`api-base`、`api-error`、`ai-composer`、`ai-conversation`、`ai-errors`、`ai-intent`、`gap-prefill`、`import-profile-merge`、`resume-export`、`plain-text-to-source`、`demo-steps`）；`npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org`；`git diff --stat 2ba6ec2 -- backend`；`git status --short` | lint 0 错误；tsc 0 错误；build 通过并输出 8 条静态路由（含 `/demo`）；10 个测试文件通过（demo-steps 17、ai-composer 5、ai-conversation 11、ai-errors 6、ai-intent 13、gap-prefill 4、import-profile-merge 6、api-base 5、api-error 3、resume-export 10）；`plain-text-to-source.test.ts` 为历史失败（硬编码 fixture `backend/data/resumes/user_1798036151206_c5n1pm.json` 不存在，基线已记）；audit 官方 registry `found 0 vulnerabilities`（默认 npmmirror 不支持 audit 端点）；`backend` diff 为空；工作区仅改动 `tasks.md`/`verification.md`，`frontend/dist` 未入库 | 新增失败 0；已知历史失败 1；文档改动不涉及前端产物 |

## 规格一致性

## 回归验证

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|

## 审查

| 意见 | 来源 | 处理 |
|---|---|---|

## QA

## 验收条件

| 验收条件 | 证据（测试名、命令输出或可观察结果） | 结论 |
|---|---|---|

## 未覆盖的范围

## 交付

变更说明：

| 步骤 | 状态 | 链接或说明 |
|---|---|---|

本任务记下的范围外问题：无。
