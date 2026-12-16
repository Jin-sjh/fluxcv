# Proposal

## Why

核心先行方案（`docs/ideas/fluxcv-core-first.md`）的 MVP 包含“AI 增强（需 Key）”：导入抽取、JD 匹配选点、缺口追问补点。核心工作区（变更 2）和模型配置（变更 A）已交付，但 AI 增强尚未接入：

- 工作区只有录入、手动选点、快照、导出四个确定性入口，没有 JD 匹配选点和缺口追问入口（`frontend/src/app/workspace/page.tsx`）。
- 后端 `POST /api/resume-selection/{user_id}` 与 `/api/gap-fill/{user_id}/*` 已实现并有正式规格，但前端没有对应 API 方法与界面，用户无法使用。
- 导入抽取接口 `POST /api/experience/structure` 仍是旧接口：`raw_input` 从查询参数读取，前端 `structureExperience` 发送 JSON 请求体会得到 422；返回结构是单条旧 STAR，而不是点库可用的项目信息与多条点草稿（`backend/app/routes/data_entry/experience.py:49-58`、`backend/app/modules/data_entry/experience_service.py:75-97`）。
- 缺口追问与导入产生的 AI/草稿点如果没有审阅与确认入口，就无法进入手动选点和快照流程，AI 增强不能形成可用闭环。

本变更只做工作区 AI 增强接入；旧页面、旧接口与相关测试的清理放到下一个变更。

## Classification

- **Type**: feature（工作区接入已有 AI 能力、修复并扩展导入抽取接口、补充 AI 草稿审阅）
- **Level**: L3。C3：跨后端抽取路由/服务/模型、前端工作区交互与新 API 类型、点库状态与草稿确认流程、测试和接口文档。R2：涉及 LLM 输出校验、受管理令牌保护和点库写入，但密钥仍只在服务端经统一网关读取，不新增外部系统。

## What Changes

- 工作区新增可展开的 AI 增强区域，包含 JD 匹配选点、缺口追问补点、导入抽取三个入口。仅当服务端已配置 LLM Key 时显示可用；未配置 Key 时不显示 AI 入口且不报错，原有四个入口保持可用。
- **BREAKING** 修复并扩展 `POST /api/experience/structure`：改为从 JSON 请求体接收 `raw_input`，返回项目信息（名称、组织、角色、时间、类型）和多条点草稿建议（每条含 `line`、`tags`、可选 `metric`）；输入校验和输出解析经统一 LLM 网关，失败按统一分类返回。该接口此前无可用调用方，前端旧方法和相应测试随本变更更新。
- 工作区导入抽取：用户粘贴经历原文，调用修复后的抽取接口，预览并编辑项目信息与多条点草稿后保存；保存通过点库接口创建新项目和多条 `status=draft` 的点；未点击保存或放弃预览时不写入点库，也不写旧档案。
- JD 匹配选点：用户输入 JD 与可选场景，调用已有 `POST /api/resume-selection/{user_id}`，展示 JD 要求、按模块/项目分组的推荐点及理由、未覆盖要求、提示和警告；可把推荐点带入手动选点，仅带入后端返回且在点库中仍为 `confirmed`/`locked` 的点。匹配本身不写点库、不创建快照。
- 缺口追问补点：针对未覆盖的 JD 要求选择目标项目，调用已有 `/api/gap-fill/{user_id}/questions` 与 `/answer`；展示追问，支持多轮回答与 `need_more` 继续追问；`proposed` 时展示并刷新新写入的 `suggested` 点及警告。
- 工作区 AI 草稿审阅：列出点库中的 `draft` 与 `suggested` 点，允许人工编辑描述、标签、量化结果并通过已有状态接口确认；确认后可在手动选点中使用。不新增状态规则，不改变 AI/人工来源与重写保护规则。
- 前端补充 AI 相关类型与 API 客户端方法（匹配选点、缺口追问、抽取、点编辑与状态确认）；`backend/API.md` 同步导入抽取接口说明。
- 不包含：旧页面和旧接口删除（`/chat`、`/resume`、`/onboarding`、`generate`、`evaluate`、`experience` 等旧入口，留待变更 4）；按用途选模型；多用户或每人自带 Key；真实调用 LLM 的自动化测试。

## Existing Behavior To Preserve

- 核心工作区四个入口（录入、手动选点、快照、导出）直接打开、顺序无关、写入点库、无 JD 创建快照、导出格式等行为不变；无 Key 时不自动迁移旧档案、不报错。
- 已有 `resume-selection` 与 `gap-fill` 后端契约不变：请求校验与错误码、候选范围、只读选点、追问/回答字段、防编造校验、AI 点固定 `source=ai, status=suggested`、写入点库与警告返回保持原样（`.viberigor/specs/resume-selection/spec.md`、`.viberigor/specs/gap-fill/spec.md`）。
- 点库规则不变：用户标识校验、项目/点 CRUD、标签归一与待归位、人工优先修改、状态转换、版本/历史/回滚、归档点不可选不可改（`.viberigor/specs/experience-point-library/spec.md`、`tag-vocabulary`）。
- 人工直接录入仍默认 `confirmed`；本变更不改变现有人工新建接口的默认状态。
- 所有 LLM 调用继续经 `app/services/llm_gateway.py`；未配置 Key 返回 503 `LLM_NOT_CONFIGURED`，上游/输出失败返回 502 `LLM_FAILED`；响应、错误、日志、用量记录不出现密钥或上游原文。
- `/api/*`（除公开配置健康接口）继续要求 `FLUXCV_ADMIN_TOKEN` 管理令牌；接口错误与脱敏行为不变。
- 除本变更明确修复的 `POST /api/experience/structure`、前端 `structureExperience` 及其测试外，本变更不删除或修改旧页面、旧接口、旧前端调用及其测试；旧入口在下一个清理变更中处理。

## Acceptance Criteria

1. 服务端未配置 LLM Key 时打开工作区：不显示 AI 增强入口，不出现 AI 相关报错；录入、手动选点、快照、导出仍可完整使用。
2. 服务端配置 LLM Key 后，工作区显示 JD 匹配选点、缺口追问补点、导入抽取入口。
3. 在工作区输入 JD 与场景后调用 `POST /api/resume-selection/{user_id}`，页面展示 JD 要求、模块/项目/推荐点及理由、未覆盖要求、提示与警告；可将候选点带入手动选点，匹配过程不写点库、不创建快照。
4. 针对未覆盖要求选择项目后能获取追问并提交回答；`need_more` 时展示下一步追问且不产生新点，`proposed` 时展示新产生的 `suggested` 点与警告并刷新点库；多轮回答会把历史 `history` 带回请求。
5. 工作区可以预览导入抽取结果并编辑项目信息与多条点草稿；`POST /api/experience/structure` 以 JSON `{raw_input}` 返回项目信息与多条 `line/tags/metric` 草稿建议；空输入被拒绝；LLM 失败显示固定错误提示，不暴露上游原文或密钥。
6. 确认保存导入结果后，点库出现对应新项目与多条 `status=draft` 的点；取消或未保存时点库不新增记录；旧档案不发生变化。
7. 工作区可对 `draft` / `suggested` 点编辑并确认；确认后状态为 `confirmed`、在手动选点中可选；归档点、被保护点按既有规则拒绝并显示错误。
8. 后端新增测试覆盖：抽取接口请求体/响应校验与 LLM 失败分类、导入保存与取消、草稿审阅/确认、无 Key 与有 Key 的前端分支可验证部分；全量 `cd backend && ./venv/Scripts/python -m pytest -q tests` 通过。
9. 前端 `npx tsc --noEmit`、`npm run lint`、`npm run build` 通过（无新增错误/警告；构建后还原并清理 `frontend/dist`）；`backend/API.md` 更新导入抽取接口。
10. 不提交 `.env`、真实密钥、`backend/data/` 演示数据的改动或 `frontend/dist` 变更。

## Decisions Confirmed

- **A. 拆分变更**：先完成“工作区 AI 增强接入”并验证可用，再另开阶段 1 做旧页面、旧接口与相关测试清理。
- **B. 导入抽取结果**：修复并扩展 `POST /api/experience/structure`；输入一段经历原文，返回项目信息与多条 `line/tags` 草稿建议；用户在工作区预览编辑后保存到点库。
- **C. 草稿状态**：导入保存的点在点库中使用 `draft` 状态；缺口追问产生的点沿用既有 `source=ai, status=suggested`。
- **D. 假设：确认闭环**：为了让 AI 建议/草稿点能用于手动选点和快照，工作区提供最小范围的编辑与确认入口；不新增点库状态、不新建独立确认流程。
- **E. 假设：推荐点带入**：JD 匹配结果只读展示，可将仍为 `confirmed`/`locked` 的推荐点带入手动选点；不自动写入点库或自动创建快照。

## Capabilities

### New Capabilities
- `workspace-ai`: 工作区在配置 LLM Key 后提供 JD 匹配选点、缺口追问补点、导入抽取（预览编辑后保存为草稿）、AI 草稿审阅与确认，并在无 Key 时保持核心工作区可用且隐藏 AI 入口。

### Modified Capabilities
- `core-workspace`: 修改“无 Key 时工作区可用”需求：保留无 Key 时隐藏 AI 入口、不报错、核心流程可用；配置 Key 后工作区提供 AI 增强区域（具体交互归入 `workspace-ai`）。
- `llm-management`: 修改“现有行为不变”需求，补充 `POST /api/experience/structure` 按本变更契约调整的例外；密钥边界、用途配置与统一调用入口不变。

## Source

- **Document**: `docs/ideas/fluxcv-core-first.md`
- **Date or version**: 2026-12-15，提交 `75f65c1`
- **Added by clarification**:
  - AI 增强与旧页面/旧接口清理拆成两个变更，先做前者。
  - 导入抽取采用修复并扩展 `/api/experience/structure`，返回项目信息与多条 `line/tags` 草稿建议，工作区预览编辑后保存到点库。
  - 导入草稿保存状态为 `draft`；缺口追问点沿用 `suggested`；为形成可用闭环，工作区补充 AI 草稿编辑与确认入口。
  - JD 匹配推荐点可带入手动选点，不自动写入点库或创建快照。

## Impact

- **后端**：`backend/app/routes/data_entry/experience.py`、`backend/app/modules/data_entry/experience_service.py`、`backend/app/models/`（抽取请求/响应模型）、`backend/app/services/llm_purposes.py`（如需调整用途配置）、相关测试；已有 `resume-selection`、`gap-fill`、点库路由原则上不改契约。
- **前端**：`frontend/src/app/workspace/`（新增 AI 区域、匹配、追问、导入预览、草稿审阅组件）、`frontend/src/lib/api-client.ts`、`frontend/src/types/index.ts`、`frontend/src/hooks/useModelConfig.ts`（或复用配置读取判断是否显示 AI 入口）。
- **文档与规格**：`backend/API.md`；阶段 3 新增 `workspace-ai` 规格变更并修改 `core-workspace` 正式规格；不改 `llm-management` 的密钥边界。
- **数据**：点库新增项目/草稿点仅通过既有接口写入，验证使用临时副本，不触碰真实 `backend/data/`；LLM 用量记录仍不包含密钥。
- **调用方**：旧 `apiClient.structureExperience` 及测试 `test_llm_call_sites.py` 的抽取用例随新请求/响应契约更新；旧前端页面与旧 AI 接口调用保留且行为不变，待下一变更清理。
