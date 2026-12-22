# Spec Delta

## MODIFIED Requirements

### Requirement: 删除用户及其数据
`DELETE /api/profile/{user_id}` SHALL 删除该用户的档案和用户数据文件，并返回 200 和 `{"success": true, "user_id": <user_id>}`；用户不存在时同样返回这个结果。用户 id 符合点库的标识规则时，该用户的点库数据和全部简历快照 MUST 一并删除，两者的删除互不影响：其中一项删除失败时另一项仍然执行，失败只记日志，接口仍返回成功。用户 id 不符合规则时，MUST NOT 删除任何点库文件或简历文件。仅大小写不同的用户 id 视为不同用户，档案、点库与简历快照文件分开存放；删除其中一个用户 MUST NOT 删除另一个大小写不同的用户的数据。（第一句以外的行为是对现有代码的补记；连带删除点库是变更“经历点库”新增的行为，连带删除简历快照是变更“简历快照”新增的行为；大小写不同的用户互不影响删除是本次新增的行为。）

（本次修改：旧经历链路已删除，删除用户的描述不再包含旧经历。）

### Requirement: 读取档案
`GET /api/profile/{user_id}` SHALL 返回用户档案，包括 basic_info（name、phone、email）、education、honors、skills，以及 job_intention、certificates、self_evaluation、default_scenario。用户不存在时 MUST 返回 200 和一份空档案，不返回 404。数据文件里缺少的新字段按空值返回；新字段的值不合法时（例如 default_scenario 不是三个场景键之一）也按空值返回并记录日志，MUST NOT 让读取档案的接口失败。旧字段（basic_info、education、honors、skills）缺失或类型不符合时同样 MUST 按空值容错，不让接口失败：basic_info 缺失或不是对象时 name、phone、email 为空字符串；name、phone、email 为 null 或不是字符串时按空字符串返回；education 不是列表时按空列表返回（列表内单条继续按既有规则容错）；skills、honors 不是列表时按空列表返回，是列表时忽略其中的非字符串项；created_at、updated_at 不是字符串时按 null 返回。依赖档案的其他接口（如 `GET /api/resume-structure/{user_id}`）也 MUST NOT 因这些旧字段返回 500。档案文件 SHALL 按用户 id 编码后的文件名存放，仅大小写不同的用户 id 互不读取对方的档案；启动加载数据文件时只加载文件名与用户 id 编码结果一致的文件，旧文件名 MUST NOT 覆盖新文件。（读取已有字段和“不存在返回空档案”是对现有代码的补记；新字段及其容错是变更“简历结构”新增的行为；旧字段容错、大小写不同的用户隔离、文件名一致性加载是本次新增的行为。）

（本次修改：响应契约去掉 `experiences` 字段；「不存在的用户」场景断言不再要求 `experiences` 为空列表。）

#### Scenario: 不存在的用户
- **WHEN** 请求一个从未保存过档案的用户
- **THEN** 返回 200，`user_id` 为请求的 id，`basic_info.name` 为空字符串，`default_scenario` 为 null

#### Scenario: 数据文件里的值不合法
- **WHEN** 数据文件里 `default_scenario` 为 `gov`，`job_intention` 为一个字符串
- **THEN** `GET /api/profile` 返回 200，这两个字段按空值返回；依赖档案的其他接口也不返回 500
