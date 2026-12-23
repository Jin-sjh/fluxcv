# Tasks

验证命令：
- 后端全量：`cd backend && ./venv/Scripts/python -m pytest -q tests`
- 后端单文件：`cd backend && ./venv/Scripts/python -m pytest -q tests/<文件>`
- 前端类型检查：`cd frontend && npx tsc --noEmit`
- 前端 Lint：`cd frontend && npm run lint`
- 前端构建：`cd frontend && npm run build`，结束后按前端目录规则还原 `frontend/dist`（`git restore --source=HEAD --worktree -- frontend/dist && git clean -fd -- frontend/dist`，运行前如有本地运行时产物先备份）
- 提交信息检查：`sh tools/check-commit-msg.sh --range <范围>`
- 测试使用 `conftest.py` 临时 `DATA_DIR` 与清空后的 LLM Key，不得读写真实 `backend/data/` 或真实 `backend/.env`；浏览器 QA 使用临时 `DATA_DIR`、临时 `FLUXCV_ENV_FILE` 与本地 OpenAI 兼容桩。

## 1. 后端：文件提取与原文保存快照（CP1）

- [x] 1.1 文件解析依赖与文本提取接口
  - Files: `backend/requirements.txt`、`backend/app/models/resume_import.py`（新）、`backend/app/modules/resume_import/__init__.py`（新）、`backend/app/modules/resume_import/text_extraction.py`（新）、`backend/app/exceptions.py`、`backend/app/routes/resume_import.py`（新）、`backend/app/routes/__init__.py`、`backend/tests/test_resume_import_extraction.py`（新）
  - Steps:
    - `requirements.txt` 增加 `pypdf>=7.4.2,<8.0.0` 并在 `backend/venv` 安装，确认可导入；按安装包实际文档核对加密页与 `extract_text` 返回 `None` 的处理。
    - 先写 `test_resume_import_extraction.py` 并确认失败：`.md`/`.txt` 按 `utf-8-sig` 后 `gb18030` 解码；`.pdf` 用 `pypdf` 逐页提取、页间 `\n` 连接；`.docx` 用 `zipfile` + `ElementTree` 按文档顺序拼接段落与表格（`w:tab`→`\t`、`w:br`/`w:cr`→`\n`）；校验矩阵（`UNSUPPORTED_FILE_TYPE` 422 中文含支持类型、超 5 MB 读 `MAX+1` 返回 413 `IMPORT_FILE_TOO_LARGE`、0 字节 422 `EMPTY_FILE`、扩展名与魔数/结构不符与损坏/加密 422 `PARSE_FAILED`、DOCX 条目 >2000 或解压总大小 >50 MB 422 `PARSE_FAILED`、文本编码失败 422 `PARSE_FAILED`、无文本层 422 `NO_TEXT_EXTRACTED` 含扫描件说明）；`filename` 只回去路径 basename；提取不创建快照、不写点库、不调用 LLM、`DATA_DIR` 无新增文件；未登录 401、跨用户 403、静态段 `extract` 正确命中；成功与失败日志只含 `user_id`、文件名 basename、大小与错误类别，不含原文或文件内容。
    - 实现常量与模型 D7（`IMPORT_*` 常量、`ImportTextExtraction`）、`ResumeImportException`、`text_extraction.extract_text`；`POST /api/import/{user_id}/extract`（multipart `file`，`await file.read(MAX+1)` + `run_in_threadpool`）并挂到受保护路由（`dependencies=_session`），全部 `async def` 且 `require_current_user` + `ensure_own_identity`；校验顺序按 design D1；错误为固定中文，不透出解析库异常原文；日志只记 `user_id`、文件名 basename、大小、错误类别。
    - 运行定向与全量 pytest。
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_import_extraction.py`；`cd backend && ./venv/Scripts/python -m pytest -q tests`
  - Depends on: 无

- [ ] 1.2 原文存快照接口与路由级结构校验
  - Files: `backend/app/models/resume_import.py`、`backend/app/modules/resume_import/__init__.py`、`backend/app/modules/resume_import/service.py`（新）、`backend/app/routes/resume_import.py`、`backend/tests/test_resume_import_source.py`（新）
  - Steps:
    - 先写 `test_resume_import_source.py` 并确认失败：`POST /api/import/{user_id}/source` 新建 `draft` 快照且 `markup` 与提交文本逐字一致（保留首尾空白与混合换行，不 trim、不转换行），`GET /api/resumes/{uid}/{id}/source` 与 `GET .../export?format=markup` 逐字返回；标题缺省取传入 title（前端按文件名去扩展名或「导入的简历」）且去空白后 >100 字返回 422 中文不建快照；显式 `scenario` 合法值生效，未传时按档案默认场景，档案无默认且未传返回 400 `SCENARIO_REQUIRED`，非法 `scenario`（及非法结构字段）经路由级转换返回 422 `INVALID_IMPORT_INPUT` 固定中文且不回显输入值；文本空/超 100000 字返回 422 中文；所有失败前后 `DATA_DIR` 文件列表与内容不变；401/403。
    - 实现 `ImportSourceRequest`（`extra="forbid"`，`text`/`title?`/`scenario?`）、service 的保存原文（先完成全部校验，再调用既有 `resume_snapshot.service.create(..., selection=[])` 后同步 `save_source(resume_id, text)`，两步之间无 `await`）与 `POST /api/import/{user_id}/source` 路由；实现路由级 `_ImportRoute`（仿 `routes/config.py` 的 `_ConfigRoute`）把 `RequestValidationError` 转为 422 `INVALID_IMPORT_INPUT` 固定中文映射、不回显任何输入值、不改全局处理器、不影响既有路由；日志只记必要元数据。
    - 本任务不改 `llm_purposes._DEFAULTS`；`resume_import` 用途在 2.2 与 `tests/test_llm_purposes.py` 同一提交引入。
    - 运行定向与全量 pytest，记录结果到 `verification.md`；停下请用户确认 **CP1** 后进入 CP2。
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_import_source.py`；`cd backend && ./venv/Scripts/python -m pytest -q tests`；`git status --short -- backend/data backend/.env` 无改动
  - Depends on: 1.1

## 2. 后端：经历抽取、去重与确认写入（CP2）

- [ ] 2.1 抽取清洗与去重匹配纯函数
  - Files: `backend/app/modules/resume_import/cleaning.py`（新）、`backend/app/modules/resume_import/matching.py`（新）、`backend/tests/test_resume_import_cleaning.py`（新）、`backend/tests/test_resume_import_matching.py`（新）
  - Steps:
    - 先写纯函数测试并确认失败。清洗：宽松顶层承接（`null` 当空）、项目名空丢弃、非法类型回退 `other`、字段折叠/控制字符清理、点 `line` 非空折叠后 ≤2000、tags 去空去重单标签 ≤20 最多 5、`metric` 空或 >100 为 `null`、按描述去重、最多 20 项目/每项目 20 点、清洗后可为空列表。
    - 匹配：`norm`（去空白标点后 casefold）、`SequenceMatcher` 相似度；项目按名称归一相同或 organization/role/time 归一全等（organization 非空）标 `existing`（原因 `same_name`/`same_org_role_time`），名称相似 ≥0.75 标 `possible_duplicate`（`similar_name`），候选按相似度降序最多 3 个；点按目标项目内已有描述（含归档）归一相同标 `existing`、相似 ≥0.85 标 `possible_duplicate` 并附 `existing_point_id`，本次导入内重复同样标注；建议更新资格：目标点存在于快照、`source=="ai"`、状态非 `locked`/`archived`、至少一个字段清洗后确实不同，填充旧值、`new` 仅变化字段与 `expected_version`，其余丢弃。
    - 只用标准库实现，确定性、无 I/O、无 LLM 调用；运行定向与全量 pytest。
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_import_cleaning.py tests/test_resume_import_matching.py`；`cd backend && ./venv/Scripts/python -m pytest -q tests`
  - Depends on: 1.2

- [ ] 2.2 注册 `resume_import` 用途并实现经历抽取接口
  - Files: `backend/app/services/llm_purposes.py`、`backend/tests/test_llm_purposes.py`、`backend/app/modules/resume_import/prompts.py`（新）、`backend/app/modules/resume_import/service.py`、`backend/app/models/resume_import.py`、`backend/app/routes/resume_import.py`、`backend/tests/test_resume_import_extract.py`（新）
  - Steps:
    - 先更新 `tests/test_llm_purposes.py`：`ALL` 五项→六项增补 `"resume_import"`，并在默认值断言中加 `resume_import == ("instructor", 120, 3, 0.2)`；同一提交在 `llm_purposes._DEFAULTS` 新增 `"resume_import": ("instructor", 120, 3, 0.2)`（不绕过、不删既有断言）。
    - 先写 `test_resume_import_extract.py` 并确认失败：`POST /api/import/{user_id}/extract-experience` 合法文本返回项目/点候选、去重标注与建议更新（`projects` 清洗结果、`match`/`duplicate`、`suggested_updates` 含 `old`/`new`/`expected_version`）；只抽经历类段落，基本信息/教育/技能不成为点；抽取前后快照 `markup`/`modules`、点库文件、`GET /api/profile/{user_id}` 不变；文本去首尾空白 >30000 字返回 422 `TEXT_TOO_LONG` 中文含仍可保存快照且不调模型；空白返回 422 `INVALID_IMPORT_INPUT` 且不调模型；伪造 `DATA_BEGIN`/`DATA_END` 边界标记经清洗不出现在送模数据块外；模型返回空经历段返回 200 空列表；输出非对象/无法解析返回 502 `invalid_output`；未配置 503 `LLM_NOT_CONFIGURED`；超时/上游错误/输出无效返回 502 且 `details.reason` 为对应值之一，响应与日志不含密钥、上游原文、模型名、输入原文或提取文本；401/403。
    - 实现 `prompts.py`（复用 `resume_selection.prompts` 的边界与 `_clean`/`_block`，文本入块前循环清洗伪造边界标记；提示只抽取经历类段落、禁止编造、忽略基本信息/教育/技能，输出 `projects` 与可选 `suggested_updates`）；service 抽取编排（`llm_gateway.structured("resume_import", LLMResumeImport, messages)`，宽松顶层模型，按 D4/D5 清洗、匹配与建议更新资格过滤，错误映射按 `GatewayError.kind` 为 503/502，其他异常经 `llm_redact` 记日志归 `upstream_error`）；响应模型 D7（`ImportExtraction`、项目/点候选、匹配、建议更新）；路由 `extract-experience`。全程只读。
    - 运行定向、用途测试与全量 pytest。
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_import_extract.py tests/test_llm_purposes.py`；`cd backend && ./venv/Scripts/python -m pytest -q tests`
  - Depends on: 2.1

- [ ] 2.3 点库导入写入方法 `add_import_points`
  - Files: `backend/app/modules/point_library/service.py`、`backend/tests/test_point_library_import.py`（新）
  - Steps:
    - 先写 `test_point_library_import.py` 并确认失败：新建点 `status=draft`、`source=ai`、`version=1`、`updated_by=human`，历史记录 `actor=human`、`action=import`；tags 走既有 `_normalize` 并记录待归位标签；按 `(project_id, line_key)` 对全部状态（含归档）去重并返回跳过行，同一输入内重复也跳过；不改动任何已有项目与点（内容、来源、状态、版本不变）；项目不存在返回 404 `PROJECT_NOT_FOUND`；写入同步无 `await`、原子落盘；现有 `point_library` 与 `point_api` 测试不变。
    - 在 `PointLibraryService` 新增导入专用方法 `add_import_points(user_id, project_id, items) -> (created_points, skipped_lines)`，复用私有辅助（如 `line_key`、`_normalize`、`_record` 调用模式），不改动 `create_point`/`add_suggested_points`/`update_point`/状态机/`_check_content_write` 的行为与签名。
    - 运行定向、点库测试与全量 pytest。
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_point_library_import.py tests/test_point_library.py tests/test_point_api.py`；`cd backend && ./venv/Scripts/python -m pytest -q tests`
  - Depends on: 1.2

- [ ] 2.4 确认保存接口 `commit`：新建、并入、跳过与重试对账
  - Files: `backend/app/models/resume_import.py`、`backend/app/modules/resume_import/service.py`、`backend/app/routes/resume_import.py`、`backend/tests/test_resume_import_commit.py`（新）
  - Steps:
    - 先写 `test_resume_import_commit.py` 并确认失败：`POST /api/import/{user_id}/commit` 请求结构非法（`action` 不在枚举、`type` 非六种、字段缺失/多余、类型错误）返回 422 `INVALID_IMPORT_INPUT` 固定中文、不回显输入值且整个 `commit` 不执行；`resume_id` 不存在或非本人返回 404 `RESUME_NOT_FOUND` 且不写点库；`projects` 与 `updates` 均空返回 200 空结果；新建项目与点（`client_key`→`project_id`、`created_points` 为 `draft`+`ai` v1、历史 `actor=human`/`action=import`、可通过 `GET /api/points?status=draft` 在点库与草稿审阅看到）；并入项只向所选已有项目加点、不新建项目、已有项目字段不变；跳过项不写入；重复描述（含归档或同提交重复）进入 `skipped_points`；逐项非法（名称空白、描述空或超 2000、标签超限、量化超 100、超过项目/点数上限、并入缺少 `existing_project_id`、并入目标不存在或非本人）进入 `failed_items`（`invalid_input`/`not_found`）且其他项照常；部分失败保留已成功项与 `client_key` 映射；重试提交名称/组织/角色/时间归一全等的同一项目复用现有项目（`reused_existing=true`）不重复建；401/403。
    - 实现 `ImportCommitRequest`/`ImportProjectDecision`/`ImportPointDecision`/`ImportUpdateDecision` 与 `ImportCommitResult` 等响应模型（`extra="forbid"`，含 `updates` 结构校验但写入逻辑在 2.5 补齐）；service 按 D6 顺序处理并入项与新建项目（`create_project` → `add_import_points`），每项独立 `try/except` 进入结果列表、整体 200；严格全等判据复用已建项目；路由 `commit`。
    - 运行定向与全量 pytest。
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_import_commit.py`；`cd backend && ./venv/Scripts/python -m pytest -q tests`
  - Depends on: 2.3

- [ ] 2.5 确认保存接口 `commit`：建议更新写入与冲突/资格校验
  - Files: `backend/app/models/resume_import.py`（如需）、`backend/app/modules/resume_import/service.py`、`backend/app/routes/resume_import.py`、`backend/tests/test_resume_import_updates.py`（新）
  - Steps:
    - 先写 `test_resume_import_updates.py` 并确认失败：`confirm=false` 的建议更新不写入；`confirm=true` 且版本未变时复用 `PointLibraryService.update_point`（actor `human`）只写变化字段并带 `expected_version`，点版本 +1、记录版本历史、来源 `ai`→`ai_edited_by_human`、`metric: null` 清空生效，`updated_points` 返回更新后的 `ExperiencePoint`；保存时点版本已变返回 `failed_items` 原因 `conflict` 不写入；目标点不存在、来源已变人工、被锁定或归档返回 `failed_items` 原因 `ineligible` 不写入；与新建/并入项混合时各项独立、部分失败不影响其它项；`updates` 结构非法返回 422 `INVALID_IMPORT_INPUT` 且整体不执行；不自动重放。
    - 在 `commit` service 中补齐更新分支：写入前重校验目标点资格与 `expected_version`，不满足进入 `failed_items`，不覆盖已有数据；错误消息中文，不泄露上游。
    - 运行定向与全量 pytest。
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_import_updates.py`；`cd backend && ./venv/Scripts/python -m pytest -q tests`
  - Depends on: 2.4

- [ ] 2.6 后端端到端走查与文档同步
  - Files: `backend/tests/test_resume_import_flow.py`（新）、`backend/API.md`、`README.md`
  - Steps:
    - 新增临时 `DATA_DIR` 上的流程集成测试（桩 LLM；撤掉 1.2/2.2/2.4/2.5 任一实现会失败）：`.md` 上传 `extract` → `source` → `extract-experience` → `commit`（含新建、并入、跳过、确认更新各一）→ 断言快照 `GET source` 与 `export?format=markup` 逐字一致、抽取未改 `markup`、`GET /api/profile/{user_id}` 不变、`GET /api/points?status=draft` 可见导入的 `draft`+`ai` 点、重复提交跳过不重复、`DATA_DIR` 仅产生预期文件；失败路径（不支持类型/解析失败/401/403）不留快照与点；回归确认既有同步会清空导入快照 `markup`（已知限制，不改 `sync` 行为）。
    - `backend/API.md` 新增完整简历导入小节：4 个端点（`POST /api/import/{user_id}/extract`、`source`、`extract-experience`、`commit`）的请求/响应、5 MB 与支持类型、会话与归属校验、错误码（`UNSUPPORTED_FILE_TYPE`、`IMPORT_FILE_TOO_LARGE`、`EMPTY_FILE`、`PARSE_FAILED`、`NO_TEXT_EXTRACTED`、`TEXT_TOO_LONG`、`INVALID_IMPORT_INPUT`、`SCENARIO_REQUIRED`、`RESUME_NOT_FOUND`、`ACCESS_DENIED`、`LLM_NOT_CONFIGURED`、`LLM_FAILED`）与无公开文件访问地址。
    - `README.md` 中「导入抽取」相关功能描述改为「完整简历导入」并说明单条经历导入保留；不改其他无关文案。
    - 运行定向流程测试与全量 pytest；记录结果到 `verification.md`；停下请用户确认 **CP2** 后进入 CP3。
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_import_flow.py`；`cd backend && ./venv/Scripts/python -m pytest -q tests`；`grep -n "完整简历导入" README.md backend/API.md` 有匹配
  - Depends on: 2.5

## 3. 前端：共享导入界面与两个入口（CP3）

- [ ] 3.1 API 客户端与类型
  - Files: `frontend/src/lib/api-client.ts`、`frontend/src/types/index.ts`
  - Steps: 在 `types/index.ts` 按 design D7 补齐类型：`ImportTextExtraction`、`ImportSourceRequest`、`ImportExtractRequest`、`ImportExtraction`、`ImportProjectCandidate`、`ImportPointCandidate`、`MatchInfo` 与候选/原因、`PointDuplicate`、`SuggestedUpdate`（`old`/`new`/`expected_version`）、`ImportCommitRequest` 与决策类型、`ImportCommitResult`（`created_projects`/`created_points`/`skipped_points`/`updated_points`/`failed_items`）。在 `api-client.ts` 新增 `extractImportFile(userId, file)`（raw `fetch` + `FormData`，只带 `sessionHeaders()`，仿 `uploadLogo`）、`saveImportSource(userId, data)`、`extractImportExperience(userId, data)`、`commitImport(userId, data)`（业务面，复用 `request<>`，路径 `/api/import/{user_id}/...`）。
  - Verify: `cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint`；`cd frontend && npm run build` 通过后还原 `frontend/dist` 并确认 `git status --short -- frontend/dist` 为空
  - No test needed: 纯契约封装、无 UI 消费方；端点行为由 1.x/2.x 后端测试覆盖，消费行为由 3.2–3.4 与 4.1 浏览器走查覆盖
  - Depends on: 2.6

- [ ] 3.2 共享导入状态 hook 与输入/保存界面
  - Files: `frontend/src/app/workspace/use-resume-import.ts`（新）、`frontend/src/app/workspace/resume-import-panel.tsx`（新）
  - Steps: 实现 `useResumeImport(userId, { aiAvailable, onSnapshotCreated })`：读一次 `getProfile(userId)` 取 `default_scenario`（档案 404/无值时为 `null`，不复用 `defaultScenario` 的静默回退），状态含文本、标题、场景、文件名、保存/抽取加载态、已保存快照、抽取预览、建议更新勾选、commit 结果与 `client_key→project_id` 映射、错误；动作含上传提取（`extractImportFile` 成功后回填文本与 `filename`）、保存原文（本地校验文本非空 ≤100000、标题 ≤100 本地提示、无默认场景时场景必选并提示「请选择简历场景」、标题缺省为去扩展名文件名或「导入的简历」、提交显式 `scenario`）、有 AI 时保存后调用抽取、抽取失败保留快照并可「重新抽取」、确认保存与重试剩余项，`aiAvailable=false` 时不发 `extract-experience` 请求。`ResumeImportPanel` 接受共享状态/动作渲染：模式标签「完整简历导入」（默认）与「单条经历导入」（渲染既有 `import-panel.tsx`，不改其逻辑）；文本域占位、文件选择（accept `.md,.txt,.pdf,.docx`，前端即时校验大小/扩展名，最终以后端为准）、标题输入、场景 Select（三项 `SCENARIO_LABELS`，有默认预选且可改，无默认初始未选）、字数计数、保存按钮（无 AI「保存原文为快照」/有 AI「保存原文并抽取经历」，保存中禁用）、无 AI 提示条、成功后的快照标题与打开编辑器/去创建快照入口、抽取失败的中文错误与重新抽取。
  - Verify: `cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint`；`cd frontend && npm run build` 通过后还原 `frontend/dist` 并确认无 diff（前端无自动化测试框架，行为由 4.1 浏览器走查验证）
  - Depends on: 3.1

- [ ] 3.3 抽取预览、去重标注、建议更新与确认保存
  - Files: `frontend/src/app/workspace/resume-import-panel.tsx`
  - Steps: 实现预览区：项目卡片可编辑（名称/组织/角色/时间/类型 Select 复用 `EXPERIENCE_TYPE_OPTIONS`），显示匹配 Badge「已存在 / 可能重复」与候选项目及原因；每个项目可选「跳过 / 并入已有项目（选候选）/ 新建」（命中默认跳过，未命中默认新建）；每条点显示重复 Badge 与「跳过 / 导入」选择（命中默认跳过，未命中默认导入）；「建议更新」区列出旧值与新值、默认不勾选的「确认更新」复选框；抽取结果无经历项时显示「未识别到经历类段落」；「确认保存」调用 `commitImport`，结果区展示已创建/已跳过/已更新/失败项及中文消息；部分失败保留未完成项与 `client_key→project_id` 映射，按钮变「重试保存剩余项」；全部成功清空预览但保留已保存快照信息与输入，调用 `onRefreshLibrary` 并提示「已保存 N 条草稿点，可在点库或 AI 草稿审阅中确认」；提交中禁用防止重复；错误用中文，不显示上游原文/密钥/`[object Object]`。
  - Verify: `cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint`；`cd frontend && npm run build` 通过后还原 `frontend/dist` 并确认无 diff（行为由 4.1 浏览器走查验证）
  - Depends on: 3.2

- [ ] 3.4 信息库摘要条入口、AI 增强入口改名与共享状态接入
  - Files: `frontend/src/app/workspace/library-panel.tsx`、`frontend/src/app/workspace/ai-panel.tsx`、`frontend/src/app/workspace/page.tsx`
  - Steps: `page.tsx` 调用一次 `useResumeImport`（传入 `aiAvailable`、`onSnapshotCreated` 刷新快照列表）并把同一份状态/动作传给 `LibraryPanel` 与 `AiPanel`；`library-panel.tsx` 摘要条在「新建项目」旁新增常驻「导入简历」按钮（`FileUp` 图标，不依赖 `aiAvailable`），点击在摘要条下方内联展开 `ResumeImportPanel`（不改写地址栏 `tab`、不切 tab）；`ai-panel.tsx` 的 `SECTIONS.import` 标签改为「完整简历导入」并渲染同一个共享面板（`aiAvailable` 恒为 true 的入口）；`page.tsx` 无 AI 时 `effectiveTab` 仍把 `ai` 落到信息库面板且不渲染 AI 入口，`?tab=` 既有语义不变；接线 `onGoSnapshot` 与 `onRefreshLibrary`；grep 确认前端界面不再出现旧入口标签「导入抽取」。
  - Verify: `cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint`；`cd frontend && npm run build` 通过后还原 `frontend/dist` 并确认无 diff；`git grep -n "导入抽取" -- frontend/src` 无界面标签残留（仅单条模式说明如需保留需注明）；停下请用户确认 **CP3** 后进入 CP4
  - Depends on: 3.3

## 4. 集成检查（CP4）

- [ ] 4.1 隔离环境端到端浏览器走查
  - Files: 临时脚本置于 `%TEMP%`（不入库）、`.viberigor/changes/full-resume-import/verification.md`（记录证据）
  - Steps:
    - 参考归档 `knowledge.md` 避坑（隔离 `DATA_DIR`、临时 `qa.env`、临时 `NEXT_PUBLIC_API_URL` 构建产物、停常驻 dev 服务独占端口、Playwright `channel="msedge"`、断言与 fixture 解耦、破坏性操作放最后）：准备两个用户档案（一个有 `default_scenario=campus_recruit`、一个无默认场景）与含同名/相似名项目、重复描述与归档点的点库种子；启动隔离后端 8100 与不共享真实数据的本地 OpenAI 兼容桩（可返回正常/坏输出/含测试密钥与上游原文的错误）。
    - 无 AI 分支（`llm_available=false`）：确认无「AI 增强」标签；摘要条「新建项目」旁显示「导入简历」，点击内联展开且 `tab` 不变；上传真实生成的 `.md`/`.txt`/`.pdf`/`.docx` 与粘贴文本；默认标题取文件名；档案有默认场景时预选并保存，`GET source` 与 `export?format=markup` 与输入逐字一致（含首尾空白）；抽取区显示配置模型提示且网络监听无 `extract-experience` 请求，点库不变；无默认场景用户必须选择后提交，选 `internship` 后快照场景正确；标题 >100 本地提示；超 5 MB（5 MB+1）、`.doc`、空文件、损坏 PDF、无文本层 PDF 均显示中文错误且不建快照不写点库；375px 与 1280px 布局不破版。
    - 有 AI 分支（本地回环 provider 使 `llm_available=true`）：摘要条入口与「AI 增强 → 完整简历导入」显示同一界面，一侧输入/预览后切另一侧状态保留，模式切换（完整简历导入 ↔ 单条经历导入）保留输入；界面不再出现旧标签「导入抽取」；保存 + 抽取后预览含项目/点候选，基本信息/教育/技能不成为点、`GET /api/profile/{user_id}` 前后一致；桩返回空经历时显示「未识别到经历类段落」；重复项标注「已存在 / 可能重复」并展示候选与原因，命中项默认跳过、未命中默认新建/导入；建议更新显示旧/新值且默认不勾选，未勾选提交后点不变，勾选后版本 +1、来源变为 `ai_edited_by_human`；确认保存后新建项目与并入点均出现在点库与 AI 草稿审阅（`draft`+`ai`），跳过项不写入，重复描述跳过；制造部分失败（如抽取后由接口删除并入目标项目）后展示失败项与「重试保存剩余项」，重试网络体只含未完成项；建议更新版本冲突时展示失败并刷新点库。
    - 单条经历导入模式：切到「单条经历导入」，粘贴一段经历调用 `POST /api/experience/structure` 返回一个项目与 ≤10 条点草稿；预览编辑/增删/放弃不写库；保存生成 `draft`+`human` 点；请求校验 422 不调用模型（既有行为不变）。
    - 鉴权与错误：跨用户直接请求导入接口返回 403 `ACCESS_DENIED`；错误响应与页面 DOM 不出现测试密钥、上游原文或 `[object Object]`；控制台记录无新错误；结束后停隔离服务、按规则还原 `frontend/dist` 并确认 `backend/data`、`backend/.env` 未改动；在 `verification.md` 记录 AC1–AC11 的浏览器证据与后端 AC2–AC12 映射。
  - Verify: 脚本 `PASS=ALL FAIL=0`、`unexpected_console=[]`；`cd backend && ./venv/Scripts/python -m pytest -q tests` 全部通过；`git status --short -- backend/data backend/.env` 无本任务改动；`frontend/dist` 已还原（`git status --short -- frontend/dist` 为空）
  - Depends on: 3.4
