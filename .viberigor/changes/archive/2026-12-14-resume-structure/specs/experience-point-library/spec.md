# Spec Delta

## MODIFIED Requirements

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

### Requirement: 从旧经历迁移
系统 SHALL 提供迁移操作，把用户档案里的旧经历复制到点库，不调用 LLM。规则如下：
- 每条尚未迁移的旧经历生成一个项目，名称依次取公司、角色，都为空时取“未命名项目”；组织、角色、时间照搬；类型照搬，不是 internship、work、project、campus、research、other 之一（含为空）时记为 other。
- 来源按优先级取一个：raw_input 拆出至少一行时只用 raw_input；否则用 STAR 的 action 和 result；都没有时用 description。STAR 摘要是原始输入的压缩复述，两者都用会产生近似重复的点。
- 按行拆分时，先去掉行首的列表序号，再丢弃空行、以冒号结尾的小标题行，以及与公司、角色或项目名互相包含的 raw_input 首行。
- 剩下的行在同一经历内按去掉空白后的文本去重，每行生成一个点。点的标签合并旧经历的 tags 和 STAR 中的 tags；状态为 `confirmed`，来源为 `human`，版本号为 1。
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
