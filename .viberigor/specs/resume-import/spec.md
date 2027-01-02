# resume-import Specification

## Purpose
完整简历导入把用户已有写好的简历文本或文件原文逐字保存为草稿快照，并在可用时经 `resume_import` 用途一次主抽取（只带简历原文，不带现有点库）产出经历类候选（项目与草稿点）与六类档案字段候选，主抽取固定返回空的 `suggested_updates`：经历候选经确定性去重标注与逐项确认后写入点库，档案候选在预览中逐子字段/逐条目确认后由独立的「应用到档案」写入用户档案；现有点改写建议由独立的后台任务（`resume_import_suggestions` 用途）异步分析并轮询取回，结果后到追加且不阻塞主抽取与保存；未配置可用 LLM 时仍可保存原文。

## Requirements

### Requirement: 导入入口与共用界面
完整简历导入 SHALL 由信息库面板摘要条常驻的「导入简历」按钮与 AI 可用时的「AI 增强 → 完整简历导入」入口共同打开同一套导入状态与处理流程。两个入口 MUST 共享同一份未提交的输入、抽取预览、快照、模式选择与确认选择状态，切换入口或折叠再展开时 MUST 保留。信息库面板展开的导入界面 SHALL 提供原文文本域、标题输入框与文件选择；AI 增强入口下原文 MUST 由该面板的唯一统一输入框带入（完整模式上限 100000 字），或由统一输入框的「添加附件」选择 `.md`/`.txt`/`.pdf`/`.docx` 文件（≤5 MB）经 `POST /api/import/{user_id}/extract` 提取后载入（标题默认取文件名去扩展名或「导入的简历」），不显示独立的原文文本域，标题默认取文件名或「导入的简历」且不显示标题输入框，AI 增强入口的完整导入面板 MUST NOT 显示文件选择按钮或文件输入框；其余场景选择、保存/抽取与预览编辑行为不变。界面 SHALL 提供「完整简历导入」（默认）与「单条经历导入」两个模式；AI 增强入口下的「单条经历导入」同样由统一输入框带入经历原文（上限 10000 字）且不显示原文本域，信息库入口保持原文本域。切换完整/单条模式 SHALL 保留两个模式各自的面板状态。入口可见性 MUST 遵循 `workspace-ai` 的 AI 可用性规则。

#### Scenario: 无 AI 时仍可打开导入界面
- **WHEN** `llm_available=false` 且用户打开信息库面板
- **THEN** 摘要条显示「导入简历」按钮并可展开导入界面，不显示「AI 增强」标签或 AI 报错

#### Scenario: 两个入口共用界面与状态
- **GIVEN** `llm_available=true`
- **WHEN** 用户在信息库面板的导入界面输入文本并得到抽取预览，再切到「AI 增强 → 完整简历导入」
- **THEN** 显示同一份输入、预览与确认选择（AI 增强入口下原文以只读载入摘要呈现，无独立原文文本域与标题输入），反之亦然

#### Scenario: 切换模式保留状态
- **WHEN** 用户在「完整简历导入」输入文本后切到「单条经历导入」再切回，或在「单条经历导入」载入原文/预览后切到完整模式再切回
- **THEN** 之前输入的文本与预览状态仍在

#### Scenario: AI 增强入口通过统一输入框带入原文
- **WHEN** AI 可用时用户在「AI 增强 → 完整简历导入」的统一输入框发送简历原文
- **THEN** 导入面板显示已载入原文摘要与默认标题，点击「保存原文并抽取经历」执行保存与抽取；界面不显示独立的原文文本域与标题输入框；信息库入口仍可编辑原文和标题

#### Scenario: AI 增强入口通过统一输入框添加附件
- **WHEN** AI 可用时用户在「AI 增强」统一输入框点击「添加附件」选择合法简历文件
- **THEN** 提取成功后共享 `importState` 载入原文、文件名与默认标题并进入完整简历导入模式；面板不显示文件选择按钮或文件输入框，也不自动保存或抽取；信息库入口仍显示原文文本域、标题输入与「选择文件」按钮且行为不变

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

### Requirement: 文件校验与错误
上传文件 SHALL 在提取前校验类型、大小与内容：仅接受 `.md`/`.txt`/`.pdf`/`.docx`（按扩展名与魔数或结构判定，不信任 Content-Type），大小 MUST ≤ 5 MB，空文件、扩展名与实际内容不符、损坏或加密文件、无文本层文件 MUST 拒绝并返回对应固定中文错误码。任何失败 MUST NOT 创建快照、写入点库或生成文件公开访问路径，错误消息 MUST NOT 暴露文件内容或解析库异常原文。

#### Scenario: 超过大小上限
- **WHEN** 上传 5 MB + 1 字节的文件
- **THEN** 返回 413 `IMPORT_FILE_TOO_LARGE` 中文消息，快照与点库不变

#### Scenario: 不支持的类型
- **WHEN** 上传 `.doc` 或 `.jpg` 文件
- **THEN** 返回 422 `UNSUPPORTED_FILE_TYPE`，中文消息列出支持类型

#### Scenario: 空文件
- **WHEN** 上传 0 字节文件
- **THEN** 返回 422 `EMPTY_FILE`，不创建快照

#### Scenario: 伪造扩展名或损坏加密文件
- **WHEN** 上传扩展名 `.pdf` 但内容不以 `%PDF-` 开头，或上传损坏、加密的 `.pdf`/`.docx`（非 zip 或缺 `word/document.xml`）
- **THEN** 返回 422 `PARSE_FAILED`，消息不含解析库异常原文

#### Scenario: DOCX 压缩包超限
- **WHEN** DOCX 条目数超过 2000 或解压总大小超过 50 MB
- **THEN** 返回 422 `PARSE_FAILED`，不创建快照

#### Scenario: 文本编码无法识别
- **WHEN** `.txt` 既不能按 `utf-8-sig` 也不能按 `gb18030` 解码
- **THEN** 返回 422 `PARSE_FAILED`，不创建快照

#### Scenario: 无文本层
- **WHEN** 上传无文本层的扫描 PDF 或空白文档
- **THEN** 返回 422 `NO_TEXT_EXTRACTED`，中文提示含不支持扫描件说明，不创建快照

#### Scenario: 失败无残留
- **WHEN** 任一校验或解析失败
- **THEN** 不创建快照、不写入点库、不生成文件公开访问地址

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

### Requirement: 导入快照的标题与场景
新快照标题 SHALL 取请求的 `title`（前端默认取文件名去扩展名或「导入的简历」），去掉首尾空白后 MUST ≤100 字，超长 MUST 返回 422 中文提示且不建快照，空串视为未传。场景 SHALL 沿用快照规则：请求可显式传 `scenario`（`internship`/`campus_recruit`/`social_recruit`），非法值 MUST 返回 422 `INVALID_IMPORT_INPUT` 固定中文「简历场景无效」且不回显输入；未传时按档案默认场景解析，仍缺失 MUST 返回 400 `SCENARIO_REQUIRED`。前端在档案无默认场景时 MUST 要求用户显式选择后才能提交。

#### Scenario: 默认标题取文件名
- **WHEN** 上传 `resume.pdf` 且未填写标题
- **THEN** 新快照标题为 `resume`；无文件名时标题为「导入的简历」

#### Scenario: 标题超长
- **WHEN** `title` 去首尾空白后超过 100 字
- **THEN** 返回 422 中文提示，不创建快照

#### Scenario: 显式选择场景
- **WHEN** 档案默认场景为 `campus_recruit` 且用户改选 `internship`
- **THEN** 请求显式传 `scenario=internship`，新快照场景为 `internship`

#### Scenario: 无默认场景必须选择
- **WHEN** 档案无 `default_scenario` 或档案不存在且用户未选择场景
- **THEN** 前端阻止提交并提示「请选择简历场景」，不发送请求；选择后提交成功

#### Scenario: 未传场景按档案默认
- **WHEN** 请求未传 `scenario` 且档案有默认场景
- **THEN** 新快照场景为档案默认场景

#### Scenario: 无默认且未传
- **WHEN** 请求未传 `scenario` 且档案无默认场景
- **THEN** 返回 400 `SCENARIO_REQUIRED`

#### Scenario: 非法场景
- **WHEN** 请求 `scenario` 为不在允许集合的值
- **THEN** 返回 422 `INVALID_IMPORT_INPUT` 与固定中文消息，消息不包含输入值，不创建快照

### Requirement: 无 AI 时保存原文
当 `GET /api/ai/status` 的 `llm_available` 为 `false` 时，完整简历导入 MUST 仍能完成原文存快照；抽取区域 SHALL 显示需配置模型的提示（如「AI 抽取需要配置模型（FLUXCV_API_KEY）」），前端 MUST NOT 发送 LLM 抽取请求，点库 MUST NOT 因导入新增记录，界面 MUST NOT 出现无法理解的错误。

#### Scenario: 无 AI 保存原文
- **WHEN** `llm_available=false` 时用户提交完整简历原文保存
- **THEN** 创建 `draft` 快照且 `markup` 逐字一致，显示已保存提示与打开编辑器入口

#### Scenario: 无 AI 提示与不写点库
- **WHEN** `llm_available=false` 时用户查看抽取区域并保存
- **THEN** 抽取区域显示配置模型提示，不发送 `extract-experience` 请求，点库不变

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

### Requirement: 去重标注与逐项选择
抽取响应 SHALL 由服务端确定性算法标注每个候选项目与候选点的重复情况：项目名称归一后相同，或组织、角色、时间（至少组织非空）归一后全等，标为 `existing`；项目名称归一后相似度 ≥0.75，或较短名称至少 4 个归一字符且被另一名称包含（`name_contains`），或两名称归一后共同前缀至少 4 个字符（`name_prefix`），或组织与时间非空且归一后全等而角色不同（`same_org_time`），标为 `possible_duplicate`；返回最多 3 个候选及原因，排序为 `existing` 优先、其次按加权匹配分（名称相似度，名称包含加 0.5、名称前缀加 0.25、组织时间相同加 0.6）降序。点按目标项目内已有描述（含归档点）归一后相同或相似度 ≥0.85 分别标为 `existing`/`possible_duplicate`，本次导入内重复描述同样标注。每个项目可选「跳过 / 并入已有项目 / 新建」，每个点可选「跳过 / 导入」；命中重复时默认「跳过」，未命中默认「新建」或「导入」；系统 MUST NOT 自动合并或覆盖已有数据。项目决策为「并入已有项目」时，界面 SHALL 展示可搜索的目标项目选择器：顶部列出推荐匹配及原因，下面始终列出点库全部项目（推荐项目不重复出现）并可手动选择任一项；无推荐候选时显示提示并仍列出全部项目；选项 SHALL 显示类型、组织、角色、时间与已有经历点数量，并支持按名称、组织、角色、时间、类型或经历点描述搜索；选择后显示将并入的目标项目、已有经历点数量与抽取项目元信息对照；MUST NOT 出现仅有空列表的下拉。

#### Scenario: 同名或同组织角色时间标为已存在
- **WHEN** 候选项目名称归一后与现有项目相同，或组织、角色、时间全部相同且组织非空
- **THEN** `match.kind` 为 `existing`，`reasons` 含 `same_name` 或 `same_org_role_time`，`candidates` 含对应 `project_id`

#### Scenario: 名称相近标为可能重复
- **WHEN** 候选名称与现有项目相似度 ≥0.75 且非相同
- **THEN** `match.kind` 为 `possible_duplicate`，`reasons` 含 `similar_name`，候选按加权匹配分降序最多 3 个

#### Scenario: 版本化名称包含或前缀标为可能重复
- **WHEN** 候选名称与现有项目在归一后构成包含关系且较短名称至少 4 个字符，或共同前缀至少 4 个字符且非相同
- **THEN** `match.kind` 为 `possible_duplicate`，对应候选 `reasons` 含 `name_contains` 或 `name_prefix`

#### Scenario: 同组织同时间不同角色标为可能重复
- **WHEN** 候选与现有项目组织、时间均非空且归一后全等，但角色不同
- **THEN** 该候选标为 `possible_duplicate`，`reasons` 含 `same_org_time` 且不含 `same_org_role_time`；时间为空时该规则不命中

#### Scenario: 候选排序与截断
- **WHEN** 一个候选同时命中多个现有项目
- **THEN** `existing` 候选排在 `possible_duplicate` 前，同类按加权匹配分降序，最多返回 3 个

#### Scenario: 点重复标注
- **WHEN** 目标项目内已有归一后相同的描述（含归档）或相似度 ≥0.85 的描述
- **THEN** 分别标为 `existing`/`possible_duplicate` 并附 `existing_point_id`；本次导入内重复描述同样标注

#### Scenario: 默认不自动合并覆盖
- **WHEN** 预览加载含命中项
- **THEN** 命中项目或点默认选择「跳过」，未命中默认「新建」或「导入」，确认保存前点库不变

#### Scenario: 并入时始终可搜索选择全部点库项目
- **WHEN** 用户将任一项目决策切为「并入已有项目」，无论后端是否给出推荐候选
- **THEN** 打开目标项目选择器显示推荐匹配（如有，含中文原因）与全部项目分组或空库提示，不出现仅空列表；可搜索并选中点库任一项目，选中后显示并入对照摘要

#### Scenario: 选择器关闭不连带关闭外层弹窗
- **WHEN** 目标项目选择器展开时按 Esc
- **THEN** 只关闭选择器并将焦点还给触发按钮，外层「工作区功能」弹窗保持打开且导入内容不丢失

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

### Requirement: 档案字段候选
档案候选 SHALL 覆盖六类常规模块：基本信息（姓名、电话、邮箱）、教育经历（学校、专业、学位、时间、GPA、排名，不含主修课程）、技能、荣誉、证书（名称、成绩或等级）、自我评价；MUST NOT 抽取求职意向、默认场景、主修课程。响应中的 `profile_candidates` SHALL 为可为 null 的对象，无有效档案候选时不输出该键；抽取 MUST 只读，档案写入只能由用户经独立的「应用到档案」显式触发。

#### Scenario: 六类字段抽取范围
- **WHEN** 简历含基本信息、教育、技能、荣誉、证书与自我评价
- **THEN** 档案候选含对应六类内容，且不含求职意向、默认场景与主修课程

#### Scenario: 空白档案文本无候选
- **WHEN** 简历文本不含任何档案类内容
- **THEN** 经历抽取照常进行，响应不含 `profile_candidates` 键或各类均为空

### Requirement: 档案建议预览与应用
完整简历导入预览 SHALL 展示「档案建议」区块：基本信息逐子字段、教育/技能/荣誉/证书逐条、自我评价整段，均可勾选。默认规则 SHALL 为：当前档案对应项为空且候选非空时默认勾选，已有值时默认不勾；与现有档案按唯一归一键命中「已存在」的条目 MUST 禁用勾选并标注「已存在」。档案合并基线拉取失败时 MUST 全部默认不勾、显示中文错误与「重试加载档案」，MUST NOT 以空档案推断用户未填。「应用到档案」按钮 SHALL 独立调用既有 `POST /api/profile/{user_id}`：仅写勾选内容，勾选的单值字段覆盖、未勾子字段保留现有值；勾选的列表条目按唯一归一键去重追加、现有条目保持原顺序与全部字段，不提供整列表替换；实际有效项数为 0 时 MUST 禁用按钮且不发请求。应用 MUST NOT 修改点库、快照或经历预览状态，与「确认保存」互不影响；所有错误 SHALL 显示固定中文消息，无 AI 时不显示该区块。

#### Scenario: 空字段默认勾选已填默认不勾
- **WHEN** 档案只有姓名已填，抽取得到姓名、电话与教育候选
- **THEN** 电话与教育候选默认勾选，姓名候选默认不勾并标注已存在

#### Scenario: 基线加载失败全部不勾
- **WHEN** 抽取成功后获取档案基线请求失败
- **THEN** 档案候选全部默认不勾，显示中文错误与「重试加载档案」，不发送任何档案写入请求

#### Scenario: 逐子字段应用并保留未勾值
- **WHEN** 用户只勾选电话候选并点击「应用到档案」
- **THEN** `POST /api/profile` 载荷中 `basic_info` 含候选电话与原姓名、原邮箱；姓名与邮箱不变，点库与快照不变

#### Scenario: 列表条目去重追加
- **WHEN** 档案已有技能「Python」，用户勾选技能候选「Python」与「SQL」并应用
- **THEN** 技能为「Python」「SQL」且顺序如此，原有教育、证书、荣誉字段不变

#### Scenario: 无有效勾选不发请求
- **WHEN** 用户勾选的全部条目均与现有档案重复且未改动
- **THEN** 「应用到档案」按钮禁用，不发送 `POST /api/profile`，档案不变

#### Scenario: 应用失败中文提示且状态隔离
- **WHEN** 「应用到档案」返回 422/403/500 或网络错误
- **THEN** 显示固定中文错误、档案不变、勾选状态保留，「重试保存」按钮与经历预览不受影响

#### Scenario: 无 AI 不显示档案建议
- **GIVEN** `llm_available=false`
- **WHEN** 用户打开导入界面并保存原文
- **THEN** 不显示「档案建议」区块与「应用到档案」按钮，不触发抽取

### Requirement: 单条经历导入模式保留
完整简历导入界面的「单条经历导入」模式 SHALL 渲染既有导入抽取界面，MUST 保持 `POST /api/experience/structure` 的请求校验、清洗、503/502 分类与「导入预览编辑与保存」的预览编辑、放弃、部分保存锁定、按描述重试对账与成功提示行为不变；该模式产生的点仍为 `status=draft`、`source=human`。入口归属改为「完整简历导入 → 单条经历导入」，旧文案「导入抽取」不再作为入口标签。

#### Scenario: 单条模式仍调用原接口
- **WHEN** 用户切到「单条经历导入」并粘贴一段经历
- **THEN** 调用 `POST /api/experience/structure`，返回一个项目与不超过 10 条点草稿

#### Scenario: 预览与保存行为不变
- **WHEN** 用户在单条模式编辑或增删点、放弃预览、部分保存失败后重试
- **THEN** 行为与 `workspace-ai`「导入预览编辑与保存」的场景一致，未点击保存前不写库

#### Scenario: 请求校验不变
- **WHEN** `raw_input` 为空、超过 10000 字或含多余字段
- **THEN** 返回 422 且不调用模型

### Requirement: AI 增强入口下的单条经历导入原文来自统一输入框
AI 增强入口下的「单条经历导入」模式 MUST 通过统一输入框带入经历原文（上限 10000 字），不显示原文文本域；带入后保留「抽取草稿」按钮与既有预览编辑、放弃、部分保存锁定、按描述重试对账与成功提示行为；信息库入口的「单条经历导入」模式 MUST 保持原有原文文本域与交互不变。

#### Scenario: AI 增强入口带入单条经历原文
- **WHEN** 用户进入 AI 增强的完整简历导入并切到「单条经历导入」，在统一输入框发送一段经历原文后点击「抽取草稿」
- **THEN** 调用 `POST /api/experience/structure` 并展示既有可编辑预览，整个过程不出现单条导入自己的原文文本域，保存结果仍为 `status=draft`、`source=human`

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

### Requirement: 保存整体失败重试入口
完整简历导入「确认保存」请求整体失败（请求异常，如网络错误或服务器 5xx）时，系统 SHALL 在错误提示旁显示可点击的「重试保存」按钮；点击后 SHALL 以相同请求重新提交 `commit`。部分失败时 SHALL 仅显示既有「重试保存剩余项」流程，「重新抽取」的既有行为 MUST 保持不变。

#### Scenario: 整体失败显示重试按钮
- **GIVEN** 完整简历导入预览已生成
- **WHEN** 「确认保存」请求整体失败（如服务器 500 或网络中断）
- **THEN** 错误提示可见且旁边有可点击的「重试保存」按钮；点击后重新发送相同的 `POST /api/import/{uid}/commit` 请求

#### Scenario: 部分失败不改变既有行为
- **GIVEN** 「确认保存」请求返回部分失败
- **WHEN** 用户查看面板
- **THEN** 失败项列表与「重试保存剩余项」按钮行为与改前一致，重试只补未完成项