# experience-point-library Specification

## Purpose

经历点库保存用户的项目和原子经历点。经历点的编辑由人工和 AI 共同参与，系统按状态、来源和版本规则约束这种共同编辑，保证人工修改不被 AI 覆盖、每次修改都能回滚。点库是后续按 JD 选点和拼接简历的数据基础。

## Requirements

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
- 新建的点版本号为 1。

#### Scenario: 人工新建
- **WHEN** 以 human 身份新建一个点，不指定状态
- **THEN** 点的状态为 `confirmed`，来源为 `human`，版本号为 1

#### Scenario: AI 新建
- **WHEN** 以 ai 身份新建一个点，并请求状态 `confirmed`
- **THEN** 点的状态仍为 `suggested`，来源为 `ai`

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
项目、点和历史 SHALL 持久化在后端数据目录中，后端重启后仍然存在。写入 MUST 是原子的：写入中断不会留下损坏的点库文件。点库 MUST NOT 修改用户现有的档案数据文件。

#### Scenario: 重新加载
- **WHEN** 写入点后，按重启后的方式从数据目录重新读取
- **THEN** 项目、点和历史与写入时相同

### Requirement: 从旧经历迁移
系统 SHALL 提供迁移操作，把用户档案里的旧经历复制到点库，不调用 LLM。规则如下：
- 每条尚未迁移的旧经历生成一个项目，名称依次取公司、角色，都为空时取“未命名项目”；组织、角色、时间照搬；类型照搬，不是 internship、work、project、campus、research、other 之一（含为空）时记为 other。
- 来源按优先级取一个：raw_input 拆出至少一行时只用 raw_input；否则用 STAR 的 action 和 result；都没有时用 description。STAR 摘要是原始输入的压缩复述，两者都用会产生近似重复的点。
- 按行拆分时，先去掉行首的列表序号，再丢弃空行、以冒号结尾的小标题行，以及与公司、角色或项目名互相包含的 raw_input 首行。
- 剩下的行在同一经历内按去掉空白后的文本去重，每行生成一个点。点的标签合并旧经历的 tags 和 STAR 中的 tags，并经过标签归一（词表外的标签记入待归位清单）；状态为 `confirmed`，来源为 `human`，版本号为 1。
- 迁移 MUST 只读旧数据；重复执行时 MUST NOT 为已迁移的经历再次生成项目或点。
- 迁移的响应包含新建的项目数和点数。

#### Scenario: 首次迁移
- **WHEN** 用户有一条旧经历：公司为“某科技”；raw_input 为“某科技\n主要工作：\n1. 清洗用户数据\n2. 优化召回模型”；star.result 为“召回率提升15%”
- **THEN** 生成 1 个项目和 2 个点：“清洗用户数据”“优化召回模型”，状态都为 `confirmed`；STAR 的“召回率提升15%”不再单独成点

#### Scenario: 没有原始输入时用 STAR
- **WHEN** 旧经历的 raw_input 为空，star.action 为“搭建数据看板”，star.result 为“周报耗时减少一半”
- **THEN** 生成 2 个点：“搭建数据看板”“周报耗时减少一半”

#### Scenario: 重复迁移
- **WHEN** 对同一用户再执行一次迁移
- **THEN** 新建项目数和点数都为 0，点库内容不变

#### Scenario: 旧数据不变
- **WHEN** 迁移前后比较该用户的档案数据文件，以及 `GET /api/profile/{user_id}` 的响应
- **THEN** 文件逐字节相同，响应相同

#### Scenario: 先读档案再迁移
- **WHEN** 先请求 `GET /api/profile/{user_id}`，再执行迁移
- **THEN** 结果与直接迁移相同，不返回 500

#### Scenario: 没有档案的用户
- **WHEN** 对一个没有档案的合法用户 id 执行迁移
- **THEN** 返回 200，新建项目数和点数都为 0

#### Scenario: 迁移照搬新增的类型
- **WHEN** 两条旧经历的类型分别为 `work` 和 `research`，执行迁移
- **THEN** 生成的两个项目类型分别为 `work` 和 `research`
