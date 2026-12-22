# Spec Delta

## REMOVED Requirements

### Requirement: 从旧经历迁移
系统 SHALL 提供迁移操作，把用户档案里的旧经历复制到点库，不调用 LLM。规则如下：
- 每条尚未迁移的旧经历生成一个项目，名称依次取公司、角色，都为空时取“未命名项目”；组织、角色、时间照搬；类型照搬，不是 internship、work、project、campus、research、other 之一（含为空）时记为 other。
- 来源按优先级取一个：raw_input 拆出至少一行时只用 raw_input；否则用 STAR 的 action 和 result；都没有时用 description。STAR 摘要是原始输入的压缩复述，两者都用会产生近似重复的点。
- 按行拆分时，先去掉行首的列表序号，再丢弃空行、以冒号结尾的小标题行，以及与公司、角色或项目名互相包含的 raw_input 首行。
- 剩下的行在同一经历内按去掉空白后的文本去重，每行生成一个点。点的标签合并旧经历的 tags 和 STAR 中的 tags，并经过标签归一（词表外的标签记入待归位清单）；状态为 `confirmed`，来源为 `human`，版本号为 1。
- 迁移 MUST 只读旧数据；重复执行时 MUST NOT 为已迁移的经历再次生成项目或点。
- 迁移的响应包含新建的项目数和点数。

（该需求整体移除：旧经历链路已删除，点库不再提供从旧经历复制的迁移能力；已删端点的 404 约束见 `legacy-cleanup`。）
