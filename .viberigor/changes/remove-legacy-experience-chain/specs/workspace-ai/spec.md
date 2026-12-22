# Spec Delta

## MODIFIED Requirements

### Requirement: 导入抽取接口契约
`POST /api/experience/structure` SHALL 是 `/api/experience` 路由组下唯一的端点；动态 `POST /api/experience/{user_id}` 等旧 CRUD 路由已移除（带会话请求返回 404，见 `legacy-cleanup`），静态抽取路由不再需要防动态路由抢占的注册顺序防御。请求 MUST 为 JSON `{raw_input}`（禁止多余字段；去首尾空白后非空且不超过 10000 字），响应 SHALL 返回 `{project:{name,organization,role,time,type}, points:[{line,tags,metric?}]}`。LLM 输出经网关 `experience_structuring` 宽松承接并清洗：项目名为空按无效输出；非法类型回退 `other`；坏点、空行、重复行丢弃，`line` 非空且不超过 2000 字，`tags` 单个不超过 20 字且最多 5 个，`metric` 空串或超过 100 字变为 `null`，`points` 最多保留 10 条；清洗后无有效点按无效输出。抽取接口 MUST NOT 写入点库或档案。

（本次修改：动态 CRUD 路由删除后，路由顺序前提消失；「旧档案」措辞统一为「档案」。）

#### Scenario: JSON 请求返回项目与多条点草稿
- **WHEN** 受登录会话保护调用 `POST /api/experience/structure`，请求体为 `{"raw_input":"一段经历原文"}`，LLM 返回合法项目信息与多条 `line/tags/metric`
- **THEN** 返回 200 和项目信息（名称、组织、角色、时间、类型为合法六种之一）及多条点草稿（每条含 `line`、`tags` 与可选 `metric`）；点库与档案不新增记录

#### Scenario: 静态路由唯一命中
- **WHEN** 调用 `POST /api/experience/structure` 并提交合法 JSON 请求体
- **THEN** 请求命中抽取接口并返回 200，不返回 404，也不为任何 `user_id` 写入旧经历

#### Scenario: 请求校验失败不调用模型
- **WHEN** 请求体为空、`raw_input` 为空白或超过 10000 字、含多余字段或 JSON 畸形
- **THEN** 返回 422，且不调用 LLM、不写入点库或档案

### Requirement: 导入预览编辑与保存
工作区导入抽取 SHALL 展示可编辑的项目信息（名称、组织、角色、时间、类型）与多条点草稿（`line`、`tags`、`metric`），支持增删点与放弃预览；保存前 MUST 校验项目名称非空、至少一条点且每条 `line` 非空后，经既有 `POST /api/points/{user_id}/projects` 创建一次项目，再经 `POST /api/points/{user_id}` 逐条创建 `status=draft` 的点（不指定 `actor`）。点击保存前或放弃预览 MUST NOT 写入点库或档案。部分保存失败时，已创建项目与已保存行 MUST 锁定保留并刷新点库；重试 SHALL 只补建未保存项，并在创建前按该项目现有点与 `line_key` 对账跳过重复行；部分保存后放弃预览 SHALL 提示已保存点保留且不删除；全部成功后 SHALL 清空预览并提示可在 AI 草稿审阅中确认。

（本次修改：「旧档案」措辞统一为「档案」，行为不变。）

#### Scenario: 预览编辑与取消不写库
- **WHEN** 导入抽取返回一个项目与两条点草稿，用户编辑项目信息、修改一行并删除另一行后点击放弃预览
- **THEN** 不调用创建项目或创建点的写接口，点库不新增记录，档案不发生变化
