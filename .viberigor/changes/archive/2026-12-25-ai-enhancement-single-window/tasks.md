# Tasks

## 1. 纯函数与单测（意图判断、对话持久化、缺口预填映射）

- [x] 1.1 意图判断纯函数 `ai-intent.ts` 与测试 `ai-intent.test.ts`
  - Files: `frontend/src/app/workspace/ai-intent.ts`, `frontend/src/app/workspace/ai-intent.test.ts`
  - Steps: 先写失败测试覆盖四类命中、空输入、无关口语返回 null、混合文本优先级（import > jd > gap > draft）、长非 JD 文本不误判、大小写不敏感；再实现 `AiSection`、`AI_SECTIONS`、`sectionLabel`、`detectAiIntent`
  - Verify: `node --experimental-strip-types src/app/workspace/ai-intent.test.ts` 全部通过
  - Depends: 无

- [x] 1.2 对话持久化纯函数 `ai-conversation.ts` 与测试 `ai-conversation.test.ts`
  - Files: `frontend/src/app/workspace/ai-conversation.ts`, `frontend/src/app/workspace/ai-conversation.test.ts`
  - Steps: 先写失败测试覆盖键 `fluxcv_ai_conversation:<userId>` 隔离、读写往返、空 userId、坏 JSON/错结构容错、50 条上限丢最旧、单条 2000 字截断、清空只清当前用户、存储抛错静默降级、`summarizeInput` 一行摘要；再实现
  - Verify: `node --experimental-strip-types src/app/workspace/ai-conversation.test.ts` 全部通过
  - Depends: 1.1

- [x] 1.3 缺口预填映射 `gap-prefill-helper.ts` 与测试 `gap-prefill.test.ts`
  - Files: `frontend/src/app/workspace/gap-prefill-helper.ts`, `frontend/src/app/workspace/gap-prefill.test.ts`, `frontend/src/app/workspace/gap-fill-panel.tsx`
  - Steps: 先写失败测试覆盖短输入、>200 字截断并回填 jdText、恰好 200 字、空输入；实现 `gapPrefillFromInput` 并从 `gap-fill-panel.tsx` 重导出
  - Verify: `node --experimental-strip-types src/app/workspace/gap-prefill.test.ts` 全部通过
  - Depends: 无

## 2. 主窗口与确认/冲突弹窗

- [x] 2.1 确认与冲突弹窗组件 `ai-intent-dialog.tsx`
  - Files: `frontend/src/app/workspace/ai-intent-dialog.tsx`
  - Steps: 基于 `components/ui/dialog.tsx` 实现 `AiIntentDialog`（功能名、理由、四功能单选默认判断结果、取消/确认并切换）与 `AiSwitchConflictDialog`（说明、保留当前/覆盖并切换）
  - Verify: `npx tsc --noEmit` 0 错误、`npm run lint` 0 错误
  - Depends: 1.1

- [x] 2.2 面板可选预填与只读状态上报
  - Files: `frontend/src/app/workspace/jd-match-panel.tsx`, `frontend/src/app/workspace/gap-fill-panel.tsx`, `frontend/src/app/workspace/resume-import-panel.tsx`
  - Steps: `JdMatchPanel` 新增可选 `prefill?: JdPrefill | null`（effect 中设 JD、清结果/错误）与 `onStateChange`；`GapFillPanel`、`ResumeImportPanel` 新增可选 `onStateChange`；不改既有业务逻辑
  - Verify: `npx tsc --noEmit` 0 错误、`npm run lint` 0 错误
  - Depends: 无

- [x] 2.3 `ai-panel.tsx` 改为单一对话式主窗口
  - Files: `frontend/src/app/workspace/ai-panel.tsx`
  - Steps: 标题/副标题/清空对话、左侧对话与统一输入 + 快捷 chips、右侧「结果与功能」、处理区四面板常驻挂载用 `hidden` 切换；实现 `AiSection | null` 首页语义、意图判断→确认弹窗→切换预填、未识别四功能点选、冲突判定与覆盖（离开导入清空原文）或保留、外部跳转直接进入、消息记录与持久化（按 userId 加载/保存/清空）
  - Verify: `npx tsc --noEmit` 0 错误、`npm run lint` 0 错误
  - Depends: 1.2, 1.3, 2.1, 2.2

- [x] 2.4 `page.tsx` 适配首页 `aiSection = null`
  - Files: `frontend/src/app/workspace/page.tsx`
  - Steps: `aiSection` 初始 `null`、`setAiSection` 类型放宽为 `AiSection | null`；`onGoDraftReview` 仍设 `"draft"`；`AiPanel` props 不变
  - Verify: `npx tsc --noEmit` 0 错误、`npm run lint` 0 错误、`npm run build` 通过并还原 `frontend/dist`
  - Depends: 2.3

## 3. 集成验证与收尾

- [x] 3.1 隔离浏览器走查（Playwright + stub LLM + 临时数据目录）
  - Files: `%TEMP%\opencode\s53-qa\`（临时脚本，不入库）
  - Steps: 隔离后端 + stub LLM（`/api/ai/status` 可用/不可用）+ 前端静态服务，覆盖 AC1 主窗口、AC2 JD 确认/改选/取消/预填、AC3 其它三类识别、AC4 未识别点选无后端请求、AC5 手动 chips 与功能列表、AC6 冲突保留/覆盖、AC7 持久化恢复/隔离/清空/坏数据、AC8 四个面板既有行为与深链跳转、无 AI 隐藏与 `?tab=ai` 回退；断言任一时刻仅一个 `data-ai-panel` 可见、0 pageerror/console error
  - Verify: 走查脚本断言全通过；`tsc`/`lint`/`build` 0 错；四个纯函数测试通过；`frontend/dist` 0 改动
  - Depends: 2.4

- [x] 3.2 回归、审查、规格同步与归档
  - Files: `.viberigor/changes/ai-enhancement-single-window/verification.md`, `.viberigor/specs/workspace-ai/spec.md`, `.viberigor/artifacts/project/architecture/domain-model.md`
  - Steps: 阶段 5 回归与确认性审查，写 `verification.md`（任务验证/QA/审查/门禁）并提交；阶段 6 同步 `workspace-ai` 正式规格并更新 `domain-model.md`「AI 增强」描述；阶段 7 写 `knowledge.md`、归档到 `.viberigor/changes/archive/2026-12-25-ai-enhancement-single-window/`、更新 `workflow-state.md` 并关闭 S53
  - Verify: `sh tools/check-commit-msg.sh --range 5de6011..HEAD` 通过；`git status` 无未跟踪的源码/规划文件（除既有开发日志）
  - Depends: 3.1
