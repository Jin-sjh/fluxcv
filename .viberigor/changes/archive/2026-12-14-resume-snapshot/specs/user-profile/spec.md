# Spec Delta

## MODIFIED Requirements

### Requirement: 删除用户及其数据
`DELETE /api/profile/{user_id}` SHALL 删除该用户的档案、旧经历和用户数据文件，并返回 200 和 `{"success": true, "user_id": <user_id>}`；用户不存在时同样返回这个结果。用户 id 符合点库的标识规则时，该用户的点库数据和全部简历快照 MUST 一并删除，两者的删除互不影响：其中一项删除失败时另一项仍然执行，失败只记日志，接口仍返回成功。用户 id 不符合规则时，MUST NOT 删除任何点库文件或简历文件。（第一句以外的行为是对现有代码的补记；连带删除点库是变更“经历点库”新增的行为，连带删除简历快照是变更“简历快照”新增的行为。）

#### Scenario: 删除有点库的用户
- **WHEN** 用户有档案和点库，调用 `DELETE /api/profile/{user_id}`
- **THEN** 返回 `{"success": true, "user_id": ...}`，之后 `GET /api/points/{user_id}` 返回空列表

#### Scenario: 删除不存在的用户
- **WHEN** 对一个从未存在的用户调用删除
- **THEN** 返回 200 和 `{"success": true, "user_id": ...}`

#### Scenario: 非法 id 不触及点库
- **WHEN** 删除时传入的用户 id 含有点库标识规则不允许的字符
- **THEN** 数据目录下没有任何点库文件被删除

#### Scenario: 删除有简历的用户
- **WHEN** 用户有若干份简历快照（各种状态），调用 `DELETE /api/profile/{user_id}`
- **THEN** 返回 `{"success": true, "user_id": ...}`，之后 `GET /api/resumes/{user_id}` 返回空列表，其他用户的简历仍在

#### Scenario: 点库删除失败不跳过简历
- **WHEN** 删除点库时抛出文件系统错误
- **THEN** 该用户的简历快照仍被删除，接口仍返回成功

#### Scenario: 非法 id 不触及简历
- **WHEN** 删除时传入的用户 id 含有标识规则不允许的字符
- **THEN** 数据目录下没有任何简历文件被删除
