# Spec Delta

## MODIFIED Requirements

### Requirement: 工作区入口相互独立
核心工作区 SHALL 在简历编辑页的侧边抽屉中提供「简历信息库」与「快照」「导出」两类区域：信息库的总览、档案、录入、手动选点 SHALL 合并为单一可滚动折叠面板（顶部摘要条、档案区、项目点库区与底部已选操作条），快照、导出 SHALL 保留为抽屉下方的独立入口；抽屉顶部提供「AI 增强」与「简历信息库」两个一级标签（AI 不可用时只显示「简历信息库」）。任一入口 MUST 能直接打开，不要求先完成其他入口的操作，页面不规定固定的操作顺序。打开 `/workspace?tab=overview|profile|entry|ai|select|snapshot|export` 时抽屉 MUST 自动展开：`overview` 显示信息库面板顶部，`profile` 展开档案区，`entry` 与 `select` 展开项目点库区，`ai`、`snapshot`、`export` 行为不变；不带 `tab` 或值不在上述键中时抽屉收起。切换一级入口或收起抽屉时，地址栏的 `tab` 参数 MUST 同步更新（收起时删除）；面板内展开或收起区段 MUST NOT 改写地址栏。抽屉收起后再展开时，区段展开状态、录入与就地编辑未提交内容、档案表单已填内容、勾选状态、AI 匹配结果与快照详情 MUST 保留。

#### Scenario: 直接进入某个功能
- **WHEN** 用户没有录入任何经历，直接打开 `/workspace?tab=snapshot`
- **THEN** 抽屉自动展开并显示快照入口的空状态，主区仍是简历编辑页，不跳转到录入

#### Scenario: 不带参数进入
- **WHEN** 用户打开 `/workspace`
- **THEN** 抽屉收起，主区是简历编辑页

#### Scenario: 切换与收起同步地址栏
- **WHEN** 用户在抽屉里切到「导出」，然后收起抽屉
- **THEN** 地址栏的 `tab` 先变为 `export`，收起后被删除

#### Scenario: tab 定位到面板区段
- **WHEN** 用户打开 `/workspace?tab=profile`，随后打开 `/workspace?tab=select`
- **THEN** 第一次抽屉展开且信息库面板的档案区已展开；第二次抽屉展开且项目点库区已展开；两次地址栏 `tab` 保持对应键

#### Scenario: 面板内展开区段不改地址栏
- **WHEN** 用户在信息库面板里点击展开某个项目卡或收起档案区
- **THEN** 地址栏的 `tab` 参数不变

#### Scenario: 收起后重新展开保留面板状态
- **WHEN** 用户在抽屉里填了一半新点表单、展开了两个项目卡后收起抽屉，再重新展开
- **THEN** 表单已填内容仍在，两个项目卡仍展开，档案表单已填内容、勾选状态与其他面板状态也仍在
