# resume-selection Specification

## Purpose
按 JD 对用户点库里的经历做两层选择：先选出该放哪几段经历，再选出每段经历里该放哪几条描述，并给出命中理由和 JD 里没被覆盖的要求，供前端展示和用户调整。

## Requirements
### Requirement: 选择接口与请求校验
`POST /api/resume-selection/{user_id}` 需要有效登录会话（见 `api-access-control`），路径 `user_id` 与会话身份不一致时返回 403 `ACCESS_DENIED`。SHALL 接收 `{"jd_text": 文本, "scenario": 场景键或 null}`。请求体不允许出现其他字段。`jd_text` 去掉首尾空白后 MUST 非空且不超过 10000 个字符，否则返回 422，并且不调用 LLM。`scenario` 只能是 `internship`、`campus_recruit`、`social_recruit` 或 null，其他值返回 422。场景的决定和对应错误码与简历结构接口相同：请求里的场景优先，其次是档案的默认场景。

#### Scenario: 空白 JD
- **WHEN** `jd_text` 为 "   "
- **THEN** 返回 422，不调用 LLM

#### Scenario: JD 过长
- **WHEN** `jd_text` 有 10001 个字符
- **THEN** 返回 422，不调用 LLM

#### Scenario: 多余字段
- **WHEN** 请求体里带有 `jd_text` 和 `scenario` 之外的字段
- **THEN** 返回 422

#### Scenario: 场景取值非法
- **WHEN** `scenario` 为 `gov`
- **THEN** 返回 422，不调用 LLM

#### Scenario: 没有场景
- **WHEN** 请求没带 `scenario`，档案也没有默认场景
- **THEN** 返回 400 `SCENARIO_REQUIRED`，不调用 LLM

#### Scenario: 用默认场景
- **WHEN** 请求没带 `scenario`，档案的默认场景是 `campus_recruit`
- **THEN** 按 `campus_recruit` 选择，响应里 `scenario_source` 为 `default`

#### Scenario: 身份不一致
- **WHEN** 路径里的用户 id 与会话身份不一致
- **THEN** 返回 403 `ACCESS_DENIED`，不调用 LLM

### Requirement: 候选范围与前置校验
选择的候选 SHALL 只来自简历结构接口为该场景整理出的经历模块：点的状态为 confirmed 或 locked，所属项目的类型在该场景的模板里有对应的经历模块；suggested、archived 的点和没有可用点的项目不是候选。没有任何候选时 MUST 返回 400 `NO_CANDIDATE_POINTS`，并且不调用 LLM。候选点总数为 1 到 4 个时，响应的 `hints` MUST 包含 `LOW_POINT_COVERAGE`。

#### Scenario: 点库为空
- **WHEN** 用户没有任何项目
- **THEN** 返回 400 `NO_CANDIDATE_POINTS`，不调用 LLM

#### Scenario: 点都在被隐藏的类型里
- **WHEN** 用户的已确认点都属于 `campus` 项目，请求的场景是 `social_recruit`
- **THEN** 返回 400 `NO_CANDIDATE_POINTS`，不调用 LLM，错误信息里带有场景

#### Scenario: 未确认的点不是候选
- **WHEN** 一个项目下有 1 个 suggested 的点、1 个 archived 的点和 1 个 confirmed 的点
- **THEN** 交给 LLM 的候选里只有那个 confirmed 的点

#### Scenario: 候选很少
- **WHEN** 候选点一共 3 个
- **THEN** 返回 200，`hints` 包含 `LOW_POINT_COVERAGE`

#### Scenario: 候选充足
- **WHEN** 候选点一共 5 个
- **THEN** `hints` 不包含 `LOW_POINT_COVERAGE`

### Requirement: 提取 JD 要求
系统 SHALL 先用一次 LLM 调用从 JD 提取关键要求，再做两层选择。后端 MUST 清洗提取结果：去掉首尾空白和空条目，按去空白后全等去重，每条最多保留 200 个字符，最多保留 12 条，并依次编号 `R1`、`R2`……。超过 12 条被截掉时，`warnings` 里加 `REQUIREMENTS_TRUNCATED`。清洗后没有任何要求时，按 LLM 失败处理。响应里的 `jd_requirements` 列出这些要求。

#### Scenario: 清洗与编号
- **WHEN** LLM 返回 ["  数据分析 ", "数据分析", "", "沟通协作"]
- **THEN** `jd_requirements` 为 R1 数据分析、R2 沟通协作

#### Scenario: 要求过多
- **WHEN** LLM 返回 15 条不同的要求
- **THEN** 只保留前 12 条，`warnings` 包含 `REQUIREMENTS_TRUNCATED`

#### Scenario: 单条过长
- **WHEN** 一条要求有 300 个字符
- **THEN** 该条被截断为 200 个字符

#### Scenario: 没有要求
- **WHEN** LLM 返回的要求全是空条目
- **THEN** 返回 502 `LLM_FAILED`

### Requirement: 第一层选经历
系统 SHALL 用一次 LLM 调用，在候选项目里选出与 JD 要求相关的项目，每个入选项目必须带命中理由。LLM 只看到项目别名，不看到真实 id；后端 MUST 只接受候选里的别名，不存在的别名丢弃并告警 `UNKNOWN_PROJECT`，重复的别名保留第一次并告警 `DUPLICATE_PROJECT`，缺少理由或理由为空、不是字符串的项丢弃并告警 `MALFORMED_ITEM`。每个模块里，入选项目的顺序 MUST 沿用时间倒序，不采用 LLM 返回的顺序。

#### Scenario: 选出相关项目
- **WHEN** 候选有 3 个项目，LLM 选了 p1 和 p3，并各给了理由
- **THEN** 只有这两个项目进入第二层，响应里它们各带自己的理由

#### Scenario: 不存在的项目
- **WHEN** LLM 返回别名 p9，候选里没有 p9
- **THEN** 该项被丢弃，`warnings` 包含 `UNKNOWN_PROJECT`，其余照常

#### Scenario: 重复的项目
- **WHEN** LLM 两次返回 p1
- **THEN** 保留第一次，`warnings` 包含 `DUPLICATE_PROJECT`

#### Scenario: 缺少理由
- **WHEN** LLM 选了 p2，但理由为空
- **THEN** p2 被丢弃，`warnings` 包含 `MALFORMED_ITEM`

#### Scenario: 顺序沿用时间倒序
- **WHEN** 同一模块里 p1 的时间早于 p2，LLM 返回的顺序是 p1、p2
- **THEN** 响应里 p2 在前，p1 在后

#### Scenario: 没有相关经历
- **WHEN** LLM 在第一层没有选出任何项目，或选出的项目全被丢弃
- **THEN** 不发起第二层的 LLM 调用，返回 200，`modules` 为空，`uncovered_requirements` 是全部要求，`hints` 包含 `NOTHING_SELECTED`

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

### Requirement: 未覆盖的 JD 要求
`uncovered_requirements` SHALL 由后端计算：`jd_requirements` 里没有被任何最终保留的点引用的要求，保持原来的顺序。系统不依据 LLM 自己声明的覆盖情况。所有要求都被覆盖时 MUST 为空列表。

#### Scenario: 部分覆盖
- **WHEN** 要求有 R1、R2、R3，最终保留的点只引用了 R1 和 R3
- **THEN** `uncovered_requirements` 只有 R2

#### Scenario: 被丢弃的点不算覆盖
- **WHEN** 引用了 R2 的点因为别名不存在被丢弃
- **THEN** R2 仍在 `uncovered_requirements` 里

#### Scenario: 全部覆盖
- **WHEN** 每条要求都被至少一个保留的点引用
- **THEN** `uncovered_requirements` 为空列表

### Requirement: LLM 失败的处理
LLM 未配置（所选 provider 需要密钥但未配置）、调用失败、超时或整个响应结构不合规时，接口 MUST 返回错误，不返回部分结果，也不降级成规则选点。未配置可用 LLM 返回 503 `LLM_NOT_CONFIGURED`；本地免 Key provider 配置后正常调用，不因没有 `FLUXCV_API_KEY` 返回 503；其余失败返回 502 `LLM_FAILED`。普通账号余额小于 1（或多次内部调用中途余额不足）时 MUST 返回 402 `INSUFFICIENT_CREDITS`，`details` 含当前余额与 `required: 1`，不返回部分结果，且已成功的内部调用不退款。每次 LLM 调用的总时间不超过 45 秒，最多 2 次尝试。错误的 `details` MUST 只含失败类别（`timeout`、`upstream_error`、`invalid_output`）或余额不足详情，不含上游的原始错误文本。响应里列表中的单个坏项不算整体失败，按各自的规则丢弃并告警。

#### Scenario: 没有配置 Key
- **WHEN** 当前 provider 需要密钥且 `FLUXCV_API_KEY` 为空，请求其他方面都合法
- **THEN** 返回 503 `LLM_NOT_CONFIGURED`

#### Scenario: 本地模型免密钥可调用
- **WHEN** 当前 provider 为本地免密钥服务（如 `ollama`）且 `FLUXCV_API_KEY` 为空，请求其他方面都合法
- **THEN** 正常调用 LLM 并返回选择结果，不返回 503 `LLM_NOT_CONFIGURED`

#### Scenario: 调用失败
- **WHEN** 第二层的 LLM 调用抛出异常
- **THEN** 返回 502 `LLM_FAILED`，不返回第一层已选出的结果

#### Scenario: 超时
- **WHEN** 一次 LLM 调用超过 45 秒
- **THEN** 返回 502 `LLM_FAILED`，`details` 为 `{"reason": "timeout"}`

#### Scenario: 不泄露上游错误
- **WHEN** 上游抛出的错误文本里带有地址和密钥片段
- **THEN** 响应里没有这些文本，只有失败类别

#### Scenario: 结构不合规
- **WHEN** LLM 返回的内容不是合法的对象
- **THEN** 返回 502 `LLM_FAILED`，`details` 为 `{"reason": "invalid_output"}`

#### Scenario: 单个坏项
- **WHEN** LLM 返回的点列表里有一项是字符串而不是对象
- **THEN** 这一项被丢弃并告警 `MALFORMED_ITEM`，请求仍返回 200

#### Scenario: 余额不足返回 402
- **GIVEN** 普通账号余额小于 1
- **WHEN** 调用 `POST /api/resume-selection/{user_id}` 且请求其他方面合法
- **THEN** 返回 402 `INSUFFICIENT_CREDITS`（`details` 含 `balance` 与 `required: 1`），不发起上游请求，不返回部分选点结果，不写用量事件或 `usage` 流水

#### Scenario: 多次内部调用中途余额不足
- **GIVEN** 普通账号初始余额为 1，选点请求的第一次成功调用扣费后余额变为 0
- **WHEN** 第二次内部 LLM 调用执行准入
- **THEN** 返回 402 `INSUFFICIENT_CREDITS`，不返回部分结果，不退还第一次已扣积分

### Requirement: 选择只读
选择接口 MUST NOT 写入档案、点库、简历快照或点库备份等业务数据，也 MUST NOT 保存选择结果；`llm_usage_events` 的用量记录与成功计费产生的积分余额变化、`usage` 积分流水除外（见 `credits-billing`）。调用前后，该用户的档案、点库与简历快照数据 MUST 完全相同。

#### Scenario: 调用不改业务数据
- **WHEN** 对一个用户调用选择接口，成功一次，再让 LLM 失败一次
- **THEN** 每次调用前后，`user_profiles`、`point_libraries`、`resume_snapshots` 与 `point_library_backups` 的行内容与行摘要都不变