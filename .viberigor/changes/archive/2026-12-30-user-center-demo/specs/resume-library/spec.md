# Spec Delta

## MODIFIED Requirements

### Requirement: 功能区两部分切换
工作区居中模态框 SHALL 提供单层一级入口「简历信息库」「AI 增强」（仅 AI 可用时）与「快照」，MUST NOT 提供「导出」入口，默认选中「简历信息库」；导出由编辑页顶部「导出」菜单承接（见 `resume-export`）。点击编辑页顶部「功能」按钮打开模态框时 SHALL 显示当前选中的入口（首次为信息库面板顶部摘要条）。AI 不可用时 MUST NOT 渲染「AI 增强」入口。点击一级入口切换时地址栏 `tab` 参数 SHALL 同步更新，同一时间只显示一个入口面板；模态框 SHALL 支持 Esc、点击遮罩、关闭按钮与 URL `tab` 参数消失关闭，Esc 与遮罩关闭时同步删除 `tab` 参数。各入口面板 SHALL 常驻挂载，切换一级入口与关闭后再打开 MUST 保留上次一级入口、各面板中间状态以及每个入口各自的滚动位置；普通点击一级入口切换 MUST NOT 强制把滚动位置重置到顶部（无 `tab` 深链定位行为保持不变）。

#### Scenario: 默认打开简历信息库
- **WHEN** 用户点击编辑页顶部「功能」按钮打开模态框
- **THEN** 模态框显示单层「简历信息库」「AI 增强」（AI 可用时）「快照」两或三个一级入口且没有「导出」入口，默认选中「简历信息库」并显示整合面板（顶部为摘要条）

#### Scenario: 切换一级入口同步地址栏
- **WHEN** AI 可用时，用户在模态框里从「简历信息库」点击「AI 增强」，再点击「简历信息库」
- **THEN** 第一次切换后显示 AI 增强主窗口且地址栏 `tab=ai`；第二次切换后回到信息库面板且地址栏 `tab=overview`

#### Scenario: AI 不可用不显示入口
- **WHEN** `GET /api/config` 返回 `config.llm_available=false`，用户打开模态框
- **THEN** 不显示「AI 增强」一级入口或任何 AI 报错，只显示「简历信息库」「快照」两个入口，没有「导出」入口

#### Scenario: 切换到快照入口
- **WHEN** 用户点击模态框一级入口中的「快照」
- **THEN** 内容区显示快照面板，地址栏 `tab=snapshot`，「快照」入口处于选中态

#### Scenario: 关闭方式、重开保留入口与状态
- **WHEN** 用户在信息库展开项目卡并填写表单后，按 Esc 或点击遮罩关闭模态框，再点击「功能」按钮重新打开
- **THEN** 地址栏 `tab` 参数在关闭时被删除，重开后仍选中「简历信息库」，展开的项目卡与已填表单内容仍在

#### Scenario: 切换一级入口保留各自滚动位置
- **WHEN** 用户在「简历信息库」向下滚动后切到「AI 增强」，再点击「简历信息库」回来，或收起模态框后重新展开
- **THEN** 回到「简历信息库」时滚动位置保持离开时的位置，而不是跳回顶部；「AI 增强」的对话与处理结果也仍在

### Requirement: 简历信息库入口与地址栏定位
简历信息库 SHALL 以单一可滚动折叠面板呈现，区段为摘要条、档案区与项目点库区。`?tab=` SHALL 继续支持 `overview`、`profile`、`entry`、`ai`、`select`、`snapshot`，原有入口 MUST 保持可用；`export` MUST NOT 再作为合法键，`?tab=export` 与其它未知值一样按收起处理。打开 `/workspace?tab=<键>` MUST 自动展开并定位：`overview` 显示面板顶部，`profile` 展开档案区，`entry` 与 `select` 展开项目点库区，`ai`/`snapshot` 行为不变；不带 `tab` 或值不在上述键中时 MUST 收起。切换一级入口或收起模态框时 `tab` 参数 MUST 同步更新（收起时删除），面板内展开区段 MUST NOT 改写 `tab`。`?tab=ai` 且 AI 不可用时 SHALL 展开并显示信息库面板，不显示 AI 入口或报错，且 MUST NOT 改写 `tab`。收起后重新展开 MUST 保留区段展开、表单内容与 AI 结果。

#### Scenario: 直接进入简历信息库区段
- **WHEN** 用户打开 `/workspace?tab=profile`
- **THEN** 模态框自动展开，选中「简历信息库」并显示整合面板，档案区已展开

#### Scenario: 兼容原有入口
- **WHEN** 用户打开 `/workspace?tab=entry`
- **THEN** 模态框自动展开并展开项目点库区；打开 `?tab=select` 同样展开项目点库区；`?tab=snapshot` 显示创建快照

#### Scenario: 旧导出页签不再展开
- **WHEN** 用户打开 `/workspace?tab=export`
- **THEN** 模态框保持收起，不显示导出面板也不报错

#### Scenario: 不带或未知参数
- **WHEN** 用户打开 `/workspace` 或 `/workspace?tab=unknown`
- **THEN** 模态框收起

#### Scenario: AI 不可用时访问 `?tab=ai`
- **WHEN** `config.llm_available=false` 时用户打开 `/workspace?tab=ai`
- **THEN** 模态框自动展开并显示信息库面板，不显示 AI 入口或报错，地址栏 `tab` 仍为 `ai`

#### Scenario: 收起后重新展开保留状态
- **WHEN** 用户在档案区修改了若干字段后收起模态框，再重新展开
- **THEN** 档案区仍展开，已填内容仍在
