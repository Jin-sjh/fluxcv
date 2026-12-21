# resume-library Specification

## Purpose
工作区抽屉的「简历信息库」部分：以档案和点库为信息库，提供总览、档案编辑与录入入口，以及顶部「AI 增强 / 简历信息库」两部分切换下的 `?tab=` 定位与无 Key 适配。

## Requirements

### Requirement: 功能区两部分切换
工作区抽屉顶部 SHALL 提供「AI 增强」与「简历信息库」两个一级标签，同一时间只显示其中一个部分，默认选中「简历信息库」；点击编辑页顶部「功能」按钮打开抽屉时 SHALL 显示当前选中的入口（首次为简历信息库总览）。AI 不可用时 MUST NOT 渲染「AI 增强」标签。点击一级标签切换时地址栏 `tab` 参数 SHALL 同步更新；当激活的是保留入口（手动选点、快照、导出）时两个一级标签都不显示选中态，内容区只显示对应保留面板。

#### Scenario: 默认打开简历信息库
- **WHEN** 用户点击编辑页顶部「功能」按钮打开抽屉
- **THEN** 抽屉顶部显示「AI 增强」与「简历信息库」两个一级标签，默认选中「简历信息库」并显示总览

#### Scenario: 切换一级标签同步地址栏
- **WHEN** AI 可用时，用户在抽屉里从「简历信息库」点击「AI 增强」，再点击「简历信息库」
- **THEN** 第一次切换后显示 AI 增强的四个子功能且地址栏 `tab=ai`；第二次切换后回到总览且地址栏 `tab=overview`

#### Scenario: AI 不可用不显示标签
- **WHEN** `GET /api/config` 返回 `config.llm_available=false`，用户打开抽屉
- **THEN** 不显示「AI 增强」一级标签或任何 AI 报错，只显示「简历信息库」

#### Scenario: 保留入口激活时一级标签不高亮
- **WHEN** 用户点击抽屉下方保留的「手动选点」入口
- **THEN** 内容区显示手动选点面板，地址栏 `tab=select`，两个一级标签均无选中态

### Requirement: 简历信息库入口与地址栏定位
简历信息库 SHALL 提供「总览」「档案」「录入」三个子入口。`?tab=` SHALL 支持 `overview`、`profile`、`entry`、`ai`、`select`、`snapshot`、`export`，原有 `entry`、`select`、`snapshot`、`export` MUST 保持可用。打开 `/workspace?tab=<键>` 时抽屉 MUST 自动展开并定位到对应入口；不带 `tab` 或值不在上述键中时抽屉 MUST 收起。切换入口或收起抽屉时 `tab` 参数 MUST 同步更新（收起时删除）。`?tab=ai` 且 AI 不可用时 SHALL 展开抽屉并显示简历信息库总览，不显示 AI 入口或报错，且 MUST NOT 改写地址栏的 `tab`。抽屉收起后再展开时当前入口、表单已填内容与 AI 结果 MUST 保留；切换不同入口时未提交内容不保证保留。

#### Scenario: 直接进入简历信息库子入口
- **WHEN** 用户打开 `/workspace?tab=profile`
- **THEN** 抽屉自动展开，选中「简历信息库」并显示「档案」子入口

#### Scenario: 兼容原有入口
- **WHEN** 用户打开 `/workspace?tab=entry`
- **THEN** 抽屉自动展开，选中「简历信息库」并显示「录入」；打开 `?tab=select` 显示手动选点，`?tab=snapshot` 显示创建快照，`?tab=export` 显示导出

#### Scenario: 不带或未知参数
- **WHEN** 用户打开 `/workspace` 或 `/workspace?tab=unknown`
- **THEN** 抽屉收起

#### Scenario: AI 不可用时访问 `?tab=ai`
- **WHEN** `config.llm_available=false` 时用户打开 `/workspace?tab=ai`
- **THEN** 抽屉自动展开并显示简历信息库总览，不显示 AI 入口或报错，地址栏 `tab` 仍为 `ai`

#### Scenario: 收起后重新展开保留状态
- **WHEN** 用户在「档案」修改了若干字段后收起抽屉，再重新展开
- **THEN** 仍在「档案」入口，已填内容仍在

### Requirement: 信息库总览
总览 SHALL 展示档案摘要与点库摘要：档案摘要含姓名（为空显示「未填写」）及基本信息、教育、技能、荣誉、证书、求职意向、自我评价与旧经历数量的已填情况；点库摘要含项目数、经历点总数、待确认（`draft`+`suggested`）、可选用（`confirmed`+`locked`）、已归档（`archived`）数量及每个项目的名称与经历点数量。数据 SHALL 由档案（`GET /api/profile/{user_id}`）、项目与经历点接口实时计算。加载中显示提示；档案全空显示「档案还没有内容」与「编辑档案」；无项目或点显示「点库还没有经历点」与「去录入」；失败显示错误与「重试」，MUST NOT 当成空状态。有待确认点时显示数量；AI 可用时提供跳转到「AI 增强 → AI 草稿审阅」的入口，不可用时 MUST NOT 显示指向 AI 的入口。总览 SHALL 提供「编辑档案」与「去录入」快捷入口。

#### Scenario: 展示档案与点库摘要
- **WHEN** 用户的档案有姓名、1 条教育、2 项技能，点库有 2 个项目共 3 个点（1 个 `confirmed`、1 个 `suggested`、1 个 `archived`），用户打开总览
- **THEN** 总览显示姓名、各档案项的已填情况、项目数 2、经历点总数 3、待确认 1、可选用 1、已归档 1，并按项目显示经历点数量

#### Scenario: 空档案与空点库
- **WHEN** 档案为空且点库没有项目或点，用户打开总览
- **THEN** 总览显示「档案还没有内容」与「编辑档案」，以及「点库还没有经历点」与「去录入」

#### Scenario: 读取失败与重试
- **WHEN** 档案或点库请求失败
- **THEN** 对应区域显示错误与「重试」，点击「重试」重新请求，成功后显示摘要

#### Scenario: 待确认跳转
- **WHEN** 存在待确认点且 `config.llm_available=true`，用户点击「去确认」
- **THEN** 切到「AI 增强」一级标签并显示「AI 草稿审阅」

#### Scenario: AI 不可用不显示 AI 入口
- **WHEN** 存在待确认点且 `config.llm_available=false`，用户打开总览
- **THEN** 只显示待确认数量，不显示「去确认」按钮

#### Scenario: 录入后统计更新
- **WHEN** 用户在「录入」新增一个项目与一个经历点后切回总览
- **THEN** 项目数、经历点数与状态统计包含新增内容

### Requirement: 档案编辑与保存
「档案」入口与总览「编辑档案」SHALL 打开档案编辑表单，可编辑基本信息、教育经历（可增删：学校、专业、学位、时间、GPA、排名、主修课程）、技能、荣誉、证书与语言（可增删：名称、成绩/等级）、求职意向、自我评价、默认场景（不指定/校招/实习/社招）。列表字段按中英文逗号分隔、去空白、去空项并保序去重；空名称证书与全空教育条目 MUST 忽略；GPA 与默认场景「不指定」为空时 SHALL 发 `null`。保存 SHALL 调用 `POST /api/profile/{user_id}`，含 `user_id` 与可编辑顶层字段，MUST NOT 发 `experiences`、`created_at`、`updated_at`。保存中禁用输入与增删按钮并显示「保存中…」；成功后重新读取档案、更新表单与总览并显示「档案已保存」；失败（含重读失败）显示错误并保留输入。加载中显示「正在加载档案…」，失败显示错误与「重试」。保存后新建的快照 SHALL 包含更新后的档案内容，已有快照 MUST 不变。

#### Scenario: 打开并编辑档案
- **WHEN** 用户点击「档案」入口
- **THEN** 表单带出当前档案的基本信息、教育、技能、荣誉、证书、求职意向、自我评价与默认场景；空档案显示空表单且默认场景为「不指定」

#### Scenario: 保存档案请求体
- **WHEN** 用户填写姓名、一条教育（主修课程填「数学, 统计」）、技能填「Python，SQL」、一项证书并选择默认场景「校招」后保存
- **THEN** 请求 `POST /api/profile/{user_id}` 的请求体含 `user_id` 与 `basic_info`、`education`、`skills`、`honors`、`job_intention`、`certificates`、`self_evaluation`、`default_scenario`，不含 `experiences`；技能为 `["Python","SQL"]`，主修课程为 `["数学","统计"]`，空证书行被忽略

#### Scenario: 保存成功刷新
- **WHEN** 保存请求成功
- **THEN** 显示「档案已保存」，重新读取档案并刷新表单与总览摘要，重新读取的内容与提交内容一致，`experiences` 保持不变

#### Scenario: 保存失败保留输入
- **WHEN** 保存请求返回错误
- **THEN** 显示可读错误，表单已填内容保留，总览不变

#### Scenario: 新建快照使用更新后档案
- **WHEN** 用户保存档案后创建一份新快照
- **THEN** 快照包含更新后的档案内容；保存前已存在的快照内容保持不变

#### Scenario: 保存中禁用
- **WHEN** 保存请求尚未返回
- **THEN** 输入框、增删按钮与保存按钮禁用，保存按钮显示「保存中…」

### Requirement: 简历信息库录入入口
简历信息库的「录入」子入口 SHALL 显示现有录入面板，提供选择/新建项目、录入经历点（写入点库 `confirmed`）与旧档案迁移；操作成功后 SHALL 刷新点库，使总览的项目数、经历点数与状态统计随之更新。录入面板的其他行为与文案 MUST 保持既有规格 `core-workspace` 的规定。

#### Scenario: 录入后点库与总览更新
- **WHEN** 用户在「录入」选择项目并提交一条经历点
- **THEN** 点库新增该点并刷新，切到总览可见项目数与经历点数增加

#### Scenario: 旧档案迁移
- **WHEN** 用户在「录入」触发旧档案迁移且成功
- **THEN** 点库刷新，总览统计包含迁移出的项目与经历点
