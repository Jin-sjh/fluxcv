# Spec Delta

## MODIFIED Requirements

### Requirement: 账号存储与凭据安全
账号 SHALL 存储在 PostgreSQL 的 `accounts` 表，每条记录含 `username`（原始大小写）、`username_lower`（主键、唯一键）、`user_id`（唯一）、`password_hash`、`password_version`、`active_sessions`、`is_demo`、`created_at`；写入 MUST 以单条原子 SQL 或事务完成，数据库唯一约束保证同一 `username_lower` 与同一 `user_id` 不重复。密码 MUST 只以 bcrypt 哈希存储。明文密码、密码哈希、会话密钥与数据库连接串 MUST NOT 出现在任何响应体、错误详情或日志中。清空 `accounts` 表即回到无账号状态，其余业务数据表不受影响。

#### Scenario: 响应与日志不含凭据
- **WHEN** 注册、登录、改密请求与它们的响应、服务端日志
- **THEN** 任何位置不出现请求中的明文密码、bcrypt 哈希、`FLUXCV_JWT_SECRET` 的值或 `FLUXCV_DATABASE_URL` 的值

#### Scenario: 清空账号表回到无账号状态
- **WHEN** 清空 `accounts` 表后用任意用户名登录
- **THEN** 返回 HTTP 401，错误码 `INVALID_CREDENTIALS`（按账号不存在处理），档案与点库数据仍在
