# Tasks

验证命令：
- 后端全量：`cd backend && ./venv/Scripts/python -m pytest -q tests`
- 后端单文件：`cd backend && ./venv/Scripts/python -m pytest -q tests/<文件>`
- 前端类型检查：`cd frontend && npx tsc --noEmit`
- 前端 Lint：`cd frontend && npm run lint`
- 前端构建：`cd frontend && npm run build`，结束后必须执行 `git restore --source=HEAD --worktree -- frontend/dist && git clean -fd -- frontend/dist`
- 提交信息检查：`sh tools/check-commit-msg.sh --range <范围>`
- 后端测试使用 `conftest.py` 临时 `DATA_DIR` 与清空后的 LLM Key；浏览器 QA 使用临时 `FLUXCV_ENV_FILE`、临时 `DATA_DIR` 副本与本地 OpenAI 兼容桩，不得读写真实 `backend/.env`、`backend/data/`，不提交 `frontend/dist` 变化或无关既有工作区改动。

## 1. 后端清理

- [x] 1.1 删除旧后端路由、业务模块、旧模型与缓存，新增删除面测试并迁移受影响测试
  - Files: `backend/app/routes/__init__.py`、`backend/app/routes/chat.py`（删除）、`backend/app/routes/optimization.py`（删除）、`backend/app/routes/resume_gen/`（删除）、`backend/app/modules/resume_gen/`（删除）、`backend/app/services/cache_service.py`（删除）、`backend/app/models/{jd.py,resume.py,optimization.py,common.py}`（删除）、`backend/app/models/__init__.py`、`backend/tests/test_legacy_cleanup.py`（新建）、`backend/tests/test_characterization.py`、`backend/tests/test_fixes_batch.py`、`backend/tests/test_llm_call_sites.py`、`backend/tests/test_llm_config_routes.py`
  - Steps:
    - 先写 `backend/tests/test_legacy_cleanup.py`：用带合法管理令牌的 `client` 参数化请求全部已删路径，断言 404 且路由表中无旧路径；断言 `app.modules.resume_gen` 与 `app.services.cache_service` 不可导入；先运行确认失败（旧路由仍可访问/旧模块仍存在）。
    - 修改 `routes/__init__.py`：移除 `chat_router`、`optimization_router`、`resume_gen_router` 的导入与 `include_router`，保留其他路由注册与顺序不变。
    - 删除旧路由、业务模块、缓存与旧模型文件；清理 `models/__init__.py` 中旧模型导入与 `__all__` 条目，保留 `base.py`（档案/经历仍用 `Experience`、`StarExperience`）、点库、快照、选点、缺口追问、导入抽取、导出与模型配置模型。
    - 迁移现有测试：`test_characterization.py` 删除 JD 分析/简历生成用例、`JDAnalysisResult`/`JD_ANALYSIS`/`JDParser` 桩及无用导入，保留健康检查、档案、经历、配置与连接测试；`test_fixes_batch.py` 删除 I-002 语义匹配用例并更新模块 docstring，保留 I-010 与自定义标签用例；`test_llm_call_sites.py` 删除 `gap_star`/`jd_analysis` 旧用例与语义匹配注释，保留 `experience_structuring`、`gap_fill`、`resume_selection` 用例；`test_llm_config_routes.py` 的清除 Key 用例移除 `JDParser` 桩、`/api/jd/analyze` 与 `/api/resume/generate` 断言，保留选点 503 与连接测试断言。
    - 运行目标测试与全量后端测试，确认保留接口测试全部通过、旧模块导入不再出现在测试输出中。
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_legacy_cleanup.py tests/test_characterization.py tests/test_fixes_batch.py tests/test_llm_call_sites.py tests/test_llm_config_routes.py`；`cd backend && ./venv/Scripts/python -m pytest -q tests`
  - Depends on: 无

- [x] 1.2 移除 5 个旧 LLM 用途并迁移用途表与网关测试
  - Files: `backend/app/services/llm_purposes.py`、`backend/tests/test_llm_purposes.py`、`backend/tests/test_llm_gateway.py`、`backend/tests/test_legacy_cleanup.py`
  - Steps:
    - 先更新 `test_llm_purposes.py`：保留用途集合改为 `resume_selection`、`gap_fill`、`point_tagging`、`experience_structuring`、`connection_test`，删除旧用途默认值断言，新增参数化用例断言 5 个退役用途均抛 `UnknownPurposeError`；在 `test_legacy_cleanup.py` 新增用例，分别以退役用途调用 `structured`/`text`/`text_sync` 断言抛未知用途错误、模型客户端零调用且不生成用量记录；先运行确认失败。
    - 从 `llm_purposes.py` 的 `_DEFAULTS` 删除 `jd_analysis`、`gap_star`、`semantic_match`、`resume_tailor`、`optimization`，保留 5 个用途的默认模型、超时、尝试次数、温度与环境变量覆盖逻辑不变。
    - 迁移 `test_llm_gateway.py` 中的旧用途样本：`text` 用例改用保留用途 `connection_test`（默认模型路径），同步路径用例改用 `connection_test` 并把温度断言改为 0、超时上限改为 30，退避截止用例改用 `LLM_PURPOSE_CONNECTION_TEST_MAX_ATTEMPTS=3`/`LLM_PURPOSE_CONNECTION_TEST_TIMEOUT=1`；保留原有重试、超时、退避、未配置、脱敏、用量记录与同步路径场景覆盖。
    - 运行用途/网关/删除面测试与全量后端测试。
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_llm_purposes.py tests/test_llm_gateway.py tests/test_legacy_cleanup.py`；`cd backend && ./venv/Scripts/python -m pytest -q tests`
  - Depends on: 1.1

- [x] 1.3 更新后端接口文档移除旧接口与旧用途
  - Files: `backend/API.md`
  - Steps:
    - 删除第 1–5 节旧接口说明（AI 对话、JD 解析与匹配、简历生成、旧 Gap 补充、经历优化）；保留第 12 节新 `/api/gap-fill/*` 与其余保留接口说明。
    - 将剩余 6–14 节顺序编号为 1–9（含 14.1–14.6 改为 9.1–9.6），同步修正交叉引用（新 Gap 补点追问中“第 9 节”改为“第 4 节”）；第 8 节模型配置用途表删除 5 个旧用途，只保留 5 个在用用途。
    - 全篇核对不再描述已删除旧接口路径、旧模块或旧用途。
  - Verify: 人工核对 `backend/API.md` 章节编号、交叉引用与用途表；`grep -nE "/api/(chat|jd/analyze|match/|resume/(generate|evaluate|export))|/api/optimization|/api/gap/(identify|questions|fill)|jd_analysis|gap_star|semantic_match|resume_tailor|optimization" backend/API.md` 无结果
  - No test needed: 仅文档更新，删除面行为由 1.1–1.2 测试覆盖。
  - Depends on: 1.2

## 2. 前端清理

- [x] 2.1 删除旧页面、旧专用组件与死链，并更新首页链接
  - Files: `frontend/src/app/chat/`、`frontend/src/app/onboarding/`、`frontend/src/app/resume/`、`frontend/src/app/warehouse/`（以上删除）、`frontend/src/components/step-indicator.tsx`、`frontend/src/components/markdown-content.tsx`、`frontend/src/components/profile-panel.tsx`、`frontend/src/components/user-selector.tsx`（以上删除）、`frontend/src/components/ui/{avatar.tsx,calendar.tsx,date-range-picker.tsx,popover.tsx,scroll-area.tsx,separator.tsx}`（删除前确认无保留页面/组件引用）、`frontend/src/app/page.tsx`、`frontend/tsconfig.json`
  - Steps:
    - 删除前全仓检索待删 UI 基础组件与旧组件引用，确认仅旧页面或旧组件使用；保留 `button`、`badge`、`card`、`dialog`、`input`、`select`、`tabs`、`textarea` 与模型配置/管理令牌组件。
    - 修改 `page.tsx` 中 5 处旧链接（`/onboarding`、`/resume`、`/warehouse`）为 `/workspace`，保留首页内容、按钮文案与 `ModelConfigModal`；不改工作区页面“返回首页”`/` 链接。
    - 删除旧页面目录、旧专用组件与仅被其引用的 UI 基础组件；检索 `frontend/src` 确认不存在指向 `/chat`、`/onboarding`、`/resume`、`/warehouse`、`/jd-input` 的链接或跳转（排除已删目录）。
    - 运行类型检查与 Lint。
  - Verify: `cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint`；检索 `frontend/src`（不含已删除目录）无 `/chat`、`/onboarding`、`/resume`、`/warehouse`、`/jd-input` 链接或 `router.push` 目标
  - Depends on: 无

- [x] 2.2 精简前端 API 调用、类型与本地存储并适配体验类型
  - Files: `frontend/src/lib/api-client.ts`、`frontend/src/lib/storage.ts`、`frontend/src/types/index.ts`、`frontend/src/types/api.ts`（删除）、`frontend/src/types/models.ts`（删除）、`frontend/src/lib/experience-type.ts`
  - Steps:
    - `api-client.ts` 删除旧方法：`getAllProfiles`、`getProfile`、`updateProfile`、`deleteProfile`、`getExperiences`、`addExperience`、`deleteExperience`、`extractStar`、`analyzeJd`、`matchExperiences`、`matchSkills`、`matchComprehensive`、`generateResume`、`evaluateResume`、`identifyGaps`、`getGapQuestions`、`fillGap`、全部优化会话方法、`exportPdf`、`exportResume` 及仅旧导出使用的 `requestBlob`；保留健康检查、配置、`structureExperience`（`/api/experience/structure`）、点库、选点、缺口追问（`/api/gap-fill/*`）、标签迁移、快照与 `exportResumeSnapshot`。
    - `storage.ts` 只保留 `getCurrentUserId`/`setCurrentUserId`，沿用 `fluxcv_current_user` key 与 `hasStorage` 判断；删除旧档案类型、再导出与用户 CRUD，不迁移或删除已有 localStorage 数据。
    - `types/index.ts` 删除仅旧页面/旧接口使用的档案、聊天、JD 分析/匹配、旧简历生成/评估、旧优化/旧缺口类型；保留模型配置、点库、工作区、导入抽取、选点、缺口追问、快照与导出所需类型；删除无引用的 `types/api.ts` 与 `types/models.ts`。
    - `experience-type.ts` 改为引用 `ProjectType`（或等价字面量联合），保持 `ExperienceType`、`EXPERIENCE_TYPE_OPTIONS` 与 `normalizeExperienceType` 的导出和行为不变。
    - 检索 `frontend/src` 无旧 `apiClient` 方法调用、旧接口路径与旧本地存储导入；运行类型检查、Lint、构建并还原清理 `frontend/dist`。
  - Verify: `cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint`；`cd frontend && npm run build` 后执行 `git restore --source=HEAD --worktree -- frontend/dist && git clean -fd -- frontend/dist`；`git status --short -- frontend/dist` 为空；检索源码无已删 `apiClient` 方法与旧接口路径
  - Depends on: 2.1

## 3. 验收与回归

- [x] 3.1 在临时环境执行浏览器 QA 并覆盖验收条件 4、5、8
  - Files: `.viberigor/changes/legacy-cleanup/verification.md`
  - Steps:
    - 使用指向临时 env 副本的 `FLUXCV_ENV_FILE`、临时 `DATA_DIR` 副本与本地 OpenAI 兼容桩启动后端；前端用当前源码构建/启动，确保不改真实 `backend/.env`、`backend/data/`；如执行构建，结束后还原清理 `frontend/dist`。
    - 首页与入口：打开 `/` 正常显示，打开模型配置弹窗；确认页面无指向 `/chat`、`/onboarding`、`/resume`、`/warehouse`、`/jd-input` 的链接，旧流程入口指向 `/workspace` 并可进入工作区；工作区“返回首页”回到 `/`。
    - 旧 URL：本地浏览器访问 `/chat`、`/onboarding`、`/resume`、`/warehouse` 均显示 404。
    - 无 Key 分支：配置管理令牌后完成录入、手动选点、创建无 JD 快照与导出等核心流程，AI 区域按无 Key 逻辑隐藏/降级，页面无控制台报错与失败请求。
    - 有 Key 分支：通过模型配置保存 Key 与本地桩 Base URL，无需刷新验证 AI 区域可见，执行 JD 匹配、缺口追问、导入抽取等核心 AI 流程与既有流程，页面无控制台报错与失败请求；完成后清除密钥与临时数据不影响真实环境。
    - 记录操作、网络请求摘要、可见结果与受保护路径核对到 `verification.md`。
  - Verify: 浏览器 QA 逐项通过并在 `verification.md` 记录证据；`git status --short -- backend/.env backend/data frontend/dist` 无改动
  - Depends on: 1.2、2.2

- [x] 3.2 全量回归检查、验收条件 1–10 映射与阶段 4 收尾
  - Files: `.viberigor/changes/legacy-cleanup/verification.md`、`.viberigor/state/workflow-state.md`
  - Steps:
    - 运行全量后端测试与前端 `npx tsc --noEmit`、`npm run lint`、`npm run build`；构建后还原清理 `frontend/dist` 并核对无 diff。
    - 核对源码与文档残留：无旧页面目录/组件/调用/链接，`backend/API.md` 不描述旧接口与旧用途，删除面测试与用途测试通过。
    - 对照 `proposal.md` Acceptance Criteria 1–10 逐条填写验证方式与结果（命令输出摘要、测试名、浏览器 QA 证据、文档更新确认）；确认 `.env`、真实密钥、`backend/data/` 与 `frontend/dist` 未进入改动，未暂存其余无关既有改动。
    - 记录阶段 4 任务验证、阶段 4 代码恢复点与阶段小结所需信息，等待用户确认后再进入阶段 5。
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests`；`cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint`；`cd frontend && npm run build` 后还原清理 `frontend/dist`；`git status --short` 仅含本变更流程文件与既有无关工作区改动
  - Depends on: 1.3、3.1
