# Spec Delta

## MODIFIED Requirements

### Requirement: 用户标识校验
点库的全部接口需要有效登录会话（见 `api-access-control`），且 SHALL 只操作与会话身份一致的数据：路径 `user_id` 与会话身份不一致时（含仅大小写不同）返回 HTTP 403，错误码为 `ACCESS_DENIED`，不读写任何数据库记录、不泄露对方数据是否存在的信息。会话身份由注册时的用户名规则约束，与路径一致时必然满足点库对 id 格式的要求。仅大小写不同的用户 id 视为不同用户，其点库数据 MUST 以 `user_id` 为键分行隔离，互不读取、互不覆盖、删除互不影响。

#### Scenario: 身份不一致被拒绝
- **WHEN** 已登录用户请求 `GET /api/points/other_user/projects`，路径用户 id 与会话身份不一致
- **THEN** 返回 403，响应体为 `{"status":"error","code":"ACCESS_DENIED",...}`，不返回对方数据是否存在的信息

#### Scenario: 未知用户
- **WHEN** 会话身份的用户从未写入过点库，请求 `GET /api/points/{user_id}`
- **THEN** 返回 200 和空列表，数据库中没有该用户的 `point_libraries` 行

#### Scenario: 大小写不同的用户点库隔离
- **WHEN** 会话身份为 `alice`，用路径 `Alice` 查询项目列表或创建项目
- **THEN** 返回 403 `ACCESS_DENIED`，不读写 `Alice` 的点库行；`alice` 自己的点库不受影响

#### Scenario: 与会话身份一致时正常处理
- **WHEN** 已登录用户请求路径 `user_id` 与会话身份一致的点库接口
- **THEN** 请求按原有业务行为处理

### Requirement: 持久化
项目、点和历史 SHALL 持久化在 PostgreSQL 的 `point_libraries` 表中，后端重启后仍然存在。写入 MUST 以单次原子写入或事务完成：写入中断或失败不会留下部分数据，原有点库文档保持不变。点库写入 MUST NOT 修改用户现有的 `user_profiles` 行。

#### Scenario: 重新加载
- **WHEN** 写入点后，关闭并重新建立数据库连接后从数据库重新读取
- **THEN** 项目、点和历史与写入时相同

#### Scenario: 写入失败保留旧点库
- **WHEN** 已有点库后执行失败的保存（如写入非 JSON 值或注入数据库错误）
- **THEN** 保存失败，数据库中该用户的点库文档与写入前完全相等
