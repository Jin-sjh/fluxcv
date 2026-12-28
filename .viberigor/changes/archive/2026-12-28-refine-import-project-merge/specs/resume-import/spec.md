# Spec Delta

## MODIFIED Requirements

### Requirement: 去重标注与逐项选择
抽取响应 SHALL 由服务端确定性算法标注每个候选项目与候选点的重复情况：项目名称归一后相同，或组织、角色、时间（至少组织非空）归一后全等，标为 `existing`；项目名称归一后相似度 ≥0.75，或较短名称至少 4 个归一字符且被另一名称包含（`name_contains`），或两名称归一后共同前缀至少 4 个字符（`name_prefix`），或组织与时间非空且归一后全等而角色不同（`same_org_time`），标为 `possible_duplicate`；返回最多 3 个候选及原因，排序为 `existing` 优先、其次按加权匹配分（名称相似度，名称包含加 0.5、名称前缀加 0.25、组织时间相同加 0.6）降序。点按目标项目内已有描述（含归档点）归一后相同或相似度 ≥0.85 分别标为 `existing`/`possible_duplicate`，本次导入内重复描述同样标注。每个项目可选「跳过 / 并入已有项目 / 新建」，每个点可选「跳过 / 导入」；命中重复时默认「跳过」，未命中默认「新建」或「导入」；系统 MUST NOT 自动合并或覆盖已有数据。项目决策为「并入已有项目」时，界面 SHALL 展示可搜索的目标项目选择器：顶部列出推荐匹配及原因，下面始终列出点库全部项目（推荐项目不重复出现）并可手动选择任一项；无推荐候选时显示提示并仍列出全部项目；选项 SHALL 显示类型、组织、角色、时间与已有经历点数量，并支持按名称、组织、角色、时间、类型或经历点描述搜索；选择后显示将并入的目标项目、已有经历点数量与抽取项目元信息对照；MUST NOT 出现仅有空列表的下拉。

#### Scenario: 同名或同组织角色时间标为已存在
- **WHEN** 候选项目名称归一后与现有项目相同，或组织、角色、时间全部相同且组织非空
- **THEN** `match.kind` 为 `existing`，`reasons` 含 `same_name` 或 `same_org_role_time`，`candidates` 含对应 `project_id`

#### Scenario: 名称相近标为可能重复
- **WHEN** 候选名称与现有项目相似度 ≥0.75 且非相同
- **THEN** `match.kind` 为 `possible_duplicate`，`reasons` 含 `similar_name`，候选按加权匹配分降序最多 3 个

#### Scenario: 版本化名称包含或前缀标为可能重复
- **WHEN** 候选名称与现有项目在归一后构成包含关系且较短名称至少 4 个字符，或共同前缀至少 4 个字符且非相同
- **THEN** `match.kind` 为 `possible_duplicate`，对应候选 `reasons` 含 `name_contains` 或 `name_prefix`

#### Scenario: 同组织同时间不同角色标为可能重复
- **WHEN** 候选与现有项目组织、时间均非空且归一后全等，但角色不同
- **THEN** 该候选标为 `possible_duplicate`，`reasons` 含 `same_org_time` 且不含 `same_org_role_time`；时间为空时该规则不命中

#### Scenario: 候选排序与截断
- **WHEN** 一个候选同时命中多个现有项目
- **THEN** `existing` 候选排在 `possible_duplicate` 前，同类按加权匹配分降序，最多返回 3 个

#### Scenario: 点重复标注
- **WHEN** 目标项目内已有归一后相同的描述（含归档）或相似度 ≥0.85 的描述
- **THEN** 分别标为 `existing`/`possible_duplicate` 并附 `existing_point_id`；本次导入内重复描述同样标注

#### Scenario: 默认不自动合并覆盖
- **WHEN** 预览加载含命中项
- **THEN** 命中项目或点默认选择「跳过」，未命中默认「新建」或「导入」，确认保存前点库不变

#### Scenario: 并入时始终可搜索选择全部点库项目
- **WHEN** 用户将任一项目决策切为「并入已有项目」，无论后端是否给出推荐候选
- **THEN** 打开目标项目选择器显示推荐匹配（如有，含中文原因）与全部项目分组或空库提示，不出现仅空列表；可搜索并选中点库任一项目，选中后显示并入对照摘要

#### Scenario: 选择器关闭不连带关闭外层弹窗
- **WHEN** 目标项目选择器展开时按 Esc
- **THEN** 只关闭选择器并将焦点还给触发按钮，外层「工作区功能」弹窗保持打开且导入内容不丢失
