# Spec Delta

## MODIFIED Requirements

### Requirement: 场景的选择与错误
接口需要有效登录会话（见 `api-access-control`）。请求带了 `scenario` 时 SHALL 使用它，`scenario_source` 为 `request`；没带时使用档案的默认场景，`scenario_source` 为 `default`。两者都没有时 MUST 返回 HTTP 400，错误码为 `SCENARIO_REQUIRED`。`scenario` 不是三个场景键之一时返回 422。路径 `user_id` 与会话身份不一致时返回 403 `ACCESS_DENIED`；会话身份的校验（网关层）先于场景判断。身份一致但没有档案和点库时，带了场景就返回 200，模块列表为空。

#### Scenario: 使用默认场景
- **WHEN** 档案的默认场景为 `internship`，请求不带 `scenario`
- **THEN** 返回 200，`scenario` 为 `internship`，`scenario_source` 为 `default`

#### Scenario: 没有可用的场景
- **WHEN** 档案没有默认场景，请求也不带 `scenario`
- **THEN** 返回 400，错误码 `SCENARIO_REQUIRED`

#### Scenario: 场景取值非法
- **WHEN** 请求 `scenario=gov`
- **THEN** 返回 422

#### Scenario: 身份不一致
- **WHEN** 路径 `user_id` 与会话身份不一致，并带了合法的场景
- **THEN** 返回 403 `ACCESS_DENIED`

#### Scenario: 新用户
- **WHEN** 会话身份对应的用户没有档案和点库，带 `scenario=internship` 请求
- **THEN** 返回 200，`modules` 为空列表
