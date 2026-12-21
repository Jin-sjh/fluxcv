# Spec Delta

## MODIFIED Requirements

### Requirement: 请求校验与错误顺序
两个接口需要有效登录会话（见 `api-access-control`），网关在请求体解析之前完成会话校验。SHALL 拒绝不合格的请求，并且在调用 LLM 之前：请求体多余字段、`requirement`、`answer`、`history[].question`、`history[].answer`、`project_id` 为空白，或超过长度上限（要求 200 字、回答 2000 字、`history[].question` 500 字、`jd_text` 10000 字、`history` 6 轮），`jd_text` 传空白字符串，返回 422；`jd_text` 不传或为 null 表示没有。请求体合法时，路径 `user_id` 与会话身份不一致返回 403 `ACCESS_DENIED`，项目不存在返回 404 `PROJECT_NOT_FOUND`。这些情况都不调用 LLM、不写点库。

#### Scenario: 各种不合格的请求体
- **WHEN** 已登录用户提交的请求要求为空白、回答超过 2000 字、`history` 有 7 轮、`jd_text` 是空白字符串、或有多余字段
- **THEN** 返回 422，LLM 没有被调用

#### Scenario: 身份不一致和项目
- **WHEN** 路径 `user_id` 与会话身份不一致，或项目 id 不存在
- **THEN** 分别返回 403 `ACCESS_DENIED` 和 404 `PROJECT_NOT_FOUND`，LLM 没有被调用
