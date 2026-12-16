# Tasks

验证命令：
- 后端全量：`cd backend && ./venv/Scripts/python -m pytest -q tests`
- 后端单文件：`cd backend && ./venv/Scripts/python -m pytest -q tests/<文件>`
- 前端类型检查：`cd frontend && npx tsc --noEmit`
- 前端 Lint：`cd frontend && npm run lint`
- 前端构建：`cd frontend && npm run build`，结束后必须执行 `git restore --source=HEAD --worktree -- frontend/dist && git clean -fd -- frontend/dist`
- 提交信息检查：`sh tools/check-commit-msg.sh --range <范围>`
- 测试使用 `conftest.py` 临时 `DATA_DIR` 与清空后的 LLM Key，不得读写真实 `backend/data/` 或真实 `backend/.env`；浏览器 QA 使用 `FLUXCV_ENV_FILE` 指向临时 env 副本与临时 `DATA_DIR`。

## 1. 后端导入抽取接口（CP1）

- [x] 1.1 实现抽取请求/响应模型、宽松输出清洗与单元测试
  - Files: `backend/app/models/experience_structure.py`（新建）、`backend/app/models/__init__.py`、`backend/app/exceptions.py`、`backend/app/modules/data_entry/experience_service.py`、`backend/tests/test_experience_structure.py`（新建）
  - Steps:
    - 先写 `test_experience_structure.py` 中服务层/模型用例并运行确认失败：`ExperienceStructureRequest` 禁止多余字段、`raw_input` strip 后非空且 ≤10000；宽松模型 `LLMExperienceDraft` 承接 mixed types / `points: null`；清洗覆盖项目名为空→`invalid_output`、非法 type→`other`、非字符串 organization/role/time→空串、空行/重复行（`line_key`）丢弃、line 空或 >2000 丢弃、tags 单个 ≤20 且最多 5、metric 空串/>100/非字符串→`null`、最多 10 条、清洗后无有效点→`invalid_output`。
    - 新增 `ExperienceStructureRequest`、`ExperienceStructureResponse`、项目/点草稿响应模型与 `ExperienceStructureException`（或 `GatewayError` 分类入口），在 `models/__init__.py` 导出。
    - 在 `experience_service.py` 实现经 `llm_gateway.structured`（purpose=`experience_structuring`）调用与逐项 `isinstance` 清洗，不写点库/旧档案；提示词使用数据块边界，不把原文写入错误信息。
    - 运行新增单测与相关点库/旧经历测试。
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_experience_structure.py`；`cd backend && ./venv/Scripts/python -m pytest -q tests`
  - Depends on: 无

- [x] 1.2 修复抽取路由顺序与 JSON 契约、错误分类并更新调用点测试
  - Files: `backend/app/routes/data_entry/experience.py`、`backend/tests/test_experience_structure.py`、`backend/tests/test_llm_call_sites.py`
  - Steps:
    - 先补充路由/接口测试并确认失败：`POST /api/experience/structure` 合法 JSON 返回 `{project:{name,organization,role,time,type},points:[...]}` 且不写入 `user_id="structure"` 旧经历；空/空白/超长/缺字段/多余字段/畸形 JSON 返回 422 且不调用 LLM（打桩 LLM 客户端断言零调用）；无管理令牌返回 401；未配置 Key 走真实网关返回 503 `LLM_NOT_CONFIGURED`；上游超时/错误/无效输出/清洗后无点返回 502 `LLM_FAILED` 且 `details` 只含对应 `reason`（测试可设 `LLM_PURPOSE_EXPERIENCE_STRUCTURING_MAX_ATTEMPTS=1` 提速）；响应与错误详情不含测试密钥与上游原文，`caplog` 不含测试密钥；usage purpose 为 `experience_structuring`；`.env`/真实数据不触碰。
    - 调整 `routes/data_entry/experience.py`：把 `@router.post("/structure")` 注册在 `@router.post("/{user_id}")` 之前；从 JSON 请求体接收 `ExperienceStructureRequest`；移除宽 `try/except` 500，按 `GatewayError.kind` 映射 503/502（消息格式与 `resume_selection/llm.py` 一致，上游原文仅脱敏日志）；不改其他旧接口行为。
    - 更新 `test_llm_call_sites.py` 中原 `story/structure` 调用断言为新请求/响应契约，保留其他测试用途不变。
    - 运行路由相关测试与全量后端测试。
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_experience_structure.py tests/test_llm_call_sites.py`；`cd backend && ./venv/Scripts/python -m pytest -q tests`
  - Depends on: 1.1

- [x] 1.3 更新导入抽取接口文档
  - Files: `backend/API.md`
  - Steps: 将 `POST /api/experience/structure` 说明改为 JSON `{raw_input}`（≤10000 字、禁止多余字段）、成功返回项目信息（合法 type 六种之一）与多条点草稿（`line/tags/metric?`）、422 校验失败、503 `LLM_NOT_CONFIGURED`、502 `LLM_FAILED`（`reason` 为 timeout/upstream_error/invalid_output）、受管理令牌保护与不泄露密钥/上游原文；其他接口文档不动。
  - Verify: 人工核对 `backend/API.md` 对应小节与实际接口一致。
  - No test needed: 仅文档更新，行为由 1.1–1.2 测试覆盖。
  - Depends on: 1.2

- [x] 1.4 补充 AI 流程依赖的点库行为测试
  - Files: `backend/tests/test_workspace_ai_flow.py`（新建）
  - Steps:
    - 用既有项目/点/状态接口在临时 `DATA_DIR` 测试：新建项目后 `POST /api/points/{user_id}` 以 `status=draft`、不传 `actor` 创建的点 `source=human`；人工 PATCH 该 draft 点后 `source` 仍为 `human`；confirm 后状态 `confirmed` 且默认可选点列表可见（未归档）。
    - 用 `actor=ai` 创建 `source=ai,status=suggested` 点，人工 PATCH 后 `source` 变为 `ai_edited_by_human`，confirm 后 `status=confirmed`。
    - 覆盖归档点更新返回 409 `POINT_PROTECTED`、归档点确认返回 409 `INVALID_STATUS_TRANSITION`、`expected_version` 不匹配返回 409 `VERSION_CONFLICT`，且后端状态/版本不变。
    - 覆盖无变化 PATCH 不递增 version（按 `model_fields_set` 判定）。
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_workspace_ai_flow.py`；`cd backend && ./venv/Scripts/python -m pytest -q tests`
  - Depends on: 1.1

- [x] 1.5 CP1 后端集成检查并记录恢复点
  - Files: `.viberigor/changes/workspace-ai/verification.md`、`.viberigor/state/workflow-state.md`
  - Steps:
    - 运行全量后端测试并记录结果到 `verification.md` 的“任务验证”。
    - 确认 `backend/app/routes/data_entry/experience.py` 路由顺序与错误映射无回归、`git status` 不包含 `backend/.env` 或 `backend/data/` 改动。
    - 在 `verification.md` 记录任务起点提交与 CP1 代码恢复点；向用户报告本段完成的任务、验证结果与恢复点，等待确认后再进入前端。
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests`
  - Depends on: 1.2、1.3、1.4

## 2. 前端 AI 增强接入（CP2）

- [x] 2.1 补充前端 AI 类型、API 方法与令牌变化事件
  - Files: `frontend/src/types/index.ts`、`frontend/src/lib/api-client.ts`、`frontend/src/lib/admin-token.ts`、`frontend/src/components/admin-token-gate.tsx`
  - Steps:
    - 在 `types/index.ts` 新增 `ExperienceStructureRequest/Response`、`ExperienceDraftProject/Point`、`ResumeSelectionRequest/Response`（含 `jd_requirements/modules/project/points/reason/matched_requirements/uncovered_requirements/hints/warnings`）、`GapQuestionsRequest/Response`、`GapAnswerRequest/Response`、`GapTurn`、`GapWarning`、`PointUpdate`、`StatusChange` 等，`jd_text` 类型允许 `null | undefined`。
    - 在 `api-client.ts` 更新 `structureExperience(data: ExperienceStructureRequest)`，新增 `selectPointsByJd`、`askGapQuestions`、`submitGapAnswer`、`updatePoint`、`changePointStatus`，路径与请求体遵循 design D7；不改名/删除旧 `/api/gap/*` 方法。
    - 在 `admin-token.ts` 导出 `ADMIN_TOKEN_CHANGED_EVENT`；在 `admin-token-gate.tsx` 保存与清除令牌成功后派发该事件（清除不触发额外配置请求）。
    - 运行类型检查与 lint。
  - Verify: `cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint`
  - Depends on: 1.5

- [x] 2.2 实现导入抽取与预览保存组件
  - Files: `frontend/src/app/workspace/import-panel.tsx`（新建）
  - Steps:
    - 实现原文输入（本地非空、≤10000 字校验）、调用 `structureExperience`、加载/错误状态、固定中文 503/502 提示（按 `reason` 区分 timeout/upstream_error/invalid_output）与 422 输入不符合要求提示，不展示上游原文/密钥/`[object Object]`。
    - 实现预览编辑项目名称/组织/角色/时间/类型（合法六种）与多条点 `line/tags/metric`，支持增删点与放弃预览；保存前校验项目名非空、至少一条点、每条 line 非空 ≤2000、metric ≤100、tags 中英文逗号解析去重；保存中禁用操作。
    - 实现保存：先 `createProject` 一次（`savedProjectId`），再逐条 `createPoint`（`status:"draft"`，不传 `actor`）；任一步写后回调 `onRefreshLibrary`；部分失败时锁定项目和已保存行，重试前调用 `listPoints(userId)` 按 `project_id` 与 `line_key` 对账跳过已有行，只补剩余行；部分保存后放弃提示已保存点保留且不删除；全部成功清空预览并提示可在 AI 草稿审阅确认；未保存放弃不调用写接口。
    - 运行类型检查与 lint。
  - Verify: `cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint`
  - Depends on: 2.1

- [x] 2.3 实现 JD 匹配选点组件
  - Files: `frontend/src/app/workspace/jd-match-panel.tsx`（新建）
  - Steps:
    - 实现 JD 文本（本地去空白非空、≤10000 字）与场景 select（不指定/校招 `campus_recruit`/实习 `internship`/社招 `social_recruit`；不指定不发送 `scenario`），调用 `selectPointsByJd`。
    - 只读展示 `jd_requirements`、按 `modules` 分组的项目与推荐点（line/tags/metric/reason/matched_requirements）、`uncovered_requirements`、`hints`（`LOW_POINT_COVERAGE`/`NOTHING_SELECTED` 中文映射，未知码原样）与 `warnings`；提供“带入选点”与每条未覆盖要求的“用此要求补点”入口。
    - 带入时通过父级 `onBringInRecommendedPoints(ids)` 重拉点库并合并仍为 `confirmed`/`locked` 的推荐点、切到手动选点并提示排除数量；无可用点不改变当前选择并提示；错误按固定 503/502 与 400 可读中文展示。
    - 运行类型检查与 lint。
  - Verify: `cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint`
  - Depends on: 2.1

- [x] 2.4 实现缺口追问补点组件
  - Files: `frontend/src/app/workspace/gap-fill-panel.tsx`（新建）
  - Steps:
    - 实现目标项目选择、需求（非空 ≤200 字）、可选 JD（≤10000 字；为空时不发送 `jd_text` 或传 `null`，不得发送空字符串），调用 `askGapQuestions` 展示 2–3 条追问；请求中只含 requirement/project_id/有值 jd_text。
    - 实现回答（本地非空 ≤2000 字）与 `submitGapAnswer`；多轮 `history` 只保留最近 6 轮，`question` 首轮为多条追问拼接（超 500 截取前 500）、后续为 `follow_up`，`answer` 非空 ≤2000；成功才追加历史。
    - `need_more` 展示 `follow_up` 与 `warnings` 且不写库/不刷新；`proposed` 展示新 `suggested` 点 line/tags/metric 与 `warnings`，回调 `onRefreshLibrary` 并结束，防止重复提交；失败保留问题/历史/回答并显示固定中文错误（含 503/502 按 `reason`）。
    - 支持接收父级预填的需求与 JD（来自匹配面板未覆盖要求），换项目/重新获取/开始新追问时重置状态；运行类型检查与 lint。
  - Verify: `cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint`
  - Depends on: 2.1

- [x] 2.5 实现 AI 草稿审阅与确认组件
  - Files: `frontend/src/app/workspace/draft-review-panel.tsx`（新建）
  - Steps:
    - 从父级 `points` 过滤 `status` 为 `draft`/`suggested` 的点并按项目分组，展示 line/tags/metric 行内编辑；本地校验 line 非空 ≤2000、tags 中英文逗号解析去重、metric ≤100 空转 `null`。
    - 保存调用 `updatePoint`，按相对原始值只提交变化字段（清空 metric 显式 `null`）并带 `expected_version`；无变化不发送 PATCH；成功后用响应更新原始值/行内状态/version。
    - 确认调用 `changePointStatus`（`action:"confirm"`、`actor:"human"`、`expected_version`）；存在未保存修改时先保存并用新 version 确认；保存成功确认失败提示“修改已保存，但确认失败”并刷新行内版本/状态；成功后 `onRefreshLibrary`，点从审阅列表消失且可在手动选点选择。
    - 409 `POINT_PROTECTED`/`INVALID_STATUS_TRANSITION`/`VERSION_CONFLICT`、404 等错误以 `role="alert"` 展示可读信息并刷新点库，不绕过状态与来源规则；运行类型检查与 lint。
  - Verify: `cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint`
  - Depends on: 2.1

- [x] 2.6 集成 AI 增强区域到工作区页面并完成前端构建
  - Files: `frontend/src/app/workspace/ai-panel.tsx`（新建）、`frontend/src/app/workspace/page.tsx`
  - Steps:
    - 在 `page.tsx` 保留既有四个核心入口与 `?tab=` 行为，新增默认折叠的 `AiPanel`；探测前先 `getAdminToken()`，无令牌不请求 `GET /api/config` 并隐藏 AI 区域；有令牌调用 `getModelConfig()`，仅当 `success === true && config?.has_api_key === true` 显示 AI 增强区域（含 JD 匹配、缺口追问、导入抽取、AI 草稿审阅四个子区/入口）；探测失败不显示 AI 错误也不影响核心流程。
    - 监听 `ADMIN_TOKEN_CHANGED_EVENT`：保存令牌后重新探测并在已配置 Key 时无需刷新显示 AI 区域；清除令牌后隐藏且不额外发起配置探测、不弹新错误。
    - `AiPanel` 传入并串联 `userId`、`projects`、`points`、`libraryLoading`、`libraryError`、`onRefreshLibrary`、`onSelectTab`、`onBringInRecommendedPoints(pointIds)`；带入逻辑重新 `listPoints` 更新父级 points 并只合并仍存在且 `confirmed`/`locked` 的点 id 与当前 `selectedPointIds`；匹配面板未覆盖要求预填缺口追问并切到该子区；草稿确认/追问 proposed/导入保存后统一刷新点库。
    - 运行类型检查、lint 与构建；构建后还原并清理 `frontend/dist`。
  - Verify: `cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint`；`cd frontend && npm run build` 后执行 `git restore --source=HEAD --worktree -- frontend/dist && git clean -fd -- frontend/dist`；`git status --short -- frontend/dist` 为空
  - Depends on: 2.2、2.3、2.4、2.5

- [x] 2.7 CP2 前端集成检查并记录恢复点
  - Files: `.viberigor/changes/workspace-ai/verification.md`、`.viberigor/state/workflow-state.md`
  - Steps:
    - 记录 `tsc --noEmit`、`npm run lint`、`npm run build` 结果与原基线对比（无新增错误/警告）；构建后还原清理 `frontend/dist` 并记录。
    - 运行全量后端测试确认未受影响；记录 CP2 代码恢复点。
    - 向用户报告本段完成的任务、验证结果与恢复点，等待确认后再做 CP3 浏览器 QA。
  - Verify: `cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint`；`cd backend && ./venv/Scripts/python -m pytest -q tests`；`git status --short -- frontend/dist` 为空
  - Depends on: 2.6

## 3. 浏览器 QA、验收取证与收尾（CP3）

- [x] 3.1 在临时环境执行浏览器 QA 并覆盖验收条件 1–7
  - Files: `.viberigor/changes/workspace-ai/verification.md`
  - Steps:
    - 使用 `FLUXCV_ENV_FILE` 指向的临时 env 副本与临时 `DATA_DIR` 启动后端，不改真实 `backend/.env` 与 `backend/data/`；用本地 OpenAI 兼容桩模拟 LLM 响应（正常、坏输出、超时/500 错误、含测试密钥与上游原文的错误文本）。
    - 无 Key 分支：打开工作区无 AI 入口/AI 报错，完成录入、手动选点、创建无 JD 快照、导出；`GET /api/config` 返回失败/无令牌分支同样不显示 AI 区域且核心流程可用。
    - 有 Key 分支：保存管理令牌后无需刷新显示 AI 区域并可展开见四入口；清除令牌后隐藏且不额外探测/报错。
    - JD 匹配：提交 JD+场景与不指定场景（核对请求不含 `scenario`），展示要求/分组推荐点/理由/对应要求/未覆盖/提示与警告，列表与点库不变且不创建快照；带入仅合并当前点库仍 `confirmed`/`locked` 的点并切手动选点、提示排除数量；全部不可带给提示且不改选择；未覆盖要求点击补点预填并切换子区。
    - 缺口追问：空 JD 请求无空字符串 `jd_text`；need_more 展示 follow_up 与 warnings 且点库文件不变；多轮回答 history 最多 6 轮且 question≤500；proposed 展示新 suggested 点与 warnings 并刷新点库与草稿审阅；本地校验拦截与失败保留状态。
    - 导入抽取：预览编辑/增删/取消不调用写接口、点库与旧档案不变；校验失败不写；全部成功保存后点库出现新项目与多条 `status=draft` 项目点且提示草稿审阅；模拟部分保存失败后重试不重复创建项目/不重复已有 `line_key` 行，放弃提示已保存点保留。
    - 草稿审阅：只列 draft/suggested 点；无修改确认不发 PATCH、只发状态确认并带当前 version；修改 line/tags/清空 metric 后确认先 PATCH 变化字段（metric 为 null）再以返回新 version 确认，AI 点来源为 `ai_edited_by_human`、确认后 confirmed 且在手动选点可选；另一标签页/接口归档点后原页保存/确认显示 409 错误并刷新；并发改版本触发 409 `VERSION_CONFLICT`；保存成功确认失败显示部分成功提示。
    - 错误与不泄露：503/502 固定中文提示、400 `SCENARIO_REQUIRED`/`NO_CANDIDATE_POINTS` 可读中文、页面 DOM 不出现测试密钥/上游原文/`[object Object]`。
    - 验证真实 `backend/.env`、`backend/data/`、`frontend/dist` 无改动，记录每条验收 1–7 的证据（操作、网络请求摘要、可见结果）到 `verification.md`。
  - Verify: 浏览器 QA 逐项通过并在 `verification.md` 记录证据；`git status --short -- backend/.env backend/data frontend/dist` 无改动
  - Depends on: 2.7

- [x] 3.2 CP3 全量集成检查、验收 1–10 映射并等待确认
  - Files: `.viberigor/changes/workspace-ai/verification.md`、`.viberigor/state/workflow-state.md`
  - Steps:
    - 运行全量后端测试与前端类型检查、lint、build；构建后还原清理 `frontend/dist` 并确认无 diff。
    - 对照 `proposal.md` Acceptance Criteria 1–10 逐条填写验证方式与结果（命令输出摘要、浏览器 QA 证据、`backend/API.md` 更新确认）；确认 `.env`、真实密钥、`backend/data/` 演示数据、`frontend/dist` 未进入改动。
    - 记录 CP3 代码恢复点；向用户报告任务完成情况、验收映射和恢复点，等待确认后再进入阶段 5。
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests`；`cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint`；`cd frontend && npm run build` 后还原清理 dist；`git status --short` 仅含流程文件与工作区原有无关改动
  - Depends on: 3.1
