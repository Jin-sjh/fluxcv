# Spec Delta

## MODIFIED Requirements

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
