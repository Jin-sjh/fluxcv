# 验证记录：工作区三项体验改进 + AI 增强轻量诊断工作台

- 任务起点提交：`8137dfb`

## 任务验证

（逐任务执行时记录）

### 任务 1.1 模态框放大到 1280px / 94vh
- 命令：`cd frontend && npx tsc --noEmit`、`npm run lint`
- 结果：退出码 0，0 错误、0 警告；`page.tsx:499` 已改为 `max-w-[1280px] max-h-[94vh]`，居中/滚动/关闭路径与常驻挂载未动。

### 任务 1.2 项目点库增加类型标签 + 计数 + 关键词搜索
- 命令：`cd frontend && npx tsc --noEmit`、`npm run lint`
- 结果：退出码 0，0 错误、0 警告；`library-panel.tsx` 新增 `typeFilter`/`keyword`、类型计数标签、关键词 AND 过滤、空态「清除筛选」；摘要条/归档区/兜底列表/展开态/`?tab=` 未改动。

### 任务 2.1 打印容器与 @media print 样式
- 命令：`cd frontend && npx tsc --noEmit`、`npm run lint`
- 结果：退出码 0，0 错误、0 警告；`page.tsx` 挂载 `.fluxcv-print-root`（`ResumePreview` + `DEFAULT_RESUME_STYLE`），`globals.css` 增加 `@page { size: A4; margin: 0; }` 与 `@media print` 隔离。

### 任务 2.2 导出面板增加「导出 PDF」按钮
- 命令：`cd frontend && npx tsc --noEmit`、`npm run lint`
- 结果：退出码 0，0 错误、0 警告；`export-panel.tsx` 每份快照增加「导出 PDF (.pdf)」，走 `format=markup` → `parseResumeSource` → `document.title` 设为安全文件名 → `window.print()`，取消打印后恢复标题与页面状态。
- 浏览器：请求 `format=markup` 命中、`window.print()` 被调用、`page.pdf()` 生成 29639 字节 3 页 A4 PDF、打印媒体下仅打印根可见、取消打印标题恢复且按钮仍可用；`.md`/`.txt` 导出文件名回归正常。

### 任务 3.1 四个子入口改 Tabs 并默认 JD 诊断
- 命令：`cd frontend && npx tsc --noEmit`、`npm run lint`
- 结果：退出码 0，0 错误、0 警告；`ai-panel.tsx` 换 Radix `<Tabs>`（`activationMode="manual"`、`forceMount hidden`），默认 `jd`，`onGoDraftReview` 跳转保持。

### 任务 3.2 JD 匹配结果增加诊断概览与要求三色分组
- 命令：`cd frontend && npx tsc --noEmit`、`npm run lint`
- 结果：退出码 0，0 错误、0 警告；`jd-match-panel.tsx` 增加「JD 诊断概览」（场景/已覆盖/未覆盖/推荐点/覆盖率/带入选点）、绿色已覆盖要求 + 覆盖点、红色未覆盖要求 + 「用此要求补点」、紧凑建议卡保留理由与命中要求。
- 浏览器（Playwright 打桩 `POST /api/resume-selection`）：概览 `已覆盖 2 / 未覆盖 1 / 推荐点 1 / 覆盖率 67%（2/3）`、三色分组与建议卡全部断言通过，带入选点与补点预填跳转正常。

### 任务 1.3 / 3.3 CP1 + CP2 集成走查
- 命令：Playwright `qa_all.py`（隔离静态 3123 + 隔离后端 8123 + 数据副本 `ux-qa/data`）；`npm run build` 后按前端规则还原 `frontend/dist`。
- 结果：47/47 断言通过（模态框三档尺寸、类型筛选计数与 AND/清除/空态/状态保留、PDF 打印与 `.md`/`.txt` 回归、AI 诊断工作台 13 项），0 pageerror、0 console warning/error。

## 规格一致性

- 逐条比对 `tasks.md` 8/8 任务、7 条验收条件与 `specs/{resume-library,resume-export,workspace-ai}/spec.md` delta：模态框 `1280px / 94vh`、类型标签计数与 AND 关键词过滤、`format=markup` 打印另存 PDF、AI 诊断概览与三色分组、四子入口 Tabs 均已实现。
- 保留行为逐项核对：摘要条统计/已选/归档/展开态/`?tab=`、`.md`/`.txt` 请求与文件名、AI 四能力接口与写入、后端 `format=pdf` 422 均不变；无新增 npm 依赖、无后端改动。

## 回归验证

- `cd frontend && npx tsc --noEmit`：退出码 0；`npm run lint`：`✔ No ESLint warnings or errors`。
- `cd frontend && npm run build`：成功（`/workspace` 60.3 kB），构建后按前端规则 `git clean -fd -- frontend/dist` + `git restore --source=HEAD --staged --worktree -- frontend/dist` 还原 0 行改动。
- `cd backend && ./venv/Scripts/python -m pytest -q tests`：1476 passed, 1 skipped。
- `git log --format='%h %s' 8137dfb..HEAD`：`99c1865`、`678e3cc`，提交信息符合约定格式（`sh`/`bash` 本机不可用，未运行 `tools/check-commit-msg.sh`）。

## 审查

独立代码审查（针对 `99c1865`、`678e3cc`）：0 CRITICAL，4 WARNING/SUGGESTION；已逐条处置：

| 级别 | 问题 | 处置 |
|---|---|---|
| WARNING | `page.tsx:701` 打印根 `aria-hidden` 裸写恒为 true；`@media print` 用 `visibility:hidden` + `position:fixed` 可能多出空白页或裁切多页内容；缺 `break-inside: avoid` | `aria-hidden={!printDoc}`；打印根改 `position: static`，预览改 `width:100%; min-height:auto`，并对 `section` 与 `section > div` 加 `break-inside: avoid`；重跑 QA 47/47 且 PDF 3 页 A4 |
| WARNING | `library-panel.tsx:473` 空态条件多余 `points.length > 0`，项目存在但无点时不显示「清除筛选」 | 去掉该条件，与规格「项目总数 > 0 且筛选结果 0」一致 |
| WARNING | `jd-match-panel.tsx:225` 按钮文案「一键带入选点」改变既有「带入选点」断言关键字，与 `design.md:37`、`proposal.md:50` 不一致 | 改回「带入选点」，QA A9 同步按该关键字断言 |
| SUGGESTION | `export-panel.tsx:70-86` `document.title` 仅依赖 `afterprint` 恢复；`pendingPrint` 常驻 | 增加 5s `setTimeout` 兜底恢复并在 cleanup 清除定时器；取消打印回归通过 |
| SUGGESTION | `library-panel.tsx:150-159` 类型计数/过滤未用 `normalizeExperienceType`，旧中文标签不计入六类 | 改用 `normalizeExperienceType(project.type)`，兼容旧数据 |
| SUGGESTION | 审查时 delta 规格集中在一份文件、验证阶段 5–7 为占位 | 已在 `bb6d763` / `d1d25ba` / `fdb01cb` 拆分为三份规格并完成交付表与归档 |

复核命令：`cd frontend && npx tsc --noEmit`、`npm run lint`、`npm run build`（还原 `frontend/dist`）；隔离 QA `qa_all.py` 47/47、`qa_cancel_print.py` 标题恢复通过。

## QA

- 隔离环境：静态副本 3123（前端 `NEXT_PUBLIC_API_URL=http://127.0.0.1:3123` 同源代理）+ 后端副本 8123（`FLUXCV_ENV_FILE`/`DATA_DIR` 指向 `ux-qa` 副本，`backend/data` 与 `.env` 无改动）。
- Playwright `qa_all.py`：47/47 通过，0 pageerror、0 console warning/error；另 `qa_cancel_print.py` 验证取消打印恢复 `document.title`、导出 tab 与 PDF 按钮可用；`page.pdf()` 输出 29639 字节 3 页 A4 PDF。
- 注：375 视口下编辑页顶栏（登出/修改密码/功能/保存/导出 .md）存在既有横向溢出，与本变更无关；模态框自身三档视口均无横向溢出。

## 验收条件

1. ✅ 模态框 `max-w-[1280px] max-h-[94vh]`，1280/768/375 三档视口自适应无溢出、内容可滚动；关闭/重开与深链行为保持。
2. ✅ 类型标签 `全部 6 / 实习 3 / 项目 2 / 兼职 0 / 社团 1 / 科研 0 / 其他 0`，选「实习」仅显示 3 个实习项目。
3. ✅ 关键词匹配项目名/组织/角色（大小写不敏感），与类型 AND，清除筛选恢复全部 6 个。
4. ✅ 摘要条统计、已选数、归档区、展开状态与 `?tab=` 不受影响；空结果显示空态与「清除筛选」；收起再展开状态保留。
5. ✅ 「导出 PDF (.pdf)」请求 `format=markup`、渲染 A4 简历并触发 `window.print()`；打印媒体下仅打印根可见，含中文且无界面按钮/遮罩；取消打印不改页面状态。
6. ✅ `.md`/`.txt` 导出文件名回归正常；无新增 npm 依赖与后端改动；tsc/lint/build 全通过且 `frontend/dist` 已还原。
7. ✅ AI 增强默认「JD 诊断」而非空草稿审阅；概览 `已覆盖 2 / 未覆盖 1 / 推荐点 1 / 覆盖率 67%`、要求状态分组与建议卡完整；「带入选点」（未改既有文案）、「用此要求补点」、四子入口与「去确认」跳转可用，接口未改。

## 交付

变更说明：工作区居中模态框放大到 `1280px / 94vh`；项目点库新增「全部 / 六类型」计数标签与项目名/组织/角色关键词 AND 筛选（含空态与「清除筛选」，不影响摘要统计、已选、归档与展开态）；导出面板为每份快照新增「导出 PDF (.pdf)」，复用既有 `format=markup` 内容渲染 A4 `ResumePreview` 并触发浏览器打印另存 PDF（无新增依赖与后端接口）；AI 增强默认进入「JD 诊断」工作台，匹配结果呈现诊断概览（已覆盖/未覆盖/推荐点/覆盖率）、绿色已覆盖与红色未覆盖要求分组及紧凑建议卡，四个原子能力与「去确认」跳转保持原样。

| 步骤 | 状态 | 链接或说明 |
|---|---|---|
| 正式规格已同步 | 已做 | 提交 `bb6d763`：`resume-library`、`resume-export`、`workspace-ai` 三份 delta 逐字并入正式规格 |
| PR | 未做 | 用户未要求推送或开 PR |
| 合并 | 未做 | 用户未要求 |
| 发布 | 未做 | 用户未要求 |
| 发布后验证 | 未做 | 用户未要求 |

本任务记下的范围外问题：无（375 视口编辑页顶栏横向溢出为既有行为，未在本次范围）。

（阶段 6/7 记录）
