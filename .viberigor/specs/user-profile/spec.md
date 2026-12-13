# user-profile Specification

## Purpose

用户档案能力管理求职者的基本信息、教育和经历，以及删除用户的全部数据。本次只补记被改到的“删除用户”行为，档案的其余行为留到以后改到时再补。

## Requirements

### Requirement: 删除用户及其数据
`DELETE /api/profile/{user_id}` SHALL 删除该用户的档案、旧经历和用户数据文件，并返回 200 和 `{"success": true, "user_id": <user_id>}`；用户不存在时同样返回这个结果。用户 id 符合点库的标识规则时，该用户的点库数据 MUST 一并删除。用户 id 不符合规则时，MUST NOT 删除任何点库文件。（前一句以外的行为是对现有代码的补记；连带删除点库是本次新增的行为。）

#### Scenario: 删除有点库的用户
- **WHEN** 用户有档案和点库，调用 `DELETE /api/profile/{user_id}`
- **THEN** 返回 `{"success": true, "user_id": ...}`，之后 `GET /api/points/{user_id}` 返回空列表

#### Scenario: 删除不存在的用户
- **WHEN** 对一个从未存在的用户调用删除
- **THEN** 返回 200 和 `{"success": true, "user_id": ...}`

#### Scenario: 非法 id 不触及点库
- **WHEN** 删除时传入的用户 id 含有点库标识规则不允许的字符
- **THEN** 数据目录下没有任何点库文件被删除
