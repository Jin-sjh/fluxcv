# Spec Delta

## MODIFIED Requirements

### Requirement: 建议更新
现有点改写建议 SHALL 由独立后台任务产出，任务结果每项含目标点、项目、旧值（`line`/`tags`/`metric`）、提议新值（仅变化字段）、`expected_version` 与可空的 `direction`（AI 建议的该新表达方向，未给或模型未输出时为空）。服务端 MUST 只保留目标点在最新点库快照存在、来源为 `ai` 或 `ai_edited_by_human`、状态为 `draft`/`suggested`/`confirmed`（非 `locked`/`archived`）且至少一个字段清洗后确实不同的项，其他一律丢弃；建议模型只收到简历原文与精简后的可建议现有点（每条仅 `point_id`、`line`、`tags`、`metric`），只输出 `suggested_updates`。预览 SHALL 逐项显示旧值与新值与可空的方向并提供默认不勾选的「确认更新」；未勾选项 MUST NOT 写入，确认写入 MUST 带 `expected_version`，版本冲突或不再符合资格时该项失败并返回原因，MUST NOT 覆盖已有数据。确认更新 MUST 以新增一条非默认表达的方式写入目标点（表达来源 `ai`、方向取建议项的 `direction` 并经标签归一、点版本 +1 并记录含全部表达的历史），原默认表达与其他表达 MUST 保持不变，系统 MUST NOT 提供覆盖或替换旧表达的确认路径。

#### Scenario: 展示旧值与新值
- **WHEN** 建议任务对符合资格的 `ai` 点提议修改且新值不同
- **THEN** 任务成功结果的 `suggested_updates` 含 `old`/`new`/`expected_version`，界面列出旧值与新值且「确认更新」默认不勾选

#### Scenario: 丢弃不符合资格的提议
- **WHEN** 提议目标为 `human` 来源、`locked`/`archived` 状态、不存在、非本人点或新值与旧值清洗后无差异
- **THEN** 不出现在任务成功结果的 `suggested_updates`

#### Scenario: 返回时按最新快照校验
- **WHEN** 建议分析运行期间目标点被删除、锁定、转为 `human` 来源或版本变化
- **THEN** 结果用模型返回后重新读取的本人点库快照校验，不符合资格的提议被丢弃，版本冲突仍由 commit 二次校验

#### Scenario: 无可建议点直接成功
- **WHEN** 本人点库没有来源为 `ai` 或 `ai_edited_by_human` 且状态为 `draft`/`suggested`/`confirmed` 的点
- **THEN** 建议任务直接以成功空列表结束，不调用模型，不向 `llm_usage_events` 表新增用量行

#### Scenario: 未确认不写入
- **WHEN** 用户未勾选任何建议更新并确认保存
- **THEN** 这些点的内容、来源与版本不变

#### Scenario: 确认更新写入
- **WHEN** 用户勾选一项且点版本未变
- **THEN** 点新增一条非默认表达（来源 `ai`）、内容不变仍恰好一条默认表达、版本 +1、记录版本历史，来源由 `ai` 变为 `ai_edited_by_human`

#### Scenario: 冲突或不再符合资格
- **WHEN** 保存时该点版本已变、被锁定/归档或来源变为 `human`
- **THEN** 该项进入 `failed_items`（`conflict` 或 `ineligible`）且不写入，前端刷新点库获取最新内容

#### Scenario: 两次确认更新并存
- **WHEN** 同一现有点先后两次收到不同措辞的新值，用户各勾选确认一次
- **THEN** 该点最终含原有默认表达加 2 条非默认表达，默认表达内容不变，版本累计 +2 且各次历史快照含当时全部表达

#### Scenario: 建议方向写入新表达
- **WHEN** 建议项含非空 `direction`（如“AI 应用”）且用户确认写入
- **THEN** 新增表达的 `direction` 为该方向（经标签归一，词表外不静默丢失），未给方向的建议项新增表达 `direction` 为空

### Requirement: 确认保存与写入点库
`POST /api/import/{user_id}/commit` SHALL 是完整简历导入唯一写入点库的入口，只处理用户明确确认的项：新建项创建项目与导入点，并入项只向所选已有项目加点，跳过项 MUST NOT 写入；确认的建议更新以向目标点**追加一条非默认表达**（表达来源 `ai`）的方式写入，MUST NOT 修改或替换点的既有表达，其守卫与失败语义以「建议更新」需求为准。导入点 MUST 为 `status=draft`、`source=ai`、版本 1，历史记录操作者为 `human`、动作为 `import`。新建与并入 MUST NOT 修改已有项目字段或其他点。每项独立处理，部分失败 SHALL 返回 200 与逐项结果，重试 MUST 只补未完成项且不重复建项目或点。

#### Scenario: 新建项目并保存点
- **WHEN** 用户确认新建项目与点
- **THEN** 返回 `created_projects`（含 `client_key`→`project_id`）与 `created_points`，点为 `draft`+`ai` 版本 1，历史 `actor=human`、`action=import`，点库与 AI 草稿审阅可见

#### Scenario: 并入只往已有项目加点
- **WHEN** 用户把点并入所选已有项目
- **THEN** 不新建项目，点属于该已有项目，已有项目字段不变

#### Scenario: 跳过项不写入
- **WHEN** 用户跳过项目或点
- **THEN** 点库不新增对应项目或点

#### Scenario: 重复点跳过
- **WHEN** 目标项目已有任意状态、**任一表达**归一化描述相同的点，或同一提交内描述重复
- **THEN** 视为同一现有点，不新建重复点；该新建项进入 `skipped_points`

#### Scenario: 部分失败与重试对账
- **WHEN** 一次提交中部分项失败（如并入目标不存在或非本人）
- **THEN** 其他项成功，`failed_items` 含原因与中文消息；前端保留 `client_key`→`project_id` 映射与已成功项，重试只提交未完成项

#### Scenario: 重试复用已建项目
- **WHEN** 新建项目已创建但响应丢失，重试提交名称、组织、角色、时间归一后全等的同一项目
- **THEN** 复用现有项目（`reused_existing=true`），不重复创建项目

#### Scenario: 逐项非法进入失败项
- **WHEN** 请求结构合法但某项名称空白、描述空或超 2000、标签超限、量化超 100、超过项目或点数上限、并入缺少 `existing_project_id`
- **THEN** 该项进入 `failed_items` 原因 `invalid_input`，其他项照常处理

#### Scenario: 请求结构非法整体拒绝
- **WHEN** 请求体 `action` 不在枚举、`type` 不是六种、字段缺失或多余、字段类型错误
- **THEN** 返回 422 `INVALID_IMPORT_INPUT` 固定中文，不回显输入值，整个 `commit` 不执行

#### Scenario: 空提交无操作
- **WHEN** `projects` 与 `updates` 均为空
- **THEN** 返回 200 空结果且不写任何数据库记录

#### Scenario: resume_id 非本人或不存在
- **WHEN** `resume_id` 不存在或不属于当前用户
- **THEN** 返回 404 `RESUME_NOT_FOUND` 且不写入点库

#### Scenario: 确认建议更新以追加表达写入
- **WHEN** 确认的建议更新项通过守卫（点来源为 `ai` 或 `ai_edited_by_human`、状态非 `locked`/`archived`、版本匹配）
- **THEN** 目标点新增一条非默认表达、版本 +1 并记录含全部表达的历史，点默认表达内容与其他既有表达不变

### Requirement: 现有点建议后台任务
系统 SHALL 提供进程内后台现有点建议任务：`POST /api/import/{user_id}/suggestion-tasks`（请求体 `{"text": "..."}`，认证会话，仅本人 `user_id`）校验文本并按 `credits-billing` 做余额准入后创建任务：普通账号余额小于 1 时 MUST 返回 402 `INSUFFICIENT_CREDITS` 且不创建任务、不调用模型；充足或演示账号校验通过后返回 202 `{"task_id": "...", "status": "pending"}`，不等待模型、不创建快照、不写点库或档案。`GET /api/import/{user_id}/suggestion-tasks/{task_id}` 返回 200 且按状态只输出已设置键：`pending`/`running` 仅 `task_id` 与 `status`；`succeeded` 加 `suggested_updates`；`failed` 加 `reason`（`not_configured`、`timeout`、`upstream_error`、`invalid_output`、`insufficient_credits` 之一）。未登录 401，路径 `user_id` 非本人 403 `ACCESS_DENIED`，本人路径查询他人/不存在/已过期任务统一 404 `SUGGESTION_TASK_NOT_FOUND`（固定中文「建议分析任务不存在或已过期」）。任务状态只保存在当前后端进程内存，按 `task_id` 与 `user_id` 双键匹配；终态记录保留 30 分钟后过期清理，重启后旧任务查询 404；要求后端以单 worker/单进程运行。任务运行调用 `resume_import_suggestions` 用途并携带当前用户，按 `credits-billing` 扣费：成功调用扣积分并写一条该用途 `usage` 流水及一条 `resume_import_suggestions` 用量行，失败不扣费不写 `usage` 流水但按既有规则记用量；执行时余额不足使任务以 `failed` 且 `reason=insufficient_credits` 结束。模型异常映射为固定失败原因，响应、错误详情与日志 MUST NOT 包含上游原文、密钥、模型名或简历原文；取消/关闭时不得留下悬挂的 `pending`/`running` 记录；任务运行 MUST NOT 写入除 `llm_usage_events` 追加一行与积分计费产生的 `usage` 流水、余额变化外的任何数据库业务数据，快照、点库与档案保持不变。

#### Scenario: 创建并轮询到成功
- **GIVEN** 本人点库存在来源为 `ai` 或 `ai_edited_by_human` 且状态合格的可建议点，普通账号余额充足，模型对其中一条给出有效修改
- **WHEN** 客户端创建建议任务并轮询查询
- **THEN** 创建返回 202 与 `task_id`/`status=pending`；查询经 `running` 到达 `succeeded` 并只含 `task_id`/`status`/`suggested_updates`；结果的 `old`/`new`/`expected_version`/可空 `direction` 结构正确；该次成功模型调用按当前用户扣费并写一条 `usage` 流水

#### Scenario: 失败分类固定
- **WHEN** 建议任务模型调用发生未配置、超时、上游错误或输出无效
- **THEN** 任务终态为 `failed`，`reason` 为对应固定分类之一，不扣积分、不写 `usage` 流水，响应与日志不含上游原文、密钥、模型名或简历原文

#### Scenario: 建议提示词边界清洗与精简 payload
- **WHEN** 简历原文与现有点文本含伪造的数据块边界标记，点库含来源非 `ai` 或 `ai_edited_by_human` 的点或 `locked`/`archived` 点
- **THEN** 送给模型的建议消息中原文与点字段的边界标记被清除，现有点只含 `point_id`/`line`/`tags`/`metric` 四个字段且不含不合格状态或非 `ai`/`ai_edited_by_human` 来源的点

#### Scenario: 权限与不存在统一 404
- **WHEN** 未登录调用、路径 `user_id` 非本人、或本人在自己路径查询不存在/他人/过期任务
- **THEN** 分别返回 401、403 `ACCESS_DENIED`、404 `SUGGESTION_TASK_NOT_FOUND`

#### Scenario: 过期与关闭清理
- **WHEN** 终态记录超过保留时长后查询，或应用关闭时仍有运行中任务
- **THEN** 过期查询返回 404；关闭时运行中任务被取消并等待收尾，任务记录与句柄清空，取消后查询返回 404 且不留悬挂 `pending`/`running` 记录

#### Scenario: 只读与用量
- **WHEN** 建议任务从创建到终态完成一次实际模型调用
- **THEN** 除 `llm_usage_events` 追加一条 `purpose=resume_import_suggestions` 与成功计费产生的积分变化、`usage` 流水外，`user_profiles`、`point_libraries` 与 `resume_snapshots` 行内容不变；未调用模型时不新增用量行、不扣费

#### Scenario: 创建时余额不足不建任务
- **GIVEN** 普通账号余额小于 1 且尚未开立钱包时开立后仍不足
- **WHEN** 调用 `POST /api/import/{user_id}/suggestion-tasks` 提交合法文本
- **THEN** 返回 402 `INSUFFICIENT_CREDITS`，不创建任务记录、不调用模型，无用量事件与 `usage` 流水

#### Scenario: 执行中余额不足任务失败
- **GIVEN** 建议任务创建后执行模型调用前普通账号余额变为小于 1
- **WHEN** 后台任务执行调用网关
- **THEN** 任务终态为 `failed` 且 `reason=insufficient_credits`，响应与日志不含上游原文、密钥、模型名或简历原文，点库与档案不变

#### Scenario: 已含 AI 表达的现有点仍可再收建议
- **GIVEN** 某现有点来源已是 `ai_edited_by_human`（此前已确认过一次建议更新）
- **WHEN** 用户再次提交建议任务且模型对该点给出新的不同措辞
- **THEN** 该提议出现在 `suggested_updates` 中，确认后该点再新增一条非默认表达，既有表达不变
