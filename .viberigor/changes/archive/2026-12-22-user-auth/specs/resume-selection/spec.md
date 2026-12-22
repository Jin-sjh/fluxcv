# Spec Delta

## MODIFIED Requirements

### Requirement: 选择接口与请求校验
`POST /api/resume-selection/{user_id}` 需要有效登录会话（见 `api-access-control`），路径 `user_id` 与会话身份不一致时返回 403 `ACCESS_DENIED`。SHALL 接收 `{"jd_text": 文本, "scenario": 场景键或 null}`。请求体不允许出现其他字段。`jd_text` 去掉首尾空白后 MUST 非空且不超过 10000 个字符，否则返回 422，并且不调用 LLM。`scenario` 只能是 `internship`、`campus_recruit`、`social_recruit` 或 null，其他值返回 422。场景的决定和对应错误码与简历结构接口相同：请求里的场景优先，其次是档案的默认场景。

#### Scenario: 空白 JD
- **WHEN** `jd_text` 为 "   "
- **THEN** 返回 422，不调用 LLM

#### Scenario: JD 过长
- **WHEN** `jd_text` 有 10001 个字符
- **THEN** 返回 422，不调用 LLM

#### Scenario: 多余字段
- **WHEN** 请求体里带有 `jd_text` 和 `scenario` 之外的字段
- **THEN** 返回 422

#### Scenario: 场景取值非法
- **WHEN** `scenario` 为 `gov`
- **THEN** 返回 422，不调用 LLM

#### Scenario: 没有场景
- **WHEN** 请求没带 `scenario`，档案也没有默认场景
- **THEN** 返回 400 `SCENARIO_REQUIRED`，不调用 LLM

#### Scenario: 用默认场景
- **WHEN** 请求没带 `scenario`，档案的默认场景是 `campus_recruit`
- **THEN** 按 `campus_recruit` 选择，响应里 `scenario_source` 为 `default`

#### Scenario: 身份不一致
- **WHEN** 路径里的用户 id 与会话身份不一致
- **THEN** 返回 403 `ACCESS_DENIED`，不调用 LLM
