---
modules: [frontend, resume-library, core-workspace, workspace-ai]
tags: [简历信息库, 档案编辑, 归档点统计, 表单校验, 规格同步, 浏览器QA]
problem_type: 缺陷
---

# 经验记录：resume-library

## 现象

- 隔离浏览器 QA 首轮发现信息库总览「已归档」始终为 0，经历点总数与按项目数量没有计入归档点。
- 独立代码审查发现档案表单邮箱输入使用 `type="email"` 且 `<form>` 未设 `noValidate`：填写 `abc` 等非标准邮箱时浏览器原生校验阻止提交，`onSubmit` 不触发，也没有应用内错误提示。
- 隔离副本浏览器 QA 一度出现新启动的后端返回上一轮已保存数据、结果在 PASS 与 FAIL 之间跳变；改用全新临时数据目录，并在同一次编排里完成结束旧进程、seed、启动隔离后端与静态服务、运行 QA 后才稳定（根因未查明）。
- 前端以默认配置构建后做隔离 QA，浏览器请求发往了 `http://localhost:8000` 而不是隔离后端。

## 根因

- 点库列表接口 `GET /api/points/{user_id}` 默认只返回非归档点，归档点需要显式传 `?status=archived`；页面只调用默认列表，导致归档统计与总数漏算。
- 设计决定放弃在前端校验邮箱/电话格式，但输入框使用了带原生约束的 `type="email"`，HTML5 校验先于 React 提交逻辑执行。
- Next.js 静态导出在构建时把 `NEXT_PUBLIC_API_URL` 固化进产物；未设置该变量构建时回落到默认 `http://localhost:8000`（实测请求发往 8000）。
- 隔离 QA 的数据跳变根因未查明，不记为已验证原因。

## 失败的尝试

- 总览只用活动点 `points` 计算归档数与经历点总数，统计看似正常但归档数恒为 0。
- 浏览器 QA 在抽屉收起后立即点击「我的简历」链接偶发未跳转；等待抽屉隐藏并短暂等待后稳定，根因未查明（推断为收起动画/重渲染竞态）。
- 只重跑 seed 而不结束占用 8100/3100 的旧进程，新后端仍可能读到旧状态；必须先结束监听进程并使用全新临时目录。

## 有效的方案

- 页面并行请求 `listPoints(uid)` 与 `listPoints(uid, "archived")`，归档点计入经历点总数与按项目数量；待确认与可选用仍只按非归档点统计。
- 表单保持宽松输入：移除邮箱输入的 `type="email"`；保存请求体只提交 `user_id` 与可编辑顶层字段，成功后调用 `getProfile` 重读并递增 `profileRevision` 重挂载表单，失败保留输入。
- 隔离 QA 使用独立临时数据目录与临时 `qa.env`（临时令牌、CORS、dummy Key）；构建前设置 `NEXT_PUBLIC_API_URL=http://127.0.0.1:8100`；在同一脚本内完成结束旧进程、seed、启动隔离后端与静态服务、运行 Playwright、停服务、还原 `frontend/dist`。
- 总览待确认提示只使用设计允许的 slate 色板；教育/证书删除按钮加行号 `aria-label` 区分条目。

## 验证证据

- 隔离副本 Playwright QA `TOTAL=86 PASS=86 FAIL=0`、`unexpected_console=[]`，覆盖验收条件 1–9、空/错/重试、AI 可用/不可用、保存失败、375px 等。
- 审查修复后重跑 `npm run lint` 0 错误 0 警告、`npx tsc --noEmit` 退出码 0、`npm run build` 通过（已还原 `frontend/dist`）；定向邮箱检查填 `abc` 保存成功（`EMAIL_SAVE_OK posts=1`、API 回读 `email=abc`）。
- 后端 `pytest -q tests` `1296 passed, 1 skipped`；独立审查第 1 轮 1 WARNING + 4 SUGGESTION，修复 `d427fab`，第 2 轮复查 0/0/0。

## 预防

- 汇总统计前先确认列表接口的默认过滤条件（如点库默认排除 archived），需要全量统计时显式取归档列表，并在 QA 种子数据里放入归档点断言。
- 设计明确「宽松输入」时，避免使用带原生约束的输入类型（`type="email"`、`type="number"` 等），或在表单显式 `noValidate`；用定向浏览器检查验证非标准格式仍可提交。
- 前端静态导出的 `NEXT_PUBLIC_*` 在构建时固化；隔离 QA 构建前显式设置 API 地址，并在浏览器请求监听里确认目标主机。
- 隔离浏览器 QA 前确认目标端口无旧监听，使用全新临时数据目录，并在单次编排中完成 seed、启动、测试、停服与 `frontend/dist` 还原。
