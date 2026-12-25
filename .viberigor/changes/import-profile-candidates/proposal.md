# Proposal

## Why

完整简历导入目前只把经历类段落抽成点库项目与草稿点，基本信息、教育、技能、荣誉、证书、自我评价一律留在原文快照里，不进档案（`backend/app/modules/resume_import/prompts.py:14` 明确"基本信息、教育经历、技能清单、自我评价忽略"）。但简历原文里恰恰有这些内容，档案却只能手工填：

- 教育经历是多条记录、每条带学校/专业/学位/时间/GPA/排名，手填成本最高；
- 档案是所有简历快照的公共底座（快照冻结时取档案模块），档案空着，所有简历的基本信息/教育/技能模块都是空的；
- 导入流程反正已经调用一次 LLM（`extract-experience`，`llm_purposes` 的 `resume_import` 用途），在同一个 prompt 里多要一份结构化的档案候选，边际成本几乎为零；
- 基本信息、教育、技能这类字段高度结构化、用户一眼能核对，是 LLM 抽取最稳的内容，且项目已有"候选 + 逐项确认 + 不自动覆盖"的整套机制（经历点去重标注与 commit 流程）可直接复用。

本变更让导入在抽取经历之外，把档案字段也抽成候选，经用户逐项确认后写入档案；不静默回填、不自动覆盖。

## Classification

- **Type**: feature
- **Level**: L3。C3：跨模块——后端扩展既有抽取契约（prompt、宽松容器、清洗、响应模型），前端新增"档案建议"区块与"应用到档案"流程，改动 1 份能力规格。R3：AI 输出进入档案写入路径；缓解：逐项用户确认后写入、未确认一律不写、写入走既有已测试的 `POST /api/profile/{user_id}` 部分更新语义，不新增写接口；可整体回退（新增区块与契约字段可移除，既有行为不变）。

## What Changes

1. **抽取返回档案候选**：AI 可用时 `POST /api/import/{user_id}/extract-experience` 同一次调用额外返回档案字段候选：基本信息（姓名/电话/邮箱）、教育经历（学校/专业/学位/时间/GPA/排名，不含主修课程）、技能、荣誉、证书（名称/等级）、自我评价。不抽求职意向、默认场景、主修课程。候选经服务端清洗（长度/类型/数量受限，非法项丢弃），抽取保持只读：不改快照、不写点库、不写档案。
2. **预览"档案建议"区块**：导入预览在经历候选之外新增档案建议区块：基本信息逐子字段（姓名/电话/邮箱）、教育/技能/荣誉/证书逐条、自我评价整段，均可勾选。默认规则：档案对应项为空 → 候选默认勾选（"填入"）；档案已有值 → 候选默认不勾（"保留现有值"），用户可显式改为采用。
3. **应用到档案**：独立的"应用到档案"按钮（与经历点"确认保存"互不影响）。点击后调用既有 `POST /api/profile/{user_id}`，只发送用户确认过的顶层字段：勾选的单值字段（姓名/电话/邮箱/自我评价）用候选值、未勾的保留现有值；勾选的列表条目（教育/技能/荣誉/证书）去重追加，原有条目与顺序保留，不提供整列表替换。成功后档案区与档案表单反映新值。
4. **不标记来源**：写入后即为档案数据，不加"来自导入"标记；档案模型与 `POST /api/profile` 契约不变。
5. **无 AI 时**：档案候选不可用（抽取本身依赖 LLM），不显示"档案建议"区块、不发送候选请求；原文保存行为不变。
6. **不做**：静默回填/自动覆盖；单条经历导入模式（`POST /api/experience/structure`）不涉及档案候选，行为不变。
7. 相关规格修订（阶段 3 出 delta）；`backend/API.md` 同步抽取响应新字段。

## Existing Behavior To Preserve

- 原文逐字保存为快照与逐字返回：`POST /api/import/{user_id}/source`、`GET .../source`、`GET .../export?format=markup` 契约不变（`resume-import` spec「原文逐字保存为草稿快照」）。
- 经历抽取只读：不改快照、不写点库；503 `LLM_NOT_CONFIGURED` / 502 `LLM_FAILED`（`details.reason` 为 `timeout`/`upstream_error`/`invalid_output`）错误分类、"重新抽取"只重发抽取请求（`resume-import` spec「抽取失败与错误分类」「失败保留快照并可重试」）。
- 保存阶段状态与已耗时、导入成功后面板重置、整体失败重试入口行为不变（`resume-import` spec「保存阶段状态与已耗时」「导入成功后面板重置」「保存整体失败重试入口」）。
- 经历候选去重标注（`existing`/`possible_duplicate`）与逐项选择（跳过/并入/新建/建议更新）、`POST /api/import/{user_id}/commit` 的写入、重试对账与部分失败语义不变（`resume-import` spec「去重标注与逐项选择」「确认保存与写入点库」）。
- 档案保存只更新请求体里出现的顶层字段、教育条目 `courses`/`ranking` 的一对一匹配保留规则不变（`user-profile` spec「保存档案只更新发来的字段」）。
- 档案表单的加载、编辑、保存与错误提示不变（`resume-library` spec「档案编辑与保存」）。
- AI 可用性入口规则不变：`llm_available=false` 时不显示 AI 增强相关入口，信息库与原文导入可用（`core-workspace`、`workspace-ai` spec）。
- 单条经历导入模式：`POST /api/experience/structure` 契约、预览编辑/放弃/部分保存锁定/重试对账不变（`workspace-ai` spec「导入预览编辑与保存」）。
- 会话与归属：既有导入接口 401/403/404 与中文错误口径不变（`resume-import` spec「鉴权与错误口径」）。

## Acceptance Criteria

1. AI 可用时，提交含基本信息、教育、技能等内容的简历文本，`extract-experience` 响应包含经历候选与档案候选（原文有对应内容时非空）；抽取前后 `GET /api/profile/{user_id}` 完全一致。
2. 导入预览出现"档案建议"区块：姓名/电话/邮箱逐子字段、教育/技能/荣誉/证书逐条、自我评价整段，均可勾选；档案为空（或对应子项为空）的候选默认勾选，档案已有值的候选默认不勾。
3. 全部候选未勾选时不能提交"应用到档案"（按钮禁用或给出提示），档案不发生任何变化。
4. 点击"应用到档案"成功后：勾选的姓名/电话/邮箱/自我评价为候选值，未勾选的保留原值；勾选的教育/技能/荣誉/证书条目按去重追加，原有条目与顺序保留；档案区摘要与档案表单均反映新值。
5. "应用到档案"与经历点"确认保存"相互独立：应用档案不改变点库与快照；确认保存经历不改变档案（除用户通过"应用到档案"写入外）。
6. `llm_available=false` 时不显示"档案建议"区块、不向抽取接口发送请求；原文保存与无 AI 提示行为不变（hook 挂载时为取默认场景而调用的 `GET /api/profile` 属既有行为，不在此列）。
7. "应用到档案"失败（校验 422/鉴权 403/服务器错误/网络异常）时显示固定中文错误且档案不变；该操作要求登录会话且只能写本人档案（跨用户 403，沿用既有档案接口口径）；无有效勾选时按钮禁用且不发请求。
8. `resume-import` 规格 delta（2 条 MODIFIED + 2 条 ADDED 与 Purpose 措辞）在阶段 6 合入正式规格；`backend/API.md` 同步抽取响应新字段与说明；全量后端 pytest 通过（含全部既有用例，空抽取响应契约不变）且新增用例覆盖 AC1–AC7 的后端部分；前端 lint/tsc/build 0 错误，浏览器走查覆盖 AC2–AC7 的界面行为（含请求体捕获、中文错误、与 commit 互不影响）。

## Capabilities

### New Capabilities

（无）

### Modified Capabilities

- `resume-import`：
  - MODIFIED「经历抽取只读」——抽取响应新增可为 null 的档案字段候选（无候选时不输出该键，兼容既有响应），抽取仍只读、不回写档案；
  - MODIFIED「抽取输入校验与输出清洗」——档案候选的服务端清洗（长度、数量、唯一归一键去重）并入同一抽取输出清洗链路；
  - ADDED「档案字段候选」——抽取范围（六类字段、不抽求职意向/默认场景/主修课程）、响应结构、清洗与只读语义；
  - ADDED「档案建议预览与应用」——预览区块与勾选粒度、默认勾选规则、"应用到档案"的合并语义（空写入、非空去重追加、单值覆盖、基线失败全不勾）、与经历确认保存的独立性、无 AI 时不可用。
- `user-profile` 不改：写入沿用「保存档案只更新发来的字段」的既有语义；应用失败的中文错误由前端固定映射保证。

## Impact

- 后端：`backend/app/modules/resume_import/prompts.py`（prompt 扩展档案候选输出）、`backend/app/models/resume_import.py`（`LLMResumeImport` 加 `profile` 宽松字段、档案候选与响应模型）、`backend/app/modules/resume_import/cleaning.py`（档案候选清洗与唯一归一键）、`backend/app/modules/resume_import/service.py`（`extract_experience` 组装档案候选）、`backend/app/routes/resume_import.py`（`response_model_exclude_unset=True`）、`backend/API.md`；`llm_purposes` 的 `resume_import` 配置与 LLM 网关不改；档案读写服务与 `POST /api/profile` 接口不改（被复用）。
- 前端：`frontend/src/app/workspace/resume-import-panel.tsx`（档案建议区块与应用按钮）、`frontend/src/app/workspace/use-resume-import.ts`（候选与勾选状态、独立应用状态、应用到档案）、`frontend/src/types/index.ts`（档案候选类型、`ProfilePatch`）、`frontend/src/lib/api-client.ts`（`updateProfile` 接受 `ProfilePatch`）、`frontend/src/app/workspace/page.tsx`（应用后刷新档案）；`apiClient.getProfile` 复用。
- 关联规格：见 Capabilities（仅 `resume-import`）；`README.md` 与 `项目说明文档.md` 的导入功能描述需同步。
- 不动：原文快照与导出、经历点 commit 流程与点库状态机、单条经历导入、档案模型与保存接口、登录与管理令牌门。
- 假设（阶段 1 澄清确认）：候选值长度与合法性沿用既有档案 API 校验（422 兜底）与服务端清洗；列表去重规则为归一化文本相同（与点库同口径，细则在阶段 2 定）；勾选状态在两个导入入口间切换时保留（沿用既有导入状态共享规则）。
