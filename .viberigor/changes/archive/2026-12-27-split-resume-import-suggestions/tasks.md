# Tasks

## 1. 后端：用途、主抽取精简与建议任务（CP1）

- [x] 1.1 新增 `resume_import_suggestions` 用途配置
  - Files: `backend/app/services/llm_purposes.py`, `backend/tests/test_llm_purposes.py`
  - Steps: 先改测试：`ALL` 列表加 `resume_import_suggestions`，断言默认 `("instructor", 600, 3, 0.2)` 且 `resume_import` 仍为 `(240, 3, 0.2)`、环境变量覆盖 `LLM_PURPOSE_RESUME_IMPORT_SUGGESTIONS_*` 生效；运行确认失败；再在 `_DEFAULTS` 新增该用途
  - Verify: `pytest -q tests/test_llm_purposes.py` 通过

- [x] 1.2 拆分主抽取与建议提示词
  - Files: `backend/app/modules/resume_import/prompts.py`, `backend/tests/test_resume_import_extract.py`
  - Steps: 先写失败测试断言主提示不含现有点/建议输出且 `build_messages(text)` 用户消息仅 `{"text": ...}`；建议提示只输出 `suggested_updates` 且 JSON 样例含 `point_id`/`new_line`/`new_tags`/`new_metric`，原文与点字段伪造边界标记被清洗；再实现 `_SUGGESTIONS_SYSTEM`/`build_suggestion_messages(text, existing_points)` 并移除主提示中的建议指令
  - Verify: `pytest -q tests/test_resume_import_extract.py` 提示词相关用例通过

- [x] 1.3 主抽取精简与建议分析服务函数
  - Files: `backend/app/models/resume_import.py`, `backend/app/modules/resume_import/matching.py`, `backend/app/modules/resume_import/service.py`, `backend/tests/test_resume_import_extract.py`, `backend/tests/test_resume_import_flow.py`
  - Steps: `LLMResumeImport` 只保留 `projects`/`profile`（extra ignore），新增宽松容器 `LLMResumeImportSuggestions`（`suggested_updates: List[Any]`，None 归一空列表）；`matching` 提取共享的可建议点谓词供资格校验与 payload 构建复用；`extract_experience` 不再构造 `existing_points`、只调用一次 `build_messages(text)` + `resume_import`，固定返回 `suggested_updates=[]`，保留档案候选与去重标注；新增 `analyze_suggested_updates(user_id, text)`：读最新快照、只筛可建议点送精简 payload（`point_id`/`line`/`tags`/`metric`），无可建议点直接返回 `[]` 不调模型，调用 `resume_import_suggestions` 后按返回时最新快照逐条 `eligible_suggested_update` 校验并构造 `SuggestedUpdate`；同步更新现有主抽取断言
  - Verify: `pytest -q tests/test_resume_import_extract.py tests/test_resume_import_flow.py` 通过

- [x] 1.4 任务管理器 `SuggestionTaskManager`
  - Files: `backend/app/modules/resume_import/suggestion_tasks.py`, `backend/tests/test_resume_import_suggestion_tasks.py`
  - Steps: 先写单元测试（可注入 `runner`/`clock`/`ttl_seconds`）覆盖：状态 `pending→running→succeeded/failed`、终态不可变、`GatewayError` 分类映射与未知异常 `upstream_error`、结果校验后写回、日志/记录不含原文或上游错误、终态 TTL 过期清理返回不存在、`shutdown()` cancel→gather→清空、取消任务删除记录不悬挂、按 `user_id` 隔离；再实现模块单例 manager、`create`/`get`/`shutdown`/`clear`、`secrets` task id、`asyncio.create_task` 与 done callback 移除 handle
  - Verify: `pytest -q tests/test_resume_import_suggestion_tasks.py` 通过

- [x] 1.5 任务路由与 lifespan 收尾
  - Files: `backend/app/routes/resume_import.py`, `backend/app/main.py`, `backend/tests/conftest.py`, `backend/tests/test_resume_import_suggestion_tasks.py`
  - Steps: 新增 `POST /api/import/{user_id}/suggestion-tasks`（`ImportExtractRequest`，复用 `_ImportRoute` 文本校验，成功 202）与 `GET /api/import/{user_id}/suggestion-tasks/{task_id}`（200，`response_model_exclude_unset=True`，本人不存在/过期统一 404 `SUGGESTION_TASK_NOT_FOUND`）；`main.py` lifespan 启动清空、`yield` 后 `await shutdown()`；`conftest.py` 加 autouse fixture 重置单例；集成测试用 `with TestClient(app) as client:` 覆盖 401/403/404、202→轮询至成功/失败、只读与用量行、模型消息不含原有点/含精简 payload、边界清洗、用途参数生效
  - Verify: `pytest -q tests/test_resume_import_suggestion_tasks.py` 通过

- [x] 1.6 后端回归（CP1 收尾）
  - Files: `backend/tests/`（必要时更新既有断言）
  - Steps: 运行相关测试与后端全量 pytest，确认 `test_resume_import_*`、`test_llm_*` 全通过
  - Verify: `backend/venv/Scripts/python -m pytest -q tests` 通过（已知基线 1 skipped）

## 2. 前端：建议任务状态机与界面（CP2）

- [x] 2.1 类型与 API 客户端
  - Files: `frontend/src/types/index.ts`, `frontend/src/lib/api-client.ts`
  - Steps: 新增 `SuggestionTaskStatus`、`SuggestionFailureReason`、`ImportSuggestionTaskCreated`、`ImportSuggestionTask`；新增 `createImportSuggestionTask(userId, {text})` 与 `getImportSuggestionTask(userId, taskId)`
  - Verify: `npx tsc --noEmit` 退出码 0

- [x] 2.2 共享固定错误文案映射
  - Files: `frontend/src/app/workspace/ai-errors.ts`
  - Steps: 导出固定 reason 文案映射与 422 文案常量，主抽取 `aiErrorMessage` 与建议任务共用；新增建议专用 404/中断与创建失败固定文案；不改展示上游信息的行为
  - Verify: `npx tsc --noEmit` 退出码 0、`npm run lint` 0 错

- [x] 2.3 hook 建议状态机、轮询与陈旧防护
  - Files: `frontend/src/app/workspace/use-resume-import.ts`
  - Steps: 新增 `suggestionStatus`/`suggestionError`/`suggestionStartedAt` 与 refs `runGenerationRef`/`activeTaskIdRef`/`pollTimerRef`/`activeSuggestionTextRef`、`invalidateSuggestionRun()`；`runExtract` 开头失效并重置，主抽取成功校验 generation 后立即写入主结果、记录绑定原文并 `startSuggestionTask(sourceText)`（不等档案基线）；`startSuggestionTask` 每次（含重试）失效取新代、POST 后校验代次、2 秒递归 `setTimeout` 轮询、每个响应/错误校验 generation 与 taskId，成功函数式更新 `suggested_updates` 并清空 `updateConfirms`，404 按中断失败可重试；卸载/userId 切换 cleanup 失效；`doCommit` 200 后在任何其他 await 前失效并把分析中建议标记中断失败，全成功清空/部分失败保留，非 200 不失效
  - Verify: `npx tsc --noEmit` 退出码 0、`npm run lint` 0 错

- [x] 2.4 面板建议区域与保存按钮条件
  - Files: `frontend/src/app/workspace/resume-import-panel.tsx`
  - Steps: 项目区空态只看项目；建议区独立显示分析中计时/成功卡片默认不勾选/空结果文案/`role="alert"` 失败与「重试分析建议」；保存按钮在存在项目行或建议更新时显示，`busy` 不含建议分析；AI 不可用与既有统一输入/附件/档案合并不变
  - Verify: `npx tsc --noEmit`、`npm run lint`、`npm run build` 通过，构建后还原 `frontend/dist`

## 3. 验证、文档与归档

- [x] 3.1 规格一致性、全量回归与静态检查
  - Files: 无（只读核对）
  - Steps: 对照规格 delta、design 与实现逐项核对；后端全量 pytest；前端 `npm run lint`、`npx tsc --noEmit`、`npm run build` 并还原 `frontend/dist`
  - Verify: 全部通过并记录命令与结果

- [x] 3.2 真浏览器 QA（stub LLM + 延迟建议任务）
  - Files: `%TEMP%\opencode\s62-qa\`（临时脚本与截图，不入库）
  - Steps: 覆盖 Availability 不可用路径、统一输入/附件回归、主结果先出现可编辑并可在建议未完成时保存、建议分析计时、建议成功追加默认不勾选并勾选保存、建议失败单独提示并重试成功（只新建建议任务）、重新抽取丢弃旧任务迟到结果、保存后迟到建议被忽略、部分失败中断建议；记录脚本与关键截图
  - Verify: 断言通过、无 pageerror/console 错误、证据写入 `verification.md`

- [x] 3.3 文档与规格同步、独立审查、归档
  - Files: `backend/API.md`, `README.md`, `.viberigor/specs/resume-import/spec.md`, `.viberigor/specs/llm-management/spec.md`, `.viberigor/changes/split-resume-import-suggestions/verification.md`, `knowledge.md`, 归档目录, `.viberigor/state/workflow-state.md`
  - Steps: `backend/API.md` 10.3 节补主抽取空建议、新任务接口与单 worker 约束、用途表补 7 个用途；同步两份正式规格；独立代码审查并处理意见；写 `verification.md`/`knowledge.md`；归档到 `.viberigor/changes/archive/2026-12-27-split-resume-import-suggestions/`；更新执行记录；本地提交（不推送/PR/合并/发布）
  - Verify: `sh tools/check-commit-msg.sh --range c46ee2d..HEAD` 通过；工作区仅剩既有运行时产物
