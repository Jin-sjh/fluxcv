# Spec Delta

## MODIFIED Requirements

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
