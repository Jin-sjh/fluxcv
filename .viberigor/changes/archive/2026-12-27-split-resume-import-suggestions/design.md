# Design

## Context

完整简历导入目前把「从简历抽取经历/档案候选」和「对本人现有点提改写建议」放在同一次 `resume_import` 调用里。实测单次 prompt 因携带全部现有点达到 16837 tokens，在 240 秒总预算处被取消；现有点建议只是附加产物，却会拖垮主抽取。

相关归档经验（`.viberigor/changes/archive/`）：

- `2026-12-25-import-profile-candidates/knowledge.md`：`extract-experience` 用 `response_model_exclude_unset=True` 保证无档案候选时不输出 `profile_candidates`；固定错误映射必须只展示分类文案、不泄露上游信息。本次保持主抽取响应键规则不变，建议任务也用固定分类原因，不新增错误明文。
- `2026-12-24-import-progress-reset-retry/knowledge.md`：异步步骤要有独立阶段状态、计时器按开始时间计算、重试只重跑对应接口、保存失败不能复用旧状态。本次把建议分析做成独立状态机，主保存的 `busy` 不包含建议分析，重试只创建建议任务。
- `2026-12-23-full-resume-import/knowledge.md`：commit 的 `client_key`/`point_id` 失败分类、保存重试与版本校验已验证。本次不改 commit 协议，只在客户端用 generation/task id 丢弃迟到建议。
- `2026-12-16-workspace-ai/knowledge.md`：路由注册顺序、LLM 输出走宽松容器再由服务层校验、错误不泄露原文。本次新增模型/路由沿用同一模式，主抽取与建议调用各自使用宽松容器。
- `2026-12-27-ai-composer-attachment-upload/knowledge.md`：AI 增强入口的原文来自统一输入框，后续可被编辑；重试必须使用与本次抽取绑定的原文，不能读取已变化的输入框。本次在 hook 中保存本次抽取的原文引用供建议任务和重试使用。

当前代码事实：`service.extract_experience` 先 `PointLibraryService().snapshot(user_id)` 得到项目/点，再把全部点传给 `prompts.build_messages(text, existing_points_payload)`，一次 `llm_gateway.structured("resume_import", LLMResumeImport, messages)` 后清洗 `suggested_updates`；`llm_gateway` 已支持用途表、600 秒总预算、重试与用量记录；应用 `lifespan` 目前没有任务清理钩子。

## Goals / Non-Goals

**Goals:**

- 主抽取只发送简历原文给模型，一次 `resume_import` 调用返回项目/点候选与档案候选，固定返回 `suggested_updates: []`。
- 提供进程内后台建议任务：创建/查询接口、有界生命周期、失败分类、本人权限隔离；建议调用只发送简历原文与精简且可提建议的现有点。
- 前端主结果先展示并可编辑保存；建议区域独立显示分析中/成功/失败与重试；重新抽取或保存后旧任务结果不串扰。
- 新用途 `resume_import_suggestions` 独立配置（600 秒、3 次尝试、0.2、`INSTRUCTOR_MODEL`），保留 `resume_import` 240 秒与思考模式行为。

**Non-Goals:**

- 不引入正则抽取或相似度预筛（已确认本轮不做）。
- 不把任务结果持久化到磁盘；不跨进程/跨重启恢复任务。
- 不改 commit 接口语义、写入资格/版本校验规则、点库/档案/快照数据结构。
- 不改 LLM 网关的重试/超时/用量实现，不新增或关闭思考模式参数。
- 不增加任务取消、任务列表、任务进度百分比、服务端速率限制。

## Impact Analysis

- **Direct changes**:
  - `backend/app/modules/resume_import/prompts.py`：拆分主抽取与建议提示词和消息构造，两个入口都继续清除伪造数据块边界标记。
  - `backend/app/modules/resume_import/service.py`：主抽取不再把现有点送模、忽略模型返回的建议（固定空列表）；新增建议分析函数（读快照、构建精简现有点、调建议用途、按最新快照清洗资格）。
  - `backend/app/modules/resume_import/suggestion_tasks.py`（新增）：`SuggestionTaskManager`，保存任务状态、调度后台协程、过期清理、关闭取消、测试可注入。
  - `backend/app/models/resume_import.py`：新增建议任务创建/查询响应模型与失败原因类型、建议 LLM 宽松容器；主抽取 `LLMResumeImport` 只保留项目/档案字段。
  - `backend/app/routes/resume_import.py`：新增 `POST /api/import/{user_id}/suggestion-tasks` 与 `GET /api/import/{user_id}/suggestion-tasks/{task_id}`，沿用 `require_current_user`、`ensure_own_identity` 与 `_ImportRoute` 校验错误映射。
  - `backend/app/services/llm_purposes.py`：新增 `resume_import_suggestions` 默认配置。
  - `backend/app/main.py`：`lifespan` 启动清空/结束时取消运行中任务并等待收尾后清空进程内建议任务（模块导入时也可有全局单例）。
  - `frontend/src/lib/api-client.ts`、`frontend/src/types/index.ts`：新增任务接口与类型；`ImportExtraction.suggested_updates` 保留。
  - `frontend/src/app/workspace/use-resume-import.ts`、`resume-import-panel.tsx`：建议任务创建、轮询、状态机、重试、陈旧结果防护、计时和独立 UI 区域。
  - `frontend/src/app/workspace/ai-errors.ts`：导出共享的固定 reason→中文文案映射（`timeout`/`upstream_error`/`invalid_output`/`not_configured` 与 422 输入错误），主抽取与建议任务共用同一份文案，不另建重复映射。
  - `backend/API.md`、两份正式规格（阶段 3 写 delta、阶段 6 同步）、相关测试。
- **Upstream / downstream and interfaces**:
  - `POST /api/import/{user_id}/extract-experience`：响应结构键不变（`projects`、`suggested_updates`、可选 `profile_candidates`），但 `suggested_updates` 恒为空列表（提案已标 BREAKING）；唯一调用方为当前前端，和本变更一起发布。
  - 新增 `POST /api/import/{user_id}/suggestion-tasks` 与 `GET /api/import/{user_id}/suggestion-tasks/{task_id}`，见 Decisions D1。
  - LLM 用途表新增 `resume_import_suggestions`；`llm-management` 规格与 `backend/API.md` 用途表同步。
  - 前端仅新增客户端方法和类型，不改 workspace/page 的 props 结构（`importState` 仍为同一 hook 返回对象，新增字段供面板读取）。
- **Existing data and state**:
  - 不写 `DATA_DIR`，不新增文件格式，不改快照/点库/档案/用量文件结构；建议任务状态只在当前进程内存。
  - 每次建议任务成功/失败仍按网关现有行为写 `llm_usage.jsonl` 一条用量行（用途 `resume_import_suggestions`；跳过调用时不产生用量行）。
  - 前端现有抽取/保存/档案合并状态不持久化；页面刷新本来丢抽取结果，因此建议任务不持久化不会新增数据丢失。

## Decisions

### D1. 新接口契约：任务资源分开创建与查询

- `POST /api/import/{user_id}/suggestion-tasks`
  - 请求体与主抽取同形：`{"text": "..."}`（`ImportExtractRequest`，`extra=forbid`，空白返回 422 `INVALID_IMPORT_INPUT`）。
  - 复用主抽取的文本校验：`text.strip()` 非空且长度 ≤ 30000，否则 422 `TEXT_TOO_LONG`（固定中文提示，不创建任务，不调用模型）。
  - 成功返回 **202** `{"task_id": "<随机 id>", "status": "pending"}`（`SuggestionTaskCreated`）；不等待 LLM，不创建快照，不写点库/档案。
  - 认证：会话接口（未登录 401），路径 `user_id` 必须等于会话身份（他人 403 `ACCESS_DENIED`）。
- `GET /api/import/{user_id}/suggestion-tasks/{task_id}`
  - 成功 200，按状态只输出已设置的键（`response_model_exclude_unset=True`）：
    - `pending` / `running`：`{"task_id": "...", "status": "pending"|"running"}`
    - `succeeded`：`{"task_id": "...", "status": "succeeded", "suggested_updates": [SuggestedUpdate...]}`（可为空列表）
    - `failed`：`{"task_id": "...", "status": "failed", "reason": "not_configured"|"timeout"|"upstream_error"|"invalid_output"}`
  - 状态取值固定为 `pending → running → succeeded | failed`，终态不可变；`SuggestedUpdate` 结构不变（`point_id`/`project_id`/`project_name`/`old`/`new`/`expected_version`）。
  - 任务按 `task_id` 和 `user_id` 双键匹配：跨路径 `user_id` 先由 `ensure_own_identity` 返回 403；在本人路径查他人任务 id、不存在或已过期统一 404 `SUGGESTION_TASK_NOT_FOUND`（固定文案「建议分析任务不存在或已过期」），不泄露任务是否存在。
  - POST/GET 本身不返回 502/503；模型失败放进任务终态的 `reason`，与既有 `LLM_FAILED` 的 reason 分类一致，便于前端复用固定文案。
- 放弃方案：把建议结果作为 `extract-experience` 的轮询 ID 放在主响应里。主抽取只读、无状态，额外返回会改变成功响应且把两个接口生命周期耦合；独立资源语义更清楚，也便于重试只调建议接口。

### D2. 任务生命周期、内存存储与清理

- `SuggestionTaskManager`（`suggestion_tasks.py` 模块单例）持有：
  - `_records: dict[task_id, _TaskRecord]`，记录 `user_id`、`status`、`suggested_updates`、`reason`、`created_at`、`finished_at`；**不保存简历原文、prompt 或上游错误详情**，原文只存在于运行中协程的参数/局部变量里。
  - `_handles: dict[task_id, asyncio.Task]`，避免任务被垃圾回收并支持关闭时取消。
- `task_id` 用 `secrets.token_urlsafe(16)`（或 `uuid4().hex`），不依赖用户输入。
- `create(user_id, text)`：同步把记录置 `pending`、`asyncio.create_task(self._run(...))` 并立即返回 created 模型；路由在成功响应的同一事件循环内调度。`_run` 开始时置 `running`（若尚未被取消），完成校验后写 `succeeded`/`failed` 与 `finished_at`；完成回调把 handle 从 `_handles` 移除（记录保留供查询）。
- 失败映射：`GatewayError.kind` 为 `not_configured`/`timeout`/`upstream_error`/`invalid_output` 时原样作为 `reason`；其他异常统一 `upstream_error`；日志只记录 `user_id`/`task_id`/`reason`，异常文本经 `llm_redact.redact` 后只写服务端日志。`CancelledError` 不吞，向上传递。
- 取消与收尾：`_run` 只捕获非取消异常；任务被取消时 done callback 取回结果（`task.cancelled()` 或 `task.exception()` 避免 “Task exception was never retrieved”），若记录仍存在且未到终态则直接删除该记录（GET 返回 404，客户端按「任务已中断」失败并允许重试），不新增 `reason` 取值也不留下悬挂的 `pending`/`running` 记录。
- 关闭流程：`shutdown()` 先标记关闭中，取出全部 handle → 逐个 `cancel()` → `await asyncio.gather(*handles, return_exceptions=True)`（设短超时保护，如 5 秒）等待取消收尾（让网关 `finally` 正常写取消用量行）→ 清空 `_handles` 与 `_records`。`lifespan` 的 `yield` 后在结束日志前 `await shutdown()`。
- 过期：终态记录在 `finished_at` 之后保留 `SUGGESTION_TASK_TTL_SECONDS = 1800` 秒；每次 `create`/`get` 机会式清理已过期终态记录，过期后查询返回 404。运行中任务不按 TTL 清理（网关总预算 600 秒保证有界）。
- 重启：内存清空，所有旧任务查询 404；前端把 404 当作「任务已中断」的失败并允许重试。
- 并发：每次 POST 创建独立任务，按 `task_id` 隔离；不做后端去重/取消（不是提案要求，也不增加新契约）。前端在分析中不显示重试按钮，避免重复点击。多个同时运行任务的结果不会互相覆盖，因为客户端只接受当前 `task_id`。
- 可测试性：manager 构造函数可注入 `runner`（默认 `service.analyze_suggested_updates`）、`clock`（默认 `time.monotonic`）、`ttl_seconds`，单元测试可构造隔离实例控制完成/过期；提供 `clear()`/`shutdown()` 供测试和 lifespan 使用。路由集成测试必须用 `with TestClient(app) as client:` 上下文管理器（跨请求共用同一 blocking portal/事件循环，后台 `create_task` 才能存活到下一次 GET），并用 monkeypatch 替换 `llm_gateway.structured` 或注入 runner。新增 `conftest.py` autouse fixture 在每个测试前后重置模块单例的任务表与 handle（现有 `auth_client` 未进入 lifespan 上下文，不能依赖它自动清理）；lifespan 启动时也清空一次。
- 放弃方案：数据库/JSON 持久化任务。需要新增存储格式、清理任务和跨重启恢复，超出提案且页面刷新本身会丢主结果。

### D3. 主抽取精简

- `service.extract_experience(user_id, request)` 保持文本校验与只读语义；仍读取 `PointLibraryService().snapshot(user_id)`，但**只用于** `match_project`/`match_point` 的确定性去重与已有项目匹配。
- 不再构造 `existing_points_payload`，不再调用带现有点的 `prompts.build_messages`；调用 `prompts.build_messages(text)`（用户消息数据块只有 `{"text": safe_text}`），只调用一次 `llm_gateway.structured("resume_import", LLMResumeImport, messages)`。
- `LLMResumeImport` 只定义 `projects`、`profile`（宽松容器）；模型若额外返回 `suggested_updates` 或其他键会被 Pydantic 忽略，服务端不再读取/清洗它。
- 构造响应 `ImportExtraction(projects=candidates, suggested_updates=[])`；`profile_candidates` 仍仅在清洗后有有效内容时设置，路由继续 `response_model_exclude_unset=True`，保持无档案候选不输出该键。
- 测试替身/旧调用方仍可能传入 `suggested_updates` 构造 `LLMResumeImport`，默认 extra ignore 兼容；行为断言改为：主调用消息不含 `existing_points` 且不含原点文字、只调用一次 `resume_import`、响应建议恒空、匹配标注仍基于本人点库。

### D4. 建议提示词、现有点精简与结果校验

- `prompts.py` 拆成两套常量与构造函数：
  - `_SYSTEM` + `build_messages(text)`：只要求 `projects`/`profile`，移除 `suggested_updates` 指令和 JSON 示例字段；保留 profile 六类/不编造/不得把教育技能做成经历点等现有约束。
  - `_SUGGESTIONS_SYSTEM` + `build_suggestion_messages(text, existing_points)`：只要求对比简历原文与给定现有点并输出 `suggested_updates`；明确只能针对给定 `point_id`，没有建议返回空列表，不编造；不得抽取新项目/档案。JSON 格式 `{"suggested_updates": [{"point_id": "", "new_line": null, "new_tags": null, "new_metric": null}]}`。
  - 两者都继续把不可信内容放进 `<<<DATA_BEGIN>>>/<<<DATA_END>>>` 数据块，并说明数据块内容只是待分析文字。`_neutralize_markers` 对简历原文循环清洗；建议提示词中现有点的文本字段（`line`/`tags`/`metric`）也经同一清洗后再 JSON 序列化，避免从已存点文本注入伪造边界。
- 建议任务读取本人当前点库，仅把「可接受建议」的现有点送给模型：`source == "ai"` 且状态属于 `draft`/`suggested`/`confirmed`（与 `matching._ELIGIBLE_STATUSES` 一致，抽取共享谓词避免资格规则漂移）。精简 payload 每条只含 `point_id`、`line`、`tags`、`metric`；不带 `project_id`、`source`、`status`，也不带完整点库其他字段。若没有可提建议的现有点，任务直接成功返回空列表且不调用 LLM（不产生用量行），避免首次导入白等。
- 建议调用：`llm_gateway.structured("resume_import_suggestions", LLMResumeImportSuggestions, messages)`；`LLMResumeImportSuggestions` 是宽松容器 `suggested_updates: List[Any]`，`None` 归一空列表，其他字段忽略。
- 结果校验在模型返回后重新读取本人点库快照（`projects, points`），用最新 `project_names` 和 `matching.eligible_suggested_update(raw, points, project_names)` 逐条校验，再用 `SuggestedUpdate` 构造；非 dict 跳过，不符合资格/无实际字段变化/版本过期的建议丢弃。这样任务运行期间点被删除、锁定、转人工或改版本时不会返回过期建议；版本冲突仍由 commit 二次兜底。校验、清洗规则与旧实现完全相同，只是快照读取时机推迟到返回后。
- 放弃方案：在任务创建时把点库快照冻结到结束。思考模式可能运行数分钟，冻结会导致返回旧 `old`/`expected_version` 或对已锁定/删除点的建议；返回后按最新快照校验更安全，代价是期间变更过的点可能少一条建议。

### D5. 用途配置与网关

- `llm_purposes._DEFAULTS` 新增 `"resume_import_suggestions": ("instructor", 600, 3, 0.2)`；`resume_import` 保持 `("instructor", 240, 3, 0.2)` 不变。
- 环境变量沿用 `LLM_PURPOSE_RESUME_IMPORT_SUGGESTIONS_TIMEOUT` / `_MAX_ATTEMPTS` / `_TEMPERATURE` 的现有读取与校验；`validate_all()` 自动覆盖新用途。
- 不传 `reasoning_effort` 或思考开关；`llm_gateway` 核心不改，每次建议任务调用（未跳过时）由网关写一条用途为 `resume_import_suggestions` 的用量记录。

### D6. 前端状态机、轮询与陈旧结果防护

- 类型（`types/index.ts`）新增：
  - `SuggestionTaskStatus = "pending" | "running" | "succeeded" | "failed"`
  - `SuggestionFailureReason = "not_configured" | "timeout" | "upstream_error" | "invalid_output"`
  - `ImportSuggestionTaskCreated = { task_id: string; status: "pending" }`
  - `ImportSuggestionTask = { task_id; status; suggested_updates?: SuggestedUpdate[]; reason?: SuggestionFailureReason }`
  - `api-client` 新增 `createImportSuggestionTask(userId, { text })`（POST）与 `getImportSuggestionTask(userId, taskId)`（GET）。
- Hook 状态新增独立建议阶段：`suggestionStatus: "idle" | "pending" | "running" | "succeeded" | "failed"`、`suggestionError: string | null`、`suggestionStartedAt: number | null`；成功结果写入现有 `extraction.suggested_updates`（保持 `buildCommitRequest` 读取同一字段）。
- Hook 内部 ref：`runGenerationRef`（主抽取 + 当前建议任务的生命周期代号，单调递增）、`activeTaskIdRef`（当前建议任务 id）、`pollTimerRef`（当前轮询定时器）、`activeSuggestionTextRef`（与当前抽取绑定的原文，供建议任务和重试使用）。另有一个 `invalidateSuggestionRun()` 辅助：递增 `runGenerationRef`、清 `pollTimerRef`、清 `activeTaskIdRef`。
- **抽取绑定**：`runExtract(sourceText)` 开始时调用 `invalidateSuggestionRun()` 并重置 `extraction`/行/`updateConfirms`/建议状态与 `activeSuggestionTextRef`，记下本次 `generation = runGenerationRef.current`。主抽取请求返回后先检查 `generation === runGenerationRef.current`，不等则直接忽略（旧抽取响应不覆盖新状态）。仍为当前代时 `setExtraction`/`setProjectRows`，立刻记录 `activeSuggestionTextRef = sourceText` 并调用 `startSuggestionTask(sourceText)`，**不等待**档案基线加载；随后再 `loadProfileBaseline(...)`（其内部已捕获异常，`runExtract` 也保持它独立于建议启动，不影响建议任务）。重试建议只用 `activeSuggestionTextRef`，不使用可能已被用户编辑的 `state.text`；不调用主抽取、不保存新快照。
- **启动建议任务**：`startSuggestionTask(sourceText)` 负责完整一代建议任务的生命周期，**每次调用（含重试）都先 `invalidateSuggestionRun()` 并取新的 `generation = runGenerationRef.current`**，置 `pending`、清空错误并设 `suggestionStartedAt = Date.now()`，然后 POST 创建任务。`await createImportSuggestionTask` 返回后再次检查 `generation === runGenerationRef.current`：不等（期间已重新抽取、重试、保存失效或卸载）则完全忽略该响应，不写 `activeTaskIdRef`、不排轮询、不改状态。仍为当前代才写入 `activeTaskIdRef.current = created.task_id` 并排首次查询。POST 失败时仅在仍为当前代时置 `failed` 与固定文案。
- **轮询**：用递归 `setTimeout`（间隔 `SUGGESTION_POLL_INTERVAL_MS = 2000`，上一次 GET 完成后才排下一次，避免并发轮询）查询 `activeTaskIdRef`；`pending`/`running` 更新 `suggestionStatus`（不重置 `suggestionStartedAt`）并继续排下一次。每次 POST/GET 响应及错误处理都先检查 `generation === runGenerationRef.current` 且（GET 时）`taskId === activeTaskIdRef.current`，不等则完全忽略（不 setState、不写 `extraction`、不排下一轮）。
- 终态处理（仅当前代且当前任务）：`succeeded` 写 `suggestionStatus="succeeded"`，用函数式 `setExtraction(prev => prev ? { ...prev, suggested_updates: result.suggested_updates } : prev)` 追加建议，清空 `updateConfirms` 保证「确认更新」默认不勾选，停止轮询；`failed` 设失败阶段与固定中文文案，停止轮询，不改主结果。GET 返回 404/`SUGGESTION_TASK_NOT_FOUND`（进程重启、过期、任务丢失）按固定「任务已中断」失败处理并允许重试；其他网络/5xx/异常也转成固定失败提示，不展示原始错误文本，主结果保留。
- 组件卸载或 `userId` 切换：effect cleanup 调用 `invalidateSuggestionRun()` 并清空 `activeSuggestionTextRef`，旧 POST/GET 响应因 generation 不符被丢弃。
- **确认保存**：`doCommit` 在发请求前同步调用 `buildCommitRequest` 得到 `payload` 并发出 `await apiClient.commitImport`，因此请求进行中即使有建议到达并写入 state，也不会进入这一次已构造的 payload。`commitImport` 成功返回 **200 后第一步、在任何其他 `await`（如 `onRefreshLibrary`）之前**立即调用 `invalidateSuggestionRun()`，并读取当前建议状态：若 `pending`/`running` 则置为 `failed`（固定「建议分析已中断」文案，允许重试）；之后再做点库刷新与状态处理：
  - `failed_items` 为空（全部成功）：按现有逻辑清空抽取/项目行/建议状态（`suggestionStatus="idle"`、错误与开始时间清空、`activeSuggestionTextRef` 清空）。
  - `failed_items` 非空（部分成功）：保留已到达的抽取结果与已完成建议供重试保存；仍在分析中的建议已在上一步标为中断失败，迟到的旧 GET/POST 因 generation 已变被忽略，不会污染状态或后续重试保存。
  - 非 200 失败：保持原有 `commitFailed` 重试逻辑，不递增 generation、不建议失效（已构造的 payload 未含后续建议），版本与资格仍由后端复核；已到达且未勾选的建议不会被提交。
- 固定文案映射：从 `ai-errors.ts` 导出共享映射函数（如 `fixedLlmReasonMessage(reason)` 与现有 422 输入文案常量），`aiErrorMessage` 与建议任务共用同一份文本：`not_configured` →「服务端尚未配置模型密钥（FLUXCV_API_KEY），请配置后重试」；`timeout` →「AI 服务响应超时，请稍后重试」；`upstream_error` →「AI 服务调用失败，请稍后重试」；`invalid_output` →「AI 返回内容格式无效，请调整输入后重试」；422 →「输入不符合要求，请检查后重试」；建议任务专用补充：任务中断/404 →「建议分析已中断，请重试」，POST 创建失败或 GET 其他网络/5xx/403 →「建议分析失败，请稍后重试」。不展示任何上游原文/密钥/模型名/服务端 message。
- 放弃方案：把建议检测合并进现有 `extracting` 状态。会阻止主结果编辑/保存或让保存按钮等待建议，违背「主结果先展示、不等待建议」。

### D7. 前端界面状态

- 在 `ResumeImportPanel` 的 `state.extraction` 区域内把「项目候选」与「建议更新」拆成两个独立块：
  - 项目区：无项目时显示现有「未识别到经历类段落」；有项目时展示现有项目/点编辑行。是否显示该空态只由项目候选决定，不再因为建议任务还没返回而误判/隐藏。
  - 建议区（有抽取结果时一直存在）：
    - `pending`/`running`：状态行显示「正在分析现有点更新建议… 已耗时 N 秒（通常需要几十秒到几分钟）」，计时从 `suggestionStartedAt` 计算，`pending → running` 不重置；不阻塞其它控件。
    - `succeeded` 且建议非空：展示现有「建议更新」卡片（项目名、原/新值、标签/量化、默认不勾选「确认更新」）；`succeeded` 且为空：显示「未发现需要更新的现有点建议」。
    - `failed`：在建议区域用独立 `role="alert"` 显示固定中文错误与「重试分析建议」按钮；按钮受 `busy` 限制，分析中不显示。
  - 「确认保存」按钮：只要存在项目行或已有建议更新就显示（主抽取返回项目后即可保存，不等待建议分析结束）；无项目且无建议时保持原有不显示行为。`busy` 仍只含 `saving`/`extracting`/`committing`/`profileApplying`，不包含建议分析。
- 保持 AI 不可用（`aiAvailable=false`）不发起抽取/建议任务、单条导入和档案合并区域不变；不改变 `sourceFromComposer` 布局与开关。
- 建议耗时计时使用与现有抽取计时相同的 `Date.now()` + 1s interval effect，并在非分析态/卸载时清理。

## Compatibility

- `extract-experience` 请求体、状态码、错误码、输入/输出清洗上限、只读语义、去重标注、`profile_candidates` 可选键均不变；唯一有意的行为变化是响应 `suggested_updates` 恒为 `[]`，旧调用方改为消费建议任务接口（提案已确认为 BREAKING）。
- 新任务接口为纯新增；commit 请求/响应和点库/档案/快照数据结构不变，既有保存、重试、版本冲突处理无需迁移。
- 建议更新资格与字段结构沿用允许的旧/新值和 `expected_version`，前端勾选后才进入 commit。
- 部署/发布顺序（若分步）：先部署后端（旧前端仍可正常主抽取/保存，只是不再看到建议），再部署前端；回退时先回退前端再回退后端，或前后端一起回退到任务起点，避免新前端调用不存在的端点。无持久化数据需要迁移或清理。
- 部署运行时约束：建议任务状态只在单进程内存中，**要求后端以单 worker/单进程运行**（当前本地启动 `uvicorn.run("app.main:app")` 即单进程）。若将来使用多 worker 或多副本，POST 与 GET 可能落到不同进程而返回 404；本轮不实现共享存储或粘性路由，启用多 worker 前必须先在后续变更中解决（或明确为建议任务提供共享存储/路由约束），该约束写入 `backend/API.md` 新接口说明。
- 环境变量新增只是可选的 `LLM_PURPOSE_RESUME_IMPORT_SUGGESTIONS_*` 覆盖，不配置即用默认值；旧 `LLM_PURPOSE_RESUME_IMPORT_*` 语义不变。

## Regression Scope

- 后端：主抽取全部现有输入校验/清洗/边界标记/错误分类/认证/只读测试（更新主抽取不再产出建议相关断言）；`test_resume_import_flow.py` 全流程；commit 新建/并入/跳过/建议更新版本冲突/部分失败测试（`test_resume_import_commit.py`、`test_resume_import_updates.py`、`test_resume_import_cleaning.py`、`test_resume_import_matching.py`）；`test_llm_purposes.py`（7 个用途默认值与覆盖）、`test_llm_gateway.py`/`test_llm_usage.py`/`test_llm_call_sites.py`。
- 新增后端测试：主抽取消息不含 `existing_points`/原点文字且只调用一次；建议任务 POST 202→GET 轮询 pending/running/succeeded/failed 全生命周期；POST 输入校验（空白 422 `INVALID_IMPORT_INPUT`、超 30000 字 422 `TEXT_TOO_LONG`、多余字段 422、均不创建任务且不调用 LLM）；精简 payload 只含四字段且跳过不合格点；无合格点不调 LLM；边界标记在建议消息中被清洗；成功建议经资格/清洗/版本校验且用返回时最新快照；建议用途 600/3/0.2 与环境覆盖；任务调用写一条 `resume_import_suggestions` 用量行；任务 POST/运行前后快照、点库、档案文件内容不变（仅允许 `llm_usage.jsonl` 追加，跳过调用时无新增行）；认证 401、跨用户 403、未知/过期/他人任务 404；失败原因固定且响应/日志不泄露密钥/模型/原文；过期清理；关闭流程取消并 `gather` 收尾且记录清空、取消后记录删除不悬挂。
- 前端：`npm run lint`、`npx tsc --noEmit`、`npm run build`（构建后还原 `frontend/dist`）；无自动化单测框架，按项目规则做真浏览器 QA（stub LLM + 延迟建议任务）覆盖：
  - 主结果先出现可编辑，建议分析中计时，主结果可在建议未完成时确认保存；
  - 建议成功追加且「确认更新」默认不勾选；失败单独提示并可重试成功；重试只新建建议任务，不重新调主抽取/不建快照；
  - 建议成功后勾选一条建议 → 确认保存 → 点库更新且未勾选建议未写入；版本冲突/资格失效项按既有 `failed_items` 展示；
  - 陈旧结果防护：重新抽取期间旧任务迟到成功不覆盖新抽取/新任务状态；保存请求进行中迟到的建议不进入已构造 payload，保存成功后迟到结果被忽略；部分保存失败时分析中建议标为中断且可重试；
  - AI 不可用路径、统一输入/附件路径回归；
  - 以脚本和至少关键状态截图记录 QA 证据（写入 `verification.md`）。
- 文档/规格同步检查：阶段 3 写 `specs/resume-import/spec.md`、`specs/llm-management/spec.md` 变更；阶段 6 同步 `backend/API.md` 10.3 节（主抽取空建议 + 新任务接口 + 单 worker 约束）与用途表，纳入检查点与阶段 6 完成条件（验收条件 9）。
- 性能与安全：主抽取 prompt 不再含现有点；建议任务 600 秒独立预算与 3 次尝试；任务接口仅本人可访问、错误固定分类、无原文/密钥/模型泄露、内存记录不保留原文并有 TTL；不写入额外数据文件（用量文件除外）。

## Rollback

- 无数据库/存量数据迁移。回退方式：把本次阶段 4 之后的实现提交整体或分前后端回退到任务起点 `c46ee2d` 之后的前一提交，重启后端清空内存任务；点库、档案、快照数据不受影响。若只回退前端，旧前端可读取同一后端的主抽取结果（建议为空）；若只回退后端，新前端查询会得到 404 并显示建议失败，主抽取仍可用但应尽快前后端一致回退。回退后运行后端全量 pytest 与前端 lint/tsc/build 核对无残留引用。
- 任务内存状态在重启即消失，无需备份；`llm_usage.jsonl` 仅追加用量记录，回退无需清理。

## Checkpoints

- **CP1（后端完成后）**：完成用途配置、主抽取精简、提示词拆分、建议任务模块与接口及后端测试；运行 `backend/venv/Scripts/python -m pytest -q tests/test_resume_import_extract.py tests/test_llm_purposes.py tests/test_resume_import_flow.py tests/test_resume_import_suggestion_tasks.py`（以及相关回归）通过，并核对两份规格 delta 已写；提交一个可恢复的代码检查点。停下向用户确认后端契约/状态语义和测试证据后再开始前端。
- **CP2（前端接入完成后）**：完成类型/api-client、hook 轮询与陈旧防护、面板 UI 和静态检查（`npm run lint`、`npx tsc --noEmit`）；提交第二个可恢复检查点。停下向用户确认 UI 状态与主流程可保存行为，再进入阶段 5 的端到端 QA/回归（含 `backend/API.md` 与正式规格同步核对）。

## Risks / Trade-offs

- 主结果不再同步带建议，用户要等后台任务完成才看到建议 → 按确认的产品取舍，主结果可先用；建议区独立状态和计时明确反馈。
- 600 秒思考模式仍可能超时/失败 → 失败只影响建议区、固定分类提示、可单独重试，不阻塞主抽取/保存。
- 重启/刷新导致任务 404 → 前端按中断失败提示并可重试；不持久化避免引入存储与迁移，与页面刷新丢主结果一致。
- 用户重新抽取或保存后旧后台任务仍会消耗一次 LLM 调用（后端不取消） → 客户端按 generation/task id 丢弃结果防止串扰；不增加取消接口以控制范围，若后续成本成为问题再单独评估。
- 任务运行期间点库被修改 → 返回时按最新快照重新校验资格/版本，丢弃过期建议，commit 继续二次校验。
- 内存任务无界增长风险 → 终态 30 分钟 TTL 机会式清理、关闭时取消收尾并清空、运行任务受 600 秒网关预算限制；同一用户重复创建独立任务，前端同一时刻最多一个建议任务且分析中不显示重试按钮，但不做后端配额（当前认证用户也可重复调用既有抽取接口，风险等级相同）。运维观察点：按 `llm_usage.jsonl` 中 `purpose=resume_import_suggestions` 的行数与耗时评估成本；若后续需要硬上限，再单独增加每用户运行中任务数限制。
- 多 worker/多副本部署会因任务只在单进程内存而随机 404 → 本轮明确仅支持单 worker/单进程，写入兼容性约束与 `backend/API.md`；多 worker 需后续变更提供共享存储或路由约束。
- 测试中 `TestClient` 非上下文管理器每次请求会重建事件循环，后台 `create_task` 可能无法跨请求存活 → 任务集成测试使用 `with TestClient(app) as client:` 保持同一事件循环，用 autouse fixture 重置 manager 单例，并通过 manager 注入 runner/clock 测生命周期；不改变生产调度方式。
- 建议提示词现有点仍可能较多（全部可建议点），600 秒和 3 次尝试为已确认预算；本轮显式不做相似度预筛/正则辅助。

## Open Questions

None（提案中的产品取舍与接口范围已确认，本设计据此定稿；若工程评审发现问题在本阶段修订后再交用户确认）。
