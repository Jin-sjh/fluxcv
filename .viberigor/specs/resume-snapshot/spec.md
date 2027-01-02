# resume-snapshot Specification

## Purpose

把用户为某个 JD 选定的经历点固化成一份简历快照并长期保存：保存即冻结，点库和档案后来的变化不影响它；带草稿、已投递、已淘汰三种状态和投递记录；草稿可以同步点库最新内容，任何状态都可以复制和删除。快照只读取点库和档案、不修改它们，也不调用 LLM。

## Requirements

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

### Requirement: 选择的校验
保存时，`selection` 里的每个项目和点 MUST 是当前场景下可选的：项目至少有一个状态为 confirmed 或 locked 的点，且它的类型在该场景模板里有对应的经历模块；点状态为 confirmed 或 locked 且属于所给项目。点可带可选的 `expression_id`：给出时 MUST 是该点的表达之一，否则按无效选择处理。不满足时返回 400 `INVALID_SELECTION`，`details.reason` 取 `duplicate_project`、`unknown_project`、`duplicate_point`、`unknown_point`、`point_not_in_project`、`unknown_expression` 之一，并带对应的 id（超过 64 个字符的截断）；检查顺序是先项目重复、再项目是否可用、然后逐个点依次查重复、是否存在、是否属于该项目、表达是否属于该点，遇到第一个问题就返回，且不保存任何东西。

#### Scenario: 项目不可用
- **WHEN** `project_id` 不存在，或它没有已确认的点，或它的类型在当前场景下被隐藏（例如社招下的校园经历）
- **THEN** 返回 400 `INVALID_SELECTION`，`details.reason` 为 `unknown_project`

#### Scenario: 点不可用
- **WHEN** 点不存在，或状态是草稿、已归档
- **THEN** 返回 400 `INVALID_SELECTION`，`details.reason` 为 `unknown_point`

#### Scenario: 点属于别的项目
- **WHEN** 点可用，但属于另一个项目
- **THEN** 返回 400 `INVALID_SELECTION`，`details.reason` 为 `point_not_in_project`

#### Scenario: 重复
- **WHEN** 同一个项目出现两次，或同一个点出现两次
- **THEN** 分别返回 `duplicate_project`、`duplicate_point`

#### Scenario: 表达不属于该点
- **WHEN** 点的 `expression_id` 不是该点的表达（如属于另一点的表达）
- **THEN** 返回 400 `INVALID_SELECTION`，`details.reason` 为 `unknown_expression`，不保存任何东西

### Requirement: 冻结的内容
保存时 SHALL 把选中的内容拷贝进快照：每个选中的点保存 `id`、所选表达的内容 `line`、`tags`、`metric` 和保存时的 `version`；点带 `expression_id` 时冻结该表达的内容，不带时冻结该点**默认表达**的内容，两种情形快照均可不保存 `expression_id` 以外的表达清单（快照自身完整自足）。每个项目保存 `id`、`name`、`organization`、`role`、`time`、`type`，档案模块（基本信息、求职意向、自我评价、教育、技能、证书与语言、荣誉，按场景模板，空的不出现）取保存当时的内容；经历模块按场景模板的顺序排列，同一模块内项目和点的顺序与请求一致，没有被选中的项目的模块不出现。快照 MUST NOT 保存点的状态、来源等内部字段。读取快照时 MUST 只依据快照自己的内容，不再读点库和档案；快照可选保存用户源码 `markup`，读取时原样返回，保存源码不改变 `modules`。

#### Scenario: 保存后点库改变
- **WHEN** 保存之后，点库里的点被修改、归档或删除，档案的教育被修改
- **THEN** 读取这份简历，得到的点原文和档案模块与保存时完全一致

#### Scenario: 顺序
- **WHEN** 请求里同一模块的两个项目按"先 B 后 A"的顺序给出，每个项目下的点按"后一个在前"的顺序给出
- **THEN** 快照里该模块内项目和点的顺序与请求一致，模块本身按模板顺序

#### Scenario: 只含选中的点
- **WHEN** 项目有 5 个已确认的点，请求只选了其中 2 个
- **THEN** 快照里该项目只有这 2 个点

#### Scenario: 不含内部字段
- **WHEN** 读取快照
- **THEN** 点里没有 `status`、`source` 等内部字段，只有 `id`、`line`、`tags`、`metric`、`version` 与所选表达信息（`expression_id`、`direction`）

#### Scenario: 源码随快照保存
- **WHEN** 草稿保存源码后读取快照
- **THEN** 响应里的 `markup` 是保存的源码，`modules` 与保存源码前完全一致

#### Scenario: 冻结所选表达
- **GIVEN** 某点含默认表达 e0 与一条非默认表达 e1
- **WHEN** 保存时该点带 `expression_id` 指向 e1
- **THEN** 快照里该点的 `line`/`tags`/`metric` 是 e1 的内容；保存后再切换或删除 e1，读取该简历仍得到 e1 的内容

#### Scenario: 未带表达 id 读默认表达
- **GIVEN** 某点含默认表达 e0 与一条非默认表达 e1
- **WHEN** 保存时该点不带 `expression_id`
- **THEN** 快照里该点的 `line`/`tags`/`metric` 是 e0 的内容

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

### Requirement: 标记已投递
`POST /api/resumes/{user_id}/{resume_id}/submit` SHALL 把草稿变为 `submitted` 并写入 `applied_to`：`company`、`position`、`applied_at`、`channel`。请求体可以不带；`company`、`position` 没给时各自取 `jd` 里的，任何一个最后仍为空时返回 422 `APPLICATION_INCOMPLETE`；`applied_at` 没给取当前时间（UTC），没带时区按 UTC；`channel` 默认为空，不超过 100 个字符。只有草稿可以投递，其他状态返回 409 `RESUME_STATUS_CONFLICT`。已投递的简历整份冻结：除标记已淘汰和删除外，没有任何写操作。

#### Scenario: 用 JD 里的公司和岗位
- **WHEN** 草稿的 JD 有公司和岗位，请求不带 body
- **THEN** 状态变为 `submitted`，`applied_to` 里是这对公司和岗位，`applied_at` 是当前时间

#### Scenario: 公司或岗位为空
- **WHEN** JD 里公司为空，请求也没给
- **THEN** 返回 422 `APPLICATION_INCOMPLETE`，简历不变

#### Scenario: 重复投递
- **WHEN** 对已投递的简历再次投递
- **THEN** 返回 409 `RESUME_STATUS_CONFLICT`，`applied_to` 不变

### Requirement: 标记已淘汰
`POST /api/resumes/{user_id}/{resume_id}/archive` SHALL 把草稿或已投递的简历变为 `archived`，其他内容（包括 `applied_to`）不变。`archived` 是终态：对它再做 `archive`、`submit`、`sync`、`PATCH` 都返回 409 `RESUME_STATUS_CONFLICT`；想继续使用需要复制。

#### Scenario: 已投递后淘汰
- **WHEN** 已投递的简历被标记已淘汰
- **THEN** 状态为 `archived`，`applied_to` 仍在

#### Scenario: 终态
- **WHEN** 已淘汰的简历被 `submit` 或 `archive`
- **THEN** 返回 409 `RESUME_STATUS_CONFLICT`

### Requirement: 同步点库最新
`POST /api/resumes/{user_id}/{resume_id}/sync` SHALL 只对 `draft` 有效（其他状态返回 409 `RESUME_STATUS_CONFLICT`），按快照里的场景把简历刷新成点库和档案的当前内容，不重新选点，不修改点库和档案。快照里的点以（项目 id，点 id）为键：仍可用且属于同一项目的，内容换成当前值；否则保留原文，并列入响应的 `unsynced_points`（点 id、项目 id、原文、`reason`，取 `moved` 或 `unavailable`）。档案模块以当前为准，原来有、现在为空的模块列入 `dropped_modules`。同步成功后 MUST 把快照已保存的源码清空为 null，使源码重新由最新模块生成。顺序、模块归属和选了哪些点不变，`updated_at` 总是更新。响应为 `{"resume", "unsynced_points", "dropped_modules"}`。

#### Scenario: 点被修改
- **WHEN** 草稿里的点在点库里被改了原文，调用同步
- **THEN** 快照里该点是新原文，新版本号，`unsynced_points` 为空

#### Scenario: 项目信息刷新
- **WHEN** 草稿里的项目在点库里改了 `role` 和 `type`，调用同步
- **THEN** 快照里该项目的 `role` 是新值，`name`、`organization`、`time` 也取当前值，`type` 保持保存时的值，所在模块不变

#### Scenario: 点被归档
- **WHEN** 草稿里的点在点库里被归档，调用同步
- **THEN** 快照里该点保留原文，`unsynced_points` 里有它，`reason` 为 `unavailable`

#### Scenario: 点被移到别的项目
- **WHEN** 点库里的点改属别的项目，调用同步
- **THEN** 快照里该点保留原文并留在原项目下，`reason` 为 `moved`

#### Scenario: 档案模块被清空
- **WHEN** 档案的技能后来被清空，调用同步
- **THEN** 快照里没有技能模块，`dropped_modules` 里有 `skills`

#### Scenario: 点库新增的点不加入
- **WHEN** 点库里的项目后来新增了点，调用同步
- **THEN** 快照里的点集合不变

#### Scenario: 已投递的不能同步
- **WHEN** 对已投递的简历调用同步
- **THEN** 返回 409 `RESUME_STATUS_CONFLICT`，内容不变

#### Scenario: 同步清空已保存源码
- **WHEN** 草稿保存过源码后调用同步
- **THEN** 响应的 `resume.markup` 为 null，之后读取 source 返回由最新模块生成的源码

### Requirement: 复制为新简历
`POST /api/resumes/{user_id}/{resume_id}/copy` SHALL 对任意状态的简历复制出一份新的草稿，返回 201 和完整快照：新 id，`scenario`、`jd`、`modules`、`markup` 与原简历一致，`applied_to` 为 null，标题为"原标题（副本）"，超过 100 个字符时截掉原标题的末尾；`created_at`、`updated_at` 是新的；原简历不变。

#### Scenario: 复制已投递的简历
- **WHEN** 复制一份已投递的简历
- **THEN** 新简历状态为 `draft`，`applied_to` 为 null，内容与原简历一致，原简历仍是 `submitted`

#### Scenario: 标题太长
- **WHEN** 原标题恰好 100 个字符
- **THEN** 新标题为 96 个字符加"（副本）"，共 100 个字符

#### Scenario: 复制保留源码
- **WHEN** 复制一份保存过源码的简历
- **THEN** 新简历的 `markup` 与原简历逐字相同；复制未保存过源码的简历时新快照 `markup` 为 null

### Requirement: 删除简历
`DELETE /api/resumes/{user_id}/{resume_id}` SHALL 删除这一份简历（任何状态），返回 200 和 `{"success": true, "id": <resume_id>}`，不可恢复；简历不存在时返回 404 `RESUME_NOT_FOUND`。删除 MUST NOT 影响该用户的其他简历、点库和档案。

#### Scenario: 删除已投递的简历
- **WHEN** 删除一份已投递的简历
- **THEN** 返回 200，之后读取它返回 404，该用户的其他简历仍在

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
