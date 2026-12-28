# Spec Delta

## MODIFIED Requirements

### Requirement: 输入方式与文本提取
完整简历导入 SHALL 支持粘贴文本、上传 `.md`/`.txt` 与上传 `.pdf`/`.docx`。文件上传 SHALL 调用 `POST /api/import/{user_id}/extract` 由后端提取纯文本并回填可编辑文本域，之后与粘贴文本走同一保存与抽取流程。提取接口 MUST 只返回去路径的 `filename` 与提取文本，MUST NOT 创建快照、写入点库、调用 LLM 或持久保存原始文件。

#### Scenario: 粘贴文本与文件走同一流程
- **WHEN** 用户粘贴文本并保存
- **THEN** 与上传文件提取后再保存走相同的保存与抽取流程

#### Scenario: 上传 Markdown 或文本文件
- **WHEN** 上传合法 UTF-8 或 GB18030 编码的 `.md`/`.txt` 文件
- **THEN** 返回文件名与全文，文本域回填，快照与点库不变

#### Scenario: 上传 PDF 或 DOCX
- **WHEN** 上传可解析且含文本层的 `.pdf` 或 `.docx` 文件
- **THEN** 返回提取文本（DOCX 段落与表格按文档顺序），回填文本域，服务端不保存原始文件

#### Scenario: 提取不落库不调模型
- **WHEN** 调用 `extract` 成功
- **THEN** 不创建快照、不写入点库、不调用 LLM，全部业务数据表与 `DATA_DIR` 均无新增或变更

#### Scenario: 无 AI 时提取仍可用
- **WHEN** `llm_available=false` 时用户上传文件
- **THEN** 仍返回提取文本，提取不依赖 AI

### Requirement: 原文逐字保存为草稿快照
保存原文 SHALL 调用 `POST /api/import/{user_id}/source` 新建一份 `draft` 状态快照并把提交文本逐字写入 `markup`（不裁剪首尾空白、不转换换行，仅以去首尾空白判空与校验长度 ≤100000）。之后 `GET /api/resumes/{user_id}/{resume_id}/source` 与 `GET .../export?format=markup` SHALL 逐字返回该原文，快照可在简历编辑器打开与导出。AI 抽取 MUST NOT 改写 `markup`；保存前所有校验 MUST 先完成，失败时 MUST NOT 创建快照或写入点库。

#### Scenario: 逐字保存与逐字返回
- **WHEN** 保存含首尾空白与混合换行的文本
- **THEN** 返回 201 新 `draft` 快照，`GET source` 与 `export?format=markup` 与提交文本逐字一致

#### Scenario: AI 抽取不改写原文
- **WHEN** 对导入快照执行 `extract-experience`（成功或失败）
- **THEN** 快照的 `markup` 与 `modules` 不变，点库不变

#### Scenario: 编辑器与导出可用
- **WHEN** 用户在简历编辑器打开导入快照并导出 Markdown
- **THEN** 可查看原文，导出内容与 `markup` 一致

#### Scenario: 保存失败不留快照
- **WHEN** `source` 请求文本为空、超过 100000 字、标题超长或场景非法
- **THEN** 返回对应 4xx 中文错误，快照列表与所有业务数据表不变

#### Scenario: 既有同步行为（已知限制）
- **WHEN** 用户对导入快照执行同步
- **THEN** `markup` 按既有快照同步规则被清空，这是本次未改的已知限制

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
- **THEN** 建议任务直接以成功空列表结束，不调用模型，不向 `llm_usage_events` 表新增用量行

#### Scenario: 未确认不写入
- **WHEN** 用户未勾选任何建议更新并确认保存
- **THEN** 这些点的内容、来源与版本不变

#### Scenario: 确认更新写入
- **WHEN** 用户勾选一项且点版本未变
- **THEN** 写入新值、版本 +1、记录版本历史，来源由 `ai` 变为 `ai_edited_by_human`

#### Scenario: 冲突或不再符合资格
- **WHEN** 保存时该点版本已变、被锁定/归档或来源已变
- **THEN** 该项进入 `failed_items`（`conflict` 或 `ineligible`）且不写入，前端刷新点库获取最新内容

### Requirement: 确认保存与写入点库
`POST /api/import/{user_id}/commit` SHALL 是完整简历导入唯一写入点库的入口，只处理用户明确确认的项：新建项创建项目与导入点，并入项只向所选已有项目加点，跳过项 MUST NOT 写入；导入点 MUST 为 `status=draft`、`source=ai`、版本 1，历史记录操作者为 `human`、动作为 `import`。保存 MUST NOT 修改已有项目字段或其他点。每项独立处理，部分失败 SHALL 返回 200 与逐项结果，重试 MUST 只补未完成项且不重复建项目或点。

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
- **WHEN** 目标项目已有相同归一化描述的任意状态点，或同一提交内描述重复
- **THEN** 该点进入 `skipped_points`，不新建重复点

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

### Requirement: 现有点建议后台任务
系统 SHALL 提供进程内后台现有点建议任务：`POST /api/import/{user_id}/suggestion-tasks`（请求体 `{"text": "..."}`，认证会话，仅本人 `user_id`）校验文本后创建任务并返回 202 `{"task_id": "...", "status": "pending"}`，不等待模型、不创建快照、不写点库或档案；`GET /api/import/{user_id}/suggestion-tasks/{task_id}` 返回 200 且按状态只输出已设置键：`pending`/`running` 仅 `task_id` 与 `status`；`succeeded` 加 `suggested_updates`；`failed` 加 `reason`（`not_configured`、`timeout`、`upstream_error`、`invalid_output` 之一）。未登录 401，路径 `user_id` 非本人 403 `ACCESS_DENIED`，本人路径查询他人/不存在/已过期任务统一 404 `SUGGESTION_TASK_NOT_FOUND`（固定中文「建议分析任务不存在或已过期」）。任务状态只保存在当前后端进程内存，按 `task_id` 与 `user_id` 双键匹配；终态记录保留 30 分钟后过期清理，重启后旧任务查询 404；要求后端以单 worker/单进程运行。任务运行调用 `resume_import_suggestions` 用途且每次实际调用记一条该用途用量行；模型异常映射为固定失败原因，响应、错误详情与日志 MUST NOT 包含上游原文、密钥、模型名或简历原文；取消/关闭时不得留下悬挂的 `pending`/`running` 记录；任务运行 MUST NOT 写入除 `llm_usage_events` 追加一行外的任何数据库业务数据，快照、点库与档案保持不变。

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
- **THEN** 除 `llm_usage_events` 追加一条 `purpose=resume_import_suggestions` 外，`user_profiles`、`point_libraries` 与 `resume_snapshots` 行内容不变；未调用模型时不新增用量行

### Requirement: 鉴权与错误口径
新增接口 `extract`、`source`、`extract-experience`、`commit` MUST 要求有效登录会话且只能操作本人资源：未登录返回 401，路径 `user_id` 与会话身份不一致返回 403 `ACCESS_DENIED` 且不读写对方数据，本人的资源不存在返回 404。请求结构校验失败 SHALL 由路由级转换返回 422 `INVALID_IMPORT_INPUT` 与固定中文消息，MUST NOT 回显输入值。所有错误消息 MUST 为中文，LLM 错误只透出 `details.reason`，MUST NOT 包含上游原文、密钥或模型名；日志只记录用户 id、文件名 basename、大小与错误类别，不记录原文或提取文本。

#### Scenario: 未登录被拒绝
- **WHEN** 未登录调用任一导入接口
- **THEN** 返回 401，不读写任何数据库记录

#### Scenario: 跨用户被拒绝
- **WHEN** 已登录用户以他人的 `user_id` 调用任一导入接口
- **THEN** 返回 403 `ACCESS_DENIED`，不读写对方快照与点库

#### Scenario: 静态路由段正确命中
- **WHEN** 调用 `POST /api/import/{uid}/extract`
- **THEN** 命中提取接口，不会把 `extract` 当作 `user_id` 访问点库

#### Scenario: 结构校验中文且不回显
- **WHEN** 请求含非法 `scenario`、非法 `action`、多余字段或类型错误
- **THEN** 返回 422 `INVALID_IMPORT_INPUT` 固定中文消息，消息不包含提交的输入值

#### Scenario: 错误不泄露上游与密钥
- **WHEN** 抽取或提交因上游错误失败
- **THEN** 响应与日志不包含密钥、上游原文、模型名或文件内容，`details` 只含 `reason`

#### Scenario: 日志不记原文
- **WHEN** 导入请求成功或失败
- **THEN** 日志只含 `user_id`、文件名 basename、大小与错误类别，不含原文与提取文本
