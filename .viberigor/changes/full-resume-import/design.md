# Design

## Context

- 现状入口：`frontend/src/app/workspace/ai-panel.tsx` 的 `import` 分区（标签「导入抽取」）渲染 `import-panel.tsx`，只调用 `POST /api/experience/structure`（单个项目 + ≤10 条点，`raw_input` ≤10000 字），保存时由前端串行调用 `createProject` + `createPoint(status="draft")`（无 actor → `source=human`，`workspace-ai` spec「导入预览编辑与保存」）。该入口只在 `llm_available=true` 时出现（`page.tsx:371,440`）。
- 快照落点已有能力：`POST /api/resumes/{user_id}`（`ResumeCreateRequest{title?, scenario?, jd?, selection}`，空 `selection` 允许）创建空白草稿；`PUT /api/resumes/{user_id}/{resume_id}/source` 仅草稿可写（`service.py:157-160`），`markup` ≤ `SOURCE_MAX_CHARS=100000`（`models/resume_export.py`）；`markup` 独立于 `modules`，`GET export?format=markup` 有 `markup` 时逐字输出，编辑器经 `parse_source` 容错渲染（`resume_export/source.py:189-190`：未闭合指令、格式错误行都当普通段落，永不抛错）。因此「原文逐字存 `markup`」不需要新字段。
- 点库写入能力：`PointLibraryService` 每个公开方法一次无 await 的同步读改写；`add_suggested_points`（actor `ai`）固定产出 `suggested`/`ai`，并按 `(project_id, line_key)` 跳过重复；`create_point` 只接受 `CreatableStatus = draft|confirmed|locked`；`update_point` 支持 `expected_version` 乐观锁、按 `model_fields_set` 只改提交字段、`metric: null` 清空，人工写入后 AI 源点变为 `ai_edited_by_human`。`_check_content_write` 对 actor `ai` 拒绝 archived(`archived`)、locked(`locked`)、非 `ai` 源(`human_source`)。
- 规格约束：`experience-point-library` spec 第 55 行「AI 新建的点：来源为 `ai`，状态固定为 `suggested`」；proposal AC9 要求导入点为 `status=draft`、`source=ai`。两者存在口径差，必须显式决策并在阶段 3 出 delta（见 D6）。
- LLM 基础设施：所有调用经 `llm_gateway.structured(name, response_model, messages, ...)`，用途在 `llm_purposes._DEFAULTS` 注册（含 model/timeout/max_attempts/temperature，支持 `LLM_PURPOSE_<NAME>_*` 覆盖）；未配置/失败映射 503 `LLM_NOT_CONFIGURED` / 502 `LLM_FAILED`（`details={"reason": kind}`），前端 `ai-errors.ts` 给固定中文。
- 依赖缺口：`backend/venv`（Python 3.12.8）没有 PDF/DOCX 解析库；`pip download --no-deps pypdf` 实测可得 `pypdf 7.4.2`（纯 Python，约 441 kB，无系统依赖）。DOCX 可用标准库 `zipfile` + `xml.etree.ElementTree` 读 `word/document.xml`。
- 路由现状：`routes/__init__.py` 中公开路由先挂，受保护路由统一 `dependencies=_session`；新路由只需加入受保护列表，AuthGate 默认拒绝未登记路径（无会话 401）。上传样例见 `routes/uploads.py`：`await file.read(MAX+1)` + `await run_in_threadpool(service_fn, data)`。

### 归档经验引用（`.viberigor/changes/archive/*/knowledge.md`）

- `2026-12-16-workspace-ai`（modules: backend/experience, frontend/workspace, frontend/api-client）：
  - 静态路由被动态 `/{user_id}` 吞掉 → 新路由一律静态段在动态参数之前注册，并加路由级测试（断言命中目标端点、不会往 `user_id="<stat ic>"` 写数据）。
  - 网关输出直接信任会炸 → 顶层模型宽松承接（`Any`/`List[Any]`、`null` 当空），服务层逐项 isinstance 清洗、超限丢弃、清洗后无有效项判 `invalid_output`；错误只透出 `details.reason`，日志仅脱敏密钥（`llm_redact`）。
  - 非事务批量保存 → 明确部分失败语义与按 `line_key` 的重试对账，UI 锁定已保存项。
  - 乐观锁更新只提交变化字段 + `expected_version`，409/404 给中文提示并刷新点库。
  - 前端无自动化测试框架（D8）：design 明示以浏览器 QA 为验收手段，不假装有单测。
  - 隔离验证：临时 `DATA_DIR`、临时 `FLUXCV_ENV_FILE`、本地 OpenAI 兼容桩，不动真实 `backend/.env`、`backend/data/`，结束后恢复 `frontend/dist`。
- `2026-12-22-unified-library-panel`（modules: frontend, resume-library, core-workspace, workspace-ai）：
  - 跨刷新表单数据过期 → 前端不缓存可提交的服务端对象：更新项以 `point_id` 派生当前对象，提交带 `expected_version`，版本变化即作废并提示刷新。
  - `next dev`(3000) 与 `npm run build` 同时写 `frontend/dist` 会出 chunk 404/500 → 阶段 5 QA 先停常驻服务、独占端口，再恢复 dist。
  - 深链 `page.goto` 重置内存态 → QA 脚本断言与 fixture 解耦、破坏性操作放最后。
  - 区块内展开/折叠不改 URL（`?tab=` 只是锚点）→ 导入界面在信息库面板内展开不写 URL。
- `2026-12-21-resume-library`：`NEXT_PUBLIC_*` 构建时固化（隔离 QA 用独立 `NEXT_PUBLIC_API_URL` 构建出临时产物，不提交 dist）；列表默认过滤 archived。
- `2026-12-22-user-auth`：`user_id` 用用户 id 不用用户名；新增受保护路由必须带 `Depends(require_current_user)` + `ensure_own_identity(user_id, identity)`，越权 403 `ACCESS_DENIED`；QA 用 Playwright `channel="msedge"`。

本次在每个相关决定与检查点中落实以上做法（见 D3、D7、D8、D10、D11 与 Checkpoints）。

## Goals / Non-Goals

**Goals:**

- 提供 `resume-import` 能力：粘贴或上传 `.md`/`.txt`/`.pdf`/`.docx` → 原文逐字存为新草稿快照的 `markup`（不依赖 AI）→ AI 可用时把经历类段落抽取为项目/草稿点候选，并给出与现有点库的确定性去重标注与「建议更新」→ 用户逐项选择后写入点库。
- 信息库摘要条「新建项目」旁常驻「导入简历」；AI 可用时「AI 增强 → 导入抽取」改名为「完整简历导入」，两者渲染同一套界面、共享同一份未提交状态。
- 保留原单条经历导入行为与 `POST /api/experience/structure` 契约。

**Non-Goals:**

- 不做点级人机共创（人和 AI 同屏逐句改写）——留给后续变更。
- 不把基本信息/教育/技能解析成结构化字段，不回写档案；不自动把 `markup` 转换成 `modules`。
- 不做扫描 PDF OCR、不做 `.doc`/图片/pdf 加密破解。
- 不改已有快照、导出、点库状态机、鉴权、logo 上传契约；不自动合并或覆盖已有数据。

## Impact Analysis

- **Direct changes**
  - 后端新增模块 `app/modules/resume_import/`：`text_extraction.py`（文件类型/大小/内容校验与纯文本提取）、`cleaning.py`/`models` 相关的逐项清洗、`matching.py`（确定性去重与候选匹配）、`service.py`（存快照、抽取编排、确认写入）、`prompts.py`。
  - 新增 `app/routes/resume_import.py`（`/api/import`，仅会话）；`app/routes/__init__.py` 挂载；`app/exceptions.py` 新增 `ResumeImportException(FluxCVException)`；`app/models/resume_import.py`；`app/services/llm_purposes.py` `_DEFAULTS` 新增 `"resume_import"`；`app/modules/point_library/service.py` 新增导入专用写入方法；`backend/requirements.txt` 新增 `pypdf`；`backend/API.md`；`README.md`（「导入抽取」相关描述改为「完整简历导入」，proposal 第 71 行）；`backend/tests/test_llm_purposes.py`（用途硬编码清单 5→6 并补 `resume_import` 默认值断言，见 D4/E1）。
  - 前端：新增共享导入流程组件与 hook（`frontend/src/app/workspace/resume-import-panel.tsx` 等），`api-client.ts`/`types/index.ts` 新方法与类型，`library-panel.tsx` 摘要条按钮与内联区域，`ai-panel.tsx` 标签改名与单条经历模式，`page.tsx` 提升共享状态、保存后刷新快照列表。
- **Upstream / downstream and interfaces**
  - 复用（不改契约）：`resume_snapshot.service.create` / `save_source`、`resume_export.render_markup`、`point_library.service.snapshot` / `update_point` / 标签归一化、`llm_gateway.structured`、`llm_purposes`、`llm_redact`、`security.ensure_own_identity`、`resume_selection.prompts` 的 `DATA_BEGIN`/`DATA_END`/`_block`/`_clean`（私有辅助跨模块导入沿用 `experience_service.py:22` 既有做法，不改其行为；D4 文本入块前先 `_clean`）。
  - 新增公开接口（全部会话 + `ensure_own_identity`，`user_id` 路径参数；详见 Decisions D2/D3/D4/D5/D6/D7）：
    - `POST /api/import/{user_id}/extract`（multipart `file`）→ `ImportTextExtraction{filename, text}`。
    - `POST /api/import/{user_id}/source`（JSON `ImportSourceRequest{text, title?, scenario?}`）→ 201 `ResumeSnapshot`（新 `draft`，`markup=text`）。
    - `POST /api/import/{user_id}/extract-experience`（JSON `ImportExtractRequest{text}`）→ `ImportExtraction{projects, suggested_updates}`。
    - `POST /api/import/{user_id}/commit`（JSON `ImportCommitRequest`）→ `ImportCommitResult`。
  - 下游：前端 `api-client.ts` 4 个方法；`types/index.ts` 同步；`backend/API.md` 增补。
  - 规格下游：阶段 3 新增 `resume-import`，MODIFIED `core-workspace`、`resume-library`、`workspace-ai`、`experience-point-library`（D6 的导入写入规则）、`llm-management`（用途清单 5→6，见 E1 说明/D4）。
- **Existing data and state**
  - 不新增持久化结构、不改 `DATA_DIR` 文件格式：快照仍存 `resumes`，点库仍存既有结构；导入产生的项目/点/版本记录与手工创建同构。
  - 上传的原始文件不进入应用存储：应用不写盘、不保存文件、无公开 URL；Starlette `MultiPartParser` 对超过 1 MB 的上传会写入库管理的 `SpooledTemporaryFile`（操作系统临时目录，请求结束/关闭时自动删除，仅请求期间短暂存在），不构成持久化。接口只返回/保存提取文本。
  - 新环境变量：无（`LLM_PURPOSE_RESUME_IMPORT_*` 由既有机制按需读取，不写进 `.env.example`；`pypdf` 仅为 Python 依赖）。
  - 现有数据（用户已有快照/项目/点）只读参与匹配；写入只发生在用户确认的 commit，且受版本/状态校验保护。

## Decisions

### D1 文件解析与依赖

- PDF 用 `pypdf==7.4.2`（`requirements.txt` 写 `pypdf>=7.4.2,<8.0.0`），逐页 `PdfReader(BytesIO(data)).pages[i].extract_text()`，页间以 `\n` 连接。依据（vr-official-docs）：PyPI 元数据与 `pip download --no-deps pypdf` 实测纯 Python 无系统依赖；阶段 4 安装后按安装包 README/`PdfReader` 文档核对加密页、`extract_text` 返回 `None` 的处理并回填 `knowledge.md`。
- DOCX 用标准库：`zipfile.ZipFile` 打开，读取 `word/document.xml`，`xml.etree.ElementTree` 按 `w:p` 段落拼接 `w:t`（`w:tab`→`\t`、`w:br`/`w:cr`→`\n`），表格 `w:tbl` 内段落同样按文档顺序输出。安全：拒绝条目数 > 2000 或解压总大小 > 50 MB 的压缩包；关闭 XML 外部实体（`ElementTree` 默认不解析外部实体）。
- `.md`/`.txt` 按扩展名 + 内容判定：先 `utf-8-sig`，失败回退 `gb18030`，再失败 422。
- 校验顺序：文件名取扩展名小写（`.md/.txt/.pdf/.docx`，其余 422 `UNSUPPORTED_FILE_TYPE` 中文提示含支持类型）→ 大小 ≤ 5 MB（`IMPORT_FILE_MAX_BYTES = 5 * 1024 * 1024`，读 `MAX+1` 字节，超限 413 `IMPORT_FILE_TOO_LARGE`）→ 空文件 422 `EMPTY_FILE` → 魔数校验（PDF 以 `%PDF-` 开头；DOCX 为 zip 且含 `word/document.xml`；不信任 Content-Type）→ 提取 → `strip()` 后为空 422 `NO_TEXT_EXTRACTED`（含扫描 PDF 说明）→ 损坏/加密 422 `PARSE_FAILED`。所有错误为 `ResumeImportException` 中文消息，不透出库异常原文。
- 被放弃的选项：`python-docx` + `pdfplumber`/`pymupdf`——引入 lxml 编译依赖或系统库、体积大；`pypdf` 纯 Python 满足需求，DOCX 结构简单无需额外库。

### D2 接口划分与流程顺序

- 先提取文本（`extract`）返回给前端文本框，用户可查看/修改后再提交，与粘贴走完全同一流程；`extract` 不落库、不调用 LLM。
- `source` 一步完成「新建草稿快照 + 写 `markup`」：先做全部校验（`text.strip()` 非空、`len(text) ≤ SOURCE_MAX_CHARS(100000)`、标题 ≤100、`scenario` 为 `ScenarioKey` 之一或未传），再调用 `resume_snapshot.service.create(..., selection=[])` 紧随同步 `save_source(resume_id, text)`（两步之间无 await、`save_source` 对刚建的草稿不会失败），避免「已建空快照但原文没存进去」。标题缺省：`title` 未传时取 `filename` 去扩展名（由前端传入 title）或后端默认「导入的简历」；>100 字 422 中文提示。
- 场景（AC4「沿用快照规则：档案默认场景，缺失时要求选择」）：前端读档案 `default_scenario`——有值则导入界面预选并允许改选；无值（或档案 404）时必须在导入界面显式选择场景（`SCENARIO_LABELS` 三项）后才能保存，提交显式 `scenario`。不复用 `defaultScenario(userId)`（`resume-meta.ts:39-47` 在缺失/404 时静默回退 `campus_recruit`，会绕过 AC4），也不改该函数（其他页面沿用原行为）。后端 `ImportSourceRequest.scenario: Optional[ScenarioKey]`（pydantic 校验非法值 422）；不传时 `build_structure` 仍按档案默认场景解析，缺场景且档案无默认 → 既有 `SCENARIO_REQUIRED`（`resume_structure/service.py:107-111`）。
- `text` 逐字存入 `markup`（不 trim、不转换换行），仅用 `strip()` 判空/长度校验，确保 `GET source`/`export?format=markup` 与提交一致。
- 前端流程：输入/上传 → （有 AI）提示先保存原文再抽取；点「保存并抽取」时依次调用 `source` → `extract-experience`。抽取失败（503/502/422）时快照已保存，界面保留快照结果并显示错误与「重新抽取」按钮；无 AI 时只调用 `source`，抽取区域显示需配置模型提示（`aiAvailable=false` 时不发 LLM 请求）。
- `extract-experience` 只读：读 `PointLibraryService().snapshot(user_id)` 与输入文本，返回候选与标注，不写任何文件。
- `commit` 是唯一写点库的入口，只写用户明确确认的项。
- 被放弃的选项：上传接口直接存快照并抽取（用户无法先看/改提取文本；抽取失败与快照创建混在一起）；复用 `POST /api/resumes` + `PUT source` 两步由前端拼接（失败窗口留空快照，且标题/长度校验分散在两次请求）。

### D3 上传安全与路由

- 新路由 `router = APIRouter(prefix="/api/import", route_class=_ImportRoute)`（或 `router` 自带完整路径，按现有 `routes/__init__.py` 惯例 `include_router(..., dependencies=_session)`），全部 `async def`，每个处理函数调 `ensure_own_identity(user_id, identity)`。不加入公开路由、不加入 `PUBLIC_REQUESTS`/`PUBLIC_GET_PATTERNS`，无静态文件目录、无公开访问地址。
- 结构校验错误转换（G1）：`main.py` 没有全局 `RequestValidationError` 处理器（默认 422 体是 `{"detail":[...]}` 英文、无 `code`），因此新增路由级 `APIRoute` 子类 `_ImportRoute`（仿 `routes/config.py:60-80` 的 `_ConfigRoute`），捕获 `RequestValidationError` 并返回 422 `{"status": "error", "code": "INVALID_IMPORT_INPUT", "message": <固定中文>}`，与 `ResumeImportException.to_dict()` 同形；消息按错误 `loc` 中出现的字段名查固定映射（如 `scenario`→「简历场景无效」、`action`→「操作类型无效」、`type`→「项目类型无效」、`line`→「点内容无效」、`tags`→「标签格式无效」、`metric`→「量化结果格式无效」），未命中回退「请求参数无效」；**不回显任何输入值**，不沿用 `config.py` 的 `HTTP_ERROR` code。`RequestValidationError` 不改为全局处理器，不影响既有路由。
- 路由声明顺序：`/{user_id}/extract`、`/{user_id}/source`、`/{user_id}/extract-experience`、`/{user_id}/commit` 均在 `/{user_id}` 动态段之前无冲突（本路由只有同一层级静态末尾段），并写路由级测试：`POST /api/import/{uid}/extract` 命中提取逻辑且不会把 `extract` 当 `user_id` 访问点库。
- 文件处理仿 `uploads.py`：`data = await file.read(MAX+1)`，`await run_in_threadpool(text_extraction.extract_text, file.filename, data)`；应用不写磁盘（>1 MB 上传由框架 `SpooledTemporaryFile` 暂存并于请求结束删除，见 Impact Analysis）。
- 被放弃的选项：前端本地解析 PDF/DOCX（需引入 pdf.js/mammoth，且校验口径分散）；把提取文本写入服务端临时目录（无必要且增加清理/隐私风险）。

### D4 LLM 抽取与清洗

- `llm_purposes._DEFAULTS` 新增 `"resume_import": ("instructor", 120, 3, 0.2)`；调用 `llm_gateway.structured("resume_import", LLMResumeImport, messages)`，文本先经 `resume_selection.prompts._clean` 去除伪造的 `DATA_BEGIN`/`DATA_END` 边界标记（循环清洗至稳定，同 `experience_service.py:158-159` 既有做法），再用 `resume_selection.prompts._block` 包裹进数据块，提示要求只抽取经历类段落（实习/工作/项目/校园/科研/志愿等），不得编造，基本信息/教育/技能忽略；项目字段 name/organization/role/time/type，点字段 line/tags/metric；另可输出 `suggested_updates`（候选 point_id 与 new_line/new_tags/new_metric），只能针对提供的现有点列表。
- 顶层模型宽松（`LLMResumeImport{projects: List[Any]=[], suggested_updates: List[Any]=[]}`，`null` 当空），服务层逐项清洗：`name` 必需否则丢项目；`type` 不在 `ProjectType` 回退 `other`；字段折叠换行/控制字符、截断上限；点 `line` 折叠后非空、≤2000，tags 去空/去重/单标签 ≤20/最多 5 个，metric 空或 >100 → null；按 `line_key` 去重；上限 `IMPORT_PROJECTS_MAX=20`、`IMPORT_POINTS_PER_PROJECT_MAX=20`、每条全库去重；`projects` 清洗后可为空（简历无经历段是正常结果，界面提示「未识别到经历类段落」），仅当模型整体输出无法解析/非对象时判 `invalid_output`。
- 输入上限：`IMPORT_EXTRACT_MAX_CHARS = 30000`（超过 422 `TEXT_TOO_LONG` 中文说明「原文超过 30000 字，暂不支持自动抽取，仍可保存为快照」），避免超长文本撑爆上下文与费用；快照上限仍为 100000。
- 错误映射复用 `experience_service` 模式：`GatewayError.kind` 共四类（`llm_errors.py:7-10`：`not_configured`/`timeout`/`upstream_error`/`invalid_output`），`not_configured`→503 `LLM_NOT_CONFIGURED`，其余（`timeout`/`upstream_error`/`invalid_output`）→502 `LLM_FAILED` `details={"reason": kind}`；其他异常脱敏记日志（`llm_redact`）→ `upstream_error`。
- 既有测试联动（E1）：`backend/tests/test_llm_purposes.py` 硬编码 `ALL = ["resume_selection","gap_fill","point_tagging","experience_structuring","connection_test"]` 并断言 `sorted(PURPOSES) == sorted(ALL)`，新增用途必然使其失败。本次更新该测试：`ALL` 增补 `"resume_import"`（五项→六项），并在 `test_defaults_match_current_behaviour` 增加 `resume_import == ("instructor", 120, 3, 0.2)` 断言；同步在阶段 3 出 `llm-management` MODIFIED delta（用途清单 5→6）。不绕过断言、不删既有断言。
- 被放弃的选项：分块多次 LLM 调用（成本/合并复杂度高，简历全文通常远小于 30000 字）；直接复用 `experience_structuring` 用途（它的提示与单项目输出不匹配，且改提示影响现有单条导入）。

### D5 确定性去重匹配（`matching.py`，纯函数）

- 归一化：`norm(s) = 去空白/标点后 casefold`；`sim(a,b) = difflib.SequenceMatcher(None, norm(a), norm(b)).ratio()`（标准库，确定性）。
- 项目匹配：对每个候选项目，与现有点库项目比较——`norm(name)` 相等或 `sim(name) ≥ 0.75` → `possible_duplicate`（相等为 `existing`）；或 organization、role、time 三个非空字段（至少 organization 非空）全部 `norm` 相等 → `existing`。输出全部命中候选（按相似度降序，最多 3 个）与原因 code（`same_name`/`similar_name`/`same_org_role_time`）。
- 点的重复：在目标项目内（用户选择的已有项目，或本次新建项目的同名候选）查——`(target_project_id, line_key(line))` 命中任意状态（含 archived，与 `add_suggested_points` 一致）→ `existing`；否则同目标项目内 `sim(line) ≥ 0.85` → `possible_duplicate`（附候选点 id）。本次导入内重复行同样标注。
- 默认每项 `action: "new"`（新建）或对命中已存在项目 `action: "merge"` 不自动生效——后端返回标注，前端默认「跳过」并让用户显式选「跳过 / 并入已有项目 / 新建」（AC7「默认不自动合并或覆盖」）；新建项目下已存在/可能重复的点默认跳过，用户可改选「作为新点导入」。不自动做任何合并。
- `suggested_updates`：模型提议 → 服务端验证：目标点存在于本次 snapshot；`source == "ai"` 且 `status in {draft, suggested, confirmed}`（人工源、locked、archived 一律丢弃，保持「AI 不能改人工/锁定/归档点」）；至少一个字段清洗后与当前值不同；`expected_version = 当前 version`；原值由服务端快照填充用于展示。去重/推荐均由服务端确定性重算，不信任模型给出的匹配结论。
- 被放弃的选项：把已有项目/点发给 LLM 让它判断重复（不稳定、不可测、且把用户数据多送一次上游）；编辑距离/嵌入向量（新增依赖；SequenceMatcher 对中英混合短文本足够）。

### D6 点库写入路径与 `draft + ai` 口径

- proposal AC9 要求导入点 `status=draft`、`source=ai`，与 `experience-point-library` spec 第 55 行「AI 新建的点……状态固定为 `suggested`」冲突，且现有 `create_point(actor="ai")` 只产出 `suggested`、前端旧导入实际产出 `draft+human`。决定：在 `PointLibraryService` 新增导入专用方法 `add_import_points(user_id, project_id, items) -> (created_points, skipped_lines)`：
  - 人类触发（路由会话）且经用户确认保存；每个点 `status="draft"`、`source="ai"`、`version=1`、`updated_by="human"`，`_record(..., actor="human", action="import")`；tags 走 `_normalize` 并记录 pending 标签；`line`/`tags`/`metric` 按点模型校验；按 `(project_id, line_key)` 对全部状态去重（同 `add_suggested_points`），重复的返回 skipped；不改现有任何点的字段；无 await 同步读改写。
  - 现有 `create_point`/`add_suggested_points`/`update_point`/状态机/`_check_content_write` 原样不动，所以 AI 仍不能改人工/锁定/归档点；从 draft+ai 点出发：AI 后续（不属本次）行为按 `_check_content_write`（source 为 `ai`、未锁定/归档则可写）。
  - 实现备注（F1）：`add_import_points` 可与 `add_suggested_points` 共享内部私有辅助（如 `line_key` 去重、`_normalize`、`_record` 的调用模式），但 `add_suggested_points` 等现有方法的行为与输出不变。
  - 阶段 3 为 `experience-point-library` 出 MODIFIED delta：新增「导入保存产生的点」条款（`status=draft`、`source=ai`），明确仅限用户确认的导入保存，其他 AI 新建仍固定 `suggested`；同步在 `resume-import` spec 引用。
- 确认更新（建议更新）写入：复用 `PointLibraryService.update_point`（actor `"human"`）并在 commit 中传变化字段 + `expected_version`：只有用户勾选「确认更新」的项才调用；人工写入使 ai 源点 `source → ai_edited_by_human`、version+1、写入版本历史、tags 归一化。写入前再校验：点在 snapshot 中存在、仍满足 D5 的目标资格（非 locked/archived、`source=="ai"`）、`version == expected_version`；不满足则该项记为失败（原因 `conflict`/`ineligible`），不写，返回当前点供前端刷新提示（沿用 unified-library-panel 的「版本变化即作废并提示」）。不提供自动重放。
- commit 的非事务语义：处理顺序为——先处理更新项与并入项（依赖现有项目），再处理新建项目（`create_project` → `add_import_points`）；每项独立 try/except 进入结果列表，整体返回 200 `ImportCommitResult`，包含 `created_projects`（含 client_key→project id）、`created_points` 列表（`ExperiencePoint`，与 D7 一致）、`skipped_points`、`updated_points`、`failed_items[{client_key/point_id, reason, message}]`。重试对账：前端收到部分成功后保留 `client_key → created_project_id` 映射与已成功项，重试时只提交未完成项；`add_import_points` 按 `(project_id, line_key)` 去重，即使重复提交也不会产生重复点；并入项重复点同样跳过并在结果中标注。若新建项目在失败前已创建而前端未拿到 id（请求中断），重试时服务端对新项目先按 D5 的「完全同名（norm(name)+norm(organization)+norm(role)+norm(time) 全等）」查找现有项目并作为 `resolved_project_id` 复用，否则新建——避免重试出现重复项目（复用判据严格，不误并用户手工创建的其它项目时也会返回标注）。
- 被放弃的选项：改 `create_point` 让 actor ai 接受 `draft`（影响既有公开 API 与 `CreatableStatus` 契约）；直接调用 `add_suggested_points` 产出 `suggested`（违背 proposal AC9）；前端串行调用多个既有接口（无统一失败语义、无 `client_key` 对账、无法控制 state）。

### D7 数据模型与接口契约（`app/models/resume_import.py`）

- 常量：`IMPORT_FILE_MAX_BYTES = 5*1024*1024`、`IMPORT_EXTRACT_MAX_CHARS = 30000`、`IMPORT_PROJECTS_MAX = 20`、`IMPORT_POINTS_PER_PROJECT_MAX = 20`、`IMPORT_LINE_MAX_CHARS = 2000`、`IMPORT_TAGS_MAX = 5`、`IMPORT_TAG_MAX_CHARS = 20`、`IMPORT_METRIC_MAX_CHARS = 100`、`IMPORT_TITLE_MAX_CHARS = 100`。
- 请求模型全部 `extra="forbid"`（同现有请求模型风格）：
  - `ImportSourceRequest{text: str, title: Optional[str]=None, scenario: Optional[ScenarioKey]=None}`（`ScenarioKey` 取 `app/models/base.py:10`）：`text.strip()` 非空、`len(text) ≤ 100000`（422 中文）；`title` strip 后 ≤100、空串视为未传；非法 `scenario` 由 pydantic 拒绝，经 `_ImportRoute` 转为 422 `INVALID_IMPORT_INPUT`（固定中文「简历场景无效」，不进入 `build_structure`，不产生 500）；`text` 为空/超长等请求模型校验失败同样由 `_ImportRoute` 转为 422 `INVALID_IMPORT_INPUT`（固定中文，不回显原文）。`scenario` 未传时由 `build_structure` 按档案默认场景解析，仍缺 → `SCENARIO_REQUIRED`。
  - `ImportExtractRequest{text: str}`：`strip()` 非空、`1..30000`。
  - `ImportCommitRequest{resume_id: str, projects: List[ImportProjectDecision]=[], updates: List[ImportUpdateDecision]=[]}`；`ImportProjectDecision{client_key, action: Literal["skip","new","merge"], existing_project_id?, project: {name, organization, role, time, type: ProjectType}, points: List[{client_key, action: Literal["skip","import"], line, tags, metric?}]}`；`ImportUpdateDecision{point_id, expected_version: int, confirm: bool, line?, tags?, metric?}`（仅 `confirm=true` 才写）。`resume_id` 仅校验属于本人（404 `RESUME_NOT_FOUND`），不要求其存在 `markup` 或状态为 draft（保存点库不依赖快照）。
  - `INVALID_IMPORT_INPUT`(422) 与逐项 `failed_items` 的边界（C2）：**请求结构层**由 pydantic 校验——`project.type` 非 `ProjectType` 值、`action` 不在枚举、字段缺失/多余（`extra="forbid"`）、`existing_project_id` 非字符串等，由 `_ImportRoute` 统一转为 422 `INVALID_IMPORT_INPUT`（固定中文消息，不回显输入值，整个 commit 不执行，前端提示修正）。**逐项业务层**（通过结构校验后单条不合法）进入 `failed_items` 且不阻塞其它项：`action="merge"` 但 `existing_project_id` 缺失或不属于本人/不存在（`invalid_input`/`not_found`）、新建项目 `name` 空白、导入点 `line` 折叠后为空或 >2000 字、tags 超过 5 个或单标签 >20 字、`metric` >100 字（`invalid_input`，由服务端清洗/校验判定，不静默截断用户确认过的内容）、新建项目数 > `IMPORT_PROJECTS_MAX` 或单项目导入点数 > `IMPORT_POINTS_PER_PROJECT_MAX`（`invalid_input`）、更新项 `expected_version` 不匹配（`conflict`）、更新目标不符合 D5 资格（`ineligible`）、写入时存储层异常（`write_failed`）。请求结构合法但 `projects`/`updates` 均为空 → 200 空结果（幂等无操作）。
- 响应模型：
  - `ImportTextExtraction{filename: str, text: str}`（filename 仅回传去路径后的 basename 供标题默认值，不落库）。
  - `ImportExtraction{projects: List[ImportProjectCandidate], suggested_updates: List[SuggestedUpdate]}`；`ImportProjectCandidate{client_key, name, organization, role, time, type, match: {kind: Literal["new","possible_duplicate","existing"], candidates: List[{project_id, name, organization, role, time, kind, reasons: List[str]}]}, points: List[ImportPointCandidate{client_key, line, tags, metric, duplicate: {kind: Literal["none","possible_duplicate","existing"], existing_point_id?, existing_project_id?, existing_line?}}]}`；`SuggestedUpdate{point_id, project_id, project_name, old: {line, tags, metric}, new: {line?, tags?, metric?}, expected_version}`。
  - `ImportCommitResult{resume_id, created_projects: List[{client_key, project_id, reused_existing: bool}], created_points: List[ExperiencePoint], skipped_points: List[{client_key?, project_id, line, reason}], updated_points: List[ExperiencePoint], failed_items: List[{client_key?, point_id?, reason: Literal["conflict","ineligible","not_found","invalid_input","write_failed"], message}]}`。
- 异常：`ResumeImportException(message, code, status_code, details)`；code 列表：`UNSUPPORTED_FILE_TYPE`(422)、`EMPTY_FILE`(422)、`IMPORT_FILE_TOO_LARGE`(413)、`PARSE_FAILED`(422)、`NO_TEXT_EXTRACTED`(422)、`TEXT_TOO_LONG`(422)、`LLM_NOT_CONFIGURED`(503)、`LLM_FAILED`(502)、`INVALID_IMPORT_INPUT`(422)。用户/越权错误沿用 `ACCESS_DENIED`(403)、`RESUME_NOT_FOUND`(404)、`POINT_NOT_FOUND`(404)、`PROJECT_NOT_FOUND`(404)。

### D8 前端结构与状态

- `page.tsx`（`WorkspaceContent`）持有共享导入状态（建议 `useResumeImport(userId, { aiAvailable, onSnapshotCreated: refreshSnapshots })` hook 返回 state + actions；hook 内读一次 `getProfile(userId)` 取 `default_scenario` 作场景预选，档案 404/无默认值时 `scenario` 初始为空、由用户在面板内选择，不回退默认值），传给 `LibraryPanel` 与 `AiPanel`；两处渲染的是同一个 `ResumeImportPanel` 组件实例数据（同一 state），因此切换入口/折叠不丢输入与预览（`core-workspace` spec「折叠/重新打开保留未保存编辑」）。
- 信息库摘要条：`library-panel.tsx` 统计行右侧在「新建项目」按钮旁加「导入简历」`Button variant="outline" size="sm"`（`FileUp` 图标），始终渲染（不依赖 `aiAvailable`）；点击切换 `showImport` 在摘要条下方内联展开 `ResumeImportPanel`（不写 URL、不切换 tab）。
- `AiPanel`：`SECTIONS.import` 标签改为「完整简历导入」（`ai-panel.tsx`），该分区渲染同一个共享 `ResumeImportPanel`（`aiAvailable` 恒为 true 的入口）；「无 AI 时提示」逻辑由共享组件按 `aiAvailable` 决定。`page.tsx` 无 AI 时 `effectiveTab` 仍把 `ai` 落到 overview，AI 入口仍不渲染。
- `ResumeImportPanel` 组成：
  1. 输入区：两个模式标签——「完整简历导入」（默认）与「单条经历导入」。「单条经历导入」渲染既有 `import-panel.tsx`（逻辑不动，AC11）。
  2. 完整导入：文本域（占位「粘贴简历原文，或上传 .md/.txt/.pdf/.docx，最大 5 MB」）、文件选择按钮（accept `.md,.txt,.pdf,.docx`，前端先校验大小/扩展名给即时提示，最终以后端校验为准；上传调 `extract`，成功后把 text 填入文本域并记录 `filename` 作缺省标题）、标题输入（默认文件名去扩展名或「导入的简历」，本地 >100 字提示）、场景选择（Select 三项 `SCENARIO_LABELS`；档案 `default_scenario` 有值时预选且可改，无值时未选且保存前必须选择并本地提示「请选择简历场景」，提交显式 `scenario`——不调用 `defaultScenario` 的静默回退）、字数计数（≤100000）。
  3. 保存与抽取：`保存原文为快照`（无 AI 时显示）或 `保存原文并抽取经历`（有 AI 时）按钮；保存中禁用；无 AI 时抽取区显示提示条「AI 抽取需要配置模型（FLUXCV_API_KEY）」；成功保存后显示快照标题与「原文已保存为草稿快照，可在简历编辑器查看/编辑/导出」+ 链接按钮「打开简历编辑器」/「去创建快照」（`onGoSnapshot`）；抽取失败保留快照结果并显示 `aiErrorMessage` 中文 + 「重新抽取」。
  4. 抽取预览（AI）：项目卡片（项目字段可编辑，类型 Select 复用 `EXPERIENCE_TYPE_OPTIONS`；匹配标注 Badge「已存在 / 可能重复」+ 命中候选与原因；每项单选/下拉选择「跳过 / 并入已有项目（选候选）/ 新建」，默认：命中候选时选「跳过」，否则「新建」）；每点行标注「已存在 / 可能重复」+ 选择「跳过 / 导入（到所选目标项目）」；「建议更新」区列出原值与新值、逐项 checkbox「确认更新」（默认不勾选）；「确认保存」提交 `commit`，结果区显示已建/已跳过/失败项；部分失败保留未完成项、`client_key→project_id` 映射，按钮变「重试保存剩余项」；成功后清空预览但保留原文快照信息与输入，刷新点库（`onRefreshLibrary`）并提示「已保存 N 条草稿点，可在点库或 AI 草稿审阅中确认」。
- `api-client.ts` 新增：`extractImportFile(userId, file)`（multipart，raw `fetch` + `FormData`，仅 `sessionHeaders()`，仿 `uploadLogo`）、`saveImportSource(userId, data)`、`extractImportExperience(userId, data)`、`commitImport(userId, data)`；`types/index.ts` 同步 D7 契约。
- 被放弃的选项：新建独立页面/路由（静态导出+工作区抽屉模型下多余）；把状态放在 `ImportPanel` 内部并在两入口各挂一份（切换入口丢状态、重复请求）。

### D9 单条经历导入保留

- 既有 `import-panel.tsx` 与 `POST /api/experience/structure` 原样保留，作为完整导入界面的「单条经历导入」模式；`workspace-ai` spec「导入预览编辑与保存」入口归属改为「AI 增强 → 完整简历导入 → 单条经历导入」，「导入抽取接口契约」不变。旧文案「导入抽取」更新为「完整简历导入」。

### D10 日志、隐私与错误口径

- 所有错误响应消息为中文（含 pydantic 结构校验失败：由 `_ImportRoute` 转成固定中文，不使用框架默认英文 `detail`）；LLM 相关仅 `details.reason`，不含上游文本/密钥/模型名；上传解析失败不回显文件内容；日志只记录 `user_id`、文件名 basename、大小、错误类别（code），不记录原文、提取文本或 LLM 原始输出；`GatewayError.detail` 仅经 `llm_redact` 后记录。
- 不新增环境变量；不写 `.env`。

### D11 前端验证方式

- 沿用 D8（workspace-ai 归档）：前端无自动化测试框架，不新增；验证依靠 `npm run lint`、`npx tsc --noEmit`、`npm run build`（退出码 0）与阶段 5 隔离浏览器 QA（临时 `DATA_DIR`、临时 `qa.env`、本地 OpenAI 兼容 LLM 桩、`NEXT_PUBLIC_API_URL=http://127.0.0.1:8100` 独立构建产物、`channel="msedge"`；QA 前停常驻 dev 服务避免 dist 竞态；结束后恢复 `frontend/dist` 的 HEAD 状态）。QA 覆盖 AC1–AC11，含无 AI（无 Key）与有 AI（桩）两条路径、文件上传（真实生成的 `.md`/`.txt`/`.pdf`/`.docx` 与损坏/超限/空文件样本）、两入口切换状态保留、深链 `?tab=` 行为不变。

## Compatibility

- 不改任何既有 API 的请求/响应/错误契约：`POST /api/experience/structure`、快照 CRUD/source/submit/archive/sync/copy、导出、点库全部端点、uploads、auth、ai/status 均不动。
- `PointLibraryService` 只新增方法 `add_import_points`，不改现有方法签名与行为；`_DEFAULTS` 新增用途 `resume_import` 不影响已有用途行为，但既有 `tests/test_llm_purposes.py` 的硬编码用途清单随本次更新（D4/E1），`llm-management` spec 同步 delta；`requirements.txt` 纯 Python 追加依赖。
- 已知限制（不在本次修改）：`resume_snapshot.service.sync` 会 `snapshot.markup = None`（`service.py:210`，源码由最新模块重新生成），若用户对导入的快照执行同步，逐字原文会被清空；当前前端无触发该操作的路径，本次不改 `sync`（保持「快照 CRUD/source/submit/archive/sync/copy 均不动」），在 `resume-import` spec 与 QA 说明中记为已知限制，后续变更再考虑为导入快照加保护。
- 新增路由均在会话门之后；未登录 401，跨用户 403；AuthGate 默认拒绝规则不变（未登记 `/api` 路径仍 401）。
- 前端：`/resumes` 与工作区 `?tab=` 语义不变；新增摘要条按钮与内联区不改 URL；AI 不可用时 `AI 增强` 标签仍不出现；`defaultScenario()` 等既有页面的场景逻辑不变，仅导入流程使用显式场景选择。用户已有数据无需迁移。

## Regression Scope

- 后端：快照创建/source/导出/同步（`tests` 既有用例）；点库创建/更新/状态机/保护/标签/历史/回滚；`experience/structure` 单条导入；`llm_purposes`（既有 `tests/test_llm_purposes.py` 更新为六项用途并断言 `resume_import` 默认值，其余用例不变）；AuthGate 与新路由未登录 401/跨用户 403/静态段路由顺序；`test_characterization.py` 现有行为不变。
- 前端：`npm run lint`、`npx tsc --noEmit`、`npm run build`；工作区抽屉两入口切换、`?tab=` 深链、摘要条「导入简历」与新建项目、场景缺失时必须选择、AI 草稿审阅可见导入的 draft 点、编辑器打开导入快照。`README.md` 文案与功能一致（「导入抽取」→「完整简历导入」）。
- 上下游：`resume-snapshot`、`resume-export`、`experience-point-library`、`workspace-ai`、`core-workspace`、`resume-library`、`llm-management`（用途清单 5→6）对应 spec 场景逐条走查（阶段 5 规格一致性检查）。
- 已知限制走查：`sync` 清空 `markup` 的行为对导入快照同样适用（见 Compatibility），回归中确认 `sync` 既有用例不变。

## Rollback

- 无数据库/线上数据迁移；不新增持久化字段或目录。回退方式：`git revert` 阶段 4–6 的提交（新模块、新路由、前端新增文件、`routes/__init__.py`、`exceptions.py`、`llm_purposes.py`、`requirements.txt`、`API.md`、`README.md`、`tests/test_llm_purposes.py`、specs）。回退时须一并还原 `tests/test_llm_purposes.py` 与 `llm_purposes._DEFAULTS`（二者配套，单独回退其一会使该测试失败）。
- 用户数据：导入功能运行期间创建的快照与项目/点使用既有存储结构，回退后仍可通过现有界面查看/编辑/删除，无需恢复脚本；应用不保存上传的原始文件（框架临时暂存随请求删除），无残留。
- 验证：回退后在临时 `DATA_DIR` 上用导入前导出的 `data/` 副本启动测试，运行全量 pytest 与 `git grep -n "resume_import\|/api/import"` 确认无残留引用；`frontend/dist` 以 HEAD 为准恢复，重新 `npm run build` 通过。

## Checkpoints

- CP1（后端文本提取 + 原文存快照）：完成 `models/resume_import.py`、`text_extraction.py`、`routes/resume_import.py` 的 `extract` 与 `source`、`ResumeImportException`、路由挂载；单元测试覆盖 4 种格式样本（含损坏/加密/空/超限/不支持类型/无文本层 PDF/伪造扩展名）、`markup` 逐字一致（不 trim/不转换换行）、标题/场景校验（合法 `ScenarioKey`、非法场景经 `_ImportRoute` 返回 422 `INVALID_IMPORT_INPUT` 且消息中文、不含输入值、档案无默认且未传场景 → `SCENARIO_REQUIRED`）、**失败请求（解析失败/超限/空文本/非法场景）不产生任何快照或在库文件写入**（对比 `DATA_DIR` 文件列表与内容不变）、401/403；跑后端定向与全量 pytest（含更新后的 `test_llm_purposes.py` 若 `_DEFAULTS` 已在 CP1 改动，或明确在 CP2 引入并同提交更新——二者须同一提交）。停下给用户确认后进入 CP2。
- CP2（后端 LLM 抽取 + 去重 + commit）：清洗/匹配纯函数测试、`add_import_points` 服务测试（draft+ai、版本历史、去重、标签归一化、不改现有点）、`extract-experience` 桩 LLM 测试（503/502/invalid_output、`timeout`/`upstream_error`→502 `LLM_FAILED`、`_clean` 后边界标记不出现在用户消息块中、建议更新资格过滤）、`test_llm_purposes.py` 更新（六项用途 + `resume_import` 默认值）、**抽取只读断言**（抽取前后 `resume.markup` 不变、点库文件不变、`GET /api/profile/{user_id}` 返回不变，AC6）、**错误体不含上游文本/密钥/模型名**（`details.reason` 仅为四类之一）、`commit` 部分失败与重试对账、`expected_version` 冲突、结构非法→422 `INVALID_IMPORT_INPUT`（经 `_ImportRoute`，中文消息、不回显输入值、整个 commit 不执行）、逐项非法→`failed_items`；更新 `backend/API.md`、`README.md`。停下确认后进入 CP3。
- CP3（前端界面与两入口）：`types`、`api-client`、hook、`resume-import-panel.tsx`、`library-panel.tsx`、`ai-panel.tsx`、`page.tsx`（含档案无默认场景时场景必须选择）；lint/tsc/build 通过；停下确认后进入 CP4。
- CP4（集成 QA）：全量 pytest、规范一致性、隔离浏览器 QA（无 AI 与桩 AI 两条路径，含档案无默认场景必须选择场景、两入口状态保留、场景选择后 `markup` 逐字一致）、`frontend/dist` 恢复检查；进入阶段 5 审查。

## Risks / Trade-offs

- PDF 多栏/复杂排版提取顺序错乱或漏字 → 提取文本回填到可编辑文本域，用户可修改后再保存；不支持扫描件，明确中文提示。
- DOCX 压缩炸弹/超大包 → 限制条目数与解压总大小，超限 422；XML 外部实体不解析。
- 长文本超过 LLM 上下文或费用过高 → 抽取上限 30000 字，超出明确提示且原文仍可保存。
- LLM 编造经历或建议更新 → 提示禁止编造；建议更新只接受与现有点同项目/同语义的既有 `point_id` 且字段确实不同、目标必须 `source=ai` 且非 locked/archived，默认不勾选，用户逐项确认；导入点一律 `draft`，需人工确认。
- 抽取后点库被并发改动（项目删除、点版本变化/锁定/归档）→ commit 逐项重校验，失败项返回 `conflict`/`ineligible` 不写入并提示刷新（unified-library-panel 教训）。
- 非事务 commit 部分失败/重试重复 → 返回逐项结果与 `client_key` 映射，按 `(project_id, line_key)` 去重，严格全等判据复用已建项目；前端只重试未完成项。
- `draft+ai` 与 `experience-point-library` 第 55 行冲突 → 新增专用写入方法不改既有规则，阶段 3 出 MODIFIED delta 显式限定适用范围。
- 上传文件隐私 → 应用不写盘、无公开 URL、日志不记原文与内容；仅提取文本进快照（用户可见/可删）；>1 MB 文件在请求期间由框架 `SpooledTemporaryFile` 暂存于系统临时目录，请求结束自动删除（D1/D3）。
- 对导入快照执行 `sync` 会清空逐字原文（`markup = None`）→ 本次不改 `sync`（保持既有契约不动），当前前端无该路径；在 spec 与 QA 记已知限制，后续变更再评估保护。
- 新增 LLM 用途使 `test_llm_purposes.py` 既有硬编码清单失败 → 同一提交更新测试为六项并补默认值断言，阶段 3 同步 `llm-management` delta，禁止绕过断言。
- 无 AI 时界面误发 LLM 请求或报错难懂 → 共享组件按 `aiAvailable` 隐藏抽取动作，只保留保存原文与提示条。
- 两入口状态不同步/丢失 → 状态提升到 `page.tsx` 共享 hook，两处渲染同一 state；切换 tab 或折叠保留。
- 跨用户越权/未登录访问新路由 → 全部路由 `require_current_user` + `ensure_own_identity`，测试覆盖 401/403/404。
- 前端无自动化测试 → 明确以 lint/tsc/build + 隔离浏览器 QA 验收，QA 脚本断言与 fixture 解耦；构建与 dev 不同时写 dist。
- 新依赖 `pypdf` 维护性 → 纯 Python、活跃维护、版本锁定 `<8.0.0`；阶段 4 安装后核对实际版本文档。

## Open Questions

- 无阻塞问题。`pypdf` 7.4.2 的加密页/异常具体行为在阶段 4 安装后按安装包文档实测核对，若有差异只在 `text_extraction.py` 内部处理并记入 `knowledge.md`。
