# Spec Delta

## MODIFIED Requirements

### Requirement: 导入抽取接口契约
`POST /api/experience/structure` SHALL 是 `/api/experience` 路由组下唯一的端点；动态 `POST /api/experience/{user_id}` 等旧 CRUD 路由已移除（带会话请求返回 404，见 `legacy-cleanup`），静态抽取路由不再需要防动态路由抢占的注册顺序防御。请求 MUST 为 JSON `{raw_input}`（禁止多余字段；去首尾空白后非空且不超过 10000 字），响应 SHALL 返回 `{project:{name,organization,role,time,type}, points:[{line,tags,metric?}]}`。LLM 输出经网关 `experience_structuring` 宽松承接并清洗：项目名为空按无效输出；非法类型回退 `other`；坏点、空行、重复行丢弃，`line` 非空且不超过 2000 字，`tags` 单个不超过 20 字且最多 5 个，`metric` 空串或超过 100 字变为 `null`，`points` 最多保留 10 条；清洗后无有效点按无效输出。抽取接口 MUST NOT 写入点库或档案。

#### Scenario: JSON 请求返回项目与多条点草稿
- **WHEN** 受登录会话保护调用 `POST /api/experience/structure`，请求体为 `{"raw_input":"一段经历原文"}`，LLM 返回合法项目信息与多条 `line/tags/metric`
- **THEN** 返回 200 和项目信息（名称、组织、角色、时间、类型为合法六种之一）及多条点草稿（每条含 `line`、`tags` 与可选 `metric`）；点库与档案不新增记录

#### Scenario: 静态路由唯一命中
- **WHEN** 调用 `POST /api/experience/structure` 并提交合法 JSON 请求体
- **THEN** 请求命中抽取接口并返回 200，不返回 404，也不会命中任何按 `user_id` 的动态路由

#### Scenario: 请求校验失败不调用模型
- **WHEN** 请求体为空、`raw_input` 为空白或超过 10000 字、含多余字段或 JSON 畸形
- **THEN** 返回 422，且不调用 LLM、不写入点库或档案

#### Scenario: 输出清洗
- **WHEN** LLM 返回混合类型字段、非法项目类型、空行、重复行、超长标签或超长 `metric`
- **THEN** 返回清洗后的项目信息与有效点：类型回退 `other`，坏项被丢弃，`tags` 去空白去重并受限，`metric` 空串或超长变为 `null`；清洗后没有可用点时返回 502 `LLM_FAILED` 且 `details.reason` 为 `invalid_output`

#### Scenario: 抽取接口错误分类与不泄露
- **WHEN** 抽取时未配置 Key，或上游失败、超时、返回无效输出，且上游错误文本含有密钥
- **THEN** 未配置 Key 返回 503 `LLM_NOT_CONFIGURED`；超时、上游错误、输出无效返回 502 `LLM_FAILED` 且 `details` 只含对应的 `reason`；响应与错误详情不包含密钥或上游原文，日志经脱敏不包含密钥（非密钥上游文本按网关既有规则写入日志）

（本次修改：动态 CRUD 路由删除后，正文改为「structure 是路由组唯一端点、不再需要注册顺序防御」，「旧档案」措辞统一为「档案」；原「静态路由不被动态路由抢占」场景改写为「静态路由唯一命中」；「输出清洗」「抽取接口错误分类与不泄露」两个场景原样保留。）

### Requirement: 导入预览编辑与保存
工作区导入抽取 SHALL 展示可编辑的项目信息（名称、组织、角色、时间、类型）与多条点草稿（`line`、`tags`、`metric`），支持增删点与放弃预览；保存前 MUST 校验项目名称非空、至少一条点且每条 `line` 非空后，经既有 `POST /api/points/{user_id}/projects` 创建一次项目，再经 `POST /api/points/{user_id}` 逐条创建 `status=draft` 的点（不指定 `actor`）。点击保存前或放弃预览 MUST NOT 写入点库或档案。部分保存失败时，已创建项目与已保存行 MUST 锁定保留并刷新点库；重试 SHALL 只补建未保存项，并在创建前按该项目现有点与 `line_key` 对账跳过重复行；部分保存后放弃预览 SHALL 提示已保存点保留且不删除；全部成功后 SHALL 清空预览并提示可在 AI 草稿审阅中确认。

#### Scenario: 预览编辑与取消不写库
- **WHEN** 导入抽取返回一个项目与两条点草稿，用户编辑项目信息、修改一行并删除另一行后点击放弃预览
- **THEN** 不调用创建项目或创建点的写接口，点库不新增记录，档案不发生变化

#### Scenario: 保存生成项目与多条 draft 点
- **WHEN** 用户编辑导入预览后点击保存且所有请求成功
- **THEN** 点库新增一个项目与多条属于该项目的 `draft` 状态点（`source=human`）；预览清空并提示可在 AI 草稿审阅确认；点库刷新后可见这些记录

#### Scenario: 本地校验阻止无效保存
- **WHEN** 项目名称为空、没有点或任一点 `line` 为空时点击保存
- **THEN** 界面显示可读校验错误，且不调用创建项目或创建点接口

#### Scenario: 部分保存失败后重试不重复
- **WHEN** 项目创建成功且第一条点保存成功后第二条保存失败，用户点击重试
- **THEN** 项目字段和已保存行只读，点库刷新显示已保存项目与第一条草稿点；重试不重复创建项目、不重复保存已存在行（含同项目内 `line_key` 相同的行），只补建剩余未保存行

#### Scenario: 部分保存后放弃保留已保存内容
- **WHEN** 已成功保存项目或部分点后，用户放弃当前预览
- **THEN** 界面明确提示已保存的草稿点会保留在点库且不会被删除，仅未保存内容被丢弃

（本次修改：「旧档案」措辞统一为「档案」，行为不变；5 个场景全部保留，其中「预览编辑与取消不写库」的 THEN 由「旧档案」改为「档案」。）
