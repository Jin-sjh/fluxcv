# Spec Delta

## MODIFIED Requirements

### Requirement: 第二层选描述
系统 SHALL 用一次 LLM 调用，在入选项目的候选点里选出相关的点，按相关性从高到低排序，每个点必须带命中理由和它对应的要求编号。点的别名在所有入选项目里全局唯一。入选点的候选表达（默认表达在前、按创建时间排序，每点最多 5 条）随点一并提供，LLM 为每个入选点输出所选表达的别名（宽松输出，可缺失）；后端校验：别名合法（属于该点）则采用，别名缺失或不属于该点则回退该点默认表达，其中不属于该点的情形 MUST 记 `UNKNOWN_EXPRESSION` 告警（告警文本限长）。后端 MUST 丢弃并告警：不存在的点别名（`UNKNOWN_POINT`）、属于别的项目的点（`POINT_NOT_IN_PROJECT`）、重复出现的点保留第一次（`DUPLICATE_POINT`）、不是第一层入选项目的项目组（`UNKNOWN_PROJECT`）、同一项目的重复分组保留第一组（`DUPLICATE_PROJECT`）、缺少理由的点（`MALFORMED_ITEM`）。要求编号去掉首尾空白后必须与某个 `R` 编号完全相等（大小写不同的变体不算），不在清单里的编号被丢弃并告警 `UNKNOWN_REQUIREMENT`，点本身保留。入选项目最后没有点时，该项目不出现，并告警 `PROJECT_WITHOUT_POINTS`。

#### Scenario: 按相关性排序
- **WHEN** LLM 在项目 p1 下依次返回 q3、q1
- **THEN** 响应里该项目的点依次是 q3 对应的点、q1 对应的点

#### Scenario: 不存在的点
- **WHEN** LLM 返回别名 q99
- **THEN** 该点被丢弃，`warnings` 包含 `UNKNOWN_POINT`

#### Scenario: 点属于别的项目
- **WHEN** LLM 把属于项目 p2 的 q5 放进了 p1 的分组
- **THEN** q5 被丢弃，`warnings` 包含 `POINT_NOT_IN_PROJECT`

#### Scenario: 重复的点
- **WHEN** LLM 在不同位置两次返回 q1
- **THEN** 保留第一次，`warnings` 包含 `DUPLICATE_POINT`

#### Scenario: 没入选的项目
- **WHEN** 第二层的返回里有一个第一层没有选中的项目 p4
- **THEN** 该项目的整组被丢弃，`warnings` 包含 `UNKNOWN_PROJECT`

#### Scenario: 重复的项目分组
- **WHEN** 第二层对 p1 返回了两个分组
- **THEN** 保留第一组，`warnings` 包含 `DUPLICATE_PROJECT`

#### Scenario: 缺少理由的点
- **WHEN** LLM 返回的点没有理由
- **THEN** 该点被丢弃，`warnings` 包含 `MALFORMED_ITEM`

#### Scenario: 要求编号不合法
- **WHEN** 一个点的要求编号是 ["R1", "r2", "R9"]，而清单只有 R1、R2、R3
- **THEN** 该点只保留 R1，`r2` 和 `R9` 被丢弃，`warnings` 包含 `UNKNOWN_REQUIREMENT`

#### Scenario: 项目没有点
- **WHEN** 第一层选了 p1 和 p2，第二层只给了 p1 的点
- **THEN** 响应里没有 p2，`warnings` 包含 `PROJECT_WITHOUT_POINTS`

#### Scenario: 选中非默认表达
- **WHEN** 点 q1 有默认表达 e0 和带方向「大模型·LLM」的表达 e1，LLM 对 q1 返回表达别名 e1
- **THEN** 该点采用的表达为 e1（其内容取自点库），点本身保留

#### Scenario: 表达别名缺失回退默认
- **WHEN** LLM 对某入选点返回了理由但没有表达别名
- **THEN** 该点采用其默认表达，`warnings` 不含 `UNKNOWN_EXPRESSION`

#### Scenario: 表达别名不属于该点
- **WHEN** LLM 对点 q1 返回了属于点 q2 的表达别名
- **THEN** q1 采用其默认表达，`warnings` 包含 `UNKNOWN_EXPRESSION`，告警文本被限长

### Requirement: 响应内容
响应 SHALL 包含 `user_id`、`scenario`、`scenario_source`、`jd_requirements`、`modules`、`uncovered_requirements`、`hints` 和 `warnings`。`modules` 只含经历模块，按模板的模块顺序排列，没有入选项目的模块不出现；每个入选项目带它在点库里的名称、组织、角色、时间和类型、理由，以及入选的点（点库里的 id，以及所选表达的表达 id、描述、标签、量化结果与方向，加理由和对应的要求编号；该点其余表达作为 `alternatives` 附出，带各自的 id、描述、标签、量化结果、方向与默认标记，供界面切换）。响应里的项目和点的内容 MUST 取自点库，不取自 LLM 的输出。命中理由 MUST 截断到 300 个字符。`hints` 和 `warnings` 里是机器可读的码和说明。

#### Scenario: 内容取自点库
- **WHEN** LLM 在理由里写了一段与点库不同的描述
- **THEN** 响应里点的描述仍是点库里的原文，LLM 的文字只出现在 `reason` 里

#### Scenario: 空模块不出现
- **WHEN** 实习模块有入选项目，项目经历模块没有
- **THEN** `modules` 里只有实习经历模块

#### Scenario: 理由过长
- **WHEN** LLM 返回的一条理由有 500 个字符
- **THEN** 响应里的这条理由是 300 个字符

#### Scenario: 非经历模块不返回
- **WHEN** 请求成功
- **THEN** `modules` 里没有基本信息、教育、技能等非经历模块

#### Scenario: 附所选表达与其他表达
- **WHEN** 入选点 q1 含默认表达 e0 与两条带方向的表达 e1、e2，第二层选中了 e1
- **THEN** 响应中 q1 的描述等字段取自 e1 并带其表达 id 与方向，`alternatives` 含 e0、e2 的 id 与方向，全部取自点库
