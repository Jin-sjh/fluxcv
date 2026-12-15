## MODIFIED Requirements

### Requirement: 保存简历
`POST /api/resumes/{user_id}` SHALL 接收 `{"title"?, "scenario"?, "jd"?: {"company"?, "position"?, "text"}, "selection": [{"project_id", "point_ids"}]}`，成功时返回 201 和完整的简历快照，状态为 `draft`，带新生成的 `id`、`created_at`、`updated_at`，`applied_to` 为 null。请求体不允许多余字段。`jd` MAY 省略；省略时快照的 `jd.company`、`jd.position`、`jd.text` 均为空字符串。提供 `jd` 时，`jd.text` 去首尾空白后 MUST 非空且不超过 10000 个字符；`title`、`company`、`position` 各不超过 100 个字符；`selection` 至少 1 项且不超过 50 项，每项的 `point_ids` 至少 1 个且不超过 200 个，所有 id 不超过 64 个字符；违反时返回 422，且不保存任何东西。`scenario` 只能是 `internship`、`campus_recruit`、`social_recruit` 或 null。

#### Scenario: 保存成功
- **WHEN** 用户有已确认的点，请求带合法的 JD 和选择
- **THEN** 返回 201，响应里有 `id`、`status` 为 `draft`、`scenario`、`jd`、`modules`、`applied_to` 为 null、`created_at`、`updated_at`

#### Scenario: 没给标题
- **WHEN** 请求没有 `title`，`jd.company` 为"字节"、`jd.position` 为"产品实习生"
- **THEN** 标题为"字节 · 产品实习生"；只有一个非空时取那一个；都为空时为"未命名简历"；拼出的标题超过 100 个字符时截断到 100

#### Scenario: 请求体不合法
- **WHEN** 提供了 `jd` 且 `jd.text` 为空白或超过 10000 个字符，或 `selection` 为空、某项的 `point_ids` 为空、出现多余字段、`scenario` 为 `gov`、或任何 id 超过 64 个字符
- **THEN** 返回 422，用户的简历文件不变

#### Scenario: 不带 JD 保存
- **WHEN** 请求没有 `jd`，`selection` 合法且只含已确认或已锁定的点
- **THEN** 返回 201，状态为 `draft`，`jd.company`、`jd.position`、`jd.text` 为空字符串，`modules` 与带 JD 时的冻结规则一致

#### Scenario: 不带 JD 且没给标题
- **WHEN** 请求没有 `jd` 也没有 `title`
- **THEN** 标题为"未命名简历"
