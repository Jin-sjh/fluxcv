---
modules: [frontend/workspace, frontend/resume-library, frontend/resume-export, frontend/workspace-ai, specs]
tags: [模态框尺寸, 分类筛选, AND过滤, 浏览器打印PDF, format=markup, A4打印隔离, JD诊断工作台, Radix Tabs, 覆盖率, 隔离QA代理]
problem_type: 其他
---

# 经验记录：工作区三项体验改进与 AI 增强 JD 诊断工作台（workspace-ux-improvements）

## 现象

用户对照 `/workspace` 截图提出三点体验问题（模态框偏小、项目点库缺分类筛选、导出不支持 PDF），并认为「AI 增强」不够智能。已完成竞品调研（Teal / Rezi / StackResume / CVTailor）与布局交流，用户拍板四项推荐方案一次跑完。

## 有效的方案

- **模态框放大**：`page.tsx` 中 `DialogPrimitive.Content` 尺寸从 `max-w-[960px] max-h-[90vh]` 改为 `max-w-[1280px] max-h-[94vh]`，不动 `forceMount + modal={false}` + 自绘遮罩、`aria-describedby={undefined}`、遮罩位移阈值与 Esc 层栈。
- **点库筛选**：`library-panel.tsx` 增 `typeFilter`/`keyword` 两个纯前端状态，类型标签复用 `EXPERIENCE_TYPE_OPTIONS` 并以 `projects` 计数；关键词匹配 `name`/`organization`/`role`（`toLowerCase().includes(trim().toLowerCase())`），与类型 AND，只替换 `filteredProjects.map` 数据源，摘要条/归档区/兜底列表/展开态/`?tab=` 与常驻挂载状态均不受影响；空结果空态带「清除筛选」。
- **浏览器打印 PDF**：复用 `GET /api/resumes/{user_id}/{resume_id}/export?format=markup` 与 `parseResumeSource` + `ResumePreview` + `DEFAULT_RESUME_STYLE`，在 `page.tsx` 挂载 `.fluxcv-print-root`；`globals.css` 用 `@page { size: A4; margin: 0; }` 与 `@media print` 隐藏非打印根（含遮罩与按钮）。`export-panel.tsx` 每份快照增加「导出 PDF (.pdf)」按钮，临时把 `document.title` 设为 `${safeFilename(...)}.pdf` 供浏览器另存默认文件名，`requestAnimationFrame` 里 `window.print()`，`afterprint` 与 effect cleanup 恢复标题。零新增依赖、零后端改动，`format=pdf` 仍 422。
- **JD 诊断工作台**：`ai-panel.tsx` 四子入口换 Radix `<Tabs activationMode="manual">` 并 `forceMount hidden` 写死（沿用 S48 经验），默认 `jd`；`jd-match-panel.tsx` 由 `jd_requirements - uncovered_requirements` 派生「已覆盖」，输出概览（场景/已覆盖/未覆盖/推荐点/覆盖率进度条/一键带入选点）、绿色已覆盖要求（附覆盖点原文）与红色未覆盖要求（保留「用此要求补点」），推荐建议卡保留理由、命中要求编号与标签/量化徽标；全部接口与写入行为不变。

## 验证证据

- 8/8 任务完成，提交 `99c1865`、`678e3cc`、`bb6d763`、`d1d25ba`；正式规格三份同步（`resume-library`、`resume-export`、`workspace-ai`）。
- Playwright 隔离 QA 47/47 通过（静态副本 3123 + 后端副本 8123 + 数据副本 `ux-qa/data`），0 pageerror、0 console warning/error；`page.pdf()` 产出 29639 字节 3 页 A4 PDF；取消打印后标题恢复、导出 tab 与按钮仍可用。
- `tsc`/`lint`/`build` 0 错（`frontend/dist` 已按规则还原）；后端 `pytest -q tests` 1476 passed, 1 skipped。

## 预防 / 已知限制

- **隔离 QA 代理三处坑**：① 静态构建时 `NEXT_PUBLIC_API_URL` 被内联，必须与 QA 静态服务同源（如 `3123`）并由该服务代理到隔离后端，否则 CORS 拦截；② 代理必须透传 `Authorization` 与 `Content-Type` 请求头，否则业务接口 401、登录接口 422；③ 代理响应要去掉 `content-length` 并以字符串缓冲转发，避免 `ENOBUFS`。后端 QA 实例用 `FLUXCV_ENV_FILE`/`DATA_DIR` 指向临时副本，避免污染 `backend/data` 与 `.env`。
- **Playwright 选择器陷阱**：`forceMount hidden` 的 Radix Tabs 会让非激活面板内容留在 DOM 中，判定是否可见要用 `is_visible()` 或 `data-state`，不能用 `count()`；测试匹配接口 URL 要写 `**/api/resume-selection/**`（POST 带路径参数），`**/api/resume-selection*` 可能漏匹配。
- **本机无 `sh`/`bash` 可用**：`tools/check-commit-msg.sh` 调用会失败（WSL 未安装），提交格式以 `git log` 人工核对。
- **范围外既有现象**：375px 视口下编辑页顶栏（登出/修改密码/功能/保存/导出 .md）存在横向溢出，与本次模态框改动无关；模态框自身三档视口无横向溢出。
