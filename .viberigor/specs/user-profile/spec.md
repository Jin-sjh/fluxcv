# user-profile Specification

## Purpose

用户档案能力管理求职者的基本信息、教育和经历，以及删除用户的全部数据。本次只补记被改到的“删除用户”行为，档案的其余行为留到以后改到时再补。

## Requirements

### Requirement: 删除用户及其数据
`DELETE /api/profile/{user_id}` SHALL 删除该用户的档案、旧经历和用户数据文件，并返回 200 和 `{"success": true, "user_id": <user_id>}`；用户不存在时同样返回这个结果。用户 id 符合点库的标识规则时，该用户的点库数据和全部简历快照 MUST 一并删除，两者的删除互不影响：其中一项删除失败时另一项仍然执行，失败只记日志，接口仍返回成功。用户 id 不符合规则时，MUST NOT 删除任何点库文件或简历文件。仅大小写不同的用户 id 视为不同用户，档案、点库与简历快照文件分开存放；删除其中一个用户 MUST NOT 删除另一个大小写不同的用户的数据。（第一句以外的行为是对现有代码的补记；连带删除点库是变更“经历点库”新增的行为，连带删除简历快照是变更“简历快照”新增的行为；大小写不同的用户互不影响删除是本次新增的行为。）

#### Scenario: 删除有点库的用户
- **WHEN** 用户有档案和点库，调用 `DELETE /api/profile/{user_id}`
- **THEN** 返回 `{"success": true, "user_id": ...}`，之后 `GET /api/points/{user_id}` 返回空列表

#### Scenario: 删除不存在的用户
- **WHEN** 对一个从未存在的用户调用删除
- **THEN** 返回 200 和 `{"success": true, "user_id": ...}`

#### Scenario: 非法 id 不触及点库
- **WHEN** 删除时传入的用户 id 含有点库标识规则不允许的字符
- **THEN** 数据目录下没有任何点库文件被删除

#### Scenario: 删除有简历的用户
- **WHEN** 用户有若干份简历快照（各种状态），调用 `DELETE /api/profile/{user_id}`
- **THEN** 返回 `{"success": true, "user_id": ...}`，之后 `GET /api/resumes/{user_id}` 返回空列表，其他用户的简历仍在

#### Scenario: 点库删除失败不跳过简历
- **WHEN** 删除点库时抛出文件系统错误
- **THEN** 该用户的简历快照仍被删除，接口仍返回成功

#### Scenario: 非法 id 不触及简历
- **WHEN** 删除时传入的用户 id 含有标识规则不允许的字符
- **THEN** 数据目录下没有任何简历文件被删除

#### Scenario: 大小写不同的用户删除互不影响
- **WHEN** 用户 `Alice` 与 `alice` 各有档案、点库和简历快照，调用 `DELETE /api/profile/Alice`
- **THEN** 返回 200；之后用 `alice` 读取档案、点库和简历快照仍得到原有数据

### Requirement: 读取档案
`GET /api/profile/{user_id}` SHALL 返回用户档案，包括 basic_info（name、phone、email）、education、experiences、honors、skills，以及 job_intention、certificates、self_evaluation、default_scenario。用户不存在时 MUST 返回 200 和一份空档案，不返回 404。数据文件里缺少的新字段按空值返回；新字段的值不合法时（例如 default_scenario 不是三个场景键之一）也按空值返回并记录日志，MUST NOT 让读取档案的接口失败。旧字段（basic_info、education、honors、skills）缺失或类型不符合时同样 MUST 按空值容错，不让接口失败：basic_info 缺失或不是对象时 name、phone、email 为空字符串；name、phone、email 为 null 或不是字符串时按空字符串返回；education 不是列表时按空列表返回（列表内单条继续按既有规则容错）；skills、honors 不是列表时按空列表返回，是列表时忽略其中的非字符串项；created_at、updated_at 不是字符串时按 null 返回。依赖档案的其他接口（如 `GET /api/resume-structure/{user_id}`）也 MUST NOT 因这些旧字段返回 500。档案文件 SHALL 按用户 id 编码后的文件名存放，仅大小写不同的用户 id 互不读取对方的档案；启动加载数据文件时只加载文件名与用户 id 编码结果一致的文件，旧文件名 MUST NOT 覆盖新文件。（读取已有字段和“不存在返回空档案”是对现有代码的补记；新字段及其容错是变更“简历结构”新增的行为；旧字段容错、大小写不同的用户隔离、文件名一致性加载是本次新增的行为。）

#### Scenario: 不存在的用户
- **WHEN** 请求一个从未保存过档案的用户
- **THEN** 返回 200，`user_id` 为请求的 id，`experiences` 为空列表，`basic_info.name` 为空字符串，`default_scenario` 为 null

#### Scenario: 旧文件缺少新字段
- **WHEN** 用户的数据文件里只有旧字段
- **THEN** 返回 200，`job_intention` 的岗位和城市为空列表，`certificates` 为空列表，`self_evaluation` 为空字符串，`default_scenario` 为 null

#### Scenario: 数据文件里的值不合法
- **WHEN** 数据文件里 `default_scenario` 为 `gov`，`job_intention` 为一个字符串
- **THEN** `GET /api/profile` 返回 200，这两个字段按空值返回；依赖档案的其他接口（如迁移）也不返回 500

#### Scenario: 旧字段缺失或类型异常
- **WHEN** 数据文件缺少 `basic_info`，或 `basic_info` 为 null/字符串，或 `name` 为 null/数字，或 `skills`/`honors` 为字符串/对象/混合列表，或 `education` 不是列表
- **THEN** `GET /api/profile/{user_id}` 返回 200：`basic_info` 的三个字段为空字符串，非列表的 `skills`/`honors`/`education` 为空列表，混合列表只保留字符串项；带合法场景请求 `GET /api/resume-structure/{user_id}?scenario=internship` 也返回 200

#### Scenario: 大小写不同的用户档案互不读取
- **WHEN** 用户 `Alice` 保存了姓名为“甲”的档案，用户 `alice` 保存了姓名为“乙”的档案，分别读取两者的档案
- **THEN** 各自读回自己的姓名；只有 `Alice` 有档案时，`GET /api/profile/alice` 得到空档案而不是“甲”

#### Scenario: 非字符串的时间戳
- **WHEN** 用户档案里的 `created_at` 或 `updated_at` 是数字或对象
- **THEN** `GET /api/profile/{user_id}` 返回 200，对应字段为 null

#### Scenario: 旧文件名与新编码文件并存
- **WHEN** 数据目录里同时有旧文件名 `user_Alice.json` 和编码文件名 `user_%41lice.json`，内容里的 `user_id` 都是 `Alice`
- **THEN** 重新加载后读取 `Alice` 得到编码文件里的数据，旧文件被跳过

### Requirement: 档案的新增字段
档案 SHALL 支持以下可选字段：
- `job_intention`：`{positions: [文字], cities: [文字]}`；
- `certificates`：列表，每项为 `{name, detail}`，`detail` 可为空，用于成绩或等级，发 `null` 时按空字符串保存；
- `self_evaluation`：一段文字；
- 每个教育条目下的 `courses`（文字列表）和 `ranking`（文字）；
- `default_scenario`：`internship`、`campus_recruit`、`social_recruit` 之一，或为 null。

`default_scenario` 取其他值时返回 422。列表或对象类型的字段显式传 null 时返回 422。

#### Scenario: 保存并读回新字段
- **WHEN** POST 一份带求职意向、两项证书、自我评价、教育主修课程与排名、默认场景 `campus_recruit` 的档案，再 GET
- **THEN** 这些字段的值与发送的完全相同

#### Scenario: 非法的默认场景
- **WHEN** POST 的 `default_scenario` 为 `gov`
- **THEN** 返回 422，档案不变

#### Scenario: 清除默认场景
- **WHEN** 已有默认场景，POST 发送 `default_scenario: null`
- **THEN** 之后 GET 得到的 `default_scenario` 为 null

### Requirement: 保存档案只更新发来的字段
`POST /api/profile/{user_id}` SHALL 只更新请求体里出现的顶层字段（basic_info、education、skills、honors、job_intention、certificates、self_evaluation、default_scenario）；没有出现的字段 MUST 保留原值。要清空一个字段，必须显式发送空值。教育条目没带 `courses` 或 `ranking` 时，按顺序取原列表中第一个还没用过、且 school、major、degree 都相同的条目的值，每个原条目只用一次；三项都为空的条目不参与匹配；找不到时为空。响应 SHALL 保持 `{"success": true, "user_id": <user_id>}`。已有数据文件的根或 `user_profile` 不是对象时 MUST 按空对象处理，保存 MUST NOT 失败。保存后，同一进程内的读取和服务重启后的读取 MUST 得到相同的结果；`created_at`、`updated_at` 除外，现有代码只把它们存在内存里，本次不改。（“已有数据文件结构异常时按空对象处理”是本次新增的行为；本要求只补充这一句与对应场景，其余内容沿用正式规格。）

#### Scenario: 旧格式请求不清掉新字段
- **WHEN** 先保存带求职意向和自我评价的档案，再 POST 一份只含 basic_info、education、skills、honors 的档案，其中姓名改为“新名字”
- **THEN** GET 得到的姓名为“新名字”，求职意向和自我评价保持原值

#### Scenario: 只写默认场景
- **WHEN** 档案已有姓名、教育和技能，POST 只发送 `{"user_id": ..., "default_scenario": "internship"}`
- **THEN** 默认场景为 `internship`，姓名、教育、技能都不变

#### Scenario: 教育条目保留课程
- **WHEN** 原档案有一个带主修课程的教育条目，新请求发来同一 school、major、degree 的条目但不带 `courses`
- **THEN** 该条目的主修课程保持原值

#### Scenario: 重复的教育条目各自匹配
- **WHEN** 原档案有两个 school、major、degree 相同、课程不同的条目，新请求发来两个同样的条目且都不带 `courses`
- **THEN** 第一个条目取原第一个的课程，第二个取原第二个的课程

#### Scenario: 同一进程内和重启后一致
- **WHEN** 保存后立即 GET，再重新加载数据文件后 GET
- **THEN** 两次结果除 `created_at`、`updated_at` 外相同

#### Scenario: 结构异常的旧文件之后保存档案
- **WHEN** 用户数据文件的根是数组，或 `user_profile` 是字符串/数组/null，用户随后 POST 一份合法档案
- **THEN** 返回 200 和 `{"success": true, "user_id": ...}`，立即读取和重新加载后读取都得到新保存的档案
