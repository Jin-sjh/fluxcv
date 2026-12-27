# 验证记录：ai-enhancement-unified-input

任务起点提交：`ac1d099`（阶段 4 第一个任务提交之前）

## 任务验证

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 `ai-composer.ts` | `node --experimental-strip-types src/app/workspace/ai-composer.test.ts`（在 `frontend/`） | 5 passed | 先写失败测试；覆盖首页/各功能/缺口回答阶段/完整导入上限与占位文案 |
| 2.1 `jd-match-panel.tsx` | `npx tsc --noEmit`、`npm run lint` | 0 错误 | 移除 JD 文本域；`JdPrefill.autoMatch` 自动匹配，按 nonce 去重 |
| 2.2 `gap-fill-panel.tsx` | `npx tsc --noEmit`、`npm run lint` | 0 错误 | 移除需求/JD/回答输入；`answerSubmit` / `onPhaseChange` / `onAnswerFailed` |
| 2.3 `resume-import-panel.tsx`、`import-panel.tsx` | `npx tsc --noEmit`、`npm run lint` | 0 错误 | `sourceFromComposer` / `singlePrefill` / `externalSource`；信息库入口行为不变 |
| 3.1 `ai-panel.tsx`、`ai-intent-dialog.tsx` | `npx tsc --noEmit`、`npm run lint` | 0 错误 | 单输入两栏布局、上下文路由、失败回填、删除冲突弹窗 |
| 3.2 `page.tsx`、`library-panel.tsx` | `npx tsc --noEmit`、`npm run lint`、`npm run build` + 还原 `frontend/dist` | 0 错误；build 退出码 0；`frontend/dist` 0 改动 | 滚动位置按入口记录/恢复；普通点击入口不锚点定位；deep link/去选择/带入选点仍定位 |
| 4.1 隔离浏览器走查 | 见「QA」节（`qa.py` 84 checks） | 84 checks passed, 0 failed | 0 pageerror、0 非预期 console error（仅故意注入的 502 失败资源日志） |
| 4.2 回归、规格同步与归档 | 见「规格一致性」「回归验证」「交付」 | 完成 | 本记录所在提交 |

## 规格一致性

对照规格 delta（`specs/workspace-ai/spec.md`、`specs/resume-import/spec.md`、`specs/resume-library/spec.md`）、`tasks.md` 与 `ac1d099..HEAD` 代码逐条核对：

| 需求 | 实现位置 | 测试/走查 | 结论 |
|---|---|---|---|
| MODIFIED `AI 增强入口按 Key 显示` | `ai-panel.tsx` 两栏布局；入口按 Key 条件不变 | QA S1/S8 | 一致 |
| MODIFIED `JD 诊断工作台` | `ai-panel.tsx` 唯一输入与快捷按钮；`jd-match-panel.tsx` 无 JD 文本域、只读摘要与诊断结果 | QA S1–S3 | 一致 |
| MODIFIED `AI 增强单一主窗口与意图路由` | `ai-panel.tsx` 首页规则/确认/点选与带入；`ai-intent.ts` 未改 | `ai-intent.test.ts` 13；QA S1–S3 | 一致 |
| MODIFIED `JD 匹配选点与带入` / `缺口追问补点` / `AI 草稿审阅与确认` 等既有需求 | 业务函数与接口调用未改；面板仅改输入来源 | QA S3/S4/S5/S6 | 一致（既有需求正文未改） |
| ADDED `统一输入上下文路由与只读处理区` | `ai-composer.ts`、`ai-panel.tsx`、`jd-match-panel.tsx`、`gap-fill-panel.tsx`、`resume-import-panel.tsx`、`import-panel.tsx` | `ai-composer.test.ts` 5、`gap-prefill.test.ts` 4；QA S2–S6 | 一致 |
| ADDED `意图确认与窗口状态冻结` | `ai-panel.tsx`（无冲突弹窗/不清空）、`page.tsx` 滚动冻结、`library-panel.tsx` 仅在显式锚点时定位 | QA S2/S3/S6/S7 | 一致 |
| REMOVED `意图确认与切换冲突` | 删除 `AiSwitchConflictDialog` 与 `panelDirty`/冲突处理 | QA 切换全程无「保留当前/覆盖并切换」 | 已移除 |
| MODIFIED `resume-import` 导入入口与共用界面 + ADDED 单条 AI 入口 | `resume-import-panel.tsx` `sourceFromComposer`、`import-panel.tsx` `externalSource`；信息库入口不传保持原样 | QA S5/S6；LibraryPanel 调用未改 | 一致 |
| MODIFIED `resume-library` 功能区两部分切换 | `page.tsx` `TabsContent forceMount hidden`、按入口滚动记录与恢复、`onOpenAutoFocus` 防回滚；`library-panel.tsx` 锚点副作用修正 | QA S7 | 一致 |

问题汇总：

- CRITICAL：无。
- WARNING（已修复）：
  1. 切回信息库时 `LibraryPanel` 的 `useEffect([anchor, anchorNonce])` 因 `anchor` 从 `null` 变为 `"overview"` 仍执行 `scrollIntoView`，把恢复的 260 滚动位置覆盖为 116 → 改为仅响应 `anchorNonce` 变化（`anchorRef` + `handledAnchorNonce`）。
  2. 收起再展开时 `useSearchParams` 同步 `selectTab` 写回的 `tab` 参数，`tabParam` effect 再递增 `anchorNonce` 触发定位 → 用 `activeTabRef`/`modalOpenRef` 判断 `alreadyShowing`，仅真正深链才递增。
  3. 重新展开模态框时 Radix 自动聚焦使容器滚到 116 → `onOpenAutoFocus` 阻止默认并把焦点以 `preventScroll` 放到弹窗容器本身。
  4. QA 中发现 `gap-fill-panel` 回答失败时输入已被清空 → 增加 `onAnswerFailed` 回调把原文放回统一输入框。
- SUGGESTION（保留）：模态框头部（含一级入口 Tabs）随内容滚动，滚到下方时需回到顶部才能切换入口；本次按最小改动只做滚动位置冻结，未把头部改为 sticky。

结论：实现与规格 delta 一致；三份正式规格已在阶段 6 同步。

## 回归验证

项目无 CI、无前端测试框架；纯函数用 `node --experimental-strip-types`，界面走查用隔离后端（临时数据目录 + stub LLM，端口 18000/19001）+ `next dev -p 3100` + Playwright Chromium headless。

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|
| 静态检查 | `cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint` | 均退出码 0；lint `✔ No ESLint warnings or errors` | 0 | 0 |
| 单元（纯函数） | `node --experimental-strip-types src/app/workspace/{ai-composer,ai-intent,ai-conversation,gap-prefill,import-profile-merge}.test.ts` | 5 + 13 + 11 + 4 + 6 = 39 passed | 0 | 0 |
| 集成/端到端 | `python -X utf8 qa.py`（隔离环境） | 84 checks passed, 0 failed | 0 | 0 |
| 构建 | `cd frontend && npm run build` + `git restore --source=HEAD --staged --worktree -- frontend/dist` + `git clean -fdq -- frontend/dist` | build 退出码 0（6 条静态路由，`/workspace` 76.7 kB / 218 kB）；`git status --short -- frontend/dist` 0 行 | 0 | 0 |
| 兼容性回归 | QA S2–S6：JD 匹配/诊断概览/用此要求补点/带入选点、缺口多轮与失败回填、完整/单条导入预览与 commit、草稿审阅、信息库入口未改 | 通过（见 QA） | 0 | 0 |
| 性能与安全 | 无新增依赖、无 dangerouslySetInnerHTML；本地状态与 localStorage 键沿用；仅前端改动 | 通过 | 0 | 0 |
| 后端测试 | 未运行（后端零改动，沿用基线 1484 passed、1 skipped） | — | — | — |
| 提交信息 | `D:\Git\bin\sh.exe tools/check-commit-msg.sh --range ac1d099..HEAD` | 通过（`c390238`、`e89d6d1` 及归档提交均由 commit-msg hook 放行；归档前对前两条运行退出码 0） | 0 | 0 |

## 审查

范围 `ac1d099..HEAD`。独立审查子代理未使用，由主执行者按只读审查标准逐文件复核：

| 检查点 | 结论 |
|---|---|
| 各面板状态是否会在切换时丢/清 | `applySection` 只更新目标面板；无清空 `importState`；`section=null` 只隐藏；四面板始终挂载 `hidden` |
| `ResumeImportPanel` 信息库入口行为是否变化 | 不传 `sourceFromComposer` 时分支保持原文本域、标题输入；QA 只验证 AI 入口；LibraryPanel 调用未改 |
| `LibraryPanel` 锚点修复是否破坏 `?tab=profile/entry/select` 与「带入选点」 | 深链 effect 初始递增 `anchorNonce`；`selectTab` 默认 `jump:true` 给程序化调用；仅 Tabs 点击与重新打开传 `jump:false`；QA 用此要求补点/去确认通过，深链由代码核对 |
| 自动匹配是否重复发请求 | `JdPrefill.nonce` + `lastPrefillNonce` 去重；QA S2/S3 断言 JD 发送触发匹配且切换确认本身不发请求 |
| 失败回答回填是否覆盖用户新输入 | `setInput(prev => prev.trim() ? prev : text)` 仅在输入框为空时回填 |
| 页面 hooks 依赖/清理 | `tsc`/`lint` 0 错 0 警告；`activeTabRef`/`modalOpenRef` 同步赋值无循环 |
| 规格与实现出入 | 发现并修复 `workspace-ai` delta 中「A I 增强」笔误；主规格同步后核对 dir 内无冲突要求 |

未发现 CRITICAL/WARNING 残留。

## QA

环境：`qa_backend.py`（临时 `FLUXCV_DATA_DIR`/`DATA_DIR`，stub LLM 19001，真实 FastAPI 18000）+ `next dev -p 3100`（`NEXT_PUBLIC_API_URL=http://127.0.0.1:18000`）+ Playwright Chromium headless（1280×900 与 900×900 窄屏）。脚本 `C:\Users\ThinkPad\AppData\Local\Temp\opencode\s55-qa\qa.py`（临时，不入库），最后一次运行：

```
84 checks passed, 0 failed
```

覆盖路径：

- S1 首页：副标题、全局仅 1 个可见 `textarea`、无 `aside[aria-label='AI 结果面板']`、输入占位、空态提示、4 枚 chips、空输入与 10001 字拦截且无请求/无消息。
- S2 首页意图：JD 命中弹确认窗（功能名+理由+默认 JD）、首页发送零请求、取消保留输入不切换、重复发送不重复记用户消息、确认后切 JD 面板并自动匹配、JD 面板无任务输入框、只读摘要与「匹配选点」按钮。
- S3 JD 上下文：面板内再发新 JD 无弹窗/自动重新匹配、摘要更新；「用此要求补点」直达缺口（需求与可选 JD 只读、无任务输入框）；切回 JD 状态保留且无冲突弹窗。
- S4 缺口：项目选择、需求发送不自动请求、>200 字截断且全文作可选 JD、获取追问、回答阶段占位/上限 2000、2001 字拦截、统一输入提交回答、`need_more` 后继续回答、注入 502 时显示固定中文错误且原文回填输入框、历史保留。
- S5 导入：完整模式外部视图无任务输入框、提示统一输入框、占位/上限 100000、首页 10001 拦截但完整导入允许 10001、带入不自动请求、默认标题只读、替换原文、保存+抽取预览、结果编辑控件保留、确认保存提示、保存后摘要清空；单条模式无原文本域、占位/上限 10000、带入摘要、抽取预览与结果编辑、放弃预览。
- S6 状态冻结：完整导入载入原文→草稿→切回导入原文仍在、无「已覆盖并放弃」、多次切换 JD 结果仍在；信息库「去确认」直达草稿审阅无弹窗、列待确认点与确认按钮。
- S7 一级入口：切回 AI 保留处理面板与对话；信息库滚动 260 → 切 AI → 切回恢复 260；收起再展开保留入口与滚动 260；AI 收起再展开保留面板与对话；返回主窗口不重置面板；未识别输入（「你好」）不弹确认窗并显示四功能点选、点选后状态保留；确认弹窗改选「缺口追问补点」并带入；900px 窄屏无横向溢出且统一输入框可见；0 非预期 pageerror/console.error（一次冷启动 dev 编译期出现瞬时 `Invalid or unexpected token`，热身后连跑两次 84/84 无 pageerror，属 dev 编译竞态，非产品代码错误）。
- S8 无 AI：`llm_available=false` 时不显示 AI 入口、`?tab=ai` 回退信息库、无 AI 文案、0 pageerror。

### 无障碍

未做独立无障碍专项。针对性检查：意图确认弹窗保留 Radix Dialog 焦点陷阱与 `aria-label`；统一输入框保留 `aria-label='AI 增强输入'`；新增只读摘要使用文本/`details`，按钮均为中文文案；弹窗容器 `tabIndex={-1}` 并在打开时以 `preventScroll` 接管焦点，避免滚动跳动。

## 验收条件

| 验收条件 | 证据 | 结论 |
|---|---|---|
| AC1 首页只有一个任务输入框、无右侧重复功能列表、右区提示空态 | QA S1 全部 PASS；截图 `s1-home.png` | 通过 |
| AC2 四面板无任务输入框/文本域（结果编辑控件保留） | QA S2 JD、S3 缺口、S5 导入、S6 草稿；截图 `s2-jd.png`、`s5-import.png`、`s6-draft.png` | 通过 |
| AC3 首页意图确认/取消/改选/未识别/chips 与可手动切换 | QA S2（确认/取消/不重复记消息）、S3/S6（手动 chips）、S7（未识别四功能点选、确认弹窗改选缺口并带入）；`ai-intent.test.ts` 13 passed | 通过 |
| AC4 功能内统一输入路由与字数上限、失败回填、写操作需按钮确认 | QA S3/S4/S5 全部 PASS；`ai-composer.test.ts` 5 PASS | 通过 |
| AC5 AI 内切换不弹冲突、不清空、状态冻结、仅一面板可见 | QA S3/S6/S7 全部 PASS | 通过 |
| AC6 一级入口状态与滚动冻结、收起展开保留、深链仍定位 | QA S7 全部 PASS；`LibraryPanel` 深链代码路径核对 | 通过 |
| AC7 既有流程/无 AI/深链/窄屏回归 | QA S2–S8 全部 PASS（84/84）；0 非预期错误 | 通过 |
| AC8 静态检查/构建/纯函数/走查/规格同步与归档 | 见「回归验证」「交付」 | 通过 |

## 未覆盖的范围

- 真实上游 LLM 返回质量与网络异常：走查全部用 stub LLM；真实模型由既有 `test_llm_*` 与后端错误分类覆盖。
- 信息库入口内联导入的文本域/标题输入与两入口互切：只做了代码走查确认分支未改，未在本次 Playwright 中逐项重测（既有 `workspace-ai`/`resume-import` 流程此前已走查）。
- 深链 `?tab=profile`/`?tab=entry`/`?tab=select` 的浏览器级定位：本次未用 Playwright 重测，通过 `selectTab` 默认 `jump` 逻辑与 `LibraryPanel` `anchorNonce` 代码复核；`?tab=ai` 与无 AI 回退已由 QA S8 覆盖。
- 屏幕阅读器/纯键盘全流程、Chromium 外浏览器、真实移动设备。
- 顶部 Tabs 在内容滚到下方时随内容滚动不可见（已记为 SUGGESTION），未改为 sticky。

## 交付

- 变更说明（面向使用者）：AI 增强界面简化为左侧对话 + 唯一统一输入框 + 右侧结果区，四个处理面板不再各自带输入框；在功能内继续输入直接走同一个输入框（JD 自动重匹配、缺口分阶段带入需求/提交回答、导入带入原文、草稿转意图切换）。切换工作区一级入口或 AI 内四个功能不再弹「覆盖/放弃」确认，所有面板状态与一级入口滚动位置都会保留。原截图里的外部文件卡片不是 fluxcv 功能，未实现。
- 范围外问题：无新增；既有暂缓项保持不变。
- 推送/PR/合并/发布：未做（需用户当次明确同意）。
- 归档目标：`.viberigor/changes/archive/2026-12-27-ai-enhancement-unified-input/`。
- 提交信息检查：`D:\Git\bin\sh.exe tools/check-commit-msg.sh --range ac1d099..HEAD` 退出码 0（`c390238` 功能、`e89d6d1` 规格同步、归档提交由本地 hook 放行）。
