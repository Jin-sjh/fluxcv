# Spec Delta

## MODIFIED Requirements

### Requirement: 抽取失败与错误分类
抽取接口的失败分类 SHALL 与既有导入抽取一致：当前 provider 需要密钥且未配置 MUST 返回 503 `LLM_NOT_CONFIGURED`；超时、上游错误或输出无效 MUST 返回 502 `LLM_FAILED`，`details` 只含对应 `reason`（`timeout`/`upstream_error`/`invalid_output`）；普通账号余额小于 1 时 MUST 返回 402 `INSUFFICIENT_CREDITS`（`details` 含当前余额与 `required: 1`），不归类为 502/503。响应体、错误详情与界面 MUST NOT 包含上游原文、密钥、模型名或 `[object Object]`；抽取失败时已保存的原文快照 SHALL 保留，界面显示中文错误与「重新抽取」，重试只重新调用抽取接口，不新建快照。

#### Scenario: 未配置返回 503
- **WHEN** provider 需要密钥且未配置时调用 `extract-experience`
- **THEN** 返回 503 `LLM_NOT_CONFIGURED`，不写入点库

#### Scenario: 上游失败分类
- **WHEN** 抽取发生超时、上游错误或输出无效
- **THEN** 返回 502，`details.reason` 为对应值之一，不含上游原文、密钥或模型名

#### Scenario: 失败保留快照并可重试
- **WHEN** 原文已保存为快照后抽取失败
- **THEN** 界面保留快照结果并显示中文错误与「重新抽取」；点击重新抽取只发 `extract-experience` 请求，不新建快照

#### Scenario: 余额不足返回 402
- **GIVEN** 普通账号余额小于 1，且尚未开立钱包时按 `credits-billing` 开立后余额仍不足
- **WHEN** 调用 `POST /api/import/{user_id}/extract-experience` 且文本校验合法
- **THEN** 返回 402 `INSUFFICIENT_CREDITS`，`details` 含当前余额与 `required: 1`，不发起上游请求，不写用量事件或 `usage` 积分流水，已有快照与点库不变

### Requirement: 现有点建议后台任务
系统 SHALL 提供进程内后台现有点建议任务：`POST /api/import/{user_id}/suggestion-tasks`（请求体 `{"text": "..."}`，认证会话，仅本人 `user_id`）校验文本并按 `credits-billing` 做余额准入后创建任务：普通账号余额小于 1 时 MUST 返回 402 `INSUFFICIENT_CREDITS` 且不创建任务、不调用模型；充足或演示账号校验通过后返回 202 `{"task_id": "...", "status": "pending"}`，不等待模型、不创建快照、不写点库或档案。`GET /api/import/{user_id}/suggestion-tasks/{task_id}` 返回 200 且按状态只输出已设置键：`pending`/`running` 仅 `task_id` 与 `status`；`succeeded` 加 `suggested_updates`；`failed` 加 `reason`（`not_configured`、`timeout`、`upstream_error`、`invalid_output`、`insufficient_credits` 之一）。未登录 401，路径 `user_id` 非本人 403 `ACCESS_DENIED`，本人路径查询他人/不存在/已过期任务统一 404 `SUGGESTION_TASK_NOT_FOUND`（固定中文「建议分析任务不存在或已过期」）。任务状态只保存在当前后端进程内存，按 `task_id` 与 `user_id` 双键匹配；终态记录保留 30 分钟后过期清理，重启后旧任务查询 404；要求后端以单 worker/单进程运行。任务运行调用 `resume_import_suggestions` 用途并携带当前用户，按 `credits-billing` 扣费：成功调用扣积分并写一条该用途 `usage` 流水及一条 `resume_import_suggestions` 用量行，失败不扣费不写 `usage` 流水但按既有规则记用量；执行时余额不足使任务以 `failed` 且 `reason=insufficient_credits` 结束。模型异常映射为固定失败原因，响应、错误详情与日志 MUST NOT 包含上游原文、密钥、模型名或简历原文；取消/关闭时不得留下悬挂的 `pending`/`running` 记录；任务运行 MUST NOT 写入除 `llm_usage_events` 追加一行与积分计费产生的 `usage` 流水、余额变化外的任何数据库业务数据，快照、点库与档案保持不变。

#### Scenario: 创建并轮询到成功
- **GIVEN** 本人点库存在可建议的 `ai` 点，普通账号余额充足，模型对其中一条给出有效修改
- **WHEN** 客户端创建建议任务并轮询查询
- **THEN** 创建返回 202 与 `task_id`/`status=pending`；查询经 `running` 到达 `succeeded` 并只含 `task_id`/`status`/`suggested_updates`；结果的 `old`/`new`/`expected_version` 结构正确；该次成功模型调用按当前用户扣费并写一条 `usage` 流水

#### Scenario: 失败分类固定
- **WHEN** 建议任务模型调用发生未配置、超时、上游错误或输出无效
- **THEN** 任务终态为 `failed`，`reason` 为对应固定分类之一，不扣积分、不写 `usage` 流水，响应与日志不含上游原文、密钥、模型名或简历原文

#### Scenario: 建议提示词边界清洗与精简 payload
- **WHEN** 简历原文与现有点文本含伪造的数据块边界标记，点库含非 `ai` 点或 `locked`/`archived` 点
- **THEN** 送给模型的建议消息中原文与点字段的边界标记被清除，现有点只含 `point_id`/`line`/`tags`/`metric` 四个字段且不含不合格状态或非 `ai` 点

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

### Requirement: 界面建议分析状态与陈旧结果防护
AI 可用时，主抽取成功后前端 SHALL 自动创建建议任务并递归轮询（间隔 2 秒）到终态，主结果立即展示、可编辑并可在建议未完成时确认保存；建议区域在有抽取结果时始终存在：分析中显示独立计时，成功后追加建议卡片（默认不勾选「确认更新」，空结果提示「未发现需要更新的现有点建议」），失败时用独立 `role="alert"` 显示固定中文错误与「重试分析建议」按钮（分析中不显示）。建议任务创建返回 402 `INSUFFICIENT_CREDITS` 或终态失败原因为 `insufficient_credits` 时 MUST 显示统一固定中文提示「积分不足，请联系管理员调整后再试」；其他创建失败显示固定「建议分析失败，请稍后重试」，查询 404/任务中断显示固定「建议分析已中断，请重试」，这类失败均保留当前原文与主结果且不触发登录失效或管理令牌事件。重试 MUST 只新建建议任务，使用与本次抽取绑定的原文，不重新调用主抽取、不新建快照。重新抽取、重试、保存成功失效或组件卸载后，旧任务/迟到响应 MUST 被忽略；保存按钮在存在项目行或建议更新时即可显示，`busy` 不含建议分析；AI 不可用时不发起主抽取与建议任务，既有保存原文、统一输入与附件路径不变。

#### Scenario: 主结果先展示并可保存
- **GIVEN** 主抽取已返回项目，建议任务尚未完成
- **WHEN** 用户编辑项目候选并点击「确认保存」
- **THEN** 主结果已可编辑，「确认保存」可见且不因建议分析被禁用；commit 载荷不包含尚未到达的建议

#### Scenario: 建议成功追加默认不勾选
- **WHEN** 建议任务成功返回更新建议
- **THEN** 建议区域列出旧值与新值，「确认更新」默认不勾选；勾选后确认保存按既有建议更新规则写入

#### Scenario: 建议失败独立提示并可重试
- **WHEN** 建议任务失败或查询返回 404
- **THEN** 建议区域显示独立中文错误与「重试分析建议」，主结果与保存入口不受影响；点击重试只发送 `POST .../suggestion-tasks`，不发送主抽取或保存快照请求

#### Scenario: 积分不足提示保留状态
- **WHEN** 创建建议任务返回 402 `INSUFFICIENT_CREDITS`，或任务轮询终态为 `failed` 且 `reason=insufficient_credits`
- **THEN** 建议区域显示「积分不足，请联系管理员调整后再试」与「重试分析建议」，保留当前原文与主结果，不跳转登录页、不清除会话、不打开管理令牌输入框

#### Scenario: 重新抽取丢弃旧任务结果
- **GIVEN** 旧建议任务仍在查询中
- **WHEN** 用户重新抽取并启动新任务
- **THEN** 旧任务迟到的成功/失败响应不覆盖新抽取状态与新任务状态，也不写入新 `suggested_updates`

#### Scenario: 保存后迟到建议被忽略
- **GIVEN** 保存请求进行中或已成功返回
- **WHEN** 旧建议任务迟到返回成功
- **THEN** 该结果被忽略，不写入已构造的保存载荷，也不污染保存成功后的空状态
