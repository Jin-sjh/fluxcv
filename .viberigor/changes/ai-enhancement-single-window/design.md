# Design

## Context

现状（已核对代码）：

- `frontend/src/app/workspace/ai-panel.tsx` 是 Radix `<Tabs>`，四个 `<TabsContent forceMount hidden>` 分别挂 `JdMatchPanel`、`GapFillPanel`、`ResumeImportPanel`、`DraftReviewPanel`；`section` 来自 `page.tsx` 的 `aiSection`（原默认 `"jd"`）。`onGoDraftReview` 设 `aiSection="draft"` 再 `selectTab("ai")`；`JdMatchPanel.onUseRequirementForGap` 把要求交给 `GapFillPanel` 的 `GapPrefill`（`requirement`/`jdText`/`nonce`）。
- `page.tsx` 里 `useResumeImport(userId, ...)` 只创建一次，`importState` 同时传给 `LibraryPanel`（信息库内联导入）与 `AiPanel`（S52 AC8；`resume-import`「导入入口与共用界面」）。
- 四个面板各自持有本地 state 且常驻挂载，切走再切回不丢状态（`core-workspace`「收起再展开保留状态」）。
- 登录态在 `localStorage` 的 `fluxcv_session`（`frontend/src/lib/session.ts`），`userId` 由工作区传入；既有本地存储键 `fluxcv_admin_token`。
- 前端无测试框架：纯函数用 `node --experimental-strip-types *.test.ts` 断言（同 `import-profile-merge.test.ts`），界面走查用隔离后端 + stub LLM + Playwright（同 S52 QA）。
- 归档经验：`workspace-modal-unified-nav`（`TabsContent forceMount` 必须显式 `hidden`；工作区模态框 `DialogContent` 不传 `forceMount`）、`workspace-ux-improvements`（深链跳转要直接落到真实面板）、`import-profile-candidates`（`importState` 单一实例；隔离 QA 用临时 `FLUXCV_ENV_FILE`/`DATA_DIR`/管理令牌，结束后还原 `frontend/dist`；`next dev` 与 `next build` 不并行）。
- 参考图 `C:\Users\ThinkPad\Downloads\界面AI感设计.png`：顶部标题 `AI 增强` + 副标题；左列为主的对话/输出卡片、右侧结果卡片（参考图里是带进度条的「匹配结果」示意）、底部一排 chips（`解析 JD` / `补充项目细节` / `优化项目描述`）与输入框 + 发送按钮。样式沿用 shadcn/ui + Tailwind（`rounded-lg border bg-white`、`text-slate-*`、`bg-slate-900` 主按钮、`Badge`）与 `Card`/`Button`/`Textarea` 既有外观，不引入新色值或新依赖。

**界面状态清单（改动/新增组件）**

| 状态 | 表现 |
|---|---|
| 首次打开（首页） | 左侧欢迎语 + 对话历史，右侧「结果与功能」列出四个功能并提示「尚未进入处理功能」，处理区显示虚线占位；输入框占位 `粘贴 JD 或继续补充项目经历...` |
| 有历史消息（刷新后） | 从 `localStorage` 恢复用户输入（压成一行 80 字）与 AI 回复，带功能 Badge；「清空对话」可用 |
| 发送空输入 / 超 10000 字 | 输入下方红色提示，不发请求、不记消息（沿用 `workspace-ai` 本地校验先行） |
| 规则命中 | 弹确认窗：判断理由 + 四个功能单选（默认判断结果） + 「取消」/「确认并切换」 |
| 规则未命中 | 对话区记一条系统消息并在对话下方显示四功能按钮；用户点选后带着原输入进入对应面板 |
| 确认切换 | 目标面板预填（JD/缺口/导入）并显示；对话区记「已切换到…」；输入框清空 |
| 当前功能有未完成内容时切换 | 冲突弹窗「当前功能还有未完成内容」：保留当前（不切换、不改输入）/ 覆盖并切换（离开导入时清空其原文与预览，再切） |
| 外部深链（去确认 / 用此要求补点） | 直接进入对应面板，对话区记一条「已进入…」，不经确认弹窗 |
| 处理中（各面板已有） | 各面板自身加载/报错/重试原样（如导入耗时、JD 匹配中、草稿审阅 409），主窗口不重复请求 |
| 存储不可用/坏 JSON | 静默降级为内存态，不报错；存储结构变化见 Compatibility |
| 窄屏（<1024px） | 右栏移到对话区下方（`lg:grid-cols-[minmax(0,1fr)_260px]` 之下的单列），对话区高度固定可滚动，极端长输入被 80 字摘要截断 |

## Goals / Non-Goals

**Goals**：一个主窗口完成「输入 → 判断/点选 → 确认 → 切到对应面板」；规则判断为纯函数可单测；既有深链与四个面板行为不变；对话记录按 userId 持久化、可清空、坏数据容错。

**Non-Goals**：不改后端/数据模型/LLM 用途；不做 LLM 意图分类；不把面板表单收拢到主输入框；不改工作区模态框、信息库、快照、导出、编辑器。

## Impact Analysis

- 新增 `frontend/src/app/workspace/ai-intent.ts`（`AiSection`、`AI_SECTIONS`、`sectionLabel`、`detectAiIntent`）+ `ai-intent.test.ts`。
- 新增 `frontend/src/app/workspace/ai-conversation.ts`（`AiConversationMessage`、`loadAiConversation`/`saveAiConversation`/`clearAiConversation`/`appendMessage`/`makeMessage`/`summarizeInput`/`parseAiConversation`/`capMessages`，键 `fluxcv_ai_conversation:<userId>`）+ `ai-conversation.test.ts`。
- 新增 `frontend/src/app/workspace/gap-prefill-helper.ts`（`gapPrefillFromInput`，从 `gap-fill-panel.tsx` 抽出的纯函数，便于单测）+ `gap-prefill.test.ts`；`gap-fill-panel.tsx` 重导出该函数并新增可选 `onStateChange`。
- 新增 `frontend/src/app/workspace/ai-intent-dialog.tsx`（`AiIntentDialog`、`AiSwitchConflictDialog`，基于 `components/ui/dialog.tsx`）。
- 改 `ai-panel.tsx`：主窗口（标题/副标题/清空对话、左侧对话与输入区、右侧「结果与功能」、处理区四个常驻面板用 `hidden` 切换、确认/冲突弹窗）；`section` 类型为 `AiSection | null`。
- 改 `page.tsx`：`aiSection` 初始 `null`（首页），`onSectionChange` 类型放宽为 `AiSection | null`；`onGoDraftReview` 仍设 `"draft"`；`AiPanel` 其余 props 不变。
- 改 `jd-match-panel.tsx`：可选 `prefill?: JdPrefill | null`、`onStateChange?: (dirty: boolean) => void`；`resume-import-panel.tsx`：可选 `onStateChange`。
- 不改：`api-client.ts`、`types/index.ts`、其余面板内部逻辑、后端、`library-panel.tsx`。
- 数据：仅新增浏览器 `localStorage` 键 `fluxcv_ai_conversation:<userId>`（`{ version: 1, messages: [...] }`，上限 50 条，单条正文 2000 字）。
- 规格：`workspace-ai` MODIFIED「AI 增强入口按 Key 显示」「JD 诊断工作台」+ ADDED「AI 增强单一主窗口与意图路由」「意图确认与切换冲突」「AI 对话记录持久化」；`resume-import`/`core-workspace` 语义不变。

## Decisions

- **D1 意图判断：前端纯函数 `detectAiIntent`，规则按 import → jd → gap → draft 优先级**。命中返回 `{ section, reason, confidence }`，否则 `null` 让用户点选；不调后端。放弃 LLM 分类（需新接口/延迟/失败路径）。
- **D2 确认弹窗**：`AiIntentDialog` 展示「AI 判断需要使用『X』」+ 判断理由 + 四功能单选（默认判断结果）+ 「取消」/「确认并切换」；改选即选中其它单选后确认。
- **D3 `aiSection: AiSection | null`，`null` 为主窗口首页；外部深链仍直接设具体功能**（`onGoDraftReview` → `"draft"`，`onUseRequirementForGap` → `"gap"`），首次打开不再默认 JD 诊断 Tabs。
- **D4 四个面板常驻挂载，用 `hidden` 切换**（`<div hidden={section !== "jd"} data-ai-panel="jd">`），保留各自状态（等价原 `forceMount hidden`）。
- **D5 预填**：JD 用新增 `JdPrefill`（与 `GapPrefill` 同构，带 `nonce`）；缺口复用 `GapPrefill` 并以 `gapPrefillFromInput` 映射（>200 字截断需求、全文作可选 JD）；导入直接 `importState.setText`（截断到 100000 字）；草稿审阅无预填。草稿审阅的输入（如有）在切换时记入对话但不预填。
- **D6 冲突判定与处理**：`requestSection` 在 `section !== null && section !== target` 且当前面板 `dirty`（面板通过 `onStateChange` 上报：JD 有文本/结果/错误/进行中；缺口有项目/需求/JD/追问/历史/回答/结果；导入有原文/快照/抽取/预览/进行中；导入冲突判断同时兜底 `importState.text/extraction/savedSnapshot`）时弹 `AiSwitchConflictDialog`。「保留当前」关闭弹窗、不改 `section`、不清输入；「覆盖并切换」离开导入时 `importState.setText("")` 清空导入原文，再 `applySection`（JD/缺口/导入按新输入覆写或重置；草稿审阅无输入可清）。点选/快捷按钮本身已是用户选择，不再额外弹冲突窗的「保留/覆盖」以外的确认步骤；确认弹窗的「确认」在冲突时弹冲突窗（单层，不同时显示两个弹窗）。
- **D7 持久化**：`ai-conversation.ts` 纯函数读写，键 `fluxcv_ai_conversation:<userId>`；消息 `{ id, role: "user"|"assistant", section, kind: "input"|"intent"|"system"|"result", text, createdAt }`；上限 50 条丢最旧、单条 2000 字；坏 JSON/错结构返回 `[]`；读写全部 try/catch 静默降级；「清空对话」调 `clearAiConversation` 并清空界面。放弃后端持久化与 zustand persist。
- **D8 消息产生时机**：发送 → 一条 user 消息（同一条消息在确认/点选时补齐 `section`，不重复记）；规则命中 → 确认窗，确认后记 assistant `intent`；取消不改消息；未命中 → 记 assistant `system` + 四功能按钮，再次发送同一未处理输入不重复记 user 消息；外部跳转与「用此要求补点」记 `system`；「带入选点」记 `result`；面板内部操作不逐条记。右侧「结果与功能」只读展示当前功能与派生摘要（导入快照/抽取、缺口项目数、草稿待确认数），不发请求。
- **D9 快捷 chips**：`解析 JD`→jd、`补充项目细节`→gap、`导入简历`→import、`优化项目描述`→draft；有输入时带输入进入（受冲突判定约束），输入为空时仅切换功能；右侧功能列表同逻辑并显示当前功能高亮。
- **D10 规格**：见 Impact Analysis；阶段 6 同步正式 `workspace-ai` 并补 `domain-model.md`「AI 增强」形态说明。

## Compatibility

- `public` props 仅新增可选字段；`section` 允许 `null` 仅影响 `page.tsx`（唯一调用方）。
- 未写过 `fluxcv_ai_conversation:*` 时视为空；新键不影响旧代码（旧代码不读）。
- `?tab=ai` 行为、入口按 Key 显示规则、各面板接口/载荷/错误文案不变。

## Regression Scope

- 四个面板既有流程（隔离浏览器走查）：JD 匹配选点/诊断概览/带入选点/用此要求补点；缺口追问多轮与 proposed；完整简历导入（含 S52 档案建议、部分失败重试、两入口状态共享）；AI 草稿审阅确认/编辑。
- 外部跳转：信息库「去确认」→ `AI 草稿审阅`；无 AI 时入口隐藏与核心流程可用；`/workspace?tab=ai` 直接打开。
- 宽度：桌面（≥1024px，双栏）与窄屏（<1024px，单列）；极端长输入（>200 字）在缺口预填与对话摘要中的截断。
- 检查：`npx tsc --noEmit`、`npm run lint`、`npm run build` + 还原 `frontend/dist`、四个纯函数测试。

## Rollback

全部为前端源码改动：`git revert` 本变更提交（或还原 `ai-panel.tsx`/`page.tsx`/`jd-match-panel.tsx`/`gap-fill-panel.tsx`/`resume-import-panel.tsx` 并删除新增文件）回到四 Tabs；新增 localStorage 键不被旧代码读取，可不清理。回退后跑 `tsc`/`lint`/`build` 与四面板走查确认。

## Risks / Trade-offs

- 规则误判 → 理由文案可读 + 确认弹窗可改选；`ai-intent.test.ts` 覆盖误判边界（长非 JD 文本、短简历词）。
- `onStateChange` 摆动 → 仅布尔值变化时更新，回调用 `useMemo` 稳定引用。
- 主窗口改版较大，`hidden` 漏写会让多面板同屏 → 走查断言每个 `data-ai-panel` 仅当前一个可见。
- 隔离 QA 与常驻 `next dev` 抢 `frontend/dist` → 用临时端口与临时目录，结束后还原 `frontend/dist`。
- 导入内容被「覆盖并切换」清空 → 只在用户明确点「覆盖并切换」且离开导入时清空原文（`setText("")`），并写一条系统消息提示；「保留当前」不丢任何内容。

## Open Questions

无。
