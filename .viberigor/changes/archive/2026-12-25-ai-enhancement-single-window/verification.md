# 验证记录：ai-enhancement-single-window

任务起点提交：`cba4d0f`（阶段 4 第一个任务提交 `756d280` 之前）

## 任务验证

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 `ai-intent.ts` | `node --experimental-strip-types src/app/workspace/ai-intent.test.ts`（在 `frontend/`） | 13 passed（提交 `756d280`；审查修正后 `1d7210f`/`f738037` 仍 13 passed） | 先写失败测试；审查中把「优化项目描述/优化项目经历」归到 draft 与 chip 一致，补了断言 |
| 1.2 `ai-conversation.ts` | `node --experimental-strip-types src/app/workspace/ai-conversation.test.ts` | 11 passed（提交 `756d280`） | 先写失败测试 |
| 1.3 `gap-prefill-helper.ts` | `node --experimental-strip-types src/app/workspace/gap-prefill.test.ts` | 4 passed（提交 `756d280`） | 先写失败测试 |
| 2.1 `ai-intent-dialog.tsx` | `npx tsc --noEmit`、`npm run lint` | 0 错误（提交 `756d280`；审查加 `aria-label` 后 `1d7210f` 复跑 0 错误） | — |
| 2.2 面板可选预填与状态上报 | `npx tsc --noEmit`、`npm run lint` | 0 错误（提交 `5263bf7`） | `JdPrefill`/`onStateChange` 均为可选 prop，不改面板内部逻辑 |
| 2.3 `ai-panel.tsx` 单一主窗口 | `npx tsc --noEmit`、`npm run lint` | 0 错误（提交 `5263bf7`；`f738037`、`1d7210f` 修正后复跑 0 错误） | 行为走查见 QA 节 |
| 2.4 `page.tsx` 适配首页 `null` | `npx tsc --noEmit`、`npm run lint`、`npm run build` + 还原 `frontend/dist` | 0 错误；build 退出码 0；`git status --short -- frontend/dist` 0 行（提交 `5263bf7` 后复跑） | `npm run build` 期间无 `next dev` 运行 |
| 3.1 隔离浏览器走查 | 见「QA」节（`qa.py` 81 checks） | 81 checks passed, 0 failed（2026-12-25，HEAD `1d7210f`；补「缺口意图确认」断言后为 81 checks） | 修复 QA 发现的问题后复跑；`frontend/dist` 还原 0 改动 |
| 3.2 回归、审查、规格同步与归档 | 见「规格一致性」「回归验证」「交付」 | 完成 | 本记录所在提交 |

## 规格一致性

对照规格 delta（已归档为 `.viberigor/changes/archive/2026-12-25-ai-enhancement-single-window/specs/workspace-ai/spec.md`）（2 MODIFIED + 3 ADDED Requirements）、`tasks.md` 与 `cba4d0f..1d7210f` 代码（手工核对：`vr-spec-verify` 的检查点在本项目无自动化脚本，逐 Scenario 对照测试与走查断言）：

| 需求 | 实现位置 | 测试/走查 | 结论 |
|---|---|---|---|
| MODIFIED `AI 增强入口按 Key 显示` | `page.tsx` 入口条件不变；`ai-panel.tsx` 选中后为单一主窗口 | QA S1、S9（无 AI 隐藏、`?tab=ai` 回退信息库）、S11（`?tab=ai` 直达首页） | 一致 |
| MODIFIED `JD 诊断工作台` | `ai-panel.tsx` 首页统一输入/快捷按钮；`jd-match-panel.tsx` 诊断概览与跳转不变 | QA S1、S8（诊断概览三色、用此要求补点、带入选点） | 一致 |
| ADDED `AI 增强单一主窗口与意图路由` | `ai-intent.ts` 规则；`ai-panel.tsx` 主窗口、四面板 `hidden` 常驻、预填、空/超长拦截 | `ai-intent.test.ts` 13；`gap-prefill.test.ts` 4；QA S1–S5 | 一致 |
| ADDED `意图确认与切换冲突` | `ai-intent-dialog.tsx` 两个 Dialog；`ai-panel.tsx` `requestSection`/`applySection`/四功能点选 | QA S2、S4、S6、S8（外部跳转无弹窗） | 一致 |
| ADDED `AI 对话记录持久化` | `ai-conversation.ts`；`ai-panel.tsx` 加载/保存/清空 | `ai-conversation.test.ts` 11；QA S7（键/隔离/清空/坏 JSON/其他键不动/刷新恢复） | 一致 |

问题汇总：

- CRITICAL：无。
- WARNING（均已修复，见「审查」表）：① 规则识别不了时四功能点选仅在首页渲染、用户点 chip/改选 后再回到首页或已识别场景下不可用 → 改为「最后一条为 assistant/system 且存在待确认消息」即渲染；② 取消意图弹窗后再次发送同一输入会重复记用户消息 → 保留 `pendingInputId` 并在 `alreadyHandled` 分支不重复记；③ 已识别输入未改动重复发送时未走 `alreadyHandled` → 按原文比较 `pendingInputRef`；④ 冲突弹窗在「确认弹窗 → 冲突弹窗」连续切换时 `section` 可能已变导致离开导入判断失准 → 冲突打开时捕获 `currentSection`，覆盖后按 `conflictFrom` 清空导入原文；⑤ 冲突弹窗缺少被带入输入说明 → 增加「待带入的输入」提示块；⑥ 缺口预填需求是 `<input>`（非 textarea），换行会被折叠 → `gapPrefillFromInput` 单行化（见 `gap-prefill.test.ts`）。
- SUGGESTION（未处理，留作后续）：规则词表为固定词表，未覆盖口语化长句；可后续补充同义词或引入轻量分类。

结论：实现与规格变更、任务清单一致；规格 delta 已在阶段 6 合入正式规格。

## 回归验证

项目无 CI、无前端测试框架；前端纯函数测试用 `node --experimental-strip-types`，浏览器走查用隔离后端 + stub LLM + Playwright（Chromium headless，`C:\Users\ThinkPad\AppData\Local\ms-playwright\chromium-1260\chrome-win64\chrome.exe`）。后端零改动，后端测试不在本次回归范围（沿用基线 `b078dd2` 的 1484 passed、1 skipped）。

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|
| 静态检查 | `cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint` | 均退出码 0，0 错误 0 警告（HEAD `1d7210f`） | 0 | 0 |
| 单元 | `node --experimental-strip-types src/app/workspace/{ai-intent,ai-conversation,gap-prefill}.test.ts` | 13 + 11 + 4 = 28 passed | 0 | 0 |
| 集成 | 不适用（项目无前后端契约自动化）；由 QA 端到端覆盖真实 `/api/ai/*`、`/api/points/*`、`/api/profile/*` 调用 | — | — | — |
| 兼容性回归 | QA S8/S9/S11：四个面板既有能力（JD 匹配、用此要求补点、带入选点、信息库「去确认」）、无 AI 隐藏与回退、`?tab=ai` 深链、窄屏单列 | 通过（见 QA） | 0 | 0 |
| 端到端 | `python -X utf8 qa.py`（隔离 stub 后端 18000 + next dev 3100） | 81 checks passed, 0 failed；0 pageerror / 0 console.error | 0 | 0 |
| 性能与安全 | 走查中「规则识别」路径零额外网络请求（S2/S4 断言 requests 不含 AI 意图接口）；对话存储仅 localStorage、按 userId 隔离、坏数据容错，不写服务端（S7）；无新增依赖、无 `dangerouslySetInnerHTML` | 通过 | 0 | 0 |
| 提交信息 | `D:\Git\bin\bash.exe tools/check-commit-msg.sh --range 5de6011..HEAD`（含 `cba4d0f..HEAD`） | 退出码 0 | 0 | 0 |
| 构建 | `cd frontend && npm run build` + `git restore --source=HEAD --staged --worktree -- frontend/dist` + `git clean -fdq -- frontend/dist` | build 退出码 0；`frontend/dist` 0 行改动 | 0 | 0 |

## 审查

范围 `cba4d0f..1d7210f`（`feat`/`fix` 提交 4 个：`756d280`、`5263bf7`、`f738037`、`1d7210f` 及本记录提交前的 HEAD）。由主执行者按只读审查标准逐条核对并修复：

| 意见 | 来源 | 处理 |
|---|---|---|
| WARNING 规则未识别后四功能点选只在首页渲染；用户在点选前点 chip/改选后无法再从点选区进入 | 自查（QA S4 延伸场景） | 已修复（`f738037` `ai-panel.tsx`：条件改为最后一条 assistant/system 且 `pendingInputId` 非空；点选带输入走 `requestSection` 冲突语义） |
| WARNING 取消意图弹窗后再次发送同一输入重复记用户消息 | 自查 | 已修复（`f738037`：`handleCancelIntent` 不清 `pendingInputId`；`alreadyHandled` 不重复记；`1d7210f`：按原文 `pendingInputRef` 判断，改动输入视为新一条） |
| WARNING 冲突弹窗连续切换时 `section` 已变，离开导入是否清空原文判断不准 | 自查 | 已修复（`f738037`：`conflictDialog.currentSection` 捕获打开时值，`applySection(..., conflictFrom)` 按捕获值清空导入原文并发系统消息） |
| WARNING 冲突弹窗未展示将被带入的输入，用户不清楚覆盖代价 | 自查 | 已修复（`f738037`/`5263bf7` 后续：`AiSwitchConflictDialog` 增加 `pendingText` 且弹窗说明区分「会覆盖这些内容/会放弃这些内容」） |
| WARNING 意图词表「优化项目描述/优化项目经历」归 gap 与 chip「优化项目描述」→ draft 不一致 | 自查（对照 spec Scenario 四类输入与 D9） | 已修复（`f738037`：从 `GAP_STRONG` 移入 `DRAFT_WEAK` 并补单测断言） |
| WARNING 两张确认弹窗缺少可访问名称（radial dialog 无 `aria-label`） | 自查（无障碍） | 已修复（`1d7210f`：`aria-label={sectionLabel(initialSection)}` / `aria-label="切换功能确认"`） |
| WARNING `page.tsx` 遗留调试输出 | 自查 | 已清理（`5263bf7` 后仅保留 2 行说明注释；`writeUrl` 行为不变） |
| SUGGESTION 规则词表固定、口语长句需用户点选 | 自查 | 未处理：设计本即「规则优先 + 用户点选兜底」，确认弹窗可改选 |
| SUGGESTION `ai-panel.tsx` 单文件约 700 行 | 自查 | 未处理：纯函数与弹窗已拆出，主组件为状态编排，后续可再抽 hook |

`design.md` 事实判断核对：Context 中「`section` 来自 `page.tsx` 的 `aiSection`（原默认 `"jd"`）」与 `page.tsx` 初始值一致；D1–D10 与实现一致（D1 优先级经单测验证；D5 明确缺口需求为 `<input>`、超 200 字截断并折叠换行；D6 `conflictFrom` 语义与实现一致）；无需改设计决定。

## QA

环境：隔离后端 `http://127.0.0.1:18000`（`qa_backend.py`：临时 `FLUXCV_DATA_DIR`/`DATA_DIR`，stub LLM 在 19001，支持导入 JSON/缺口追问 JSON/简历选点三步 JSON 与 `/api/ai/status` 可用开关）+ `next dev -p 3100`（`NEXT_PUBLIC_API_URL=http://127.0.0.1:18000`）+ Playwright Chromium headless（1280×900 主会话；900×900 窄屏）。脚本 `%TEMP%\opencode\s53-qa\qa.py`（临时，不入库），最后一次运行输出：

```
81 checks passed, 0 failed
```

覆盖路径（场景 → 断言要点）：

- S1 首页：`AI 增强` 标题/副标题/欢迎语、输入占位「粘贴 JD 或继续补充项目经历...」、四枚 chips（解析 JD / 补充项目细节 / 导入简历 / 优化项目描述）、首次无 `data-ai-panel` 可见；空输入提示不记消息；超过 10000 字提示、不记消息、不请求。
- S2 JD 意图：粘贴 JD 后弹确认窗（功能名「JD 匹配选点」+ 判断理由 + 默认单选）；无额外网络请求；取消后输入保留、不切换、不记切换消息、再次发送不重复记用户消息；改选缺口后切入缺口并预填（>200 字截断需求、全文入 JD）、输入框清空、对话记切换消息；再次进入 JD 命中冲突 → 保留/覆盖；同功能不弹冲突直接覆写 JD 文本。
- S3 其它三类：草稿（「优化项目描述」识别为 AI 草稿审阅、默认选中 draft）；导入；导入（「我想导入完整简历」识别为完整简历导入）；缺口（「补充一段项目经历」识别为缺口追问补点、默认选中 gap）——QA S2/S3 合计覆盖四类输入。
- S4 未识别：输入「你好」发送 → 不请求后端、显示「没能确定…请直接点选」与四功能按钮；重复发送不重复记用户消息；点选后切到草稿审阅并清空输入。
- S5 手动入口：空输入点 chip「解析 JD」直接进入 JD；带输入点 chip「导入简历」直接预填导入；右侧功能列表进入草稿审阅；带输入点「优化项目描述」走冲突/切换。
- S6 冲突：保留当前 → 停在原面板、原缺口预填与输入框均保留；覆盖并切换 → 切入目标；离开导入（有预填原文）覆盖后导入原文被清空并记系统消息；空输入 chip 切走 dirty 面板也先弹冲突；「保留当前」不切换。
- S7 持久化：`localStorage['fluxcv_ai_conversation:<uid>']` 存在且 `version=1`、消息含 user/assistant 角色；刷新后恢复消息；无任何服务端对话接口请求；「清空对话」删除键、UI 历史清空、刷新不回来；坏 JSON 正常打开不报错并被覆盖为合法结构；其他键（`fluxcv_admin_token`）未被改动；另一用户 u2 看不到 u1 的键。
- S8 既有能力：预置 `default_scenario=campus_recruit` 档案、项目「校园二手交易平台」与 2 条已确认点；JD 匹配结果展示「已覆盖/未覆盖/推荐点」、未覆盖带「用此要求补点」；点「用此要求补点」进入缺口（无确认弹窗）；点「带入选点」切到信息库（`AI 面板` 隐藏，`项目点库` 可见，对话区记「已带入」结果消息）；信息库摘要条「去确认」直达 AI 草稿审阅且无 AI 确认弹窗。
- S9 无 AI：`llm_available=false` 时不显示「AI 增强」入口、`?tab=ai` 回退信息库、不发起 AI 请求、无 pageerror。
- S10 窄屏 900px：chip 切换可用；文档与 AI 根区域无横向溢出；右侧结果面板位于对话区下方（上下堆叠）；无 pageerror。
- S11 深链：`/workspace?tab=ai`（AI 可用）直接停在 AI 增强首页（无面板可见，统一输入框存在）。
- 全程 0 `pageerror`、0 `console.error`（`qa_logs` 断言）。

### 无障碍

未做独立无障碍专项（viberigor `vr-accessibility`）。已做的针对性检查：两张弹窗均为 Radix Dialog（焦点陷阱/Esc 关闭），审查中补充 `aria-label`（意图确认弹窗为功能名，冲突弹窗为「切换功能确认」）；四功能单选使用原生 `<input type="radio">` 置于 `<label>` 内；输入框有 `aria-label='AI 增强输入'`；按钮均为主要中文文案。未验证屏幕阅读器与键盘全流程。

## 验收条件

| 验收条件 | 证据（测试名、命令输出或可观察结果） | 结论 |
|---|---|---|
| AC1 单一主窗口（左对话、右结果、底部统一输入 + chips，无平铺 Tabs） | QA S1、S11 全部 PASS；`ai-panel.tsx` 无 `<Tabs>`，四个 `data-ai-panel` 初始隐藏 | 通过 |
| AC2 JD 粘贴 → 确认弹窗（功能名+理由）→ 确认切 JD 且预填；改选；取消保留输入不切换 | QA S2 全部 PASS（确认弹窗、默认单选、无额外请求、取消保留、改选缺口预填、JD 预填） | 通过 |
| AC3 缺口/导入/草稿分别识别并切换 | QA S2（缺口改选预填）、S3（草稿、导入）全部 PASS；`ai-intent.test.ts` 13 passed | 通过 |
| AC4 未识别不请求后端，四功能点选 | QA S4 全部 PASS（无后端请求、系统提示与四功能按钮、点选切入） | 通过 |
| AC5 随时手动点选 chips/功能列表 | QA S5 全部 PASS（空输入 chip 直进、带输入 chip 预填、功能列表进入） | 通过 |
| AC6 冲突弹窗保留/覆盖，不静默丢弃 | QA S6 全部 PASS（保留不切不丢、覆盖切换、离开导入清空+系统消息、空输入 chip 也弹冲突） | 通过 |
| AC7 对话记录刷新恢复、清空、按 userId 隔离、不写服务端 | QA S7 全部 PASS；`ai-conversation.test.ts` 11 passed | 通过 |
| AC8 四个面板既有行为、入口按 Key 显示、无 AI 核心流程可用 | QA S8、S9、S11 全部 PASS（JD 匹配/带入选点/用此要求补点/去确认；无 AI 隐藏与回退；窄屏布局） | 通过 |
| AC9 规格同步、`tsc`/`lint`/`build` 0 错、`dist` 还原、走查覆盖 AC1–AC8 | 回归验证表；QA 81/81；阶段 6 同步见「交付」 | 通过 |

## 未覆盖的范围

- 真实 LLM 输出下的意图规则命中率：走查全部用 stub LLM，未调用真实模型；规则为确定性词表，不由 LLM 参与。
- 完整简历导入面板内部「抽取→预览→保存→档案建议」在本次改版中的重新回归：仅验证了从主窗口带输入预填导入面板与本面板既有行为未改动；面板内部抽/存/部分失败重试逻辑本次零改动（S52 已走查）。
- 草稿审阅面板确认/编辑与 409 刷新交互：本次零改动，仅在 QA S8 验证外部「去确认」直达入口。
- 屏幕阅读器与纯键盘全流程无障碍：未做专项。
- 多标签页同时打开同一 userId 时对话记录互相覆盖：设计为最后写入生效，未验证。
- 既有已知问题（`npm audit` 5 个依赖漏洞）不在本变更范围。

## 交付

变更说明：

- 「AI 增强」改为单一对话式主窗口：统一输入框 + 四枚快捷按钮（解析 JD / 补充项目细节 / 导入简历 / 优化项目描述），左侧对话区，右侧「结果与功能」摘要；四个处理面板（JD 匹配选点 / 缺口追问补点 / 完整简历导入 / AI 草稿审阅）不再平铺为 Tabs，由主窗口按输入判断并确认后进入，或手动点选进入；面板内部逻辑与接口不变。
- 输入经前端规则判断功能：命中时弹出确认窗（功能名 + 判断理由 + 四选一可改选 + 取消/确认并切换）；识别不了时提示用户从四个功能按钮点选，不请求后端 LLM。
- 切换时若当前功能已有未完成输入/结果，弹窗提供「保留当前」或「覆盖并切换」；离开完整简历导入并覆盖时清空其未处理原文并提示。信息库「去确认」、JD 诊断「用此要求补点」仍直接进入对应面板。
- 对话记录按用户保存在浏览器 `localStorage`（键 `fluxcv_ai_conversation:<userId>`，上限 50 条），刷新恢复，可「清空对话」；不上传服务端。
- 升级注意：无后端/数据迁移；旧版不读新键，回退代码即可恢复四 Tabs，残留的对话键不影响旧版。

| 步骤 | 状态 | 链接或说明 |
|---|---|---|
| 正式规格已同步 | 已完成 | `.viberigor/specs/workspace-ai/spec.md`（阶段 6 提交） |
| PR | 未做 | 用户未要求推送/PR（本地提交） |
| 合并 | 未做 | 同上 |
| 发布 | 未做 | 同上 |
| 发布后验证 | 不适用 | 未发布 |

本任务记下的范围外问题：无。
