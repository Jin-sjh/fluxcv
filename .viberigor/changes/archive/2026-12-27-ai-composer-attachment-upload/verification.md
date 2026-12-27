# 验证记录：ai-composer-attachment-upload

任务起点提交：`2ca0a30`（阶段 4 实现之前）

## 任务验证

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 `ResumeImportPanel` 受控模式、双模式常驻、AI 入口隐藏文件选择 | `npx tsc --noEmit`、`npm run lint`、隔离 QA S2/S4 | 0 错误；QA 通过 | `mode?` 受控、未传用 `localMode`；两块 `hidden` 常驻保留单条原文/预览；`sourceFromComposer` 不渲染隐藏 file input 与「选择文件」；信息库入口保持原样 |
| 2.1 完整导入占位文案补附件提示 | `node --experimental-strip-types src/app/workspace/ai-composer.test.ts`（在 `frontend/`） | 5 passed | 新增 `/附件/` 断言；占位文案为「粘贴简历原文（最多 100000 字）或点击回形针添加附件…」 |
| 2.2 `AiPanel` 添加附件并选文件即提取载入完整导入 | `npx tsc --noEmit`、`npm run lint`、隔离 QA S1–S3/S5 | 0 错误；QA 通过 | 回形针按钮、`accept=".md,.txt,.pdf,.docx"`、读取中禁用并显示「读取中…」、成功写入 `importState.text/filename/title` + 切完整模式 + 进入 import + 两条对话消息、不隐式保存/抽取；失败提示在输入框下方且不改状态 |
| 3.1 隔离浏览器走查 + 静态/纯函数/构建 | 见「QA」「回归验证」 | 54 checks passed, 0 failed；纯函数 39 passed；build 退出码 0；`frontend/dist` 0 改动 | 0 非预期 pageerror/console error |
| 3.2 规格同步、验证记录、审查、归档 | 见「规格一致性」「交付」 | 完成 | 本记录所在提交 |

## 规格一致性

对照规格 delta（`specs/workspace-ai/spec.md`、`specs/resume-import/spec.md`）、`tasks.md` 与实现逐条核对：

| 需求 | 实现位置 | 测试/走查 | 结论 |
|---|---|---|---|
| MODIFIED `workspace-ai` 统一输入上下文路由与只读处理区：统一输入框「添加附件」+ 选文件即提取 + 成功后写入共享 `importState`/切完整导入/追加消息/不隐式保存抽取 + 读取中禁用 + 失败不改状态只在输入框下方报错 | `ai-panel.tsx`（`attachmentInputRef`/`attachmentBusy`/`attachmentError`/`handleAttachmentFile`）；复用 `validateImportFile`、`defaultTitleFromFilename`、`apiClient.extractImportFile`、`errorMessage` | QA S1（读取中、自动进入、原文/标题/消息、仅提取不保存/抽取）、S2（单条模式/其他面板）、S3（非法扩展名/>5 MB/空文件/后端失败）、S5（发送文本清空附件错误）；`ai-composer.test.ts` | 一致 |
| MODIFIED `workspace-ai`：AI 增强入口完整导入面板 MUST NOT 渲染文件选择按钮或文件输入框；信息库内联导入保持文本域/标题/选择文件 | `resume-import-panel.tsx` `sourceFromComposer` 分支；信息库入口不传 `sourceFromComposer` | QA S1（AI 入口无按钮/file input）、S4（信息库入口有选择文件/文本域/标题 input 且上传可用）；`LibraryPanel` 调用未改 | 一致 |
| MODIFIED `workspace-ai`：完整/单条导入模式切换保留各自面板状态 | `resume-import-panel.tsx` 两块 `hidden` 常驻；`AiPanel` 传 `mode={importMode}` + `onModeChange` | QA S2（单条载入原文 → 选附件切完整 → 切回单条原文仍在） | 一致 |
| MODIFIED `resume-import` 导入入口与共用界面（AI 入口附件来自统一输入框、面板无文件选择；信息库入口不变；切换模式保留状态） | `resume-import-panel.tsx`、`ai-panel.tsx`；共享 `importState` 未改 | QA S1/S2/S4 | 一致 |
| 既有需求：统一输入文本发送/字数上限/意图确认/四面板状态冻结/一级入口滚动冻结/无 AI 隐藏/窄屏 | 本次未改相关逻辑（`submitText`/`applySection`/`page.tsx`/`library-panel.tsx`） | 纯函数 `ai-composer` 5、`ai-intent` 13、`ai-conversation` 11、`gap-prefill` 4、`import-profile-merge` 6；QA S5 文本意图确认/取消、切回保留；旧 `s55-qa` 全量回归 84/84；QA S6 无 AI；S5 窄屏无横向溢出 | 一致（既有需求正文未改） |

问题汇总：

- CRITICAL：无。
- WARNING：无。
- SUGGESTION（保留）：附件错误只在再次选择文件或发送文本时清空，切换功能面板后仍显示在统一输入框下方（符合「输入框下方固定提示」且不阻塞操作）；完整导入已有抽取预览时再选附件会替换 `importState` 原文/标题但保留旧预览，沿用既有 `uploadFile` 语义（`design.md` Risks 已记录）。

结论：实现与规格 delta 一致；两份正式规格已在阶段 6 同步。

## 回归验证

项目无 CI、无前端测试框架；纯函数用 `node --experimental-strip-types`，界面走查用隔离后端（临时数据目录 + stub LLM，端口 18000/19001）+ `next dev -p 3100` + Playwright Chromium headless。

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|
| 静态检查 | `cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint` | 均退出码 0；lint `✔ No ESLint warnings or errors` | 0 | 0 |
| 单元（纯函数） | `node --experimental-strip-types src/app/workspace/{ai-composer,ai-intent,ai-conversation,gap-prefill,import-profile-merge}.test.ts` | 5 + 13 + 11 + 4 + 6 = 39 passed | 0 | 0 |
| 集成/端到端（本次） | `python -X utf8 qa.py`（`s58-qa`，隔离环境） | 54 checks passed, 0 failed | 0 | 0 |
| 集成/端到端（上一任务回归） | `python -X utf8 qa.py`（`s55-qa` 原脚本，同一隔离环境） | 84 checks passed, 0 failed | 0 | 0 |
| 构建 | `cd frontend && npm run build` + `git restore -- frontend/dist` + `git clean -fdq -- frontend/dist` | build 退出码 0（9 页，`/workspace` 77.1 kB / 218 kB）；`git status --short -- frontend/dist` 0 行 | 0 | 0 |
| 性能与安全 | 无新增依赖、无新接口/存储键；上传校验沿用前端 `validateImportFile` 与后端既有错误口径；仅前端改动 | 通过 | 0 | 0 |
| 后端测试 | 未运行（后端零改动，沿用基线 1484 passed、1 skipped） | — | — | — |
| 提交信息 | `D:\Git\bin\sh.exe tools/check-commit-msg.sh --range 2ca0a30..HEAD` | 通过 | 0 | 0 |

## 审查

范围 `2ca0a30..HEAD` 工作区。独立审查子代理未使用，由主执行者按只读审查标准逐文件复核：

| 检查点 | 结论 |
|---|---|
| 选文件后是否可能隐式触发保存/抽取 | `handleAttachmentFile` 只调用 `extractImportFile`，不调用 `saveImportSource`/`extractImportExperience`；QA S1 捕获请求验证 |
| 失败路径是否改动现有状态 | `validateImportFile` 失败与 `catch` 只写 `attachmentError`，不触碰 `importState`、不切面板；QA S3 验证原文/标题/场景/function 不变 |
| 重复选择同一文件 | `onChange` 先 `e.target.value = ""` 再处理；读取中按钮禁用且 handler 有 `attachmentBusy` 守卫 |
| 受控模式兼容信息库入口 | `mode === undefined` 时用 `localMode` 并在 `changeMode` 内更新；`LibraryPanel` 调用签名未变；QA S4 验证信息库入口行为与共享状态 |
| 双模式常驻副作用 | `ImportPanel` 无挂载期请求（代码复核）；QA S2 验证单条原文/预览保留，全流程无额外保存/抽取请求 |
| 附件错误与输入错误共存 | 两个 `role="alert"` 独立显示；`handleAttachmentFile` 与 `submitText` 互相清空对方错误，不覆盖用户已输入文本；QA S5 验证发送文本清空附件错误 |
| 无 AI 场景 | `AiPanel` 沿用既有 force-mount hidden；无可见 AI 入口与可见附件按钮，0 pageerror；QA S6 |
| 规格与实现出入 | 阶段 6 同步后核对正式规格无冲突要求；`domain-model.md`「AI 增强」补附件说明 |

复核后仅做一处小改：`handleAttachmentFile` 开始时 `setInputError(null)`，避免旧输入错误与新附件提示并存（随后 `tsc`/`lint`/纯函数/`build`/两套 QA 均复跑通过）。未发现 CRITICAL/WARNING 残留。

## QA

环境：`qa_backend.py`（临时 `FLUXCV_DATA_DIR`/`DATA_DIR`，stub LLM 19001，真实 FastAPI 18000，`/api/import/.../extract` 注入约 1.2s 延迟以观察读取中状态）+ `next dev -p 3100`（`NEXT_PUBLIC_API_URL=http://127.0.0.1:18000`）+ Playwright Chromium headless。脚本 `C:\Users\ThinkPad\AppData\Local\Temp\opencode\s58-qa\qa.py`（临时，不入库），最后一次运行：

```
54 checks passed, 0 failed
```

覆盖路径：

- S1 首页与附件主路径：存在「添加附件」按钮、隐藏 file input `accept=".md,.txt,.pdf,.docx"`、首页仅 1 个可见 textarea、按钮初始可用；选择合法 `.md` 后读取中按钮禁用并显示「读取中…」；成功后自动进入「完整简历导入」模式与面板、原文载入摘要与文件名、默认标题为文件名去扩展名、完整模式按钮选中、对话出现 `上传简历附件：…` 与系统提示；仅调用 1 次提取接口，未调用保存原文/抽取；AI 入口完整导入面板无「选择文件」按钮与 file input；随后点击「保存原文并抽取经历」成功保存并抽取，预览出现且结果编辑控件保留。
- S2 单条模式与其他面板：返回主窗口 → 切单条经历导入 → 载入原文（无原文本域）→ 选附件后切回完整导入并载入新原文 → 切回单条模式原原文仍保留。
- S3 失败路径：进入 JD 面板后选非法扩展名（报固定中文错误、留在 JD、不发提取请求、按钮恢复可用）；>5 MB（报错且不发请求）；空文件（报错且不发请求）；后端 PDF 解析失败（输入框下方固定中文错误、留在 JD、只发提取请求、按钮恢复、已输入文本保留、未调用保存/抽取、共享导入原文/标题未改、完整导入摘要未被覆盖）。
- S4 信息库入口：AI 入口隐藏面板时信息库展开仍显示「选择文件」按钮、原文文本域（共享已载入原文）、标题输入、文件 input 且位于可见面板；信息库选文件上传成功并写入共享状态。
- S5 回归：切回 AI 保留处理面板；文本发送意图确认仍可用、取消保留输入不切换；发送文本清空此前附件错误；900px 窄屏统一输入框与「添加附件」可见且无横向溢出；0 非预期 pageerror/console.error。
- S6 无 AI：`llm_available=false` 时不显示 AI 入口、无可见附件按钮、0 pageerror。
- 上一任务回归 `s55-qa/qa.py`：84 checks passed, 0 failed（含 JD 匹配/补点、缺口多轮与失败回填、完整/单条导入、草稿审阅、状态冻结、一级入口滚动恢复、深链 `?tab=ai`、无 AI 回退、窄屏）。

### 无障碍

未做独立无障碍专项。针对性检查：「添加附件」按钮保留 `aria-label="添加附件"` 与中文可见文案，隐藏 file input 有 `aria-label="添加简历附件"`；错误提示 `role="alert"`；加载中按钮 `disabled` 并保留文字「读取中…」；图标 `aria-hidden`；模式切换按钮沿用 `aria-pressed`。

## 验收条件

| 验收条件 | 证据 | 结论 |
|---|---|---|
| AC1 统一输入框可见「添加附件」，可选择 `.md`/`.txt`/`.pdf`/`.docx`（accept 一致） | QA S1；900px 窄屏 S5 | 通过 |
| AC2 首页或任一处理面板（含单条模式）选合法附件：读取中状态、自动切完整导入、`importState.text` 与默认标题正确、对话消息与系统提示、不自动保存/抽取 | QA S1（首页）、S2（单条模式） | 通过 |
| AC3 点击「保存原文并抽取经历」可正常保存抽取；其他面板状态保留 | QA S1（保存+抽取+预览编辑控件）、S2（切回单条原文仍在） | 通过 |
| AC4 非法扩展名/>5 MB/空文件/后端失败：不切面板、不改 `importState`、不建快照/不调用保存抽取、输入框下方固定中文错误、按钮恢复 | QA S3 全部 PASS | 通过 |
| AC5 AI 入口完整导入无「选择文件」/file input；信息库内联导入仍保留原文本域、标题输入与「选择文件」且行为不变 | QA S1、S4 | 通过 |
| AC6 既有文本发送、状态冻结、滚动冻结、无 AI 隐藏、信息库导入流程回归；`tsc`/`lint`/`build` 0 错、`frontend/dist` 还原、纯函数通过、走查覆盖 AC1–AC5、规格同步归档 | 见「回归验证」「QA」「交付」；`s55-qa` 84/84 | 通过 |

## 未覆盖的范围

- 真实上游 LLM 返回质量与网络异常：走查使用 stub LLM。
- 真实 PDF/DOCX 文件浏览器上传：QA 使用 `.md`/`.txt` 与后端 422 的伪 `.pdf`；真实解析由后端既有上传测试覆盖，前端复用同一提取接口与校验函数。
- 屏幕阅读器/纯键盘全流程、Chromium 外浏览器、真实移动设备。
- 信息库入口内联导入的完整「选择文件→保存→抽取预览」流程：本次仅验证选择文件上传写入共享状态与界面元素保留，完整链路沿用上一任务回归与既有测试。

## 交付

- 变更说明（面向使用者）：AI 增强左侧统一输入框新增回形针「添加附件」，支持 `.md`/`.txt`/`.pdf`/`.docx`（≤5 MB）简历文件；选中后立即读取原文并自动进入「完整简历导入」，标题默认取文件名，需再点「保存原文并抽取经历」才保存/抽取；读取失败只在输入框下方提示中文错误且不改动已有内容。AI 增强入口的完整导入面板不再显示「选择文件」按钮；信息库内联导入的原文/标题/选择文件保持不变，两入口共享同一份导入内容；切换完整/单条导入模式不再丢失单条导入原文与预览。
- 范围外问题：无新增；既有暂缓项保持不变。
- 推送/PR/合并/发布：未做（需用户当次明确同意）。
- 归档目标：`.viberigor/changes/archive/2026-12-27-ai-composer-attachment-upload/`。
- 提交信息检查：`D:\Git\bin\sh.exe tools/check-commit-msg.sh --range 2ca0a30..HEAD` 通过。
