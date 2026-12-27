# Tasks

## 1. 统一输入纯函数与测试

- [x] 1.1 新增 `ai-composer.ts` 与 `ai-composer.test.ts`
  - Files: `frontend/src/app/workspace/ai-composer.ts`, `frontend/src/app/workspace/ai-composer.test.ts`
  - Steps: 先写失败测试覆盖首页/各功能/缺口回答阶段/完整导入的输入上限与占位文案、目标功能带入上限；再实现 `GapPhase`、`ImportMode`、`composerMaxChars`、`targetMaxChars`、`composerPlaceholder`
  - Verify: `node --experimental-strip-types src/app/workspace/ai-composer.test.ts` 全部通过
  - Depends: 无

## 2. 处理面板去任务输入框

- [x] 2.1 JD 匹配面板移除文本域并支持自动匹配
  - Files: `frontend/src/app/workspace/jd-match-panel.tsx`
  - Steps: 删除 JD `<Textarea>` 与字数统计；`JdPrefill` 增加 `autoMatch?`；prefill 到达时设置 JD、清旧结果，`autoMatch` 为真且非空时用当前场景调用匹配；保留场景选择、「匹配选点」按钮（无 JD 时禁用）、只读 JD 摘要与结果区
  - Verify: `npx tsc --noEmit`、`npm run lint` 0 错误
  - Depends: 1.1

- [x] 2.2 缺口追问面板移除需求/JD/回答输入并分阶段接收
  - Files: `frontend/src/app/workspace/gap-fill-panel.tsx`
  - Steps: 删除需求 `<Input>`、JD `<Textarea>`、回答 `<Textarea>` 与回答状态；新增 `answerSubmit`/`onPhaseChange`/`onAnswerFailed` props；需求与 JD 只读展示；回答阶段提示通过下方统一输入框提交；接口或校验失败时回调 `onAnswerFailed(原回答)`；保留项目选择、获取追问、开始新追问、多轮历史、警告与 proposed 展示
  - Verify: `npx tsc --noEmit`、`npm run lint` 0 错误
  - Depends: 1.1

- [x] 2.3 完整简历导入/单条导入支持外部统一输入
  - Files: `frontend/src/app/workspace/resume-import-panel.tsx`, `frontend/src/app/workspace/import-panel.tsx`
  - Steps: `ResumeImportPanel` 新增 `sourceFromComposer?`、`singlePrefill?`、`onModeChange?`；外部模式下隐藏完整导入原文文本域与标题输入，显示只读原文摘要、文件选择、场景选择与保存按钮，标题默认展示；信息库入口保持原文本域/标题输入；单条导入新增 `externalSource?`/`prefill?`，外部模式下隐藏原文文本域、按 prefill 带入原文并可点击抽取；保留预览编辑/保存/重试逻辑
  - Verify: `npx tsc --noEmit`、`npm run lint` 0 错误
  - Depends: 1.1

## 3. AI 主窗口与一级入口冻结

- [x] 3.1 `ai-panel.tsx` 改为单输入布局与上下文路由
  - Files: `frontend/src/app/workspace/ai-panel.tsx`, `frontend/src/app/workspace/ai-intent-dialog.tsx`
  - Steps: 移除右侧「结果与功能」栏与冲突弹窗/覆盖清空逻辑；两栏布局（左对话+唯一统一输入+chips，右处理区+返回主窗口）；`composerPlaceholder`/`composerMaxChars` 随功能与阶段变化；首页规则意图+确认弹窗+点选保留；功能内发送按 JD 自动匹配、缺口需求/回答、导入完整/单条、草稿转意图路由；记录用户消息与系统消息；面板 props 接线；失败回答回填输入框；删除 `AiSwitchConflictDialog`
  - Verify: `npx tsc --noEmit`、`npm run lint` 0 错误
  - Depends: 2.1, 2.2, 2.3

- [x] 3.2 `page.tsx` 一级入口状态与滚动冻结
  - Files: `frontend/src/app/workspace/page.tsx`
  - Steps: 为模态框滚动容器记录每个一级入口的 `scrollTop`，切换入口与收起/展开时恢复；手动点击入口不强制清滚动（不 bump anchor）；深链 `?tab=profile/entry/select` 与「带入选点/去选择」仍定位到对应区段；保持所有 TabsContent 常驻
  - Verify: `npx tsc --noEmit`、`npm run lint`、`npm run build` 通过后还原 `frontend/dist`
  - Depends: 3.1

## 4. 集成验证与收尾

- [x] 4.1 隔离浏览器走查（Playwright + stub LLM + 临时数据目录）
  - Files: `%TEMP%\opencode\s55-qa\`（临时脚本，不入库）
  - Steps: 覆盖 AC1–AC7：单输入与无右侧重复栏、四面板无任务输入框、首页意图确认/取消/改选/未识别点选/chips、功能内发送路由（JD 自动匹配、缺口需求与多轮回答、失败回填、完整/单条导入带入、字数上限）、切换功能不弹冲突不清空且状态保留、一级入口切换与收起展开保留状态与滚动、既有四个功能流程与无 AI/深链/窄屏、0 pageerror/console error
  - Verify: 走查断言全部通过；纯函数测试通过；`tsc`/`lint`/`build` 0 错且 `frontend/dist` 0 改动
  - Depends: 3.2

- [x] 4.2 规格同步、记录、审查与归档
  - Files: `.viberigor/changes/ai-enhancement-unified-input/verification.md`, `.viberigor/specs/workspace-ai/spec.md`, `.viberigor/specs/resume-import/spec.md`, `.viberigor/specs/resume-library/spec.md`, `.viberigor/artifacts/project/architecture/domain-model.md`
  - Steps: 补写 verification（任务验证/规格一致性/回归/审查/QA/验收证据）；阶段 6 同步三份正式规格并更新术语；阶段 7 写 `knowledge.md`、更新 `baseline.md`、归档需求目录、更新执行记录并提交
  - Verify: `sh tools/check-commit-msg.sh --range <任务起点>..HEAD` 通过；`git status` 无新增未提交源码/规划文件
  - Depends: 4.1
