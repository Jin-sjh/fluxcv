# Spec Delta

## MODIFIED Requirements

### Requirement: 用户标识校验
点库的全部接口 SHALL 只接受由字母、数字、下划线、连字符组成、长度为 1–64 的用户 id。不符合时返回 HTTP 400，错误码为 `INVALID_USER_ID`，`details.user_id` 回显的 id 截断到最多 64 个字符，并且不读写任何文件。仅大小写不同的用户 id 视为不同用户，其点库文件 MUST 分开存放，互不读取、互不覆盖、删除互不影响。（大小写不同的用户隔离与错误详情截断是本次新增的行为。）

#### Scenario: 非法用户 id
- **WHEN** 请求 `GET /api/points/bad.id/projects`，或者请求的用户 id 中含有 `..`
- **THEN** 返回 400，响应体为 `{"status":"error","code":"INVALID_USER_ID",...}`

#### Scenario: 未知用户
- **WHEN** 用户 id 合法，但该用户从未写入过点库，请求 `GET /api/points/{user_id}`
- **THEN** 返回 200 和空列表

#### Scenario: 超长用户 id 的错误详情截断
- **WHEN** 请求 `GET /api/points/{5000 个字符的用户 id}/projects`
- **THEN** 返回 400 `INVALID_USER_ID`，`details.user_id` 长度为 64

#### Scenario: 大小写不同的用户点库隔离
- **WHEN** 用户 `Alice` 创建了一个项目，随后用 `alice` 查询项目列表并在 `alice` 下创建另一个项目
- **THEN** `alice` 第一次查询得到空列表；创建后 `Alice` 仍只看到自己的项目，`alice` 只看到自己的项目
