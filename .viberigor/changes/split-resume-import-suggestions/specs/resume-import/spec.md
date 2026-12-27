# Spec Delta

## MODIFIED Requirements

### Requirement: 经历抽取只读
AI 可用时 `POST /api/import/{user_id}/extract-experience` SHALL 读取本人点库快照与输入文本，但发给 `resume_import` 用途大模型的用户消息 MUST 只含清洗边界标记后的简历原文、MUST NOT 含 `existing_points` 或现有点文字；模型把经历类段落抽取为项目候选（名称、组织、角色、时间、类型）与点候选（描述、标签、量化结果），并同时抽取档案字段候选（基本信息、教育、技能、荣誉、证书、自我评价；不抽求职意向、默认场景、主修课程）；提示 MUST 禁止编造。基本信息、教育、技能等 MUST NOT 被抽取为经历点。一次主抽取 MUST 只调用一次 `resume_import`。本人点库快照只用于确定性的重复/已有项目匹配标注。抽取 MUST 只读：不修改快照、不写点库、不修改档案。主抽取响应 SHALL 固定返回 `suggested_updates: []`，不再同步返回建议更新；模型额外返回的 `suggested_updates` 或其他键 MUST 被忽略。无档案候选时响应 SHALL 不含 `profile_candidates` 键，兼容既有响应结构。

#### Scenario: 抽取经历与档案为候选
- **WHEN** 提交含经历、基本信息、教育与技能的合法文本
- **THEN** 返回项目与点候选以及档案字段候选；快照、点库与档案在抽取前后不变

#### Scenario: 主抽取消息不含现有点
- **WHEN** 本人点库已有点并提交简历原文抽取
- **THEN** 发给模型的用户消息只含 `{"text": ...}`，不含 `existing_points` 与原有点文字；响应 `suggested_updates` 为空列表；项目与点的重复/已有项目标注仍基于本人点库

#### Scenario: 只抽经历不回写档案
- **WHEN** 抽取前后读取 `GET /api/profile/{user_id}`
- **THEN** 返回内容完全一致，基本信息、教育与技能未成为点

#### Scenario: 无经历段返回空
- **WHEN** 文本不含经历类段落且模型返回空结果
- **THEN** 返回 200 且 `projects` 为空、`suggested_updates` 为空列表；界面提示「未识别到经历类段落」

#### Scenario: 伪造边界标记被清洗
- **WHEN** 输入文本含伪造的数据块边界标记
- **THEN** 这些标记在送模消息数据块中被清除，不能闭合或逃出数据块

#### Scenario: 无档案候选时响应兼容旧结构
- **WHEN** `extract-experience` 未产出任何有效档案候选
- **THEN** 响应体不含 `profile_candidates` 键，仅有 `projects` 与 `suggested_updates`

### Requirement: 抽取输入校验与输出清洗
抽取请求文本去首尾空白后 MUST 非空且 ≤30000 字，超出 MUST 返回 422 `TEXT_TOO_LONG` 中文提示且原文仍可保存；空或结构非法返回 422 `INVALID_IMPORT_INPUT`。模型输出 MUST 经服务端清洗：项目名空则丢弃、非法类型回退 `other`；点描述折叠后非空且 ≤2000 字，标签去空去重、单标签 ≤20 字且最多 5 个，量化结果空或 >100 字为 `null`，同描述去重；最多 20 个项目、每项目最多 20 条点；清洗后无有效经历返回空列表，仅模型输出无法解析时判无效。档案候选 MUST 经独立宽松清洗：单值空串为 null 且长度受限（姓名 100、电话 50、邮箱 100、学校与专业 100、学位 50、时间 100、GPA 50、排名 50、自我评价 2000、证书名称与等级 100）；技能与荣誉仅保留字符串、单条 ≤100 字、各最多 50 项、按归一化文本去重；教育最多 20 条、证书最多 20 条，按唯一归一键去重；非法字段仅丢弃该项，MUST NOT 影响经历候选。建议任务的创建请求 SHALL 复用同一文本校验（空白 422 `INVALID_IMPORT_INPUT`、超 30000 字 422 `TEXT_TOO_LONG`、多余字段 422），校验失败 MUST NOT 创建任务或调用模型。

#### Scenario: 输入超长
- **WHEN** 文本去首尾空白后超过 30000 字
- **THEN** 返回 422 `TEXT_TOO_LONG`，中文提示含仍可保存快照，不调用模型

#### Scenario: 输入为空
- **WHEN** 文本为空白
- **THEN** 返回 422 `INVALID_IMPORT_INPUT`，不调用模型

#### Scenario: 输出清洗
- **WHEN** 模型返回混合类型字段、非法类型、空描述、重复描述、超长标签、超长量化与超限数量
- **THEN** 非法类型回退 `other`、空描述丢弃、重复描述去重、标签与长度受限、量化空或超长为 `null`、项目与点数量受限

#### Scenario: 档案候选清洗与去重
- **WHEN** 模型返回的档案候选含超长字段、非字符串列表项、重复教育或证书、全空教育条目
- **THEN** 超长项与非法项被丢弃、列表仅保留合法字符串并去重、全空教育条目被丢弃，经历候选不受影响

#### Scenario: 输出无法解析
- **WHEN** 模型输出非对象或无法解析
- **THEN** 返回 502 `LLM_FAILED` 且 `details.reason` 为 `invalid_output`

#### Scenario: 建议任务创建输入校验
- **WHEN** 对 `POST /api/import/{user_id}/suggestion-tasks` 提交空白文本、超过 30000 字的文本或带多余字段的请求体
- **THEN** 分别返回 422 `INVALID_IMPORT_INPUT`、422 `TEXT_TOO_LONG` 或 422 校验错误，不创建任务、不调用模型

### Requirement: 建议更新
现有点改写建议 SHALL 由独立后台任务产出，任务结果每项含目标点、项目、旧值（`line`/`tags`/`metric`）、提议新值（仅变化字段）与 `expected_version`。服务端 MUST 只保留目标点在最新点库快照存在、来源为 `ai`、状态为 `draft`/`suggested`/`confirmed`（非 `locked`/`archived`）且至少一个字段清洗后确实不同的项，其他一律丢弃；建议模型只收到简历原文与精简后的可建议现有点（每条仅 `point_id`、`line`、`tags`、`metric`），只输出 `suggested_updates`。预览 SHALL 逐项显示旧值与新值并提供默认不勾选的「确认更新」；未勾选项 MUST NOT 写入，确认写入 MUST 带 `expected_version`，版本冲突或不再符合资格时该项失败并返回原因，MUST NOT 覆盖已有数据。

#### Scenario: 展示旧值与新值
- **WHEN** 建议任务对符合资格的 `ai` 点提议修改且新值不同
- **THEN** 任务成功结果的 `suggested_updates` 含 `old`/`new`/`expected_version`，界面列出旧值与新值且「确认更新」默认不勾选

#### Scenario: 丢弃不符合资格的提议
- **WHEN** 提议目标为 `human` 来源、`locked`/`archived` 状态、不存在、非本人点或新值与旧值清洗后无差异
- **THEN** 不出现在任务成功结果的 `suggested_updates`

#### Scenario: 返回时按最新快照校验
- **WHEN** 建议分析运行期间目标点被删除、锁定、转为人工来源或版本变化
- **THEN** 结果用模型返回后重新读取的本人点库快照校验，不符合资格的提议被丢弃，版本冲突仍由 commit 二次校验

#### Scenario: 无可建议点直接成功
- **WHEN** 本人点库没有来源为 `ai` 且状态为 `draft`/`suggested`/`confirmed` 的点
- **THEN** 建议任务直接以成功空列表结束，不调用模型，不新增 `llm_usage.jsonl` 用量行

#### Scenario: 未确认不写入
- **WHEN** 用户未勾选任何建议更新并确认保存
- **THEN** 这些点的内容、来源与版本不变

#### Scenario: 确认更新写入
- **WHEN** 用户勾选一项且点版本未变
- **THEN** 写入新值、版本 +1、记录版本历史，来源由 `ai` 变为 `ai_edited_by_human`

#### Scenario: 冲突或不再符合资格
- **WHEN** 保存时该点版本已变、被锁定/归档或来源已变
- **THEN** 该项进入 `failed_items`（`conflict` 或 `ineligible`）且不写入，前端刷新点库获取最新内容

### Requirement: 保存阶段状态与已耗时
完整简历导入点击「保存原文并抽取经历」后，界面 SHALL 显示当前阶段状态：保存快照阶段显示「正在保存原文…」；AI 可用时进入抽取阶段后显示「AI 正在抽取经历… 已耗时 N 秒（通常需要几十秒到几分钟）」，N 为从抽取阶段开始的本地计时（秒），MUST 随真实时间递增并在抽取结束后停止更新。主抽取结果返回后，建议区域 SHALL 独立显示建议分析状态：`pending`/`running` 时显示「正在分析现有点更新建议… 已耗时 N 秒（通常需要几十秒到几分钟）」，N 从建议任务本次开始时间起算，`pending → running` MUST NOT 重置，分析结束后停止更新；该状态 MUST NOT 阻塞主结果编辑与确认保存。界面 MUST NOT 显示百分比进度条或其他虚构的进度指示。

#### Scenario: 保存阶段显示阶段文案
- **GIVEN** `llm_available=true`
- **WHEN** 用户点击「保存原文并抽取经历」且快照请求进行中
- **THEN** 界面显示「正在保存原文…」阶段文案

#### Scenario: 抽取阶段显示递增耗时
- **GIVEN** 快照已保存、AI 抽取请求进行中
- **WHEN** 用户在抽取阶段停留 10 秒
- **THEN** 界面显示「AI 正在抽取经历…」且已耗时数字从 0 起递增至不小于 10 秒，抽取结束后停止更新

#### Scenario: 建议分析独立计时且不阻塞主结果
- **GIVEN** 主抽取已返回项目候选，建议任务仍在 `pending`/`running`
- **WHEN** 用户在建议分析阶段停留 5 秒
- **THEN** 建议区域显示「正在分析现有点更新建议…」与从建议开始时间起算的耗时数字且不清零；主结果可编辑且已显示「确认保存」

#### Scenario: 无 AI 时不出现抽取阶段
- **GIVEN** `llm_available=false`
- **WHEN** 用户保存原文成功
- **THEN** 界面不出现抽取阶段文案与耗时，显示保存成功提示与「打开简历编辑器」按钮

#### Scenario: 不出现假进度条
- **WHEN** 用户处于保存、抽取或建议分析任一阶段
- **THEN** 界面不存在百分比进度条或进度条组件

### Requirement: 导入成功后面板重置
完整简历导入「确认保存」全部成功（无失败项）后，系统 SHALL 清空原文输入框与标题输入框，保留成功提示与「打开简历编辑器」按钮，面板 SHALL 停留在导入入口，MUST NOT 自动切换标签页；同时 SHALL 失效当前建议任务并清空建议状态，之后到达的旧建议结果 MUST 被忽略。`commit` 返回 200 后（无论是否全部成功）MUST 在任何后续等待之前立即失效当前建议任务；若此时建议仍在 `pending`/`running`，SHALL 标记为中断失败（固定「建议分析已中断，请重试」文案，允许重试）；部分失败时保留已到达的抽取结果与已完成建议供重试保存，迟到的旧建议结果 MUST NOT 污染状态或后续保存载荷；`commit` 非 200 整体失败时 MUST NOT 失效建议。无 AI 时保存原文完成后，原文与标题 SHALL 同样清空。AI 可用且抽取失败或仍有预览/待确认内容时，原文 MUST 保留（重新抽取依赖原文）。

#### Scenario: 保存全部成功后重置
- **GIVEN** 完整简历导入预览已生成
- **WHEN** 用户点击「确认保存」且请求无失败项
- **THEN** 原文输入框与标题输入框为空，成功提示（「已保存 N 条草稿点…」）与「打开简历编辑器」按钮可见，面板停留在导入入口未切换标签页；建议状态清空，迟到的旧任务响应被忽略

#### Scenario: 保存成功时中断进行中的建议
- **GIVEN** 建议任务仍处于 `pending`/`running`
- **WHEN** 用户点击「确认保存」且 `commit` 成功返回
- **THEN** 建议任务立即失效并显示「建议分析已中断，请重试」；部分失败时保留已到达的抽取结果，重试按钮只创建新的建议任务

#### Scenario: 无 AI 保存完成后重置
- **GIVEN** `llm_available=false`
- **WHEN** 用户保存原文成功
- **THEN** 原文输入框与标题输入框为空，「原文已保存为草稿快照」提示与「打开简历编辑器」按钮可见

#### Scenario: 抽取失败保留原文
- **GIVEN** 原文已保存为快照
- **WHEN** AI 抽取失败
- **THEN** 原文输入框内容保留，界面显示中文错误与「重新抽取」按钮

## ADDED Requirements

### Requirement: 现有点建议后台任务
系统 SHALL 提供进程内后台现有点建议任务：`POST /api/import/{user_id}/suggestion-tasks`（请求体 `{"text": "..."}`，认证会话，仅本人 `user_id`）校验文本后创建任务并返回 202 `{"task_id": "...", "status": "pending"}`，不等待模型、不创建快照、不写点库或档案；`GET /api/import/{user_id}/suggestion-tasks/{task_id}` 返回 200 且按状态只输出已设置键：`pending`/`running` 仅 `task_id` 与 `status`；`succeeded` 加 `suggested_updates`；`failed` 加 `reason`（`not_configured`、`timeout`、`upstream_error`、`invalid_output` 之一）。未登录 401，路径 `user_id` 非本人 403 `ACCESS_DENIED`，本人路径查询他人/不存在/已过期任务统一 404 `SUGGESTION_TASK_NOT_FOUND`（固定中文「建议分析任务不存在或已过期」）。任务状态只保存在当前后端进程内存，按 `task_id` 与 `user_id` 双键匹配；终态记录保留 30 分钟后过期清理，重启后旧任务查询 404；要求后端以单 worker/单进程运行。任务运行调用 `resume_import_suggestions` 用途且每次实际调用记一条该用途用量行；模型异常映射为固定失败原因，响应、错误详情与日志 MUST NOT 包含上游原文、密钥、模型名或简历原文；取消/关闭时不得留下悬挂的 `pending`/`running` 记录；任务运行 MUST NOT 写入除用量追加外的任何数据文件，快照、点库与档案保持不变。

#### Scenario: 创建并轮询到成功
- **GIVEN** 本人点库存在可建议的 `ai` 点，模型对其中一条给出有效修改
- **WHEN** 客户端创建建议任务并轮询查询
- **THEN** 创建返回 202 与 `task_id`/`status=pending`；查询经 `running` 到达 `succeeded` 并只含 `task_id`/`status`/`suggested_updates`；结果的 `old`/`new`/`expected_version` 结构正确

#### Scenario: 失败分类固定
- **WHEN** 建议任务模型调用发生未配置、超时、上游错误或输出无效
- **THEN** 任务终态为 `failed`，`reason` 为对应固定分类之一，响应与日志不含上游原文、密钥、模型名或简历原文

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
- **THEN** 除 `llm_usage.jsonl` 追加一条 `purpose=resume_import_suggestions` 外，快照、点库与档案文件内容不变；未调用模型时不新增用量行

### Requirement: 界面建议分析状态与陈旧结果防护
AI 可用时，主抽取成功后前端 SHALL 自动创建建议任务并递归轮询（间隔 2 秒）到终态，主结果立即展示、可编辑并可在建议未完成时确认保存；建议区域在有抽取结果时始终存在：分析中显示独立计时，成功后追加建议卡片（默认不勾选「确认更新」，空结果提示「未发现需要更新的现有点建议」），失败时用独立 `role="alert"` 显示固定中文错误与「重试分析建议」按钮（分析中不显示）。重试 MUST 只新建建议任务，使用与本次抽取绑定的原文，不重新调用主抽取、不新建快照。重新抽取、重试、保存成功失效或组件卸载后，旧任务/迟到响应 MUST 被忽略；创建任务失败显示固定「建议分析失败，请稍后重试」，查询 404/任务中断显示固定「建议分析已中断，请重试」；保存按钮在存在项目行或建议更新时即可显示，`busy` 不含建议分析；AI 不可用时不发起主抽取与建议任务，既有保存原文、统一输入与附件路径不变。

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

#### Scenario: 重新抽取丢弃旧任务结果
- **GIVEN** 旧建议任务仍在查询中
- **WHEN** 用户重新抽取并启动新任务
- **THEN** 旧任务迟到的成功/失败响应不覆盖新抽取状态与新任务状态，也不写入新 `suggested_updates`

#### Scenario: 保存后迟到建议被忽略
- **GIVEN** 保存请求进行中或已成功返回
- **WHEN** 旧建议任务迟到返回成功
- **THEN** 该结果被忽略，不写入已构造的保存载荷，也不污染保存成功后的空状态
