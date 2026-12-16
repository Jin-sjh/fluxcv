# Design

## Context

本变更要清掉被核心工作区取代的旧流程，同时保持核心工作区、AI 增强和保留接口的行为不变。已核实的清理面如下：

- **前端页面与链接**：`frontend/src/app/{chat,onboarding,resume,warehouse}/` 四个旧页面仍在；首页 `frontend/src/app/page.tsx` 有 5 处链接指向 `/onboarding`、`/resume`、`/warehouse`，并保留 `ModelConfigModal`；工作区页头返回 `/`。旧组件 `step-indicator.tsx` 仍带 `/jd-input` 死链。
- **前端调用与类型**：`frontend/src/lib/api-client.ts` 仍导出旧页面/旧接口方法（含后端已不存在的 `exportResume`/`exportPdf`）；`storage.ts` 保留旧档案 CRUD；`types/index.ts` 仍定义旧档案/聊天/JD/匹配/生成/优化类型；无引用的 `types/api.ts`、`types/models.ts` 仍转发旧类型；`lib/experience-type.ts` 通过旧 `Experience["type"]` 取类型，工作区导入面板和点录入依赖它。旧页面及 `profile-panel.tsx` 是 `avatar`、`date-range-picker`、`scroll-area`、`separator` 等 UI 基础组件的唯一调用方。
- **后端路由**：`backend/app/routes/__init__.py` 注册 `chat_router`、`optimization_router`、`resume_gen_router`。`routes/resume_gen/__init__.py` 挂载 `/jd/analyze`、`/api/match/*`、`/api/resume/generate` 和旧 `/api/gap/identify|questions|fill`；`routes/optimization.py` 提供 `/api/resume/evaluate`、`/api/optimization/*` 并持有内存 `optimization_sessions`。
- **后端模块与模型**：`app/modules/resume_gen/` 只被上述旧路由使用，其中 `enhanced_matcher.py` 是 `app/services/cache_service.py` 的唯一调用方；`models/jd.py`、`models/resume.py`、`models/optimization.py`、`models/common.py` 是旧流程模型，经 `models/__init__.py` 导出，`common.py` 中的 `ModelConfigRequest/Response` 未被配置路由使用（配置路由用 `models/model_config.py`）。
- **LLM 用途**：`app/services/llm_purposes.py` 的 `_DEFAULTS` 共 10 个用途，其中 `jd_analysis`、`gap_star`、`semantic_match`、`resume_tailor`、`optimization` 只由旧模块/旧路由使用；`resume_selection`、`gap_fill`、`experience_structuring`、`connection_test` 仍由核心与 AI 能力使用；`point_tagging` 保留为既有用途，当前没有调用方（按提案保留其配置与行为不变）。
- **测试**：`test_characterization.py` 固定旧 JD 分析与简历生成；`test_fixes_batch.py` 含语义匹配用例；`test_llm_call_sites.py` 断言 `gap_star`/`jd_analysis` 用途；`test_llm_config_routes.py` 的清除 Key 用例还用 `/api/jd/analyze`、`/api/resume/generate` 验证降级；`test_llm_purposes.py` 列出全部 10 个用途；`test_llm_gateway.py` 用 `optimization`、`semantic_match` 作为网关参数化样本及 `LLM_PURPOSE_SEMANTIC_MATCH_*` 环境变量覆盖样本。保留能力另有 `test_experience_structure.py`、`test_workspace_ai_flow.py`、点库/快照/选点/缺口追问等测试守着。
- **文档与规格**：`backend/API.md` 第 1–5 节描述被删旧接口，第 12 节是新 `/api/gap-fill/*`（保留），第 13 节用途表含旧用途，第 9 节被第 12 节正文交叉引用；正式规格 `llm-management` 仍列出 10 个用途并承诺旧接口行为不变。

归档经验（`.viberigor/changes/archive/2026-12-16-workspace-ai/knowledge.md`）中本次直接沿用的教训：

- 项目不新增前端测试框架，界面行为由构建、Lint 检查与临时环境浏览器 QA 证明；阶段 5 以实际命令结果校正过期基线，不沿用旧记录。
- 前端构建会改写已入库的 `frontend/dist`，任何构建/联调后必须还原清理，并核对受保护路径无改动。
- 测试与 QA 使用临时 `FLUXCV_ENV_FILE`、临时 `DATA_DIR` 副本和本地桩，不读写真实 `backend/.env`、`backend/data/`。

## Goals / Non-Goals

**Goals:**

- 仓库只保留核心工作区流程与其依赖的保留后端接口、模块、模型和 5 个 LLM 用途；旧页面、旧接口、旧模块、旧用途与死链全部移除。
- 删除后所有保留接口和核心/AI 交互的请求、响应、错误码与提示不变。
- 用可复核的自动化测试固定“旧接口 404 / 退役用途被拒 / 旧模块不存在 / 保留用途表”，并用临时环境浏览器 QA 验证根入口、旧 URL 404 与完整核心流程。
- 文档、规格与测试基线在交付后与实际行为一致。

**Non-Goals:**

- 不修改核心工作区（四入口、状态流转、AI 增强区域）的契约或交互，不调整点库、标签、场景模板、选点、缺口追问、快照与导出的数据格式或行为。
- 不删除后端 `/api/profile`、`/api/experience`、`/api/experience/structure`、`/api/profiles`，也不改它们的正式规格与测试断言；只移除旧前端对旧档案接口的调用。
- 不修改模型配置、管理令牌鉴权、密钥边界、LLM 网关的超时/重试/脱敏/用量机制；不删除保留用途的默认值或环境变量覆盖能力。
- 不清理或迁移用户既有浏览器 localStorage 数据、`backend/data/` 演示数据或旧配置环境变量；不新增前端测试框架；不升级依赖版本。
- 不重做首页文案与视觉，只把指向旧页面的链接改到 `/workspace`，保留模型配置弹窗。

## Impact Analysis

- **Direct changes**:
  - 后端删除：`app/routes/chat.py`、`app/routes/optimization.py`、`app/routes/resume_gen/`、`app/modules/resume_gen/`、`app/services/cache_service.py`、`app/models/{jd,resume,optimization,common}.py`；修改 `app/routes/__init__.py`、`app/models/__init__.py`、`app/services/llm_purposes.py`。
  - 后端测试：修改 `tests/test_characterization.py`、`test_fixes_batch.py`、`test_llm_call_sites.py`、`test_llm_config_routes.py`、`test_llm_purposes.py`、`test_llm_gateway.py`；新增 `tests/test_legacy_cleanup.py`（或等价独立测试文件）固定删除面。
  - 前端删除：`src/app/{chat,onboarding,resume,warehouse}/`、`src/components/{step-indicator,markdown-content,profile-panel,user-selector}.tsx`、仅被旧页面/旧组件引用的 `src/components/ui/` 基础组件（`avatar`、`calendar`、`date-range-picker`、`popover`、`scroll-area`、`separator`，以全仓引用检索为零为准）、无引用的 `src/types/api.ts` 与 `src/types/models.ts`。
  - 前端修改：`src/app/page.tsx`（5 处链接改 `/workspace`，保留首页与模型配置弹窗）、`src/lib/api-client.ts`、`src/lib/storage.ts`、`src/types/index.ts`、`src/lib/experience-type.ts`。
  - 文档与规格：`backend/API.md`；阶段 3 新增 `specs/legacy-cleanup/spec.md`、修改 `specs/llm-management/spec.md`；阶段 6 同步正式规格，阶段 7 更新基线及过期架构/概况描述。
- **Upstream / downstream and interfaces**:
  - 删除的接口对任何调用方都变为 **BREAKING**：使用合法管理令牌访问 `/api/chat`、`/api/chat/extract-star`、`/api/jd/analyze`、`/api/match/*`、`/api/resume/generate`、`/api/resume/evaluate`、`/api/optimization/*`、旧 `/api/gap/identify|questions|fill` 返回 404；保留的 `/api/gap-fill/*`、`/api/profile/*`、`/api/experience/*`、点库、选点、快照、导出、配置与健康检查路径、字段、错误码不变。
  - 前端 `apiClient` 删除旧方法后不再暴露旧调用；首页链接指向 `/workspace`；旧页面静态路由不再生成，访问旧 URL 为 404；工作区回首页 `/` 不变。
  - 用途表收缩为 5 个保留用途；对这些保留用途调用 `llm_gateway` 的模型来源、超时、尝试次数、温度及环境变量覆盖不变；已退役用途名被网关按“未知用途”拒绝，不再有业务调用方传入。
- **Existing data and state**:
  - 浏览器 localStorage：工作区继续使用 `fluxcv_current_user` 与既有工作区 key；旧流程的档案/对话等本地 key 不迁移、不删除，仅移除读写代码。
  - 后端 `backend/data/`：不读取、不写入、不迁移；旧接口内存态 `optimization_sessions` 随路由删除消失，无持久化数据需要处理。
  - 前端构建：`frontend/dist` 在演示构建后按基线命令还原，不提交构建产物变化；测试与 QA 使用临时配置/数据目录。

## Decisions

- **D1 直接删除旧后端路由与模块，不保留 410/兼容开关。** 这些接口已被核心工作区和快照/导出取代，前端旧页面同时删除，保留 410 处理器或开关只会继续维护两套入口。删除后借助管理令牌鉴权对未知路径返回 404，并由测试直接断言 404 与路由表无旧前缀。放弃：返回 410 定制提示（多一套路由与文档）、保留但默认关闭（仍保留死代码和模块导入）。
- **D2 旧模块、模型、缓存与用途一并删除，而不是只取消注册路由。** `modules/resume_gen`、`cache_service`、旧模型和 5 个用途没有核心调用方；继续保留会让全量测试、类型导入和用途表长期背负旧流程。先清理 `models/__init__.py` 与 `routes/__init__.py` 的导出/注册，再删除文件；配置路由仍用 `models/model_config.py`，不受 `models/common.py` 删除影响。`models/schemas.py` 为既有空文件，不在本次清理范围。放弃：保留孤立模块/模型只删路由（死代码仍在、导入链仍可能被测试误用）。
- **D3 后端保留 `/api/profile`、`/api/experience`、`/api/profiles`，只删前端旧调用。** 这些后端接口仍有正式规格（`user-profile`、`workspace-ai` 静态路由顺序）与特征测试，删除会扩大范围；前端旧页面移除后不再调用旧档案流程，`structureExperience` 仍调用 `/api/experience/structure`。放弃：连后端档案接口一起删（违反提案“需保留的现有行为”）。
- **D4 删除整个旧页面目录与只被其引用的组件；首页仅改链接。** 旧页面无可保留入口；`step-indicator`、`markdown-content`、`profile-panel`、`user-selector` 及仅由旧页面链使用的 UI 基础组件一并删除，先确认引用为零再删。首页保留原有内容与 `ModelConfigModal`，5 处 `/onboarding`、`/resume`、`/warehouse` 链接统一改 `/workspace`，不改文案与布局。放弃：把首页重定向到 `/workspace` 或删除首页（违背已确认假设：首页保留模型配置入口）。
- **D5 前端类型与本地存储只保留工作区实际使用部分。** `api-client.ts` 保留健康检查、配置、`structureExperience` 与工作区/点库/选点/缺口/快照/导出方法，删除旧方法及仅旧导出使用的 `requestBlob`；`types/index.ts` 保留模型配置和工作区/点/选点/缺口/快照/导出/迁移类型；`storage.ts` 只保留 `getCurrentUserId`/`setCurrentUserId`。`experience-type.ts` 改为基于 `ProjectType` 或等价字面量联合，保持 `EXPERIENCE_TYPE_OPTIONS` 与 `normalizeExperienceType` 的导出与行为不变，避免导入面板/点录入受影响。删除无引用的 `types/api.ts`、`types/models.ts`，否则会引用已删除类型导致 `tsc` 失败。放弃：保留类型/存储文件中的旧定义（仍带死代码且易被误用）。
- **D6 测试按“保留覆盖、删除旧断言、补删除面断言”迁移。**
  - `test_characterization.py` 保留健康检查、档案/经历、配置与连接测试，删除旧 JD/简历生成用例及无用桩；`test_fixes_batch.py` 移除仅旧语义匹配的 I-002 用例，保留 I-010；`test_llm_call_sites.py` 移除 `gap_star`/`jd_analysis` 旧用例，保留选点、点追问、导入抽取用途断言；`test_llm_config_routes.py` 的清除 Key 用例保留选点 503 与连接测试，不再调用已删的 JD/简历接口。
  - `test_llm_purposes.py` 断言保留用途集合与保留用途默认值，并参数化断言 5 个退役用途名被拒绝；`test_llm_gateway.py` 把旧用途样本替换为保留用途（默认模型路径用 `connection_test`，需要环境变量覆盖/多尝试/同步路径的样本用 `gap_fill` 或 `resume_selection` 等），同步调整温度/超时/尝试次数断言，保持对超时、重试、退避、未配置、脱敏、用量记录与同步路径的覆盖，并确认退役用途同样按未知用途拒绝且不调用模型。
  - 新增 `tests/test_legacy_cleanup.py`：带合法管理令牌参数化请求全部已删路径为 404；旧路径不出现在 `app.routes`；`importlib.util.find_spec` 确认旧 `app.modules.resume_gen`/`app.services.cache_service` 不再可导入；用途表精确为 5 个保留用途。未实现前先让这些删除面测试按预期失败（路由仍返回 200/用途仍存在），再实施删除。放弃：删除旧测试并依赖 grep 证明删除（无回归证据）、保留整份旧测试文件但跳过（死测试仍引用旧模块）。
- **D7 文档与规格在对应阶段更新。** 阶段 3 新增 `legacy-cleanup` 规格（旧入口移除、根入口只指向工作区与模型配置、旧接口 404、用途表仅保留 5 个）并整块修订 `llm-management` 的“用途配置”和“现有行为不变”；阶段 4 更新 `backend/API.md`：删除第 1–5 节，保留第 12 节新 `/api/gap-fill`，重排剩余章节编号并同步第 12 节内“第 9 节”等交叉引用，第 13 节用途表删除 5 个旧用途；阶段 6 经规格同步落到正式规格。放弃：保留旧章节加“已废弃”标注或旧编号留空（继续误导调用方与后续变更）。
- **D8 验证沿用项目真实边界。** 后端全量 pytest 使用临时 `DATA_DIR`/`FLUXCV_ENV_FILE`；前端 `tsc`、`lint`、`build` 全跑，构建后还原清理 `frontend/dist`；浏览器 QA 在临时配置、临时数据副本与本地 OpenAI 兼容桩下验证首页/模型配置、无 Key 核心流程、配置 Key 后 AI 流程、旧 URL 404、旧页面链接不存在及控制台/网络无错误。不新增前端测试框架。放弃：依赖旧基线记录、跳过浏览器 QA 或触碰真实 `.env`/`data/`。

## Compatibility

- 保留的后端接口（健康检查、配置、管理令牌、`/api/profile`、`/api/experience`、`/api/profiles`、点库/标签/结构/选点/缺口追问/快照/导出、工作区 AI）路径、方法、请求/响应字段、错误码与提示保持不变；`/api/experience/structure` 仍先于动态路由注册。
- 保留的 5 个 LLM 用途的默认模型、超时、尝试次数、温度及 `LLM_PURPOSE_<NAME>_*` 环境变量覆盖不变；退役用途无兼容期，网关按未知用途抛错，旧用途环境变量不再被读取。
- 删除的旧接口与旧页面是本次明确的 BREAKING，无灰度/迁移窗口：核心流程已取代旧流程，无保留调用方；首页旧链接在新构建中统一指向 `/workspace`。
- 既有前端 localStorage 数据与后端 `backend/data/` 保持原样，不迁移、不清空；工作区依赖的 key 不变，因此已有用户数据在核心工作区仍可读取。
- 静态导出路由减少 4 个旧页面，`/` 与 `/workspace` 保持可用；旧书签 URL 变为 404。

## Regression Scope

- 后端：全量 `pytest -q tests`，重点覆盖健康检查、配置保存/清除/连接测试、管理令牌、档案/经历、点库草稿/确认/归档/版本冲突、标签、场景模板/结构、选点、缺口追问、快照创建（省略 JD）、导出、导入抽取、工作区 AI 流程、LLM 网关行为与用途拒绝。
- 前端：`npx tsc --noEmit`、`npm run lint`（不新增错误/警告；旧页面既有警告随删除消失）、`npm run build`（静态页数量减少且无旧页面路由）。
- 浏览器 QA：首页加载与模型配置弹窗、首页到 `/workspace` 链接、工作区“返回首页”、无 Key 核心四入口与 JD/缺口/导入 AI 隐藏或降级行为、保存 Key 后 AI 区域与完整核心流程、旧 URL `/chat` `/onboarding` `/resume` `/warehouse` `/jd-input` 404、控制台无报错且无失败请求。
- 数据与工作区保护：`backend/.env`、`backend/data/`、`frontend/dist` 无改动；不暂存 `.claude/`、`.trae/`、`.qoder/`、`skills-lock.json` 等无关既有改动。

## Rollback

- 本变更只删代码/文档/测试，不涉及数据库、缓存持久化、配置格式或用户数据迁移，回退不需要数据恢复。
- 回退方式：在 Git 中 `git revert` 本变更阶段 4 的提交（或合并后的 PR merge commit）即可恢复旧页面、旧路由、旧模块与用途；若已有后续变更，按提交顺序反向 revert。回退后重新运行后端全量 pytest 与前端 `tsc`/`lint`/`build`，构建后还原 `frontend/dist`。
- 浏览器 localStorage 与 `backend/data/` 未被修改，回退后旧页面可继续读取既有本地数据。

## Risks / Trade-offs

- 遗漏旧类型/组件导入或测试引用导致导入、`tsc` 或 pytest 失败 → 先全仓检索引用，再执行删除；以全量 pytest、`npx tsc --noEmit`、`npm run lint` 和残留路径 grep 作为完成证据。
- 网关测试迁移削弱对重试/超时/同步路径的覆盖 → 只替换用途样本名称并显式调整对应断言，保留原有场景数量；新增退役用途拒绝用例并确认未调用模型。
- 管理令牌下未知路径返回 404 与无令牌请求不同 → 删除面测试统一使用带合法管理令牌的 `client` fixture，浏览器 QA 验证静态旧 URL 404；保留接口回归仍按原鉴权测试。
- `frontend/dist` 被构建改写 → 构建后执行基线还原命令并核对 `git status` 与受保护路径无 diff；QA 后再次核对。
- 文档编号重排遗漏交叉引用 → 更新 `API.md` 时检索“第 N 节/`14.x`”并统一调整；阶段 5 做规格一致性检查，阶段 6 同步正式规格。
- 基线或架构/概况文档仍描述旧流程 → 阶段 5 用本次实际命令重跑校验，阶段 7 更新 `baseline.md` 与过期的项目文档；不把历史警告继续当现状。
- 误提交无关既有工作区改动或受保护路径 → 每次提交只按任务 `Files` 精确 `git add`，提交前检查 `git status` 与 `git diff --cached --name-only`。

## Open Questions

无。提案中的两条假设（一并删除旧 `/api/gap/*`；首页保留并改指向 `/workspace`）已确认；删除面与保留面均已核实，无阻塞任务拆分的未决问题。
