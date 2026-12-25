---
modules: [workspace-ai, frontend-workspace]
tags: [ai-enhancement, single-window, intent-routing, localStorage, playwright, radix-dialog]
problem_type: 架构
---

# 经验记录：ai-enhancement-single-window

## 现象

- 工作区「AI 增强」原来四个平铺 Tabs，用户在进入前要先猜功能；改版后要在一个主窗口里完成「输入 → 规则判断 → 确认弹窗 → 切到对应面板」，同时不能破坏四个面板的既有状态与外部深链。
- 走查中反复踩到几类环境/组件细节，记下以免重来。

## 根因

- `page.tsx` 的「工作区功能」是 Radix `Dialog modal={false}`（`aria-label='工作区功能'`），AI 确认/冲突弹窗也是 Radix Dialog；Playwright 用 `[role='dialog'][data-state='open']` 会同时命中两个，必须先排除 `[aria-label='工作区功能']`（`AI_DIALOGS = "[role='dialog'][data-state='open']:not([aria-label='工作区功能'])"`）。
- `next dev` 与 `npm run build` 共用 `frontend/next.config.mjs` 的 `distDir: 'dist'`：dev 运行时 `frontend/dist` 出现大量改动/未跟踪文件，停 dev 后 `git restore --source=HEAD --staged --worktree -- frontend/dist && git clean -fdq -- frontend/dist` 可 0 改动还原；build 前必须停 dev。
- 缺口面板的「需求」是 `<input>`（非 textarea）且后端限 200 字：长输入预填必须截断并按单行折叠换行（`gapPrefillFromInput` 在 `gap-prefill-helper.ts` 里），全文放入可选 JD。
- 规则未识别后用户点 chip / 改选 / 再次发送同一输入时，若只用「首页才渲染四功能点选」或「每次发送记一条用户消息」，会出现点选区消失或重复记消息：点选区条件改为「最后一条消息为 assistant/system 且 `pendingInputId` 非空」，并只在输入原文与 `pendingInputRef` 相同时复用待确认消息。
- 冲突弹窗在「确认弹窗 → 冲突弹窗」连续出现时，`section` 可能在异步关闭过程中已经变化；打开冲突弹窗时捕获 `currentSection`，覆盖后按 `conflictFrom` 决定是否清空导入原文。
- 「带入选点」的 `handleBringInRecommendedPoints` 走 `onSelectTab("select")`，工作区「工作区功能」弹窗保持打开并切到信息库 tab，AI 面板随 `hidden` 不可见（`data-ai-panel` 可见数为 0），属预期；走查不要断言弹窗关闭。
- 简历选点 `POST /api/resume-selection` 的 stub 契约：先返回要求 `{"requirements":[...]}`，再 `"selected"` 扫描 `{"selected":[{"project":"p1","reason":...}]}`，最后按项目点 `{"projects":[{"project":"p1","points":[{"point":"q1","reason":...,"requirements":["R1","R2"]}]}]}`；未指定场景时档案需 `default_scenario`（`POST /api/profile/{uid}` 需带 `user_id`，patch 语义只更新所发字段），且需含 `confirmed` 状态点的项目，否则 `SCENARIO_REQUIRED`/`NO_CANDIDATE_POINTS`。
- PowerShell 管道输出中文易乱码/截断：`python -X utf8 qa.py` 输出用 `Out-File -Encoding UTF8` 写文件再按 UTF-8 读；`qa_backend.py`/`qa.py` 以 UTF-8 无 BOM 写入（用 `write`/`edit` 工具，不用 `Set-Content -Encoding UTF8`）。

## 失败的尝试

- 在 `[role='dialog'][data-state='open']` 上直接找「确认并切换」：命中了工作区功能弹窗文本「你还要使用 AI 功能」等，误判弹窗未出现。
- 在 S5 从草稿面板直接填输入点 chip「导入简历」——草稿面板不报 dirty 时路径可用，但前面步骤残留的 section 状态导致断言不稳；走查先点「返回主窗口」再走 chip 带输入路径更干净。
- `git add` 全部会在 dev 运行时把 `frontend/dist` 的 dev 产物带进来：只按路径 `git add` 源码与文档。

## 有效的方案

- 规则判断、对话持久化、缺口预填映射抽成纯函数 + `node --experimental-strip-types *.test.ts`（28 断言），组件只做状态编排；`ai-section: AiSection | null` 的 `null` 表示主窗口首页，外部跳转直接设具体功能。
- 四面板常驻挂载用 `<div hidden={section !== "x"} data-ai-panel="x">` 切换，任一时刻至多一个可见；`panelDirty` 由各面板可选 `onStateChange` 上报（仅变化时 set），导入额外兜底 `importState.text/extraction/savedSnapshot`。
- 隔离走查：`qa_backend.py`（stub LLM 19001 + FastAPI 18000，临时 `FLUXCV_DATA_DIR`/`DATA_DIR`）+ `next dev -p 3100`（`NEXT_PUBLIC_API_URL=http://127.0.0.1:18000`）+ Playwright Chromium headless（`C:\Users\ThinkPad\AppData\Local\ms-playwright\chromium-1260\chrome-win64\chrome.exe`）；`fluxcv_session` 形状 `{token, userId, username}`；注册/登录走 `POST /api/auth/register`。
- 收尾流程：停 3100/18000 → `npx tsc --noEmit`、`npm run lint`、`npm run build` → 还原 `frontend/dist` → 校验 `git status --short -- frontend/dist` 为空；提交信息检查用 `D:\Git\bin\bash.exe tools/check-commit-msg.sh --range 5de6011..HEAD`。

## 验证证据

- 纯函数：`ai-intent.test.ts` 13 passed、`ai-conversation.test.ts` 11 passed、`gap-prefill.test.ts` 4 passed。
- 浏览器走查：`qa.py` 81 checks passed, 0 failed（0 pageerror / 0 console.error），覆盖 S1–S11（首页、确认/改选/取消、四类识别、未识别点选、chips/功能列表、冲突保留/覆盖/离开导入清空、持久化/隔离/坏 JSON/清空、JD 匹配/带入选点/去确认、无 AI 隐藏与回退、窄屏单列、`?tab=ai` 深链）。
- 静态：`npx tsc --noEmit` 0 错、`npm run lint` 0 错、`npm run build` 退出码 0、`frontend/dist` 0 改动；提交信息 `cba4d0f..HEAD` 通过。

## 预防

- 写 Playwright 断言前先枚举页面上所有 `[role='dialog']` 并排除已知容器弹窗；弹窗加 `aria-label` 便于稳定定位与无障碍。
- 运行 dev 期间不要提交 `frontend/dist`；每轮 QA 后按固定顺序停服务 → 检查 → 还原 dist。
- 规则类交互（识别不了/取消/重复发送）要把「点选区何时出现」「消息何时记」写成明确条件并加走查断言，不只验证首页首次路径。
