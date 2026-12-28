# Spec Delta

## MODIFIED Requirements

### Requirement: 保存简历
`POST /api/resumes/{user_id}` SHALL 接收 `{"title"?, "scenario"?, "jd"?: {"company"?, "position"?, "text"}, "selection": [{"project_id", "point_ids"}]}`，成功时返回 201 和完整的简历快照，状态为 `draft`，带新生成的 `id`、`created_at`、`updated_at`，`applied_to` 为 null，`markup` 为 null。请求体不允许多余字段。`jd` MAY 省略；省略时快照的 `jd.company`、`jd.position`、`jd.text` 均为空字符串。提供 `jd` 时，`jd.text` 去首尾空白后 MUST 非空且不超过 10000 个字符；`title`、`company`、`position` 各不超过 100 个字符；`selection` 必填，可以是空数组，最多 50 项，每项的 `point_ids` 至少 1 个且不超过 200 个，所有 id 不超过 64 个字符；违反时返回 422，且不保存任何东西。`scenario` 只能是 `internship`、`campus_recruit`、`social_recruit` 或 null。

#### Scenario: 保存成功
- **WHEN** 用户有已确认的点，请求带合法的 JD 和选择
- **THEN** 返回 201，响应里有 `id`、`status` 为 `draft`、`scenario`、`jd`、`modules`、`markup` 为 null、`applied_to` 为 null、`created_at`、`updated_at`

#### Scenario: 没给标题
- **WHEN** 请求没有 `title`，`jd.company` 为"字节"、`jd.position` 为"产品实习生"
- **THEN** 标题为"字节 · 产品实习生"；只有一个非空时取那一个；都为空时为"未命名简历"；拼出的标题超过 100 个字符时截断到 100

#### Scenario: 请求体不合法
- **WHEN** 提供了 `jd` 且 `jd.text` 为空白或超过 10000 个字符，或某项的 `point_ids` 为空、`selection` 超过 50 项、缺 `selection`、出现多余字段、`scenario` 为 `gov`、或任何 id 超过 64 个字符
- **THEN** 返回 422，该用户的 `resume_snapshots` 行不变

#### Scenario: 不带 JD 保存
- **WHEN** 请求没有 `jd`，`selection` 合法且只含已确认或已锁定的点
- **THEN** 返回 201，状态为 `draft`，`jd.company`、`jd.position`、`jd.text` 为空字符串，`modules` 与带 JD 时的冻结规则一致

#### Scenario: 不带 JD 且没给标题
- **WHEN** 请求没有 `jd` 也没有 `title`
- **THEN** 标题为"未命名简历"

#### Scenario: 保存空白草稿
- **WHEN** 请求的 `selection` 是空数组，带合法的 `scenario`
- **THEN** 返回 201，状态为 `draft`，`modules` 只含当前场景模板里的档案模块，没有任何经历模块

### Requirement: 列表与读取
`GET /api/resumes/{user_id}` SHALL 返回该用户的简历摘要列表，最新保存的在前，每项含 `id`、`title`、`status`、`scenario`、`jd.company`、`jd.position`、`applied_to`、`created_at`、`updated_at`，不含模块内容与 `markup`；可用 `?status=` 按 `draft`、`submitted`、`archived` 筛选，其他取值返回 422；没有简历时返回空列表。`GET /api/resumes/{user_id}/{resume_id}` SHALL 返回完整快照，含可空字段 `markup`（保存过的源码字符串或 null），不存在返回 404 `RESUME_NOT_FOUND`（`details` 里回显的 id 截断到 64 个字符）。简历数据 MUST 以 `user_id` 为键存储在独立的 `resume_snapshots` 行中；仅大小写不同的用户 id 视为不同用户，一个用户 MUST NOT 读到另一个用户的简历。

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

### Requirement: 修改草稿
`PATCH /api/resumes/{user_id}/{resume_id}` SHALL 只修改请求里给出的字段，可改 `title`、`jd`（`company`、`position`、`text` 各自可选，限制同保存）和 `scenario`，只允许状态为 `draft` 的简历；修改后 `updated_at` 更新，标题不因 JD 的变化自动重算；显式给空标题返回 422。`scenario` 只能是 `internship`、`campus_recruit`、`social_recruit`；只有空白草稿（`modules` 里没有任何经历模块）可以改 `scenario`，改后只更新 `scenario` 与 `updated_at`，MUST NOT 重算 `modules`、清空 `markup` 或改动 JD 与标题；带 `scenario` 但与当前值相同时不写数据库，也不校验是否空白草稿；非空白草稿把 `scenario` 改成别的值返回 409 `SCENARIO_NOT_CHANGEABLE`，`details` 带当前状态、`action` 为 `scenario`、`reason` 为 `has_selection`，且同一次请求里的其他字段也不写入。`PATCH` MUST NOT 改变快照已保存的源码 `markup`。状态是 `submitted` 或 `archived` 时 MUST 返回 409 `RESUME_STATUS_CONFLICT`，`details` 带当前状态和被拒绝的动作，内容不变。

#### Scenario: 只改给出的字段
- **WHEN** 草稿只提交 `{"jd": {"company": "美团"}}`
- **THEN** `jd.company` 变为"美团"，`jd.position`、`jd.text` 和标题不变

#### Scenario: 非草稿不能改
- **WHEN** 已投递的简历被 PATCH
- **THEN** 返回 409 `RESUME_STATUS_CONFLICT`，简历不变

#### Scenario: 修改不改变已保存源码
- **WHEN** 草稿保存过源码后，用 PATCH 修改标题或 JD
- **THEN** 快照的 `markup` 保持原值

#### Scenario: 空白草稿改场景
- **WHEN** 空白草稿提交 `{"scenario": "social_recruit"}`
- **THEN** 返回 200，`scenario` 变为 `social_recruit`，`modules`、`markup`、`jd` 与标题不变，`updated_at` 更新

#### Scenario: 已选点的草稿改场景
- **WHEN** 含有经历模块的草稿提交 `{"scenario": "social_recruit"}`
- **THEN** 返回 409 `SCENARIO_NOT_CHANGEABLE`，`details.reason` 为 `has_selection`，该用户的 `resume_snapshots` 行不变

### Requirement: 写入安全与不触及其他数据
保存、修改、保存源码、投递、淘汰、同步、复制、删除每次 SHALL 要么完全生效，要么什么都不改：校验失败、状态冲突、简历不存在时 `resume_snapshots` 行内容 MUST 不变，写入 MUST 用单事务原子完成。简历数据 MUST 存在独立的 `resume_snapshots` 表中；所有操作 MUST NOT 修改 `user_profiles` 和 `point_libraries` 行；列表和读取 MUST NOT 写入任何数据库业务表。这些接口 MUST NOT 调用 LLM，不需要 API Key。

#### Scenario: 失败不留痕
- **WHEN** 保存时选择无效，或对已投递的简历调用修改或保存源码
- **THEN** 该用户的 `resume_snapshots` 行内容与操作前完全一致

#### Scenario: 不动档案和点库
- **WHEN** 依次执行保存、修改、保存源码、投递、同步、复制、删除
- **THEN** `user_profiles` 和 `point_libraries` 行内容与操作前完全一致

#### Scenario: 状态检查在读取内容之后
- **WHEN** 同步时在读取点库和档案的过程中，同一份简历被并发地标记为已投递
- **THEN** 同步按最后的状态检查返回 409，简历内容不被同步覆盖
