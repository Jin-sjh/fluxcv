# Spec Delta

## MODIFIED Requirements

### Requirement: 工作区入口相互独立
核心工作区 SHALL 在简历编辑页的侧边抽屉里提供录入、手动选点、快照、导出四个入口。任一入口 MUST 能直接打开，不要求先完成其他入口的操作，页面不规定固定的操作顺序。打开 `/workspace?tab=entry|select|snapshot|export` 时抽屉 MUST 自动展开并显示该入口；不带 `tab` 时抽屉收起。在抽屉里切换入口或收起抽屉时，地址栏的 `tab` 参数 MUST 同步更新。抽屉收起后再展开时，面板里已有的录入内容、AI 匹配结果与快照详情 MUST 保留。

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

### Requirement: 快照创建与管理
工作区 SHALL 用所选点创建快照（`POST /api/resumes/{user_id}`），可以不带 JD，并支持列出、查看和删除快照。用户未填写标题时，前端 SHALL 生成形如 `2026-12-15 #3` 的标题：日期为创建当天（本地时间），序号为该用户当天已创建快照数加一，用户可以修改。快照列表每行 SHALL 提供「预览/编辑」入口，打开 `/workspace?resume_id=<id>`。

#### Scenario: 无 JD 创建快照
- **WHEN** 用户勾选点后直接保存，没有填写 JD 或标题，当天已有 2 份快照
- **THEN** 快照创建成功，标题为"当天日期 #3"，岗位与 JD 文本为空

#### Scenario: 删除快照
- **WHEN** 用户删除一个快照
- **THEN** 该快照不再出现在列表中，点库不变

#### Scenario: 从列表进入编辑页
- **WHEN** 用户在抽屉的快照列表点击某份快照的「预览/编辑」
- **THEN** 打开 `/workspace?resume_id=<id>`，主区显示该简历的编辑页与 A4 预览

### Requirement: 无 Key 时工作区可用
工作区 MUST 在 LLM 不可用（`GET /api/config` 的 `config.llm_available=false`）时完整可用，且 MUST NOT 显示 AI 入口或 AI 相关报错。LLM 可用（服务端配置密钥，或当前 provider 为本地/回环免 Key 模型使 `llm_available=true`）时，工作区 SHALL 在抽屉里显示可展开的 AI 增强区域，具体交互见 `workspace-ai`；AI 区域 MUST NOT 改变录入、手动选点、快照、导出四个核心入口及 `?tab=` 行为。

#### Scenario: 未配置可用 LLM
- **WHEN** 服务端 `config.llm_available=false`，用户打开工作区并完成录入、选点、快照、导出
- **THEN** 每一步都成功，界面没有 AI 相关入口或报错

#### Scenario: LLM 可用后显示 AI 区域且核心流程可用
- **WHEN** 服务端已配置密钥或使用本地免 Key 模型使 `config.llm_available=true`，用户保存管理令牌后打开工作区
- **THEN** 抽屉里显示可展开的 AI 增强区域，同时录入、手动选点、快照、导出仍可正常使用
