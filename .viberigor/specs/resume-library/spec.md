# resume-library Specification

## Purpose
工作区居中模态框的「简历信息库」部分：把档案、项目经历点与选点整合在单一可滚动折叠面板（摘要条、档案区、项目点库区、归档区与底部已选操作条）中管理，并提供工作区居中模态框单层四个一级入口下的 `?tab=` 区段定位与无 Key 适配。

## Requirements

### Requirement: 功能区两部分切换
工作区居中模态框 SHALL 提供单层四个一级入口「简历信息库」「AI 增强」（仅 AI 可用时）、「快照」「导出」，默认选中「简历信息库」；点击编辑页顶部「功能」按钮打开模态框时 SHALL 显示当前选中的入口（首次为信息库面板顶部摘要条）。AI 不可用时 MUST NOT 渲染「AI 增强」入口。点击一级入口切换时地址栏 `tab` 参数 SHALL 同步更新，同一时间只显示一个入口面板；模态框 SHALL 支持 Esc、点击遮罩、关闭按钮与 URL `tab` 参数消失关闭，Esc 与遮罩关闭时同步删除 `tab` 参数，关闭后再打开 MUST 保留上次一级入口与各面板中间状态。

#### Scenario: 默认打开简历信息库
- **WHEN** 用户点击编辑页顶部「功能」按钮打开模态框
- **THEN** 模态框显示单层「简历信息库」「AI 增强」（AI 可用时）、「快照」「导出」四个一级入口，默认选中「简历信息库」并显示整合面板（顶部为摘要条）

#### Scenario: 切换一级入口同步地址栏
- **WHEN** AI 可用时，用户在模态框里从「简历信息库」点击「AI 增强」，再点击「简历信息库」
- **THEN** 第一次切换后显示 AI 增强的四个子功能且地址栏 `tab=ai`；第二次切换后回到信息库面板且地址栏 `tab=overview`

#### Scenario: AI 不可用不显示入口
- **WHEN** `GET /api/config` 返回 `config.llm_available=false`，用户打开模态框
- **THEN** 不显示「AI 增强」一级入口或任何 AI 报错，只显示「简历信息库」「快照」「导出」三个入口

#### Scenario: 切换到快照或导出入口
- **WHEN** 用户点击模态框一级入口中的「快照」
- **THEN** 内容区显示快照面板，地址栏 `tab=snapshot`，「快照」入口处于选中态

#### Scenario: 关闭方式、重开保留入口与状态
- **WHEN** 用户在信息库展开项目卡并填写表单后，按 Esc 或点击遮罩关闭模态框，再点击「功能」按钮重新打开
- **THEN** 地址栏 `tab` 参数在关闭时被删除，重开后仍选中「简历信息库」，展开的项目卡与已填表单内容仍在

### Requirement: 简历信息库入口与地址栏定位
简历信息库 SHALL 以单一可滚动折叠面板呈现，区段为摘要条、档案区与项目点库区。`?tab=` SHALL 继续支持 `overview`、`profile`、`entry`、`ai`、`select`、`snapshot`、`export`，原有 `entry`、`select`、`snapshot`、`export` MUST 保持可用。打开 `/workspace?tab=<键>` 时模态框 MUST 自动展开并定位：`overview` 显示面板顶部，`profile` 展开档案区，`entry` 与 `select` 展开项目点库区，`ai`/`snapshot`/`export` 行为不变；不带 `tab` 或值不在上述键中时模态框 MUST 收起。切换一级入口或收起模态框时 `tab` 参数 MUST 同步更新（收起时删除），面板内展开区段 MUST NOT 改写 `tab`。`?tab=ai` 且 AI 不可用时 SHALL 展开模态框并显示信息库面板，不显示 AI 入口或报错，且 MUST NOT 改写 `tab`。收起后再展开时区段展开状态、表单已填内容与 AI 结果 MUST 保留。

#### Scenario: 直接进入简历信息库区段
- **WHEN** 用户打开 `/workspace?tab=profile`
- **THEN** 模态框自动展开，选中「简历信息库」并显示整合面板，档案区已展开

#### Scenario: 兼容原有入口
- **WHEN** 用户打开 `/workspace?tab=entry`
- **THEN** 模态框自动展开并展开项目点库区；打开 `?tab=select` 同样展开项目点库区；`?tab=snapshot` 显示创建快照，`?tab=export` 显示导出

#### Scenario: 不带或未知参数
- **WHEN** 用户打开 `/workspace` 或 `/workspace?tab=unknown`
- **THEN** 模态框收起

#### Scenario: AI 不可用时访问 `?tab=ai`
- **WHEN** `config.llm_available=false` 时用户打开 `/workspace?tab=ai`
- **THEN** 模态框自动展开并显示信息库面板，不显示 AI 入口或报错，地址栏 `tab` 仍为 `ai`

#### Scenario: 收起后重新展开保留状态
- **WHEN** 用户在档案区修改了若干字段后收起模态框，再重新展开
- **THEN** 档案区仍展开，已填内容仍在

### Requirement: 信息库摘要条
信息库面板顶部 SHALL 以摘要条展示统计：项目数、经历点总数（含归档）、待确认（`draft`+`suggested`，不含归档）与已选点数；档案区折叠头部 SHALL 显示姓名（为空显示「未填写」）及基本信息、教育、技能、荣誉、证书、求职意向、自我评价的已填概况；归档区折叠头部 SHALL 显示已归档数量。数据 SHALL 由档案（`GET /api/profile/{user_id}`）、项目与经历点接口（含 `?status=archived`）实时计算。加载中显示提示；失败显示错误与「重试」，MUST NOT 当成空状态。摘要条 SHALL 在「新建项目」旁常驻「导入简历」入口（AI 可用与不可用均显示），点击在摘要条下方内联展开完整简历导入界面（不改写地址栏 `tab`，见 `resume-import`）；有待确认点时显示数量，AI 可用时提供跳转到「AI 增强 → AI 草稿审阅」的入口，不可用时 MUST NOT 显示指向 AI 的入口。原「编辑档案」「去录入」快捷入口由档案区与项目卡的展开操作承接。

#### Scenario: 展示统计与档案概况
- **WHEN** 用户的档案有姓名、1 条教育、2 项技能，点库有 2 个项目共 3 个非归档点（1 个 `suggested`）与 1 个归档点，用户打开信息库面板
- **THEN** 摘要条显示项目数 2、经历点总数 4、待确认 1；档案区折叠头部显示姓名与教育 1、技能 2 等已填概况；归档区头部显示已归档 1

#### Scenario: 空档案与空点库
- **WHEN** 档案为空且点库没有项目或点，用户打开信息库面板
- **THEN** 档案区显示「档案还没有内容」与编辑入口，项目点库区显示「还没有项目」与「新建项目」按钮

#### Scenario: 读取失败与重试
- **WHEN** 档案或点库请求失败
- **THEN** 对应区段显示错误与「重试」，点击「重试」重新请求，成功后显示内容

#### Scenario: 待确认跳转
- **WHEN** 存在待确认点且 `config.llm_available=true`，用户点击「去确认」
- **THEN** 切到「AI 增强」一级标签并显示「AI 草稿审阅」

#### Scenario: AI 不可用不显示 AI 入口
- **WHEN** 存在待确认点且 `config.llm_available=false`，用户打开信息库面板
- **THEN** 摘要条只显示待确认数量，不显示「去确认」按钮

#### Scenario: 录入后统计更新
- **WHEN** 用户在某个项目卡新建一个项目并提交一个经历点后查看摘要条
- **THEN** 项目数、经历点总数与状态统计立即包含新增内容

#### Scenario: AI 不可用时仍有导入入口
- **WHEN** `config.llm_available=false` 时用户打开信息库面板
- **THEN** 摘要条在「新建项目」旁显示「导入简历」按钮，点击在摘要条下方展开导入界面，不出现「AI 增强」或任何指向 AI 的入口

#### Scenario: 导入入口不写地址栏
- **WHEN** 用户点击「导入简历」展开或收起导入界面
- **THEN** 地址栏的 `tab` 参数不变

### Requirement: 档案编辑与保存
档案区展开 SHALL 显示档案编辑表单（折叠头部提供展开入口），可编辑基本信息、教育经历（可增删：学校、专业、学位、时间、GPA、排名、主修课程）、技能、荣誉、证书与语言（可增删：名称、成绩/等级）、求职意向、自我评价、默认场景（不指定/校招/实习/社招）。列表字段按中英文逗号分隔、去空白、去空项并保序去重；空名称证书与全空教育条目 MUST 忽略；GPA 与默认场景「不指定」为空时 SHALL 发 `null`。保存 SHALL 调用 `POST /api/profile/{user_id}`，含 `user_id` 与可编辑顶层字段，MUST NOT 发 `experiences`、`created_at`、`updated_at`。保存中禁用输入与增删按钮并显示「保存中…」；成功后重新读取档案、更新表单与摘要条并显示「档案已保存」；失败（含重读失败）显示错误并保留输入。加载中显示「正在加载档案…」，失败显示错误与「重试」。保存后新建的快照 SHALL 包含更新后的档案内容，已有快照 MUST 不变。

#### Scenario: 展开并编辑档案
- **WHEN** 用户展开档案区
- **THEN** 表单带出当前档案的基本信息、教育、技能、荣誉、证书、求职意向、自我评价与默认场景；空档案显示空表单且默认场景为「不指定」

#### Scenario: 保存档案请求体
- **WHEN** 用户填写姓名、一条教育（主修课程填「数学, 统计」）、技能填「Python，SQL」、一项证书并选择默认场景「校招」后保存
- **THEN** 请求 `POST /api/profile/{user_id}` 的请求体含 `user_id` 与 `basic_info`、`education`、`skills`、`honors`、`job_intention`、`certificates`、`self_evaluation`、`default_scenario`，不含 `experiences`；技能为 `["Python","SQL"]`，主修课程为 `["数学","统计"]`，空证书行被忽略

#### Scenario: 保存成功刷新
- **WHEN** 保存请求成功
- **THEN** 显示「档案已保存」，重新读取档案并刷新表单与摘要条，重新读取的内容与提交内容一致，`experiences` 保持不变

#### Scenario: 保存失败保留输入
- **WHEN** 保存请求返回错误
- **THEN** 显示可读错误，表单已填内容保留，摘要条不变

#### Scenario: 新建快照使用更新后档案
- **WHEN** 用户保存档案后创建一份新快照
- **THEN** 快照包含更新后的档案内容；保存前已存在的快照内容保持不变

#### Scenario: 保存中禁用
- **WHEN** 保存请求尚未返回
- **THEN** 输入框、增删按钮与保存按钮禁用，保存按钮显示「保存中…」

### Requirement: 简历信息库录入入口
信息库面板的项目卡 SHALL 提供「添加点」内联表单（经历描述必填 ≤2000 字、标签中英文逗号分隔、量化结果可选 ≤100 字），提交 SHALL 经 `POST /api/points/{user_id}` 写入该项目、状态 `confirmed`；「新建项目」SHALL 保留在摘要条，表单字段与校验沿用原录入面板（名称必填 ≤100、组织/角色/时间可选、类型六选一），创建成功后该项目卡 SHALL 自动展开。操作成功后 SHALL 刷新点库，使摘要条统计、卡片点数与新点可见性即时更新。录入的其他行为与文案 MUST 保持既有规格 `core-workspace` 的规定。

#### Scenario: 录入后点库与统计更新
- **WHEN** 用户在某个项目卡展开「添加点」表单提交一条经历点
- **THEN** 点库新增该 `confirmed` 点并刷新，该项目卡列表中可见新点，摘要条经历点总数 +1

#### Scenario: 新建项目后自动展开
- **WHEN** 用户经摘要条「新建项目」成功创建项目 X
- **THEN** 面板刷新后项目 X 的卡片处于展开状态，可直接添加点

### Requirement: 项目卡折叠与点列表
项目点库区 SHALL 为每个项目显示一张卡片：头部含项目名、组织/角色/时间一行（空值省略）、该项目点数、折叠态已选数与编辑/删除入口。多个项目卡可同时展开，互不影响。展开区 SHALL 列出该项目全部非归档点，每条显示描述、标签、量化与状态；归档点 MUST NOT 出现在正常列表。项目没有非归档点时展开显示空态提示与「添加经历点」入口。点所属项目不存在时，面板 SHALL 以兜底列表列出该点并提供同等操作。

#### Scenario: 同时展开多个项目
- **WHEN** 用户依次展开项目 A 与项目 B 的卡片，然后收起 A
- **THEN** B 保持展开且内容不变，A 的收起不影响 B

#### Scenario: 折叠头显示已选数
- **WHEN** 用户在展开的项目 A 勾选 2 个点后收起卡片
- **THEN** A 的折叠头部显示已选 2（共 5 之类的计数），摘要条已选数不变

#### Scenario: 空项目展开
- **WHEN** 用户展开一个没有任何点的项目卡
- **THEN** 显示「该项目还没有经历点」与「添加经历点」，不显示错误

#### Scenario: 无项目的点兜底显示
- **WHEN** 点库中存在 `project_id` 没有对应项目的点，用户打开信息库面板
- **THEN** 该点出现在兜底列表中，可勾选、可就地编辑与状态操作，摘要条总数包含它

### Requirement: 点就地编辑
点行 SHALL 提供编辑入口，行内切换为表单编辑描述（非空 ≤2000 字）、标签（中英文逗号分隔、去空白、去空项、去重）与量化结果（≤100 字，清空传 `null`）。保存 SHALL 调用 `PATCH /api/points/{user_id}/{point_id}`，只提交相对原始值实际变化的字段并携带 `expected_version`=当前版本；无变化 MUST NOT 发送 PATCH。成功后 SHALL 刷新点库并使该行内容与版本号更新；409 `VERSION_CONFLICT` SHALL 自动刷新点库并提示该行已有新变化、请重新编辑，MUST NOT 静默覆盖；其他失败保留输入并显示错误。

#### Scenario: 只提交变化字段
- **WHEN** 用户仅修改某点的量化结果后保存
- **THEN** PATCH 请求体只含 `metric` 与 `expected_version`，不含 `line`/`tags`；成功后行显示新值、版本号 +1

#### Scenario: 无变化直接退出
- **WHEN** 用户进入编辑后未做任何修改，点击取消或保存
- **THEN** 不发送 PATCH，行恢复显示态

#### Scenario: 版本冲突自动重载
- **WHEN** 保存时该点已被其他途径修改，返回 409 `VERSION_CONFLICT`
- **THEN** 点库自动刷新，该行显示最新内容与重新载入提示，未提交输入不被当作已保存

### Requirement: 点状态操作
点行 SHALL 按后端状态机显示可用操作：`draft`/`suggested` 提供确认、编辑、归档；`confirmed` 提供编辑、锁定、归档、勾选；`locked` 提供编辑、解锁、归档、勾选；`archived`（归档区内）提供恢复、彻底删除。状态操作 SHALL 调用 `POST /api/points/{user_id}/{point_id}/status`（`action` 对应、`actor=human`、`expected_version`=当前版本），成功后刷新点库。点被归档后 MUST NOT 再计入已选集合且在归档区可见；恢复后回到原项目卡并保持归档前状态。不符合当前状态的操作按钮 MUST NOT 出现；后端拒绝 SHALL 显示错误并刷新点库。

#### Scenario: 草稿点确认
- **WHEN** 用户对一个 `draft` 点点击「确认」
- **THEN** 发送 `action=confirm`、`actor=human` 并带当前 `expected_version` 的请求，成功后该点徽标为已确认且出现勾选框

#### Scenario: 锁定与解锁
- **WHEN** 用户锁定一个 `confirmed` 点，随后解锁
- **THEN** 锁定时徽标变为已锁定、操作按钮含「解锁」不含「锁定」，勾选状态保持；解锁后回到 `confirmed`

#### Scenario: 归档移出已选
- **WHEN** 用户归档一个已勾选的点
- **THEN** 该点从项目卡消失，已选数减一，归档区出现该点并显示恢复前状态

### Requirement: 点版本历史与回滚
每条点 SHALL 提供「历史」入口，打开 Dialog 调用 `GET /api/points/{user_id}/{point_id}/history`，按版本号倒序列出每个版本的版本号、操作者（`actor`）、动作（`action`）、时间与内容预览；当前版本 MUST NOT 显示回滚按钮。回滚非当前版本 SHALL 先经二次确认，再调用 `POST /api/points/{user_id}/{point_id}/rollback`（`version`=目标版本、`actor=human`、`expected_version`=当前版本）。成功后 SHALL 关闭 Dialog 并刷新点库：该行内容等于目标版本、版本号比回滚前 +1、history 新增一条回滚记录；失败显示错误，Dialog 保留可重试。

#### Scenario: 查看历史列表
- **WHEN** 一个点经历创建与两次编辑（v1→v3），用户打开它的历史
- **THEN** Dialog 按 v3、v2、v1 列出三条版本记录，仅 v2 与 v1 提供「回滚到此版本」

#### Scenario: 回滚成功
- **WHEN** 用户把 v3 的点回滚到 v1 并确认
- **THEN** rollback 请求体为 `{version:1, actor:"human", expected_version:3}`；成功后行内容=v1、版本号为 4，历史含回滚记录

#### Scenario: 回滚冲突
- **WHEN** rollback 返回 409 `VERSION_CONFLICT`
- **THEN** 显示错误并刷新点库，Dialog 列表更新为最新版本，行内容不被本地旧值覆盖

### Requirement: 归档区与彻底删除
项目点库区底部 SHALL 提供可折叠「已归档」区，数据来自 `GET /api/points/{user_id}?status=archived`，头部显示数量，每条显示所属项目名与归档前状态。每条归档点 SHALL 提供「恢复」与「彻底删除」；彻底删除 MUST 经二次确认（文案含连历史版本一起删除、不可恢复）后调用 `DELETE /api/points/{user_id}/{point_id}`，成功后该点从归档区消失、摘要条经历点总数（含归档）减一。未归档点在任何位置 MUST NOT 出现「彻底删除」入口。

#### Scenario: 归档区恢复
- **WHEN** 归档区有 2 条点，用户恢复其中 1 条
- **THEN** 头部计数 2→1，该点回到原项目卡且状态为归档前状态

#### Scenario: 归档行显示归档前状态
- **WHEN** 一个 `confirmed` 点被归档，用户展开归档区
- **THEN** 该行显示其所属项目与「归档前：已确认」

#### Scenario: 彻底删除需确认
- **WHEN** 用户对一条归档点点击「彻底删除」，在确认框选择取消
- **THEN** 不发送 DELETE，该点仍在归档区；确认后 DELETE 发出且成功后该点与其历史不再出现

#### Scenario: 未归档点无硬删入口
- **WHEN** 用户查看任何非归档点的操作按钮或菜单
- **THEN** 不存在「彻底删除」

### Requirement: 项目编辑与删除
项目卡头部 SHALL 提供编辑与删除。编辑：头部切换为内联表单（名称必填 ≤100、组织/角色/时间可选、类型六选一），保存调用 `PATCH /api/points/{user_id}/projects/{project_id}` 只提交变化字段，成功后卡片与摘要条即时更新，失败显示错误并保留输入。删除：仅当项目不存在任何点（含已归档点；后端对非空项目返回 409 `PROJECT_NOT_EMPTY`）时可点击，有点时置灰并提示先处理全部点；点击经确认后调用 `DELETE /api/points/{user_id}/projects/{project_id}`，成功后卡片消失、摘要条项目数减一。

#### Scenario: 编辑项目名
- **WHEN** 用户把项目名从 A 改为 B 并保存
- **THEN** PATCH 请求体只含 `name=B`，卡片头部与摘要条即时显示 B

#### Scenario: 仅剩归档点仍禁删
- **WHEN** 一个项目只剩 1 条已归档点
- **THEN** 「删除项目」置灰并提示先彻底删除或恢复归档点，点击不发送 DELETE

#### Scenario: 空项目删除
- **WHEN** 一个没有任何点的项目，用户点击删除并确认
- **THEN** DELETE 成功，卡片消失，摘要条项目数减一

### Requirement: 已选点粘性操作条
信息库面板底部 SHALL 固定显示已选操作条：当前有效已选点数（只计状态为 `confirmed`/`locked` 的勾选项）与「去创建快照」按钮，已选为 0 时按钮禁用。点击 SHALL 打开「快照」入口（地址栏 `tab=snapshot`）并把当前勾选带入快照创建（沿用现有共享选择状态）。勾选、取消或点状态变化导致不可选时计数 MUST 即时反映。已选集合 MUST NOT 写入地址栏或本地存储。

#### Scenario: 计数即时更新
- **WHEN** 用户勾选 3 个点后取消 1 个
- **THEN** 操作条从「已选 3 个点」变为「已选 2 个点」

#### Scenario: 前往创建快照
- **WHEN** 已选 2 个点，用户点击「去创建快照」
- **THEN** 模态框切到快照入口、地址栏 `tab=snapshot`，快照面板的创建选择基于这 2 个点

#### Scenario: 零已选禁用
- **WHEN** 面板没有任何有效勾选
- **THEN** 「去创建快照」禁用，展开或收起项目卡不改变该状态
