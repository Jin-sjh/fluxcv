# Design

## Context

工作区当前只有录入、手动选点、快照、导出四个确定性入口（`frontend/src/app/workspace/page.tsx`），没有 AI 入口；模型配置能力已提供 `GET /api/config` 的 `has_api_key` 与统一网关 `app/services/llm_gateway.py`。后端已有：

- `POST /api/resume-selection/{user_id}`：只读匹配选点，返回要求、模块/项目/推荐点、未覆盖要求、提示和警告；无 Key 为 503 `LLM_NOT_CONFIGURED`，其余 LLM 失败为 502 `LLM_FAILED`，`details` 只带 `reason`（`backend/app/modules/resume_selection/llm.py`）。
- `POST /api/gap-fill/{user_id}/questions` 与 `/answer`：服务端无状态，多轮由前端把 `history`（最多 6 轮，`question` ≤ 500、`answer` ≤ 2000）带回；`jd_text` 不传或 `null` 表示没有，传空白字符串返回 422（`backend/app/models/gap_fill.py:25-71`）；`need_more` 不写库，`proposed` 经点库写入 `source=ai, status=suggested` 点（`service.py`）。
- 点库 `PATCH /api/points/{user_id}/{point_id}` 与 `POST .../status`：版本检查先于保护检查；归档点更新返回 409 `POINT_PROTECTED`，已归档点确认返回 409 `INVALID_STATUS_TRANSITION`，版本不符返回 409 `VERSION_CONFLICT`；人工修改 AI 点后 `source` 变为 `ai_edited_by_human`；只提交实际变化字段才产生新版本（`backend/app/modules/point_library/service.py:270-365`）。
- `POST /api/experience/structure` 仍是旧接口：`raw_input` 从查询参数读取、返回单条 `StarExperience`、路由用宽 `try/except` 把所有异常吞成 500（`backend/app/routes/data_entry/experience.py:49-58`）。此外 `POST /{user_id}` 注册在 `POST /structure` 之前（`:23-27`），Starlette 按注册顺序匹配，实际请求会落入 `add_experience(user_id="structure")` 并写入旧经历；本变更必须把 `/structure` 注册到动态路由之前。前端 `structureExperience` 发送 JSON 请求体（`frontend/src/lib/api-client.ts:149-153`）且无调用方，测试 `backend/tests/test_llm_call_sites.py` 仍按旧 STAR 契约打桩。
- `GET /api/config` 受管理令牌保护，返回 `{success, config: {..., has_api_key}}`；`AdminTokenGate.save` 保存令牌后不重新探测配置（`frontend/src/components/admin-token-gate.tsx:49-57`），需要增加令牌变更通知。

归档经验中与本次直接相关的坑：

- `core-workspace`：改请求模型字段要检查服务层解引用；规格场景必须与实际 UI 字段对齐；新正式规格 Purpose 不能留 TBD；前端缺自动化断言要在规格一致性阶段明确；`distDir: dist`，每次前端验证后必须还原并清理 `frontend/dist`。
- `model-config`：改密钥/权限边界先搜正式规格和旧测试的假设；副作用要有区分对错的回归测试；测试替身要辨明替掉哪一层；配置/LLM 的失败响应不得出现密钥或上游原文；临时外部调用不改全局单例；测试与 QA 用 `FLUXCV_ENV_FILE` 和临时 `DATA_DIR` 副本，不碰真实 `backend/data/`；阶段 5 以本次实际命令结果校正基线。

## Goals / Non-Goals

**Goals:**

- 仅在服务端配置 LLM Key 时展示 AI 增强区域，无 Key 时隐藏且不干扰核心四个入口；保存/清除管理令牌后无需刷新即可重新判断。
- 让 JD 匹配、缺口追问、导入抽取形成可用闭环：预览/推荐 → 人工确认 → 草稿点进入点库 → 可在手动选点中使用。
- 修复并扩展导入抽取接口为统一网关驱动的 JSON 契约，输出可预览、可编辑的项目信息和多条点草稿，并修正路由顺序使接口可达。
- 所有写入只经现有点库接口；匹配只读、追问 `need_more` 不写库、导入保存前不写库、不触碰旧档案。

**Non-Goals:**

- 不删除或修改旧页面、旧接口、旧前端调用及其测试（留待下一个变更）。
- 不按用途选模型、不支持多用户或每人自带 Key、不做真实调用 LLM 的自动化测试。
- 不新增点库状态、状态转换或来源规则；不新增点库/缺口/匹配后端接口。
- 不改 `resume-selection`、`gap-fill`、`llm-management` 的密钥边界与用途配置；`llm-management` 仅将“现有行为不变”需求补充 `data-entry` 抽取接口的例外。

## Impact Analysis

- **Direct changes**:
  - 后端：`backend/app/models/experience_structure.py`（新增抽取请求/响应/宽松 LLM 输出模型并导出到 `models/__init__.py`）、`backend/app/exceptions.py`（新增 `ExperienceStructureException`）、`backend/app/modules/data_entry/experience_service.py`（重写 `structure_experience` 与输出清洗）、`backend/app/routes/data_entry/experience.py`（把 `/structure` 注册到 `/{user_id}` 之前，改 JSON 请求体与响应模型，移除宽 `try/except`）、`backend/tests/test_experience_structure.py`（新增）、`backend/tests/test_workspace_ai_flow.py`（新增点库流程 API 级测试）、`backend/tests/test_llm_call_sites.py`（更新抽取用例）、`backend/API.md`。
  - 前端：`frontend/src/types/index.ts`、`frontend/src/lib/api-client.ts`、`frontend/src/lib/admin-token.ts`、`frontend/src/components/admin-token-gate.tsx`、`frontend/src/app/workspace/page.tsx`，新增 `frontend/src/app/workspace/ai-panel.tsx`、`jd-match-panel.tsx`、`gap-fill-panel.tsx`、`import-panel.tsx`、`draft-review-panel.tsx`。
  - 规格（阶段 3）：新增 `workspace-ai`；修改 `core-workspace` 的“无 Key 时工作区可用”需求；修改 `llm-management` 的“现有行为不变”需求，补充 `/api/experience/structure` 的例外说明（密钥边界与用途配置不变）。
- **Upstream / downstream and interfaces**:
  - `POST /api/experience/structure` 是 **BREAKING** 变更：请求从查询参数改为 JSON `{raw_input}`，响应从 `{success, structured: STAR}` 改为项目信息 + 点草稿；同时修正路由顺序使其不再落入 `POST /{user_id}`。唯一前端调用方 `apiClient.structureExperience` 同步更新，后端旧测试 `test_experience_structuring_uses_its_purpose` 同步更新。`test_admin_auth.py` 继续覆盖同一路径无令牌 401（鉴权在请求体解析前）。
  - 新增前端调用：`POST /api/resume-selection/{user_id}`、`POST /api/gap-fill/{user_id}/questions`、`POST /api/gap-fill/{user_id}/answer`、`PATCH /api/points/{user_id}/{point_id}`、`POST /api/points/{user_id}/{point_id}/status`，均只调用既有契约。
  - `GET /api/config` 只读用于判断 `has_api_key`，不写配置、不把密钥放入浏览器状态或存储；`AdminTokenGate` 保存/清除令牌时派发同一窗口事件供工作区重新探测。
- **Existing data and state**:
  - 不新增/迁移点库数据结构；AI 区域不改变现有工作区点库加载、选中点、快照状态。
  - 导入保存经现有 `createProject`/`createPoint` 写入 `status=draft`（`actor` 缺省为 human，`source=human`；现有接口的 `actor=ai` 只能产生 `suggested`，本次不改该规则）。
  - 缺口追问 `proposed` 的点由后端既有逻辑写入 `source=ai, status=suggested`，前端只刷新点库并展示。
  - 测试用临时 `DATA_DIR` 与临时 `FLUXCV_ENV_FILE`；不触碰真实 `backend/data/`、`backend/.env`；前端验证后还原清理 `frontend/dist`。

## Decisions

### D1 AI 区域布局与 Key 检测

- 在工作区页顶部说明与四个 tab 之间放一个默认折叠的 `AiPanel`（Card），展开后内含四个子区：JD 匹配选点、缺口追问补点、导入抽取、AI 草稿审阅。现有四个 tab、`?tab=` 行为与既有组件不变。
- 页面挂载及收到管理令牌变更事件时评估配置：先检查本地 `getAdminToken()`，无令牌时直接隐藏 AI、不发起配置请求（避免清除令牌后额外触发 401 弹窗）；有令牌时调用 `apiClient.getModelConfig()`，仅当响应 `success === true && config?.has_api_key === true` 时渲染 AI 区域；判断错误（如误读顶层 `has_api_key`）会导致 AI 区永不出现或误显示。请求失败（401/403/网络/其他）或 `has_api_key !== true` 时不渲染 AI 区域，不在 AI 区域展示错误块，不阻塞核心四入口。
- 401/503 对 `AdminTokenGate` 的全局提示与核心请求一致，不额外屏蔽：无令牌时与 `listProjects/listPoints` 一样弹出令牌输入/提示；令牌保存后不刷新页面也应看到 AI 区域。为此 `AdminTokenGate.save`/`clear` 派发 `ADMIN_TOKEN_CHANGED_EVENT`（常量放在 `frontend/src/lib/admin-token.ts`），工作区监听并重新探测配置（清除令牌后探测失败即隐藏 AI）。不复用 `useModelConfig`，因为其失败会 `console.error` 且无令牌变更重试。
- 父级向 `AiPanel` 传 `userId/projects/points/libraryLoading/libraryError/onRefreshLibrary/onSelectTab/onBringInRecommendedPoints(pointIds)`；匹配结果带入选中点由父级回调重拉点库并更新 `points`/`selectedPointIds`，草稿审阅刷新走 `onRefreshLibrary`，子区不各自复制点库状态。
- **放弃的选项**：新增第五个顶层 tab（改变现有四入口布局与 `?tab=` 语义）；始终显示但禁用/置灰（无 Key 时出现多余 AI 痕迹且需要错误态）；把 `/api/config` 改为公开接口（改变管理令牌边界）。

### D2 导入抽取接口契约与输出清洗

- 请求：`ExperienceStructureRequest`（`extra="forbid"`）含 `raw_input: str`，去首尾空白后非空且 ≤ 10000 字；不满足由 Pydantic/FastAPI 返回 422，不调用 LLM。上限与现有 JD 文本输入保持一致。
- 响应：`ExperienceStructureResponse` 直接返回：
  - `project: {name, organization, role, time, type}`，`type` 为六种 `ProjectType` 之一；
  - `points: [{line, tags, metric?}]`，至少 1 条可用草稿，不含 id/status（保存时才由点库接口生成）。
- LLM 输出：经 `llm_gateway.structured("experience_structuring", ...)`，使用**宽松承接模型** `LLMExperienceDraft`（`project: Any = None`、`points: List[Any] = []`，并对 `points` 为 `null` 时归一为 `[]`），避免单个坏点或非法类型触发网关整体 `invalid_output`。提示词沿用 `gap_fill/prompts.py` 的数据块边界约定，明确把 `raw_input` 当作待整理数据、只输出约定的 JSON 键；服务层只采信输入与清洗后的结构。
- 服务层逐项清洗（对每个字段 `isinstance` 防护，不对非字符串直接 `strip`）：
  - 项目：`project` 必须是对象；字段做换行/控制字符折叠与去空白；`name` 必须是非空字符串，否则 `invalid_output`；`organization/role/time` 非字符串按空串；`type` 不在六种合法字符串内回退 `other`。
  - 点：最多保留 10 条（超出的后续项忽略）；每条必须是对象；`line` 必须是非空字符串，折叠空白后 ≤ 2000 字（与手动点输入一致），不合格丢弃该条；`tags` 非列表按空，逐项取非空字符串、去空白、≤ 20 字、去重，最多 5 个，其余丢弃但保留该条；`metric` 非字符串或去空白后为空→`null`，超过 100 字→`null`；同批按 `line_key`（空白折叠、忽略大小写）去重保留第一条；清洗后无可用点→`invalid_output`。
- 错误映射：新增 `ExperienceStructureException`；`GatewayError` 的 `not_configured`→503 `LLM_NOT_CONFIGURED`，`timeout`/`upstream_error`/`invalid_output`→502 `LLM_FAILED` 且 `details={"reason": kind}`；消息与 `resume_selection` 同形，响应与错误详情不回显上游原文或密钥；日志经 `llm_redact` 脱敏，仅保证不含密钥（非密钥上游文本按网关既有规则保留）。移除路由旧宽 `try/except` 500。
- 前端展示 LLM 失败时使用固定中文提示（503：未配置密钥；502：按 reason 的固定中文提示，如超时/服务失败/返回格式问题），不直接展示上游文本；服务端 422 时由本地校验先拦截，极端情况下显示固定“输入不符合要求”而非 `[object Object]`。
- **放弃的选项**：保留 `{success, structured}` 包装和旧 STAR 字段（不能表达项目信息与多条点草稿，且提案已要求 BREAKING）；严格 Pydantic 模型直接校验 LLM 输出（坏项会整体 502，无法执行逐项丢弃）；跨模块复用 `resume_selection.llm.call_llm`（其抛 `ResumeSelectionException`，领域语义不符；保留独立异常但复用相同消息/`details`/脱敏做法）；返回额外 warnings 字段（提案未要求，坏项静默丢弃，全部无效按 `invalid_output`）。

### D3 导入预览、编辑与保存

- 导入子区：粘贴原文（≤10000 字，本地校验非空/上限后再调用）→ 调抽取接口 → 展示可编辑的项目信息（名称、组织、角色、时间、类型下拉）和点草稿列表（每行 `line`、逗号分隔 `tags`、可选 `metric`），支持增删点、放弃预览。未触发保存时不调用任何写接口，不写旧档案。
- 保存前本地校验：项目名称非空、至少 1 条点且每条 `line` 非空且 ≤2000、metric ≤100；tags 复用按中英文逗号解析去重；`metric` 空串转 `null`。保存中禁用按钮防重复提交。
- 保存通过现有点库接口顺序执行：先 `createProject` 一次，再逐条 `createPoint`，请求带 `status: "draft"`。由于非事务，前端维护明确的**部分保存态**：
  - `savedProjectId` 一旦创建成功即保留，项目字段随即只读，不重复建项目；已成功保存的点行做标记并只读，后续重试只补建未保存的点。
  - 任意写请求成功或失败后都调用 `onRefreshLibrary`，让父级点库与 AI 草稿审阅立即看到已写入记录；若项目已创建但点全部失败，项目保留并可见，提示“项目已创建，N 条点尚未保存，可重试补存或到点库处理”。
  - 重试前调用既有 `listPoints(userId)` 并按 `project_id === savedProjectId` 过滤出该项目现有点（不新增后端接口），按 `line_key` 对比未保存行；若发现同项目已有相同描述（包括上次响应丢失但实际写入成功），标记为已保存并跳过，避免重复点。
  - 全部成功后清空预览并提示已保存条数与“可在 AI 草稿审阅中确认”；部分保存后放弃预览时明确提示“已保存 N 条草稿点会保留在点库，不会被删除”，仅丢弃未保存内容。取消/放弃发生在任何写请求成功之前时不写入点库。
- **放弃的选项**：新增后端批量保存接口（提案明确不新增点库接口且要复用现有写入与标签归一/保护规则）；失败时全部回滚删除（需要新增删除编排与清理失败处理，超出范围）；失败时不刷新点库（界面与父级状态会脱节）。

### D4 JD 匹配选点与带入手动选点

- 输入 JD 文本（本地校验去空白非空、≤10000 字）和可选场景（选项：不指定/校招 `campus_recruit`/实习 `internship`/社招 `social_recruit`；不指定时不传 `scenario`），调用 `POST /api/resume-selection/{user_id}`；只发送 `jd_text` 与有值时的 `scenario`，避免 `extra="forbid"` 422。
- 展示 `jd_requirements`、按 `modules`→项目→推荐点的 line/tags/metric/reason/matched_requirements、项目 reason、`uncovered_requirements`、`hints`、`warnings`。已知 hint 码映射中文说明（`LOW_POINT_COVERAGE`、`NOTHING_SELECTED`），未知码原样显示；warnings 显示 message。
- 错误处理：503/502 用与 D2 一致的固定中文提示；400 `SCENARIO_REQUIRED`/`NO_CANDIDATE_POINTS` 显示固定可读中文说明；其他错误用 `errorMessage`。匹配失败不清空已有点库/选择。
- “带入手动选点”：由父级回调统一处理——点击时父级调用 `listPoints(userId)` 获取最新点库并更新父级 `points`，把匹配响应中仍存在且 `status` 为 `confirmed`/`locked` 的点 id 与当前 `selectedPointIds` 去重合并，再切到手动选点 tab；若有点被排除或全部不可带入，显示排除数量/不可带入提示。不自动写库、不创建快照、不改动点库。允许把全部可用推荐点一并带入，用户可在手动选点中取消勾选。
- `uncovered_requirements` 每项提供“用此要求补点”入口：把该要求文本与当前 JD 文本预填到缺口追问子区并切换子区（仅前端状态传递，无写入）。
- **放弃的选项**：带入时替换已有选择（可能误清用户当前选择）；只在 AI 子区自行拉取点库而不更新父级（手动选点可能看不到新带入点）；匹配后自动创建快照（违反只读和提案决策 E）。

### D5 缺口追问多轮与历史映射

- 子区输入：目标项目（必选，来自 `projects`，空时提示先创建项目）、需求文本（本地校验去空白非空、≤200）、可选 JD 文本（≤10000；空时不发送该字段或发送 `null`，**不发送空字符串**，否则后端 422）。
- “获取追问”调用 `/questions`，请求只含 `requirement`、`project_id` 与非空时的 `jd_text`；展示返回的 2–3 条追问，清空本次回答、`history`、`follow_up` 与上轮结果。提问不写库。
- 回答（本地校验去空白非空、≤2000）调用 `/answer`，请求含 `requirement`、`project_id`、非空时的 `jd_text`、`answer`、`history`：
  - `history` 最多保留最近 6 轮，超出丢弃最早轮次，保证符合后端上限；只有请求成功后才把本轮问题与回答追加到历史：本轮问题文本为当轮展示的追问（首轮为 2–3 条追问拼接；`need_more` 轮为该轮 `follow_up`），若超过后端 `GapTurn.question` 500 字上限则截取前 500 字；`answer` 为本次提交的回答；
  - 每轮 `GapTurn` 的 `question`/`answer` 在发送前保证非空且在长度上限内；
  - `need_more`：展示 `follow_up`，并展示返回的 warnings（如有）；不新增点、不刷新点库；用户继续回答即带历史多轮提交；
  - `proposed`：展示返回的新 `suggested` 点（line/tags/metric）与 warnings（code+message），调用 `onRefreshLibrary` 刷新点库，结束本轮追问；不重复提交。
  - 失败：展示固定错误提示（同 D2 的 503/502 处理；其他用 `errorMessage`），保留当前问题、历史与回答内容以便重试，不改变点库。
- 更改项目或重新获取追问时重置本次会话状态。提供“开始新追问”清空结果。
- **放弃的选项**：只提交单条合并回答而不带 `history`（违反验收 4，且后端数字核对会丢失前几轮回答中的数字）；逐条追问分别调用 `/answer`（会在只回答部分问题时过早产生补点）；空 JD 发送 `jd_text: ""`（后端会稳定返回 422）。

### D6 AI 草稿审阅与确认

- 子区列出父级 `points` 中 `status` 为 `draft` 或 `suggested` 的点，按项目分组（项目名来自 `projects`，缺失时显示项目 id），显示状态标签与当前字段。`listPoints` 默认不含归档点，因此正常列表不包含归档点。
- 每行可编辑 `line`（非空、≤2000）、`tags`（逗号/中文逗号解析去重）、`metric`（≤100、空→null）。保存调用 `PATCH /api/points/{user_id}/{point_id}`：**只提交相对该行原始值真正发生变化的字段**（如 `metric` 清空时显式传 `null`），带当前 `version` 作为 `expected_version`；无变化时不发 PATCH。成功后用响应更新行内值、原文值与 version（标签归一结果以响应为准）。
- 确认调用 `POST /api/points/{user_id}/{point_id}/status`，`{action: "confirm", actor: "human", expected_version}`。若行内有未保存修改，确认前先执行 PATCH 并用返回的新 version 再确认；保存成功但确认失败时，错误提示明确“修改已保存，但确认失败”，并刷新行内状态/点库；保存失败则停止确认并显示错误。成功后刷新点库，该点变为 `confirmed` 并从待审阅列表消失、可在手动选点中勾选。
- 错误展示：点库保护/状态/版本错误均为 409（`POINT_PROTECTED` 归档点更新、`INVALID_STATUS_TRANSITION` 对已确认/归档点确认、`VERSION_CONFLICT` 版本不符）及 404 等；用 `errorMessage(error)` 显示在 `role="alert"` 块，并在版本冲突/保护拒绝后调用 `onRefreshLibrary` 获取最新数据，不绕过保护规则。验收 7 的“归档点、被保护点拒绝”验证路径：在草稿审阅列表加载后，通过另一标签页或接口归档该点（或修改其版本），回到原页面点击保存/确认，断言出现 409 错误提示并刷新列表。不新增状态规则，不改 `source` 转换逻辑。
- **放弃的选项**：把编辑与确认做成一步自定义接口（需改点库契约）；每次保存都发送全部字段（点库按 `model_fields_set` 判变化，会无谓新增版本并把 AI 点来源改为 `ai_edited_by_human`，违背“无改动不算写入”）；确认前不保存修改（会丢失用户刚编辑的内容或造成用户误以为已保存）。

### D7 前端 API 与类型命名

- `frontend/src/types/index.ts` 新增：`ExperienceStructureRequest/Response`（含 `ExperienceDraftProject/Point`）、`ResumeSelectionRequest/Response` 及子结构、`GapQuestionsRequest/Response`、`GapAnswerRequest/Response`、`GapTurn`、`GapWarning`、`PointUpdate`、`StatusChange`。字段名与后端 Pydantic 模型逐字一致；`jd_text` 类型为 `string | null | undefined`，`history[].question/answer` 与前端上限常量对齐，`PointUpdate` 字段均可选、`metric` 允许 `null`。
- `frontend/src/lib/api-client.ts`：更新 `structureExperience(data: ExperienceStructureRequest)` 的请求/响应类型；新增 `selectPointsByJd(userId, data)`、`askGapQuestions(userId, data)`、`submitGapAnswer(userId, data)`、`updatePoint(userId, pointId, data)`、`changePointStatus(userId, pointId, data)`。不改名或删除旧 `/api/gap/*` 方法，避免影响尚未清理的旧页面。
- `frontend/src/lib/admin-token.ts` 导出 `ADMIN_TOKEN_CHANGED_EVENT`；`AdminTokenGate` 在保存与清除令牌时派发窗口事件。
- **放弃的选项**：复用旧 `getGapQuestions/fillGap` 名称指向新路径（旧页面仍用旧路径，同名会造成混淆和行为变化）。

### D8 测试与验证策略

- 后端新增 `backend/tests/test_experience_structure.py`：
  - 路由与请求校验：`POST /api/experience/structure` 命中抽取接口而不是 `POST /{user_id}`，且不会给 `user_id="structure"` 写入经历；空/空白/超长/缺字段/多余字段/畸形 JSON 返回 422 且不调用 LLM；无令牌仍 401（既有 `test_admin_auth.py` 覆盖）。
  - 输出清洗：stub `llm_gateway.structured` 返回构造的 `LLMExperienceDraft`，覆盖成功返回项目信息与多条 `line/tags/metric`、空行/重复行/坏标签/超长项丢弃、类型非法回退 `other`、无有效点按 `invalid_output`。
  - 失败分类与用途：在 client 层（`llm_service.get_async_openai_client`）打桩并设置测试 Key，经真实网关覆盖上游错误/超时/坏 JSON→502 `LLM_FAILED` 且 `details.reason` 对应、响应与错误详情不含上游文本或密钥、日志不含密钥、usage 记录 purpose=`experience_structuring`；失败分类用例可用 `LLM_PURPOSE_EXPERIENCE_STRUCTURING_MAX_ATTEMPTS=1` 避免真实退避等待（网关测试夹具仍需验证重试时单独覆盖）；无 Key 用例依赖 `conftest.py` 清空 Key 走真实网关断言 503 `LLM_NOT_CONFIGURED`。更新 `test_llm_call_sites.py::test_experience_structuring_uses_its_purpose` 为新契约与 purpose 断言。
- 后端新增 `backend/tests/test_workspace_ai_flow.py`（只调用既有接口，按接口级集成测试组织）：在临时 `DATA_DIR` 下通过 `POST /api/points/{uid}/projects`、`POST /api/points/{uid}`（`status=draft`，缺省 human 来源）创建项目与多条草稿点，验证列表出现 `draft`；PATCH 描述/标签/量化结果（只传变化字段，验证版本递增且 `source` 仍为 `human`），POST status confirm 验证变为 `confirmed` 且可按 `confirmed` 被点库/选点候选范围接受；另建 `actor=ai` 的 `suggested` 点，人工 PATCH 验证 `source` 变为 `ai_edited_by_human`；同时验证归档点更新/确认、受保护与版本冲突返回 409 且状态不变。导入保存与取消中的“取消不写库”属前端行为，由 CP3 浏览器 QA 取证。
- 前端无自动化测试框架：每步运行 `npx tsc --noEmit`、`npm run lint`、`npm run build`，build 后执行 `git restore --source=HEAD --worktree -- frontend/dist && git clean -fd -- frontend/dist`；记录并对比改动前后错误/警告数量（基线与实际可能已变化）。CP3 用临时 `FLUXCV_ENV_FILE`、临时 `DATA_DIR` 副本和本地 OpenAI 兼容桩服务（不动真实 `.env`/`backend/data`），在浏览器验证验收 1–7：无 Key 隐藏且核心四流程可用、有 Key（含保存管理令牌后无需刷新）展开 AI 区域后显示三入口与草稿审阅、匹配展示/带入且不写库不建快照、追问 need_more/proposed/warnings/多轮 history、导入预览编辑/保存产生 draft/取消不写/旧档案不变、草稿编辑确认/无改动不新增版本、归档或版本变化导致的拒绝错误展示。
- 验收条件到验证方式映射：1–5、7 由 CP3 浏览器 QA + 对应后端测试（抽取 5、点库确认 7）；6 的保存/草稿形成由后端流程测试 + 浏览器 QA 检查保存与取消分支；8 由新增/更新后端测试与全量 pytest 证明（前端分支在 QA 留存可验证证据）；9 由前端三项命令与 `backend/API.md` 更新证明；10 由阶段 5/6 的 git 状态检查证明。
- **放弃的选项**：新增前端单测框架（超出范围且当前项目无框架）；后端测试真实调 LLM（违反基线）；全部用例 stub 网关（会绕过真实网关的无 Key、分类与脱敏路径，测试替身层次必须与目的匹配）。

## Compatibility

- `resume-selection`、`gap-fill`、点库、模型配置接口与正式规格保持不变；本次只新增前端调用方并按既有字段要求取值。
- `llm-management` 的“现有行为不变”需求在阶段 3 增加 `/api/experience/structure` 例外（该接口按本提案已确认的 BREAKING 契约调整），其密钥边界、用途配置与统一入口需求不变。
- 工作区四个核心入口在无 Key 与有 Key 情况下都可正常使用；AI 区域新增在独立组件中，不改变现有 `?tab=` 与点库/快照状态。
- 旧页面、旧接口、旧前端 AI 方法与其测试不删除、不修改行为。`/api/experience/structure` 的破坏性变更仅影响无实际调用方的前端方法 `structureExperience` 及相关测试，随本变更同步更新；`backend/API.md` 同任务更新。
- 无数据迁移、无配置格式变化、无点库状态规则变化；导入保存的 `draft` 与默认 `source=human` 沿用现有点库模型，缺口补点沿用 `source=ai, status=suggested`。

## Regression Scope

- 工作区无 Key：四个入口、录入创建项目/点、迁移、手动选点、快照创建（含无 JD）、导出、点库刷新与错误提示。
- 有 Key 时 AI 区域新增后仍不影响上述流程；切换 tab、刷新页面、`?tab=` 初始定位、`selectedPointIds` 清理逻辑；保存/清除管理令牌后的探测与门禁交互。
- 点库已有行为：标签归一/待归位、人工修改 AI 点后的来源转换、`confirmed/locked` 可选而 `draft/suggested/archived` 不可选、版本冲突与受保护拒绝、缺省 `status=confirmed` 的人工新建、归档点不出现在默认列表。
- 动态路由修正后旧 `/api/experience/{user_id}` 的增删查行为不变（不因 `/structure` 调整而回归；测试覆盖动态路由用户 id 非 `structure` 的情况）。
- 既有旧页面/旧接口调用不因本次类型或客户端改动报错或改变请求；`tsc --noEmit` 全局通过。
- 后端全量测试（含 `test_characterization.py`、`test_admin_auth.py`、点库/缺口/匹配/网关测试）与前端构建产物还原。

## Rollback

- 本变更不涉及数据库结构迁移、不修改存量数据格式；回退代码提交即可撤销。导入/缺口创建的点属于用户点库数据，不会自动删除；回退后这些 `draft`/`suggested` 点保留在点库中，但工作区没有 AI 草稿审阅入口且手动选点不接受这两种状态，需通过既有状态接口确认或重新应用本变更后处理。
- 抽取接口为破坏性变更：回退后端提交会恢复旧代码（旧 `POST /structure` 受动态路由抢先匹配，也没有调用方依赖）；前端 AI 区域回退后工作区回到四个核心入口。无存量兼容窗口。
- 测试与 QA 均在临时目录副本和本地桩服务上进行，不涉及生产数据或外部系统状态回退；若 QA 临时修改了临时副本，直接丢弃临时目录即可。回退路径在临时数据副本上演练确认（核心四流程与旧页面可正常打开）。

## Checkpoints

- **CP1（后端抽取接口完成）**：完成 D2 的模型/服务/路由顺序/异常/测试与 `backend/API.md` 更新；全量后端 pytest 通过；停下等用户确认并记录代码恢复点。
- **CP2（前端 AI 入口与闭环完成）**：完成 D1、D3–D7 的类型/客户端/令牌事件/组件与工作区集成；`tsc --noEmit`、`npm run lint`、`npm run build` 通过并还原清理 `frontend/dist`；停下等用户确认并记录代码恢复点。
- **CP3（验证与回归收尾）**：在临时环境完成浏览器 QA（验收 1–7）与验收 8–10 证据收集（后端全量测试、前端三项检查、真实 `.env`/`backend/data/`/`frontend/dist` 无改动）；更新验证记录后停下等用户确认进入阶段 5。

## Risks / Trade-offs

- LLM 输出不稳定（坏 JSON、空项目、空点、非法类型、超长/混合类型字段）→ 网关分类 + 宽松承接 + 逐项 `isinstance` 清洗与 `invalid_output` 兜底；测试覆盖各坏项分支；提示词用数据块边界隔离输入。
- 原 `/structure` 被动态路由遮蔽 → 先注册静态路由并新增路由级测试断言命中抽取接口且不写 `user_id="structure"` 旧经历。
- 缺口一次返回 2–3 个问题但 `history[].question` 限制 500 字，且可选 JD 空串会 422 → 首轮拼接截取 500 字、后续轮次用 `follow_up`（≤300）、历史保留最近 6 轮；前端空 JD 省略字段或传 `null`。
- 导入保存非事务，部分失败可能留下项目或部分草稿 → 锁定已保存项目/行、失败后即刷新父级点库、重试前按 `line_key` 对账避免重复，提示已保留内容与未保存数量。
- 匹配响应到点击带入之间点库可能变化 → 父级重新拉取 `listPoints` 并更新自身 `points` 后只合并仍为 `confirmed`/`locked` 的点，提示排除数量。
- 草稿编辑未改动却写入导致多余版本/来源变化；并发冲突/归档 → 只 PATCH 变化字段、无变化跳过；更新与确认带 `expected_version`，409 错误展示并刷新点库，不绕过保护规则。
- 首次输入管理令牌后 AI 区域不出现或配置判断错误 → `GET /api/config` 返回结构判断 `success && config.has_api_key`，监听令牌变更事件重新探测。
- 错误信息泄露上游内容或密钥 → 仅返回分类 `reason`，固定中文前端提示，后端测试断言响应与错误详情不含密钥与上游原文、日志不含密钥；前端本地校验与固定 422 提示避免 `[object Object]`。
- 前端验证改写 `frontend/dist` → 每次 build/lint 后固定还原清理命令并纳入验收检查。
- 抽取接口 BREAKING 与 `llm-management` 规格冲突 → 设计已列明阶段 3 同步修改“现有行为不变”需求例外；旧测试/API.md 同一任务更新。

## Open Questions

无。所有影响验收条件和任务拆分的取舍已在 D1–D8 中写明；阶段 3 规格变更需同步 `llm-management` 的例外说明，已在本设计 Compatibility 中确定，不改变实现任务范围；组件内部排版和文案措辞等实现细节不改变验收与任务范围。
