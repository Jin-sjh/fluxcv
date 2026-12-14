# user-profile Specification

## Purpose

用户档案能力管理求职者的基本信息、教育和经历，以及删除用户的全部数据。本次只补记被改到的“删除用户”行为，档案的其余行为留到以后改到时再补。

## Requirements

### Requirement: 删除用户及其数据
`DELETE /api/profile/{user_id}` SHALL 删除该用户的档案、旧经历和用户数据文件，并返回 200 和 `{"success": true, "user_id": <user_id>}`；用户不存在时同样返回这个结果。用户 id 符合点库的标识规则时，该用户的点库数据和全部简历快照 MUST 一并删除，两者的删除互不影响：其中一项删除失败时另一项仍然执行，失败只记日志，接口仍返回成功。用户 id 不符合规则时，MUST NOT 删除任何点库文件或简历文件。（第一句以外的行为是对现有代码的补记；连带删除点库是变更“经历点库”新增的行为，连带删除简历快照是变更“简历快照”新增的行为。）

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

### Requirement: 读取档案
`GET /api/profile/{user_id}` SHALL 返回用户档案，包括 basic_info（name、phone、email）、education、experiences、honors、skills，以及 job_intention、certificates、self_evaluation、default_scenario。用户不存在时 MUST 返回 200 和一份空档案，不返回 404。数据文件里缺少的新字段按空值返回；新字段的值不合法时（例如 default_scenario 不是三个场景键之一）也按空值返回并记录日志，MUST NOT 让读取档案的接口失败。（读取已有字段和“不存在返回空档案”是对现有代码的补记；新字段及其容错是本次新增的行为。）

#### Scenario: 不存在的用户
- **WHEN** 请求一个从未保存过档案的用户
- **THEN** 返回 200，`user_id` 为请求的 id，`experiences` 为空列表，`basic_info.name` 为空字符串，`default_scenario` 为 null

#### Scenario: 旧文件缺少新字段
- **WHEN** 用户的数据文件里只有旧字段
- **THEN** 返回 200，`job_intention` 的岗位和城市为空列表，`certificates` 为空列表，`self_evaluation` 为空字符串，`default_scenario` 为 null

#### Scenario: 数据文件里的值不合法
- **WHEN** 数据文件里 `default_scenario` 为 `gov`，`job_intention` 为一个字符串
- **THEN** `GET /api/profile` 返回 200，这两个字段按空值返回；依赖档案的其他接口（如迁移）也不返回 500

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
`POST /api/profile/{user_id}` SHALL 只更新请求体里出现的顶层字段（basic_info、education、skills、honors、job_intention、certificates、self_evaluation、default_scenario）；没有出现的字段 MUST 保留原值。要清空一个字段，必须显式发送空值。教育条目没带 `courses` 或 `ranking` 时，按顺序取原列表中第一个还没用过、且 school、major、degree 都相同的条目的值，每个原条目只用一次；三项都为空的条目不参与匹配；找不到时为空。响应 SHALL 保持 `{"success": true, "user_id": <user_id>}`。保存后，同一进程内的读取和服务重启后的读取 MUST 得到相同的结果；`created_at`、`updated_at` 除外，现有代码只把它们存在内存里，本次不改。（响应格式是对现有代码的补记；只更新发来的字段是本次的改动，此前没发的字段会被清空。）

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
