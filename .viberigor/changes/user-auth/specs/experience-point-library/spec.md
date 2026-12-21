# Spec Delta

## MODIFIED Requirements

### Requirement: 用户标识校验
点库的全部接口需要有效登录会话（见 `api-access-control`），且 SHALL 只操作与会话身份一致的数据：路径 `user_id` 与会话身份不一致时（含仅大小写不同）返回 HTTP 403，错误码为 `ACCESS_DENIED`，不读写任何文件、不泄露对方数据是否存在的信息。会话身份由注册时的用户名规则约束，与路径一致时必然满足点库对 id 格式的要求。仅大小写不同的用户 id 视为不同用户，其点库文件 MUST 分开存放，互不读取、互不覆盖、删除互不影响。

#### Scenario: 身份不一致被拒绝
- **WHEN** 已登录用户请求 `GET /api/points/other_user/projects`，路径用户 id 与会话身份不一致
- **THEN** 返回 403，响应体为 `{"status":"error","code":"ACCESS_DENIED",...}`，不返回对方数据是否存在的信息

#### Scenario: 未知用户
- **WHEN** 会话身份的用户从未写入过点库，请求 `GET /api/points/{user_id}`
- **THEN** 返回 200 和空列表

#### Scenario: 大小写不同的用户点库隔离
- **WHEN** 会话身份为 `alice`，用路径 `Alice` 查询项目列表或创建项目
- **THEN** 返回 403 `ACCESS_DENIED`，不读写 `Alice` 的点库；`alice` 自己的点库不受影响

#### Scenario: 与会话身份一致时正常处理
- **WHEN** 已登录用户请求路径 `user_id` 与会话身份一致的点库接口
- **THEN** 请求按原有业务行为处理
