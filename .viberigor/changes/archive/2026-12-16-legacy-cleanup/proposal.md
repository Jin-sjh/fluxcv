# Proposal

## Why

核心先行方案（`docs/ideas/fluxcv-core-first.md`）的变更 1–3 与 AI 增强已交付，工作区已覆盖录入、手动选点、快照、导出以及 JD 匹配、缺口追问、导入抽取。旧流程的页面与接口仍留在仓库里：

- 旧页面 `/chat`、`/onboarding`、`/resume`、`/warehouse` 仍可打开并调用旧接口；首页多处链接指向这些旧页面。
- 后端仍注册 `/api/chat`、`/api/chat/extract-star`、`/api/jd/analyze`、`/api/match/*`、`/api/resume/generate`、`/api/resume/evaluate`、`/api/optimization/*` 以及旧 `/api/gap/*`，其中 `generate`、`evaluate`、`optimization` 等流程已被核心工作区与快照导出取代，`chat` 等接口只是占位实现。
- 旧前端 `api-client` 仍保留对应调用（含后端已不存在的 `/api/resume/export`、`/api/resume/export-pdf`），旧组件 `step-indicator.tsx` 仍带死链 `/jd-input`；旧模块、模型、LLM 用途表与相关测试继续维护已无人使用的行为。
- 正式规格 `llm-management` 仍在承诺这些旧接口行为不变、并列出了只由旧流程使用的用途。

不清理会让旧入口继续暴露失效功能、每次改动都要兼顾两套流程，也违背“旧接口放到最后删，新功能跑通之前不破坏现有入口”的收尾安排。新功能已跑通（PR #21 已合并并归档），现在删除旧流程。

## Classification

- **Type**: refactor（删除被取代的旧流程及死代码，保留核心能力行为不变）
- **Level**: L2。C2：同时删减后端路由/模块/模型/用途与测试、前端页面/组件/API 调用/类型及首页链接，并修改正式规格。R1：只移除无核心调用方的旧流程，不触碰点库/快照数据格式、密钥边界、鉴权与 LLM 网关机制；核心工作区与 AI 能力用既有测试和浏览器 QA 回归。

## What Changes

- **BREAKING** 删除后端旧接口并从路由注册中移除：`/api/chat`、`/api/chat/extract-star`、`/api/jd/analyze`、`/api/match/experiences`、`/api/match/skills`、`/api/match/comprehensive`、`/api/resume/generate`、`/api/resume/evaluate`、`/api/optimization/*`（含旧占位 `/optimization/start|chat|generate|{session_id}` 与 `/optimization/session/*`）。
- **BREAKING** 删除旧缺口接口 `/api/gap/identify`、`/api/gap/questions`、`/api/gap/fill`（假设：方案正文未单列，但它们只属于旧流程且前端已无调用方，一并清理；如需保留请在确认时指出）。
- 删除只服务于上述旧接口的后端路由文件、模块、模型、缓存与测试用例；删除只由旧流程使用的 LLM 用途 `jd_analysis`、`gap_star`、`semantic_match`、`resume_tailor`、`optimization`，保留 `resume_selection`、`gap_fill`、`point_tagging`、`experience_structuring`、`connection_test` 的配置与行为不变。
- 删除旧前端页面 `/chat`、`/onboarding`、`/resume`、`/warehouse`；首页 `/` 保留并作为入口（保留模型配置弹窗），其中的旧页面链接改为指向 `/workspace`，工作区“返回首页”仍回 `/`。
- 删除旧前端 `apiClient` 方法（`extractStar`、`analyzeJd`、`match*`、`generateResume`、`evaluateResume`、`identifyGaps`、`getGapQuestions`、`fillGap`、优化会话方法、`exportPdf`、`exportResume`，以及仅旧页面使用的档案/经历方法与 `/api/profiles` 调用），删除随之无用的组件与死链：`step-indicator`（含 `/jd-input` 死链）、`markdown-content`、`profile-panel`、`user-selector` 及只被旧页面使用的 UI 基础组件；精简前端类型与 `storage.ts` 为工作区实际使用的部分。
- 更新后端测试：保留并确保健康检查、配置、档案/经历（`/api/profile`、`/api/experience`、`/api/profiles`）、点库、迁移、快照、导出、选点、缺口追问、工作区 AI 等测试通过；删除或改写只断言旧接口/旧模块的用例，新增断言被删接口返回 404 且用途表不再包含已退役用途。
- 更新 `backend/API.md` 等接口文档中对应旧接口内容，删除失效说明。
- 不包含：修改核心工作区或 AI 增强的现有契约与交互；修改 `/api/profile`、`/api/experience`、`/api/profiles` 后端接口本身（仍保留以兼容既有规格与测试）；新增前端测试框架；调整依赖版本。

## Existing Behavior To Preserve

- 核心工作区（`/workspace`）四个入口与 AI 增强区域的行为、字段、错误提示和状态流转不变（`.viberigor/specs/core-workspace/spec.md`、`workspace-ai/spec.md`）。
- 点库、标签词表、简历结构、选点、缺口追问、快照与导出接口及正式规格不变（`experience-point-library`、`tag-vocabulary`、`resume-structure`、`resume-selection`、`gap-fill`、`resume-snapshot`、`resume-export`）。
- `/api/profile/{user_id}`、`/api/experience/{user_id}`、`/api/experience/structure`、`/api/profiles` 及其正式规格行为不变（`user-profile`、`workspace-ai` 静态路由顺序要求）。
- 模型配置、密钥边界与鉴权不变：`GET/POST /api/config`、`DELETE /api/config/api-key`、`POST /api/test-connection`、管理令牌保护、日志/用量脱敏，保留用途的默认值与覆盖规则不变（`.viberigor/specs/llm-management/spec.md`、`api-access-control/spec.md`）。
- 首页 `/` 仍可打开并配置模型；静态导出的当前页面与资源路径可正常加载，工作区链接 `/` 有效。
- 后端全量测试通过，前端 `tsc`、`lint`、`build` 通过且构建产物不影响已入库的 `frontend/dist`；不触碰真实 `backend/.env`、`backend/data/`、临时环境与受保护路径。

## Acceptance Criteria

1. 使用合法管理令牌请求已删除的后端接口路径（`/api/chat`、`/api/chat/extract-star`、`/api/jd/analyze`、`/api/match/experiences|skills|comprehensive`、`/api/resume/generate`、`/api/resume/evaluate`、`/api/optimization/*`、`/api/gap/identify|questions|fill`）均返回 404。
2. 后端不再导入或注册上述旧路由、旧 `modules/resume_gen` 模块与仅其使用的模型/缓存；用途表不再包含 `jd_analysis`、`gap_star`、`semantic_match`、`resume_tailor`、`optimization`，调用这些用途会被网关按未知用途拒绝。
3. 保留接口（健康检查、配置、档案/经历、点库、标签、结构、选点、缺口追问、快照、导出、工作区 AI）行为不变；后端全量 `pytest -q tests` 通过，新增/改写测试证明删除面与原核心行为。
4. 前端源码中不存在 `src/app/chat`、`src/app/onboarding`、`src/app/resume`、`src/app/warehouse` 页面，静态构建不再生成这些路由；首页、工作区等现有页面不包含指向 `/chat`、`/onboarding`、`/resume`、`/warehouse`、`/jd-input` 的链接。
5. 首页 `/` 可正常打开并打开模型配置弹窗，链接指向 `/workspace` 且可进入工作区；工作区“返回首页”可回到 `/`；旧页面 URL 在本地浏览器访问显示 404。
6. 前端 `apiClient` 不再包含旧页面/旧接口调用，相关类型、组件与死链已删除；`npx tsc --noEmit` 退出码 0、0 错误，`npm run lint` 退出码 0、无错误且不新增警告（旧页面带来的既有警告随文件删除消失）。
7. `cd backend && ./venv/Scripts/python -m pytest -q tests` 通过；`cd frontend && npx tsc --noEmit`、`npm run lint`、`npm run build` 通过，构建后 `frontend/dist` 还原清理且 `git status` 无受保护路径改动。
8. 浏览器 QA 在临时 `FLUXCV_ENV_FILE`、临时 `DATA_DIR` 副本与本地桩下验证：首页与模型配置可用，无 Key 工作区核心流程可用，配置 Key 后 AI 区域与既有完整流程不受影响，旧 URL 返回 404，页面无控制台报错与失败请求。
9. `backend/API.md` 不再描述已删除的旧接口；正式规格同步后 `llm-management` 不再承诺旧接口并列出保留用途，新增清理能力规格记录旧入口移除行为。
10. 不提交 `.env`、真实密钥、`backend/data/` 演示数据或 `frontend/dist` 变更，也不暂存与本任务无关的既有工作区改动。

## Capabilities

### New Capabilities
- `legacy-cleanup`: 系统不再提供被核心工作区取代的旧页面、旧后端接口、旧 LLM 用途与死链；根入口只指向工作区与模型配置。

### Modified Capabilities
- `llm-management`: 修改“用途配置”删除已无调用方的 5 个旧用途；修改“现有行为不变”把承诺范围限定为保留的业务接口，不再包含已删除的旧流程接口。

## Source

- **Document**: `docs/ideas/fluxcv-core-first.md`
- **Date or version**: 2026-12-15，提交 `75f65c1`
- **Added by clarification**:
  - 旧页面与旧接口清理单独作为变更 4 的后半部分，在 AI 增强（`workspace-ai`）交付并验证可用后执行。
  - 接口清理范围为计划列出的 `generate`、`evaluate`、`optimization`、`jd/analyze`、`match`、`chat`、`extract-star`；新增假设一并删除已无调用方的旧 `/api/gap/*` 及其前端方法（如需保留请在确认时指出）。
  - 首页 `/` 保留并继续提供模型配置弹窗，仅把旧流程链接改为工作区入口，不删除首页。

## Impact

- **后端**：删除 `backend/app/routes/chat.py`、`backend/app/routes/optimization.py`、`backend/app/routes/resume_gen/` 与 `backend/app/modules/resume_gen/`；清理只服务于旧流程的 `backend/app/models/`（如 `jd.py`、`resume.py`、`optimization.py`、`common.py` 旧模型）、`backend/app/services/cache_service.py`、`backend/app/services/llm_purposes.py`；更新 `backend/app/routes/__init__.py`；测试 `test_characterization.py`、`test_fixes_batch.py`、`test_llm_call_sites.py`、`test_llm_config_routes.py`、`test_llm_purposes.py` 等。
- **前端**：删除 `frontend/src/app/{chat,onboarding,resume,warehouse}/`；修改 `frontend/src/app/page.tsx`、`frontend/src/app/workspace/page.tsx`（如页头链接需要时）；精简 `frontend/src/lib/api-client.ts`、`storage.ts`、`types/index.ts`；删除 `components/{step-indicator,markdown-content,profile-panel,user-selector}.tsx` 及只被旧页面使用的 `components/ui/*`。
- **文档与规格**：`backend/API.md`；删除旧流程相关接口说明；阶段 3 新增 `legacy-cleanup` 能力规格变更，修改 `llm-management` 正式规格（用途配置、现有行为不变）；项目架构/概况文档如过期在阶段 7 沉淀时同步。
- **调用方与数据**：旧前端页面调用随页面删除；`/api/profile`、`/api/experience`、`/api/profiles` 后端保留，旧本地存储用户数据与 `backend/data/` 旧档案不做迁移或删除；不修改点库、快照、导出等用户数据格式。
- **验证环境**：后端测试使用临时 `DATA_DIR` 与临时 `FLUXCV_ENV_FILE`，不读写真实 `backend/.env`、`backend/data/`；前端构建后还原清理 `frontend/dist`；浏览器 QA 用临时环境与本地桩。
