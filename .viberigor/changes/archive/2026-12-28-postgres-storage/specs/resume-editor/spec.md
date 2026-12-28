# Spec Delta

## MODIFIED Requirements

### Requirement: 源码读取
`GET /api/resumes/{user_id}/{resume_id}/source` 需要有效登录会话（见 `api-access-control`），路径 `user_id` 与会话身份不一致时返回 403 `ACCESS_DENIED`。SHALL 返回 200 和 `{"resume_id", "content"}`：快照保存过源码时返回保存内容，否则由快照 `modules` 与 JD 岗位按语法生成。接口 MUST 只读，不写数据库、不改变 `updated_at`，不读点库和档案，不调用 LLM、不需要 API Key。简历不存在返回 404 `RESUME_NOT_FOUND`，缺少会话或会话失效返回 401 `UNAUTHORIZED`。

#### Scenario: 未保存过源码的快照
- **WHEN** 一份新建快照未保存过源码，请求它的 source
- **THEN** 返回 200，`resume_id` 为该简历 id，`content` 含 `@[name](姓名: 张三)` 与对应的 `::` 模块

#### Scenario: 已保存源码的快照
- **WHEN** 草稿保存过源码后再请求 source
- **THEN** 返回的 `content` 与保存内容逐字相同

#### Scenario: 旧快照无需迁移
- **WHEN** 数据库里的快照文档没有 `markup` 字段
- **THEN** source 返回按 `modules` 生成的源码，`resume_snapshots` 行不被改写

#### Scenario: 错误与只读
- **WHEN** 路径 `user_id` 与会话身份不一致、简历不存在、或读取前后比较全部业务表行摘要，或请求不带会话
- **THEN** 分别返回 403 `ACCESS_DENIED`、404 `RESUME_NOT_FOUND`、业务表行摘要与 `updated_at` 不变、401 `UNAUTHORIZED`

### Requirement: 草稿保存源码
`PUT /api/resumes/{user_id}/{resume_id}/source` 需要有效登录会话（见 `api-access-control`），路径 `user_id` 与会话身份不一致时返回 403 `ACCESS_DENIED`。SHALL 接收 `{"content": str}`（不允许多余字段，`content` 不超过 100000 个字符，违规返回 422），把源码保存到草稿快照的 `markup` 字段并返回 200 和 `{"resume_id", "content"}`，同时更新 `updated_at`；MUST NOT 修改 `modules`、`point_libraries` 和 `user_profiles`。只有 `draft` 可以保存，其他状态返回 409 `RESUME_STATUS_CONFLICT`，`details.status` 为当前状态、`details.action` 为 `"source"`。简历不存在返回 404 `RESUME_NOT_FOUND`。任何失败 MUST NOT 改变 `resume_snapshots` 行。

#### Scenario: 保存并重新读取
- **WHEN** 对草稿 PUT 合法源码后分别调用 GET source 和 GET 快照
- **THEN** GET source 返回保存内容；GET 快照的 `markup` 等于保存内容，`updated_at` 更新，`modules` 与保存前相同，点库和档案数据不变

#### Scenario: 空字符串可以保存
- **WHEN** 对草稿 PUT `{"content": ""}`
- **THEN** 返回 200；之后 GET source 返回空字符串

#### Scenario: 非草稿只读
- **WHEN** 对 `submitted` 或 `archived` 的简历 PUT source
- **THEN** 返回 409 `RESUME_STATUS_CONFLICT`，`details` 为 `{"status": 当前状态, "action": "source"}`，快照不变

#### Scenario: 请求体不合法
- **WHEN** 请求体缺少 `content`、带多余字段、`content` 不是字符串、或 `content` 超过 100000 个字符
- **THEN** 返回 422，该用户的 `resume_snapshots` 行不变

#### Scenario: 错误码与用户隔离
- **WHEN** 路径 `user_id` 与会话身份不一致、简历不存在
- **THEN** 分别返回 403 `ACCESS_DENIED`、404 `RESUME_NOT_FOUND`，目标快照不变
