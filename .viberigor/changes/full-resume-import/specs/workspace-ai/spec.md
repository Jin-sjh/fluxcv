# Spec Delta

## MODIFIED Requirements

### Requirement: AI 增强入口按 Key 显示
当用户已登录且服务端 LLM 可用时，工作区抽屉顶部 SHALL 显示「AI 增强」一级标签，选中后显示 JD 匹配选点、缺口追问补点、完整简历导入与 AI 草稿审阅四个子功能（不再使用独立的可折叠卡片）；用户未登录或 LLM 不可用时 MUST NOT 显示「AI 增强」一级标签、AI 子功能入口或 AI 相关报错，直接打开 `/workspace?tab=ai` 时显示简历信息库面板。工作区 SHALL 以有效登录会话与 `GET /api/ai/status` 的 `llm_available` 作为显示依据（`llm_available` 为 `true` 表示已保存密钥或当前 provider 不需要密钥，如本地 Ollama/vLLM/回环地址；响应另含 `has_api_key`）；只有已登录时才发起该探测，未登录时 MUST NOT 发起。登录状态变化后工作区 SHALL 重新探测并更新显示，无需刷新页面。AI 增强 MUST NOT 改变简历信息库整合面板、快照、导出入口及 `?tab=` 行为。

#### Scenario: 登录后 LLM 可用时显示 AI 入口
- **WHEN** 用户注册或登录成功后打开工作区，服务端已配置 `FLUXCV_API_KEY` 且 `GET /api/ai/status` 返回 `llm_available=true`
- **THEN** 抽屉顶部显示「AI 增强」一级标签；选中后可见 JD 匹配选点、缺口追问补点、完整简历导入、AI 草稿审阅，同时简历信息库面板、快照、导出仍可正常使用

#### Scenario: 本地模型免 Key 时显示 AI 入口
- **WHEN** 已登录用户的 `GET /api/ai/status` 返回 `has_api_key=false`、`llm_available=true`（当前 provider 为不需要密钥的本地服务）
- **THEN** 抽屉顶部显示「AI 增强」一级标签，用户无需填写密钥即可使用 AI 功能

#### Scenario: LLM 不可用时隐藏
- **WHEN** 已登录用户的 `GET /api/ai/status` 返回 `llm_available=false`（当前 provider 需要密钥但未配置），用户打开工作区
- **THEN** 页面不显示「AI 增强」一级标签、AI 子功能入口或任何 AI 报错；用户仍能在信息库面板完成录入、选点、创建快照和导出

#### Scenario: 重新登录后无需刷新恢复
- **WHEN** 工作区因未登录或 LLM 不可用而没有显示「AI 增强」，用户随后完成登录，且 `GET /api/ai/status` 返回 `llm_available=true`
- **THEN** 无需刷新页面即可显示「AI 增强」一级标签

#### Scenario: 未登录不发起探测
- **WHEN** 用户未登录打开 `/workspace`
- **THEN** 前端不发起 `GET /api/ai/status` 探测，不显示「AI 增强」一级标签，也不出现 AI 相关报错

#### Scenario: 探测失败不影响核心流程
- **WHEN** 工作区加载时 `GET /api/ai/status` 返回 401、503、网络失败或其他错误
- **THEN** 页面不显示「AI 增强」一级标签，也不在 AI 区域展示错误；信息库面板、快照、导出仍按既有行为可用

### Requirement: 导入抽取接口契约
`POST /api/experience/structure` SHALL 是 `/api/experience` 路由组下唯一的端点；动态 `POST /api/experience/{user_id}` 等旧 CRUD 路由已移除（带会话请求返回 404，见 `legacy-cleanup`），静态抽取路由不再需要防动态路由抢占的注册顺序防御。该接口对应 `resume-import` 的「单条经历导入」模式，不再是唯一导入入口，契约不变。请求 MUST 为 JSON `{raw_input}`（禁止多余字段；去首尾空白后非空且不超过 10000 字），响应 SHALL 返回 `{project:{name,organization,role,time,type}, points:[{line,tags,metric?}]}`。LLM 输出经网关 `experience_structuring` 宽松承接并清洗：项目名为空按无效输出；非法类型回退 `other`；坏点、空行、重复行丢弃，`line` 非空且不超过 2000 字，`tags` 单个不超过 20 字且最多 5 个，`metric` 空串或超过 100 字变为 `null`，`points` 最多保留 10 条；清洗后无有效点按无效输出。抽取接口 MUST NOT 写入点库或档案。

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

### Requirement: 导入预览编辑与保存
工作区「完整简历导入 → 单条经历导入」模式 SHALL 展示可编辑的项目信息（名称、组织、角色、时间、类型）与多条点草稿（`line`、`tags`、`metric`），支持增删点与放弃预览；保存前 MUST 校验项目名称非空、至少一条点且每条 `line` 非空后，经既有 `POST /api/points/{user_id}/projects` 创建一次项目，再经 `POST /api/points/{user_id}` 逐条创建 `status=draft` 的点（不指定 `actor`）。点击保存前或放弃预览 MUST NOT 写入点库或档案。部分保存失败时，已创建项目与已保存行 MUST 锁定保留并刷新点库；重试 SHALL 只补建未保存项，并在创建前按该项目现有点与 `line_key` 对账跳过重复行；部分保存后放弃预览 SHALL 提示已保存点保留且不删除；全部成功后 SHALL 清空预览并提示可在 AI 草稿审阅中确认。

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
