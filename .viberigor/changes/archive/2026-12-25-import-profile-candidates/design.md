# Design

## Context

完整简历导入已有「原文逐字存快照 → `extract-experience` 一次 LLM 抽取经历候选 → 去重标注 → commit 写点库」的链路（`backend/app/modules/resume_import/`），一次调用 `resume_import` 用途（`backend/app/services/llm_purposes.py:38`）。档案字段（`backend/app/models/base.py:19-60`）与保存语义（`backend/app/modules/data_entry/profile_service.py:82-117`）均为现成能力，无需新增写接口。

关键事实与约束：

- `POST /api/profile/{user_id}` 按 `profile.model_fields_set` 决定更新哪些顶层字段；`basic_info` 是整体顶层字段，发送时三个子字段全量落盘。因此「逐子字段勾选」必须由前端把未勾子字段的现有值一并带上。
- `ProfileService._merge_education`（`profile_service.py:149-169`）在发来的教育条目缺 `courses`/`ranking` 时，会按 `(school, major, degree)` 从旧条目补值。追加候选教育条目时必须显式带齐 `courses: []` 与 `ranking`（空时为 `""`）；回传的现有教育条目按 `GET /api/profile` 原对象透传，保留 `courses`/`ranking`/`gpa` 原值，避免一对一错配。
- 档案接口无版本锁；导入应用前重读当前档案作为合并基线，应用成功后刷新页面 `profile` 与 `profileRevision`。
- `backend/tests/test_resume_import_extract.py:122` 对空抽取响应做精确字典相等断言；`frontend/src/types/index.ts:222-232` 的 `UserProfileUpdate` 全字段必填；`frontend/src/app/workspace/errors.ts:3-7` 原样回显英文后端错误。
- 归档经验（`.viberigor/changes/archive/2026-12-23-full-resume-import/knowledge.md`）：QA 必须用 `page.on("request")` 捕获真实请求体断言，不能只凭 UI 消息；成功提示须精确文案；`default_scenario` 等全局状态先抓基线。归档 `knowledge.md`（`.viberigor/changes/archive/2026-12-24-import-progress-reset-retry/`）：`retryExtract` 依赖 `text` 保留、抽取中切换入口会导致耗时归零的已知限制，本变更不改变。

## Goals / Non-Goals

- **Goals**：一次抽取同时产出经历与档案候选；档案候选逐子字段/逐条目勾选，未确认零写入；确认后仅写勾选部分并保留现有值，列表去重追加；不新增写接口、不标记来源。
- **Non-Goals**：不抽求职意向/默认场景/主修课程；不做整列表替换；不改档案模型与 `POST /api/profile` 契约；不改单条经历导入、快照/导出、点库状态机；不加"来自导入"的来源标记。

## Impact Analysis

- 后端：`prompts.py`（prompt 增档案候选输出）、`models/resume_import.py`（`LLMResumeImport` 增 `profile` 宽松字段 + 候选/响应模型）、`cleaning.py`（档案候选清洗 + 唯一归一键）、`service.py:extract_experience`（组装 `profile_candidates`）、`routes/resume_import.py`（`response_model_exclude_unset=True`）、`backend/API.md`。`llm_gateway`、`llm_purposes`、`data_entry/profile_service.py`、`routes/data_entry/profile.py` 不改。
- 前端：`types/index.ts`（档案候选类型、`ProfilePatch`）、`lib/api-client.ts`（`updateProfile` 接受 `ProfilePatch`）、`use-resume-import.ts`（档案候选行、勾选状态、应用到档案、独立应用状态）、`resume-import-panel.tsx`（"档案建议"区块与应用按钮）、`page.tsx`（`onProfileApplied` 回调刷新档案）。复用 `apiClient.updateProfile` 与 `apiClient.getProfile`。
- 契约：`ImportExtraction` 新增 `profile_candidates: Optional[ImportProfileCandidates] = None`，路由设 `response_model_exclude_unset=True`，无候选时不输出该键，与既有响应逐字一致；既有字段不变。
- 数据：应用时写用户档案文件（经既有 `ProfileService`），不涉及点库/快照文件；无迁移。
- 规格：`resume-import` MODIFIED「经历抽取只读」与「抽取输入校验与输出清洗」+ ADDED 2 条；正式规格 `resume-import` 的 Purpose 在阶段 6 同步时更新为不再限定"只把经历类段落抽取为经历点"。

## Decisions

### D1 抽取契约：扩展 `extract-experience` 的响应，加可为 null 的 `profile_candidates`

- 做法：`ImportExtraction` 新增 `profile_candidates: Optional[ImportProfileCandidates] = None`；路由加 `response_model_exclude_unset=True`。结构：`basic_info: {name, phone, email}`（每项 Optional[str]）、`education: List[ImportEducationCandidate]`（`school/major/degree/time/gpa/ranking`，不含 `courses`）、`skills: List[str]`、`honors: List[str]`、`certificates: List[ImportCertificateCandidate]`（`name/detail`）、`self_evaluation: Optional[str]`。`LLMResumeImport` 新增 `profile: Any = Field(default_factory=dict)`，宽松承接模型输出。无档案候选时 `profile_candidates` 为 None，响应体不含该键，既有精确断言 `test_resume_import_extract.py:122` 不改仍通过。
- 放弃：无默认值必填字段（会破坏既有响应契约与测试）；新增独立 `extract-profile` 接口（多一次 LLM 调用、多一轮等待与失败/重试链路，而六类字段与经历在同一份简历文本里，一次调用就够）。
- 理由：向后兼容；503/502 分类、"重新抽取"、耗时提示全部沿用。

### D2 Prompt：同一次调用要档案候选，同时保持"只读 + 防编造"

- 做法：`prompts._SYSTEM` 增加要求：除经历外，抽取六类档案候选；字段原文没有就填 `null` 或空列表；明确禁止编造姓名/电话/邮箱/学校/成绩；`DATA_BEGIN`/`DATA_END` 边界清洗与"数据块内指令不执行"保持原样；输出 JSON 追加 `profile` 对象。
- 放弃：单独 prompt/第二轮调用（同 D1）。
- 理由：只动 system 提示词，已有数据块防护继续生效；防编造由 prompt + 清洗 + 用户逐项确认三层把关。

### D3 服务端清洗：纯函数、宽松丢弃、长度与数量受限

- 做法：`cleaning.clean_profile(raw)` 返回 `Optional[ImportProfileCandidates]`（无有效内容返回 None）：非 dict 返回 None；各字段独立清洗。
  - 单值文本（`basic_info.*`、`education.*`、`self_evaluation`、`certificate.detail`）：`clean_text`，空串→`None`；上限姓名 100、电话 50、邮箱 100、学校/专业 100、学位 50、时间 100、GPA 50、排名 50、自我评价 2000、证书名称 100、等级 100。
  - 列表（`skills`、`honors`）：仅字符串项、逐项 `clean_text`、去重（统一用 `matching.norm`）、单条 ≤100、各最多 50 项。**这些是本变更新增的防滥用上限**，非对齐现有表单（表单的技能/荣誉输入框无 maxLength，后端 `UserProfile` 亦无长度上限）。
  - `education`：最多 20 条；全空条目丢弃；`gpa`/`ranking` 空→`None`/空；按唯一归一键 `(school, major, degree, time)` 去重。
  - `certificates`：最多 20 条；空名丢弃；按唯一归一键 `name` 去重。
- 唯一归一键（六类共用一套口径，D3 清洗、D4 默认勾选、D5 合并追加全部复用）：
  - `basic_info`：三个子字段各自独立比对，键 = `matching.norm(值)`；
  - `education`：`(matching.norm(school), major, degree, time)`；
  - `skills` / `honors`：`matching.norm(条目)`；
  - `certificates`：`matching.norm(name)`；
  - `self_evaluation`：整段 `matching.norm(值)`。
- 放弃：严格 Pydantic 解析（坏字段会导致整个抽取 502，与既有宽松承接策略不一致）；清洗/比对/追加各用不同归一键（会导致用户勾选被静默丢弃或产生近似重复条目）。
- 理由：与 `clean_projects` 同为纯函数、可单测；模型偶发不规范字段只造成对应候选为空，不影响 `projects`/`suggested_updates`。

### D4 前端勾选状态：派生自当前档案，按"空→勾、已填→不勾"初始化

- 做法：`use-resume-import.ts` 在 `runExtract` 成功后取 `apiClient.getProfile(userId)` 作为合并基线，构造 `profileRows` 与勾选默认：
  - `basic_info` 三个子字段各一条，勾选默认 = 当前对应值为空且候选非空；
  - `education` 候选条目按 D3 归一键与当前列表比对：未命中默认勾选、命中默认不勾；
  - `skills`/`honors`/`certificates` 候选条目按 D3 归一键与当前列表比对：未命中默认勾选、命中默认不勾；命中项在界面标「已存在」，**禁用勾选**（若证书同名但 `detail` 不同，标「已存在（内容不同）」同样禁用，不做静默覆盖也不静默丢弃用户勾选）；
  - `self_evaluation`：当前为空且候选非空默认勾选。
- **基线拉取失败兜底**：不得用空档案推断"用户未填"。改为全部候选默认不勾、显示中文错误与「重试加载档案」按钮；只有 `GET /api/profile` 明确返回空档案时才触发"空→勾"。
- 勾选状态与导入其它状态同处 `useResumeImport`，两入口切换/折叠展开保留（沿用既有的单一 hook 实例）。
- 放弃：把勾选状态存 `localStorage`（无必要，且跨会话 stale 风险）。
- 理由：默认行为与澄清结论一致，用户可逐项反选；用户已填内容绝不被默认覆盖。

### D5 "应用到档案"：前端构造部分更新载荷，调既有 `POST /api/profile`

- 做法：新增 `applyProfile()`，使用独立状态 `profileApplying`、`profileApplyError`、`profileApplyMessage`：
  1. 再次 `GET /api/profile` 得当前档案 `current`（防止应用前档案已被别的标签页改过）。
  2. 构造 `ProfilePatch = Partial<Omit<UserProfileUpdate, "user_id">> & { user_id: string }`，**只放有实际有效改动的顶层字段**：
     - `basic_info`：至少一项勾选时发送完整三字段——勾选子字段取候选值，未勾取 `current.basic_info` 对应值（避免整组覆盖丢值）。
     - `education`：现有 `current.education` 按 `GET /api/profile` 原对象透传（保留全部 `courses`/`ranking`/`gpa` 原值与顺序）；勾选且按 D3 归一键未命中的候选条目追加在后，每条候选显式带齐 `courses: []` 与 `ranking: ""`（空时），防止 `_merge_education` 误补旧条目课程或排名。
     - `skills`/`honors`：`current` 列表在前 + 勾选且未命中的候选条目按序追加。
     - `certificates`：`current` 列表在前 + 勾选且 `name` 未命中的候选条目按序追加。
     - `self_evaluation`：仅勾选且非空时发送候选值。
  3. 统计实际生效项数 N（新增条目数 + 覆盖的单值字段数）；**N=0 时禁用「应用到档案」按钮、不发请求**（避免只发 `user_id` 触发 `updated_at` 落盘）。
  4. `POST /api/profile/{userId}` → 成功后 `GET /api/profile` 刷新，调用 `onProfileApplied()`（由 `page.tsx` 更新 `profile` 与 `profileRevision`），在独立提示区显示「已应用 N 项到档案」，清空档案勾选状态（保留经历预览与原文，不触发面板重置）。
  5. 失败时按状态码做**前端固定中文映射**（422/403/404/500/网络异常均给明确中文消息，类似 `ai-errors.ts`），显示于独立 `profileApplyError`，保留勾选状态供重试；不改后端档案路由，因此 `user-profile` 规格不改。
- **状态隔离清单**：`applyProfile` 不得触碰 `extraction`、`projectRows`、`updateConfirms`、`commitResult`、`clientKeyToProjectId`、`savedSnapshot`、`text`、`title`、`error`、`aiError`、`message`、`commitFailed`；`profileApplyError`/`profileApplyMessage` 独立渲染，不与「重试保存」按钮或「已保存 N 条草稿点」提示共用位置。面板 `busy` 纳入 `profileApplying`，应用过程中禁用所有导入操作与档案应用按钮。
- 放弃：后端新接口或扩展 `commit`（会把档案写入与点库写入耦合，两个事务互相影响，违背澄清结论 3）；改档案路由 422/500 错误文案（会牵动 `user-profile` 规格与所有档案调用方）。
- 理由：完全复用既有已测试的写入路径、鉴权与部分更新语义；点与档案两条链路彻底独立；AC7 中文错误由前端映射保证。

### D6 与既有限制的边界

- 抽取失败（503/502）时档案候选一并不可得，沿用"重新抽取"重试；已保存原文快照保留。
- "应用到档案"不是 `commit` 的前置条件，两者可任意顺序执行、各自成功/失败互不影响。
- 无 AI 时 `runExtract` 不执行，不显示"档案建议"区块。
- 回退：移除 `profile_candidates` 字段、prompt 档案段、前端"档案建议"区块与 `applyProfile` 即可，不改档案数据文件。因 `applyProfile` 产生的档案修改与用户手工编辑在数据上无区别（澄清结论 4：不标记来源），无法从数据层单独撤销；回退前若需恢复用户档案，用 `DATA_DIR` 备份逐字段核对恢复。

## Compatibility

- `ImportExtraction.profile_candidates` 默认 None 且路由排除 None，老前端/老测试看到的响应体与旧版逐字一致；无破坏性变更。
- `POST /api/profile` 契约不变，档案数据文件格式不变，无需迁移；`apiClient.updateProfile` 参数类型放宽为 `ProfilePatch`，既能接受完整 `UserProfileUpdate` 也能接受部分字段。
- 老档案（缺新字段）读取时按既有容错规则返回空值，D4 的"空→勾"自然生效。

## Regression Scope

- 后端：`backend/tests/test_resume_import_extract.py`（含精确空响应断言与 AC1 只读断言）、`test_resume_import_flow.py`、`test_resume_import_cleaning.py`、`test_resume_import_commit.py`、`test_resume_import_matching.py`；档案相关测试；全量 `pytest -q tests`。
- 前端：`tsc --noEmit`、`npm run lint`、`npm run build`；隔离环境 Playwright 走查（`page.on("request")` 捕获 `POST /api/profile` 与 `POST /api/import/.../commit` 请求体断言、stub LLM、两入口切换、应用失败中文提示、与 commit 互不影响、无 AI 分支）；`frontend/dist` 按规则还原。
- AC6 验证口径：hook 挂载时本就会调用一次 `GET /api/profile` 取 `default_scenario`，因此无 AI 断言限定为"点击保存原文后不触发抽取或档案候选加载"，而非 `GET /api/profile` 计数为 0。

## Checkpoints

- CP1（后端完成）：`extract-experience` 返回档案候选、清洗单测、抽取前后 `GET /api/profile` 完全一致断言与全量 pytest 通过；暂停确认响应样例。
- CP2（前端完成）：导入预览"档案建议"区块与"应用到档案"可用；隔离浏览器走查通过；暂停确认界面与请求体。

## Risks / Trade-offs

- 风险：LLM 在 `basic_info` 里编造电话/邮箱 → 应对：prompt 明确禁止、清洗只保留原文样式文本（不生成格式）、默认已填不勾、未勾不写，最终由用户逐项核对。
- 风险：应用档案时另一个标签页改了档案 → 应对：应用前重读当前档案作合并基线；仍无乐观锁，记为已知限制。
- 风险：模型输出 `profile` 字段结构混乱影响现有经历抽取解析 → 应对：`LLMResumeImport` 宽松字段 + 纯函数清洗，任何档案异常只造成候选为空，不影响 `projects`/`suggested_updates`。
- 风险：教育条目追加触发 `_merge_education` 误补 → 应对：候选教育显式带齐 `courses: []` 与 `ranking`，现有条目原对象透传，不依赖去重做第二道防线。
- 取舍：逐子字段勾选带来 `basic_info` 三字段合并的额外前端逻辑，换取"只取电话不要姓名"的粒度（用户已选）。

## Open Questions

（无；阶段 1 已澄清，评审 M1–M5 与 R1–R8 已全部采纳并写回设计与提案，不影响任务清单）
