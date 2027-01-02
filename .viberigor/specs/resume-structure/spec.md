# resume-structure Specification

## Purpose
简历结构能力提供实习、校招、社招三种场景模板，并按所选场景把用户档案和点库组装成有序的简历模块，供选择和渲染使用。它只读数据，不调用 LLM，也不保存结果。

## Requirements

### Requirement: 列出场景模板
`GET /api/scenarios` SHALL 返回三个场景模板，场景键分别为 `internship`、`campus_recruit`、`social_recruit`。每个模板包含：名称、模块顺序（每项有模块键和标题）、6 种项目类型（internship、work、project、campus、research、other）各自归入的经历模块（归入 null 表示不显示）、教育模块是否带出主修课程和排名，以及经历模块的选择建议（经历段数、每段描述条数、侧重点）。

#### Scenario: 三种场景
- **WHEN** 调用 `GET /api/scenarios`
- **THEN** 返回 3 个模板，场景键为 `internship`、`campus_recruit`、`social_recruit`，每个模板的类型映射都包含全部 6 种项目类型

#### Scenario: 社招合并实习、隐藏校园
- **WHEN** 查看 `social_recruit` 模板
- **THEN** `internship` 和 `work` 都归入 `work_experience`，`campus` 归入 null，`other` 归入排在最后的 `other_experience`，教育模块不带主修课程和排名

### Requirement: 模板配置必须完整
场景模板来自仓库内的配置。服务启动时 MUST 校验配置，校验不通过时启动失败，不能带着无效模板运行。校验内容：6 种项目类型都有映射；映射到的经历模块都出现在模块顺序里；模块键都属于固定集合（basic_info、job_intention、self_evaluation、education、internship_experience、work_experience、project_experience、campus_experience、research_experience、other_experience、skills、certificates、honors）；模块顺序里没有重复的键；三个场景都要有；模板里不能有未知字段（拼错的字段名会报错，而不是被忽略）。

#### Scenario: 缺少类型映射
- **WHEN** 某个模板的类型映射缺少 `research`，加载模板配置
- **THEN** 加载失败并报出缺少的类型

#### Scenario: 映射到未排序的模块
- **WHEN** 某个模板把 `campus` 映射到 `campus_experience`，但模块顺序里没有 `campus_experience`
- **THEN** 加载失败

### Requirement: 按场景组装简历模块
`GET /api/resume-structure/{user_id}?scenario=<场景键>` SHALL 返回 `{user_id, scenario, scenario_source, modules, hints}`。`modules` 按所选模板的模块顺序排列，每项为 `{key, title, content}`。没有内容的模块 MUST NOT 出现：基本信息的姓名、电话、邮箱都为空；求职意向的岗位和城市都为空；自我评价去掉空白后为空；教育、技能、证书、荣誉的列表为空；经历模块没有任何可展示的项目。教育条目只在模板要求时带出主修课程和排名。

#### Scenario: 空模块不出现
- **WHEN** 用户档案有姓名和教育，没有自我评价、证书和荣誉，按 `campus_recruit` 请求简历结构
- **THEN** 返回的模块里有 `basic_info` 和 `education`，没有 `self_evaluation`、`certificates`、`honors`，且模块的先后顺序与模板一致

#### Scenario: 社招的教育不带课程
- **WHEN** 教育条目填了主修课程和排名，按 `social_recruit` 请求
- **THEN** 教育模块的条目里不出现主修课程和排名；按 `campus_recruit` 请求时出现

#### Scenario: 社招的职业概述
- **WHEN** 用户填了自我评价，按 `social_recruit` 请求
- **THEN** `self_evaluation` 模块排在第 3 位，标题为“职业概述”

### Requirement: 经历模块的内容
经历模块 SHALL 只取点库数据。每个项目按所选模板的类型映射归入一个经历模块；归入 null 的项目不出现。每个项目下只列出状态为 `confirmed` 或 `locked` 的点，顺序与点库中相同；没有这样的点的项目 MUST NOT 出现。模块内容为 `[{project, points}]`。每个点的描述、标签与量化结果取自该点的**默认表达**（点级镜像字段），非默认表达 MUST NOT 出现在经历模块内容里。

#### Scenario: 社招里的实习
- **WHEN** 用户有一个 internship 类型、带已确认点的项目，按 `social_recruit` 请求
- **THEN** 该项目出现在 `work_experience` 模块里，标题为“工作经历”

#### Scenario: 状态过滤
- **WHEN** 一个项目下有 confirmed、locked、draft、suggested、archived 各一个点
- **THEN** 该项目下只列出 confirmed 和 locked 两个点

#### Scenario: 没有可用点的项目
- **WHEN** 一个项目下只有 draft 和 suggested 的点
- **THEN** 该项目不出现；如果模块里因此没有项目，该模块也不出现

#### Scenario: 社招不显示校园经历
- **WHEN** 用户有一个 campus 类型、带已确认点的项目，按 `social_recruit` 请求
- **THEN** 该项目不出现在任何模块里

#### Scenario: 多表达点展示默认表达
- **GIVEN** 某 confirmed 点含默认表达 e0 与一条带方向的非默认表达 e1
- **WHEN** 请求经历模块
- **THEN** 该点的描述、标签与量化结果取自 e0，e1 的内容与方向不出现在模块内容里

### Requirement: 经历按时间倒序
同一经历模块里的项目 SHALL 按时间倒序排列。从项目的时间文本中依次识别时间点，可识别的写法为 `YYYY.M(M)`、`YYYY/M(M)`、`YYYY年M(M)月` 和单独的 `YYYY`；第一个时间点是开始，最后一个是结束；文本含“至今”“现在”“目前”，或区间分隔符（`-`、`~` 等）后紧跟“今”时，结束视为最晚（“今日头条”这类名称里的“今”不算）；只有一个时间点时，结束等于开始；只有年份的时间点视为该年 0 月。排序依次按结束时间降序、开始时间降序；识别不出时间的项目排在最后，彼此保持点库中的顺序。

#### Scenario: 至今排最前
- **WHEN** 同一模块里有三个项目，时间分别为“2022.09-2023.06”“2023.06-至今”“2023.6-2023.9”
- **THEN** 顺序为“2023.06-至今”“2023.6-2023.9”“2022.09-2023.06”

#### Scenario: 时间无法识别
- **WHEN** 一个项目的时间为“大二暑假”，另一个为“2021.07-2021.09”
- **THEN** “2021.07-2021.09”在前，“大二暑假”在最后

#### Scenario: 只有年份
- **WHEN** 两个项目的时间分别为“2023”和“2023.03-2023.05”
- **THEN** “2023.03-2023.05”在前

### Requirement: 场景的选择与错误
接口需要有效登录会话（见 `api-access-control`）。请求带了 `scenario` 时 SHALL 使用它，`scenario_source` 为 `request`；没带时使用档案的默认场景，`scenario_source` 为 `default`。两者都没有时 MUST 返回 HTTP 400，错误码为 `SCENARIO_REQUIRED`。`scenario` 不是三个场景键之一时返回 422。路径 `user_id` 与会话身份不一致时返回 403 `ACCESS_DENIED`；会话身份的校验（网关层）先于场景判断。身份一致但没有档案和点库时，带了场景就返回 200，模块列表为空。

#### Scenario: 使用默认场景
- **WHEN** 档案的默认场景为 `internship`，请求不带 `scenario`
- **THEN** 返回 200，`scenario` 为 `internship`，`scenario_source` 为 `default`

#### Scenario: 没有可用的场景
- **WHEN** 档案没有默认场景，请求也不带 `scenario`
- **THEN** 返回 400，错误码 `SCENARIO_REQUIRED`

#### Scenario: 场景取值非法
- **WHEN** 请求 `scenario=gov`
- **THEN** 返回 422

#### Scenario: 身份不一致
- **WHEN** 路径 `user_id` 与会话身份不一致，并带了合法的场景
- **THEN** 返回 403 `ACCESS_DENIED`

#### Scenario: 新用户
- **WHEN** 会话身份对应的用户没有档案和点库，带 `scenario=internship` 请求
- **THEN** 返回 200，`modules` 为空列表

### Requirement: 点库为空时提示
用户在点库里一个项目都没有（包括没有 `point_libraries` 行）时，响应的 `hints` SHALL 包含 `POINT_LIBRARY_EMPTY`；有至少一个项目时不包含，即使这些项目都没有可展示的点。

#### Scenario: 点库为空
- **WHEN** 用户的点库里一个项目都没有（包括没有 `point_libraries` 行），请求简历结构
- **THEN** `hints` 包含 `POINT_LIBRARY_EMPTY`，模块里没有经历模块

#### Scenario: 有项目但没有可用点
- **WHEN** 用户有一个只含 draft 点的项目
- **THEN** `hints` 不包含 `POINT_LIBRARY_EMPTY`

### Requirement: 简历结构只读
简历结构接口 MUST NOT 写入、创建或删除任何数据库记录，也 MUST NOT 修改档案的默认场景。

#### Scenario: 调用前后数据不变
- **WHEN** 对有档案和点库的用户依次按三种场景请求简历结构
- **THEN** 该用户的 `user_profiles` 行与 `point_libraries` 行内容与调用前完全相等，`point_libraries` 没有新增其他行
