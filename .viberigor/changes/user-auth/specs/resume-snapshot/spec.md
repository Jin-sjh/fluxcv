# Spec Delta

## MODIFIED Requirements

### Requirement: 场景与用户 id 的决定
保存简历需要有效登录会话（见 `api-access-control`）。保存时，场景的决定 SHALL 与简历结构接口相同：请求里的场景优先，其次是档案的默认场景；两者都没有时返回 400 `SCENARIO_REQUIRED`；路径 `user_id` 与会话身份不一致时返回 403 `ACCESS_DENIED`，会话身份的校验（网关层）先于场景判断。快照里记录保存时用的场景。这些错误都 MUST NOT 保存任何东西。

#### Scenario: 用默认场景
- **WHEN** 请求没有 `scenario`，档案的默认场景是 `campus_recruit`
- **THEN** 保存成功，快照的 `scenario` 为 `campus_recruit`

#### Scenario: 没有场景
- **WHEN** 请求没有 `scenario`，档案也没有默认场景
- **THEN** 返回 400 `SCENARIO_REQUIRED`

#### Scenario: 身份不一致
- **WHEN** 路径 `user_id` 与会话身份不一致
- **THEN** 返回 403 `ACCESS_DENIED`，不保存任何东西
