# experience-point-library Specification

## Purpose

经历点库保存用户的项目和原子经历点。经历点的编辑由人工和 AI 共同参与，系统按状态、来源和版本规则约束这种共同编辑，保证人工修改不被 AI 覆盖、每次修改都能回滚。点库是后续按 JD 选点和拼接简历的数据基础。

## Requirements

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

### Requirement: 项目管理
系统 SHALL 支持为用户创建、查询、修改、删除项目。项目包含名称、组织、角色、时间和类型（internship、work、project、campus、research、other 之一；社会实践和志愿者归 campus）。类型取其他值时返回 422。项目下仍有任何点（包括已归档的点）时，删除操作 MUST 被拒绝，返回 HTTP 409，错误码为 `PROJECT_NOT_EMPTY`。

#### Scenario: 创建并查询项目
- **WHEN** 用户创建一个名称为“校园二手平台”的项目后，查询项目列表
- **THEN** 列表中包含该项目，带有系统分配的 id

#### Scenario: 删除非空项目
- **WHEN** 项目下有一个已归档的点，用户删除该项目
- **THEN** 返回 409 `PROJECT_NOT_EMPTY`，项目仍然存在

#### Scenario: 项目不存在
- **WHEN** 修改或删除一个不存在的项目 id
- **THEN** 返回 404 `PROJECT_NOT_FOUND`

#### Scenario: 新增的两种类型
- **WHEN** 用户创建一个类型为 `work` 的项目，再把它改为 `research`
- **THEN** 两次都成功，查询得到的类型为 `research`

#### Scenario: 非法类型
- **WHEN** 创建项目时类型为 `job`
- **THEN** 返回 422，不新建项目

### Requirement: 新建经历点
系统 SHALL 允许在已有项目下新建经历点。点包含一行描述、标签、可选的量化结果、状态、来源、版本号、最后修改者和时间戳。
- 描述去掉首尾空白后 MUST 非空。标签 MUST 先经过标签归一（见 tag-vocabulary），去重，保留原顺序；词表外的标签不保存到点上，记入待归位清单。
- 人工新建的点：来源为 `human`；状态可选 `draft`、`confirmed`、`locked`，默认 `confirmed`。
- AI 新建的点：来源为 `ai`，状态固定为 `suggested`。
- 用户确认的完整简历导入保存的新点：来源为 `ai`，状态固定为 `draft`，版本号为 1，版本历史记录操作者为 `human`、动作为 `import`；仅限用户确认的导入保存，其他 AI 新建仍固定为 `suggested`。
- 新建的点版本号为 1。

#### Scenario: 人工新建
- **WHEN** 以 human 身份新建一个点，不指定状态
- **THEN** 点的状态为 `confirmed`，来源为 `human`，版本号为 1

#### Scenario: AI 新建
- **WHEN** 以 ai 身份新建一个点，并请求状态 `confirmed`
- **THEN** 点的状态仍为 `suggested`，来源为 `ai`

#### Scenario: 导入保存新建点
- **WHEN** 用户在完整简历导入中确认保存一个新点
- **THEN** 点的状态为 `draft`、来源为 `ai`、版本号为 1，历史记录的操作者为 `human`、动作为 `import`

#### Scenario: 导入保存不重复已有描述
- **WHEN** 目标项目下已存在归一后相同描述的点（包括已归档点），导入保存同一描述
- **THEN** 不新建点，返回跳过结果，已有点的内容、版本与状态不变

#### Scenario: 导入保存不改动现有点
- **WHEN** 用户确认保存完整简历导入的新点
- **THEN** 同一项目下其他已有项目与点的内容、来源、状态和版本保持不变

#### Scenario: 项目不存在或描述为空
- **WHEN** 新建点时项目 id 不存在，或者描述只有空白
- **THEN** 项目不存在时返回 404 `PROJECT_NOT_FOUND`；描述为空时返回 422；两种情况都不创建点

#### Scenario: 标签归一后保存
- **WHEN** 新建点时标签为 `["数据驱动", "数据分析", "区块链"]`，其中“数据驱动”是“数据分析”的别名，“区块链”未知
- **THEN** 点的标签为 `["数据分析"]`，“区块链”记入待归位清单；响应中的标签与保存的一致

### Requirement: 查询经历点
系统 SHALL 返回用户的经历点列表，并支持按项目、状态、标签过滤。未指定状态时，结果 MUST 不包含 `archived` 的点；指定 `status=archived` 时只返回已归档的点。标签过滤 MUST 先把查询的标签经过归一，再与点上保存的标签比较。

#### Scenario: 默认不含归档
- **WHEN** 用户有 2 个已确认的点和 1 个已归档的点，不带过滤条件查询
- **THEN** 返回 2 个点

#### Scenario: 按标签过滤
- **WHEN** 带 `tag=数据驱动` 查询，其中“数据驱动”是“数据分析”的别名
- **THEN** 只返回标签中包含“数据分析”的点

#### Scenario: 点不存在
- **WHEN** 查询、修改或删除一个不存在的点 id
- **THEN** 返回 404 `POINT_NOT_FOUND`

### Requirement: 人工优先的内容修改
系统 SHALL 允许修改点的描述、标签、量化结果和所属项目，规则如下：
- 人工可以修改任何非 `archived` 的点。被修改的点来源为 `ai` 时，来源改为 `ai_edited_by_human`。
- AI 只能修改来源为 `ai`、且状态不是 `locked` 或 `archived` 的点；其他情况 MUST 被拒绝，返回 HTTP 409 `POINT_PROTECTED`，点保持不变。
- 已归档的点不能修改，返回 409 `POINT_PROTECTED`，原因为 archived。
- 修改标签时，标签 MUST 先经过标签归一，并同步更新待归位清单（见 tag-vocabulary）。

#### Scenario: AI 修改人工来源的点
- **WHEN** 以 ai 身份修改一个来源为 `human` 的点
- **THEN** 返回 409 `POINT_PROTECTED`，details 中的原因为 human_source，点的内容和版本号不变

#### Scenario: AI 修改锁定的点
- **WHEN** 以 ai 身份修改一个来源为 `ai`、状态为 `locked` 的点
- **THEN** 返回 409 `POINT_PROTECTED`，details 中的原因为 locked

#### Scenario: 人工修改 AI 的点
- **WHEN** 以 human 身份修改一个来源为 `ai` 的点的描述
- **THEN** 修改成功，来源变为 `ai_edited_by_human`，版本号加 1

#### Scenario: 修改标签时归一
- **WHEN** 以 human 身份把点的标签改为 `["区块链", "Python"]`，“区块链”未知
- **THEN** 点的标签为 `["Python"]`，“区块链”记入待归位清单

### Requirement: 状态转换
系统 SHALL 只允许人工发起状态变更：
- confirm：从 draft 或 suggested 变为 confirmed；
- lock：从 draft、suggested 或 confirmed 变为 locked；
- unlock：从 locked 变为 confirmed；
- archive：从任何未归档的状态变为 archived，并记下原状态；
- restore：从 archived 恢复为归档前的状态。

起始状态不允许时，MUST 返回 409 `INVALID_STATUS_TRANSITION`。AI 发起时，MUST 返回 409 `POINT_PROTECTED`。

#### Scenario: 归档后恢复
- **WHEN** 人工归档一个 `locked` 的点，然后恢复它
- **THEN** 点恢复为 `locked`，描述和历史版本都保留

#### Scenario: 非法转换
- **WHEN** 对一个 `confirmed` 的点执行 unlock
- **THEN** 返回 409 `INVALID_STATUS_TRANSITION`，状态不变

#### Scenario: AI 归档
- **WHEN** 以 ai 身份对任何点执行 archive
- **THEN** 返回 409 `POINT_PROTECTED`

### Requirement: 版本与历史
点的每一次写入 SHALL 使版本号加 1，并把写入后的完整内容作为一条历史记录保存。写入包括新建、修改内容、状态变更和回滚。写请求带上 `expected_version` 且与当前版本号不一致时，MUST 返回 409 `VERSION_CONFLICT`，不写入。

#### Scenario: 查看历史
- **WHEN** 一个点被新建后修改了 2 次，查询它的历史
- **THEN** 返回版本 1、2、3 三条记录，每条都有当时的完整内容、操作者和时间

#### Scenario: 没有改动的修改不算写入
- **WHEN** 对一个 AI 来源的点提交空的修改请求，或所有字段都为 null
- **THEN** 返回当前点，版本号、来源和历史都不变

#### Scenario: 版本冲突
- **WHEN** 点的当前版本是 3，以 `expected_version=2` 提交修改
- **THEN** 返回 409 `VERSION_CONFLICT`，点保持版本 3

### Requirement: 回滚
系统 SHALL 允许人工把非归档的点回滚到任一历史版本：
- 描述、量化结果、所属项目恢复为该版本的值；标签恢复为该版本的值，并 MUST 经过标签归一（历史版本中不在词表内的标签进入待归位清单，不直接恢复到点上）；
- 状态保持当前值；
- 版本号继续加 1，原有历史不删除；
- 来源按人工修改的规则处理（当前为 `ai` 时改为 `ai_edited_by_human`），不恢复为历史版本的来源。

AI 发起回滚时 MUST 被拒绝。目标版本不存在时返回 404。

#### Scenario: 回滚到旧版本
- **WHEN** 点处于版本 3，人工回滚到版本 1
- **THEN** 内容等于版本 1 的内容（标签经归一），版本号为 4，历史中仍有版本 1–3

#### Scenario: 回滚后仍受保护
- **WHEN** 一个 AI 写的点经人工修改后，来源变为 `ai_edited_by_human`，人工再把它回滚到 AI 写的版本 1
- **THEN** 来源仍为 `ai_edited_by_human`，之后 AI 修改它时返回 409 `POINT_PROTECTED`

#### Scenario: 历史标签不在词表内
- **WHEN** 历史版本 1 的标签为 `["区块链"]`，人工回滚到版本 1
- **THEN** 点的标签为空，“区块链”进入待归位清单

### Requirement: 删除仅限人工
系统 SHALL 允许人工删除点；删除时连同该点的历史一起删除。AI 发起删除时 MUST 返回 409 `POINT_PROTECTED`，点保持不变。

#### Scenario: AI 删除
- **WHEN** 以 ai 身份删除一个点
- **THEN** 返回 409 `POINT_PROTECTED`，点仍可查询到

#### Scenario: 人工删除
- **WHEN** 以 human 身份删除一个点
- **THEN** 返回成功，之后查询该点和它的历史都返回 404

### Requirement: 持久化
项目、点和历史 SHALL 持久化在 PostgreSQL 的 `point_libraries` 表中，后端重启后仍然存在。写入 MUST 以单次原子写入或事务完成：写入中断或失败不会留下部分数据，原有点库文档保持不变。点库写入 MUST NOT 修改用户现有的 `user_profiles` 行。

#### Scenario: 重新加载
- **WHEN** 写入点后，关闭并重新建立数据库连接后从数据库重新读取
- **THEN** 项目、点和历史与写入时相同

#### Scenario: 写入失败保留旧点库
- **WHEN** 已有点库后执行失败的保存（如写入非 JSON 值或注入数据库错误）
- **THEN** 保存失败，数据库中该用户的点库文档与写入前完全相等

