# Spec Delta

## MODIFIED Requirements

### Requirement: 工作区入口相互独立
核心工作区 SHALL 在简历编辑页的居中模态框中提供单层一级入口「简历信息库」「AI 增强」（仅 AI 可用时）、「快照」「导出」，同一时间只显示一个面板，默认选中「简历信息库」；信息库的总览、档案、录入、手动选点 SHALL 合并为单一可滚动折叠面板（摘要条、档案区、项目点库区、底部已选操作条）。任一入口 MUST 能直接打开，不规定固定操作顺序。`/workspace?tab=overview|profile|entry|ai|select|snapshot|export` 时模态框 MUST 自动展开：`overview` 显示信息库顶部，`profile` 展开档案区，`entry`/`select` 展开项目点库区，`ai`/`snapshot`/`export` 行为不变；无 `tab` 或未知值时收起。模态框 SHALL 支持 Esc、遮罩、关闭按钮与 `tab` 消失关闭，关闭时删除 `tab` 且主区仍可交互、可滚动。切换一级入口或收起模态框时 `tab` MUST 同步更新（收起时删除），面板内展开区段 MUST NOT 改写 `tab`。收起后再展开 MUST 保留区段展开状态、未提交表单、档案表单、勾选、AI 匹配结果与快照详情，并回到上次一级入口。

#### Scenario: 直接进入某个功能
- **WHEN** 用户没有录入任何经历，直接打开 `/workspace?tab=snapshot`
- **THEN** 模态框自动展开并显示快照入口的空状态，主区仍是简历编辑页，不跳转到录入

#### Scenario: 不带参数进入
- **WHEN** 用户打开 `/workspace`
- **THEN** 模态框收起，主区是简历编辑页

#### Scenario: 切换与收起同步地址栏
- **WHEN** 用户在模态框里切到「导出」，然后收起模态框
- **THEN** 地址栏的 `tab` 先变为 `export`，收起后被删除

#### Scenario: tab 定位到面板区段
- **WHEN** 用户打开 `/workspace?tab=profile`，随后打开 `/workspace?tab=select`
- **THEN** 第一次模态框展开且信息库面板的档案区已展开；第二次模态框展开且项目点库区已展开；两次地址栏 `tab` 保持对应键

#### Scenario: 面板内展开区段不改地址栏
- **WHEN** 用户在信息库面板里点击展开某个项目卡或收起档案区
- **THEN** 地址栏的 `tab` 参数不变

#### Scenario: 收起后重新展开保留面板状态
- **WHEN** 用户在模态框里填了一半新点表单、展开了两个项目卡后收起模态框，再重新展开
- **THEN** 表单已填内容仍在，两个项目卡仍展开，档案表单已填内容、勾选状态与其他面板状态也仍在，且仍停留在收起前的一级入口

#### Scenario: Esc 与遮罩关闭后主区可交互
- **WHEN** 模态框打开时用户按 Esc 或点击遮罩，随后点击编辑器主区并滚动
- **THEN** 模态框收起、地址栏 `tab` 参数被删除，编辑器主区可正常交互与滚动
