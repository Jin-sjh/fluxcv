# Spec Delta

## MODIFIED Requirements

### Requirement: 工作区入口相互独立
核心工作区 SHALL 在简历编辑页的侧边抽屉中提供录入、手动选点、快照、导出四个入口，抽屉顶部提供「AI 增强」与「简历信息库」两个一级标签（AI 不可用时只显示「简历信息库」）。录入 SHALL 位于「简历信息库」的子入口中；手动选点、快照、导出 SHALL 保留为抽屉下方的独立入口；任一入口 MUST 能直接打开，不要求先完成其他入口的操作，页面不规定固定的操作顺序。打开 `/workspace?tab=overview|profile|entry|ai|select|snapshot|export` 时抽屉 MUST 自动展开并显示该入口；不带 `tab` 或值不在上述键中时抽屉收起。在抽屉里切换入口或收起抽屉时，地址栏的 `tab` 参数 MUST 同步更新。抽屉收起后再展开时，面板里已有的录入内容、档案表单已填内容、AI 匹配结果与快照详情 MUST 保留。

#### Scenario: 直接进入某个功能
- **WHEN** 用户没有录入任何经历，直接打开 `/workspace?tab=snapshot`
- **THEN** 抽屉自动展开并显示快照入口的空状态，主区仍是简历编辑页，不跳转到录入

#### Scenario: 不带参数进入
- **WHEN** 用户打开 `/workspace`
- **THEN** 抽屉收起，主区是简历编辑页

#### Scenario: 切换与收起同步地址栏
- **WHEN** 用户在抽屉里切到「导出」，然后收起抽屉
- **THEN** 地址栏的 `tab` 先变为 `export`，收起后被删除

#### Scenario: 收起后重新展开保留面板状态
- **WHEN** 用户在抽屉里填了一半录入表单后收起抽屉，再重新展开
- **THEN** 表单里已填的内容仍在，抽屉里的其他面板状态也仍在

### Requirement: 无 Key 时工作区可用
工作区 MUST 在 LLM 不可用（`GET /api/config` 的 `config.llm_available=false`）时完整可用，且 MUST NOT 显示「AI 增强」一级标签或任何 AI 相关报错；直接打开 `/workspace?tab=ai` 时 SHALL 显示简历信息库总览。LLM 可用（服务端配置密钥，或当前 provider 为本地/回环免 Key 模型使 `llm_available=true`）时，抽屉 SHALL 显示「AI 增强」一级标签与四个子功能，具体交互见 `workspace-ai`；AI 增强 MUST NOT 改变录入、手动选点、快照、导出四个核心入口及 `?tab=` 行为。

#### Scenario: 未配置可用 LLM
- **WHEN** 服务端 `config.llm_available=false`，用户打开工作区并完成录入、选点、快照、导出
- **THEN** 每一步都成功，界面没有「AI 增强」入口或 AI 相关报错

#### Scenario: LLM 可用后显示 AI 区域且核心流程可用
- **WHEN** 服务端已配置密钥或使用本地免 Key 模型使 `config.llm_available=true`，用户保存管理令牌后打开工作区
- **THEN** 抽屉顶部显示「AI 增强」与「简历信息库」一级标签，AI 增强包含 JD 匹配选点、缺口追问补点、导入抽取、AI 草稿审阅，同时录入、手动选点、快照、导出仍可正常使用
