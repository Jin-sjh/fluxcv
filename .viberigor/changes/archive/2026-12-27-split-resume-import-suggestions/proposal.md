# Proposal

## Why

用户反馈完整简历导入仍会出现超时。实测 2026-12-27 21:31 与 21:35 两次请求输入均为 16837 tokens，都在 240 秒总预算处被取消；21:12 成功那次为 8553 tokens、已耗时 229.5 秒。原因是单次调用把 41 条现有点库全部送模（`existing_points` 约 11797 字符，占 16837 tokens 的约 70%；简历原文 3555 字，system 1326 字符），思考模式下 reasoning 又占输出的 60%–79%，点库继续增长后主抽取会被越拖越慢；同时用户只能干等，现有点建议失败还会导致整次抽取失败。

把“从简历抽取经历/档案”和“对现有点提改写建议”拆成两次独立调用：主抽取只带简历原文，先返回可用结果；现有点建议作为后台任务自动运行，完成后追加，超时或失败不阻塞主流程。

## Classification

- **Type**: performance
- **Level**: L3（C3 跨模块：后端抽取/建议任务/用途配置 + 前端状态与轮询 + 规格与接口文档；R2 改动 `extract-experience` 的返回行为并新增后台任务接口，涉及公共契约与核心导入链路；取较高 C3 → L3）

## What Changes

1. **BREAKING** 主抽取不再把现有点库送模，也不再同步返回 `suggested_updates`：`POST /api/import/{user_id}/extract-experience` 仍读取本人点库快照用于确定性的重复/已有项目匹配，但发给模型的消息只带简历原文；响应保留 `suggested_updates: []` 字段以兼容现有结构，`projects` 与 `profile_candidates` 行为不变，仍只读。
2. 新增后台“现有点建议”任务与查询接口：主抽取成功后前端自动发起；建议调用只把简历原文与精简后的现有点（仅保留建议判别所需字段）传给模型，只产出 `suggested_updates`，并经与现在相同的资格、版本与清洗校验；任务状态可查询（等待/运行/成功/失败），成功返回建议列表，失败只给固定分类原因。所有新接口要求登录会话，只能访问本人任务。
3. 新增 LLM 用途 `resume_import_suggestions`：模型 `INSTRUCTOR_MODEL`、总超时 600 秒、最多 3 次尝试、温度 0.2，沿用网关总预算语义、错误分类、用量记录与环境变量覆盖；`resume_import` 主抽取用途保持 240 秒，思考模式不变。提示词拆分为主抽取与建议两套，为防止边界标记注入的清洗继续保留。
4. 前端在 AI 可用且主抽取成功后自动开始建议任务并轮询进度：主结果立即展示、编辑、确认保存，不等待建议；建议区域单独显示分析中（含已耗时），成功后展示旧值/新值且「确认更新」默认不勾选，失败只显示固定中文错误与「重试分析建议」；重试只重跑建议任务，不重新抽取、不新建快照。
5. 任务结果防串扰：重新抽取或确认保存后，旧建议任务的迟到结果必须被忽略，不覆盖新状态、不把过期建议带入保存；后端保存时继续按 `expected_version` 与资格复核。
6. 假设：任务状态只保存在当前后端进程内。页面刷新本来就会丢弃当前抽取结果，因此建议任务不持久化；后端重启后进行中的任务中断，前端查询视同建议失败并允许重试。
7. 同步更新 `resume-import`、`llm-management` 规格与 `backend/API.md`；不修改点库/档案/快照的数据结构，不改保存（commit）接口语义，不改网关超时/重试实现，不新增思考参数或关闭思考。

## Existing Behavior To Preserve

- 主抽取输入校验（去空白后非空且 ≤30000 字，422 `TEXT_TOO_LONG` / `INVALID_IMPORT_INPUT`）、输出清洗上限与宽松丢弃、只读不写快照/点库/档案、无档案候选时不含 `profile_candidates`、伪造边界标记清洗（`backend/app/modules/resume_import/service.py:96-182`、`prompts.py`、`tests/test_resume_import_extract.py`）。
- 确定性去重与匹配：读取本人点库快照（含归档点）标 `existing`/`possible_duplicate` 与候选/原因，默认选择策略不变（`service.py:106-160`、`matching.py`、`resume-import` 规格「去重标注与逐项选择」）。
- 建议更新资格与写入约束：只保留当前存在、`source=ai`、非 `locked`/`archived` 且字段确有变化的点；带 `expected_version`；未勾选不写入；保存时冲突/失格进 `failed_items`（`service.py:162-176,214-367`、`matching.py`、规格「建议更新」）。
- 失败与错误不准泄露：主抽取未配置 503 `LLM_NOT_CONFIGURED`，超时/上游/无效 502 `LLM_FAILED` 且 `details.reason` 仅分类值；响应、界面不出现上游原文、密钥、模型名；失败保留原文快照且「重新抽取」只调抽取接口（`service.py:52-66,114-123`、`tests/test_resume_import_extract.py`、`frontend/src/app/workspace/use-resume-import.ts`）。
- 保存流程：`POST /api/import/{user_id}/commit` 唯一写入入口、新建/并入/跳过、`draft`+`ai` 版本 1、历史记录、部分失败重试只补剩余项（`service.py:214-367`、`tests/test_resume_import_flow.py`）。
- 认证与越权边界：所有 `/api` 路由要登录会话，`ensure_own_identity` 只允许操作本人 `user_id`（`backend/app/routes/resume_import.py`、`app/security.py`、`user-auth` 规格）。
- LLM 网关契约：用途表默认与环境变量覆盖、总超时覆盖所有尝试与退避、只重试可恢复原因、每次调用记一条用量行、不改变思考模式参数（`app/services/llm_purposes.py`、`llm_gateway.py`、`llm-management` 规格）。
- 界面现有流程：AI 不可用（`llm_available=false`）不发起抽取仍可保存；统一输入框路由/附件行为不变；保存成功后刷新点库与档案合并确认行为不变（`workspace-ai`、`resume-import` 规格、`resume-import-panel.tsx`）。
- 执行段 60 确认的 `resume_import` 主抽取默认 240 秒保持。

## Acceptance Criteria

1. 后端测试断言：主抽取调用网关时发给模型的消息不含 `existing_points`（仅简历原文/系统提示），但服务端仍用本人当前点库完成候选项目/点的重复标注；一次主抽取只产生一次 `resume_import` 调用。
2. 主抽取响应保留 `projects`（含 `match`/`points`）、`profile_candidates`（有则含、无则省略）与空 `suggested_updates`；快照、点库、档案在抽取前后不变；现有输入/清洗/边界/错误分类测试回归通过。
3. 主抽取成功后前端自动创建建议任务并按间隔查询到终态；任务进行中主结果已可编辑并可成功确认保存。
4. 建议任务成功返回的 `suggested_updates` 与现有结构一致（`point_id`/`project_id`/`project_name`/`old`/`new`/`expected_version`），资格与清洗规则与旧实现一致，界面列出旧值/新值且「确认更新」默认不勾选，勾选后可正常保存更新。
5. 建议任务在模型超时/上游错误/输出无效时终态为失败且只返回固定分类原因；界面在建议区域单独显示中文错误与重试按钮，主结果与保存入口不受影响；点击重试只新建建议任务，不重新调用主抽取、不新建快照。
6. 新用途 `resume_import_suggestions` 默认值断言为 `(instructor, 600, 3, 0.2)`，环境变量覆盖生效；建议任务每次 LLM 调用记一条 `resume_import_suggestions` 用量行；`resume_import` 仍为 240 秒且不传思考开关参数。
7. 建议任务 POST/GET 接口要求登录会话，只允许访问本人任务；他人/不存在/已过期任务按既有权限契约返回 403/404 且不泄露任何上游/密钥/提示词；状态字段只按约定生命周期变化。
8. 重新抽取或确认保存后旧任务结果被忽略，不污染新抽取状态或保存请求；保存时版本冲突/资格失效仍按原契约返回 `failed_items`。
9. 前端 `npm run lint`、`npx tsc --noEmit`、`npm run build` 通过；后端全量 `pytest` 通过（已知基线失败除外）；接口文档与两份正式规格同步。
10. 实际浏览器 QA 走通：保存原文并抽取 → 主结果先出现并显示建议分析中 → 建议成功追加/失败单独提示并重试成功 → 确认保存/更新；记录测试脚本或截图证据。

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `resume-import`: 新增「现有点建议后台任务」需求；修改「经历抽取只读」「抽取输入校验与输出清洗」「抽取失败与错误分类」「建议更新」中关于主抽取不再带现有点、建议异步返回和展示/重试的部分。
- `llm-management`: 修改「用途配置」：用途表新增 `resume_import_suggestions`（600 秒、3 次尝试、0.2、`INSTRUCTOR_MODEL`）。

## Impact

- 后端：`backend/app/modules/resume_import/prompts.py`、`service.py`（可能新增同模块任务/建议模块）、`backend/app/models/resume_import.py`、`backend/app/routes/resume_import.py`、`backend/app/services/llm_purposes.py`；`backend/API.md` 与相关测试（`tests/test_llm_purposes.py`、`tests/test_resume_import_extract.py`、`tests/test_resume_import_flow.py`，新增建议任务测试）。不改 `llm_gateway.py` 核心逻辑，只使用既有总超时、错误分类与用量记录。
- 前端：`frontend/src/app/workspace/use-resume-import.ts`、`resume-import-panel.tsx`、`frontend/src/lib/api-client.ts`、`frontend/src/types/index.ts`；可能涉及共享 `importState` 的 `workspace/page.tsx`，但统一输入与单条导入流程不变。前端无自动化单测，按项目规则用 lint/tsc/build 与浏览器 QA。
- 规格：`.viberigor/specs/resume-import/spec.md`、`.viberigor/specs/llm-management/spec.md`（阶段 3 写 delta，阶段 6 同步）。
- 数据与外部状态：不新增或迁移持久化数据；建议任务状态仅在进程内存（见假设）；不触碰 `backend/data`、`frontend/dist` 等既有运行时产物。
- 外部调用方：仅当前前端使用 `extract-experience`；返回行为变化会影响旧调用方读取 `suggested_updates`（**BREAKING**），需按新接口获取建议。
