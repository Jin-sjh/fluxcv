# Spec Delta

## MODIFIED Requirements

### Requirement: 列表与读取
`GET /api/resumes/{user_id}` SHALL 返回该用户的简历摘要列表，最新保存的在前，每项含 `id`、`title`、`status`、`scenario`、`jd.company`、`jd.position`、`applied_to`、`created_at`、`updated_at`，不含模块内容与 `markup`；可用 `?status=` 按 `draft`、`submitted`、`archived` 筛选，其他取值返回 422；没有简历时返回空列表。`GET /api/resumes/{user_id}/{resume_id}` SHALL 返回完整快照，含可空字段 `markup`（保存过的源码字符串或 null），不存在返回 404 `RESUME_NOT_FOUND`（`details` 里回显的 id 截断到 64 个字符）。仅大小写不同的用户 id 视为不同用户，简历文件 MUST 分开存放；一个用户 MUST NOT 读到另一个用户的简历。（仅大小写不同的用户隔离是本次新增的行为。）

#### Scenario: 列表顺序与筛选
- **WHEN** 先后保存 A、B 两份，再把 A 标记已投递
- **THEN** 不带筛选时列表是 B、A；`?status=submitted` 只有 A；`?status=gov` 返回 422

#### Scenario: 不存在
- **WHEN** 读取一个不存在的简历 id
- **THEN** 返回 404 `RESUME_NOT_FOUND`

#### Scenario: 用户之间隔离
- **WHEN** 用户甲保存了简历，用用户乙的路径读取甲的简历 id
- **THEN** 返回 404

#### Scenario: 大小写不同的用户隔离
- **WHEN** 用户 `Alice` 保存了一份简历，用 `alice` 的路径查询列表和读取该简历 id
- **THEN** `alice` 的列表为空，读取该简历 id 返回 404；`Alice` 仍能读到自己的简历

#### Scenario: 读取包含源码字段
- **WHEN** 读取一份新建未保存源码的快照
- **THEN** 完整快照包含 `markup` 且为 null；列表摘要不含 `markup`
