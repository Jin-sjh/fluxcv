# core-workspace Specification

## Purpose
核心工作区提供不依赖 AI 与 JD 的确定性简历流程：在单一页面完成经历录入（写入点库）、选点、快照创建与管理，以及 Markdown/纯文本导出。

## Requirements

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

### Requirement: 录入写入点库
工作区的录入 SHALL 把经历写入点库：用户先选择或新建项目（`POST /api/points/{user_id}/projects`），再提交点（`POST /api/points/{user_id}`，`status` 为 `confirmed`）。录入 MUST NOT 写入旧的档案或经历结构。

#### Scenario: 录入一条经历
- **WHEN** 用户选择一个已有项目，填写一条描述
- **THEN** 点库中新增一个 `confirmed` 状态的点，属于该项目；旧的档案文件不变

#### Scenario: 项目不存在
- **WHEN** 用户提交的点的 `project_id` 不存在
- **THEN** 界面显示错误，点库不新增记录

### Requirement: 手动选点不依赖 JD 与 AI
工作区 SHALL 按项目分组列出点库中的点，用户可以勾选任意已确认或已锁定的点，形成快照的选择。手动选点 MUST NOT 调用 JD 匹配或 LLM，也 MUST NOT 要求填写 JD。

#### Scenario: 没有 JD 也能选点
- **WHEN** 用户从未填写 JD，在工作区勾选两个点
- **THEN** 选择可以提交，界面不要求 JD

#### Scenario: 草稿和归档的点不可选
- **WHEN** 点库中某个点的状态是 `draft` 或 `archived`
- **THEN** 该点在选点列表中不可勾选，或提交时被后端拒绝并显示错误

### Requirement: 快照创建与管理
工作区抽屉的「快照」标签 SHALL 用所选点创建快照（`POST /api/resumes/{user_id}`），可以不带 JD，并 SHALL 提供「前往简历管理」入口（打开 `/resumes`）；抽屉 MUST NOT 显示快照列表、查看详情或删除，这些操作由「我的简历」管理页提供（见 `resume-management`）。用户未填写标题时，前端 SHALL 生成形如 `2026-12-15 #3` 的标题：日期为创建当天（本地时间），序号为该用户当天已创建快照数加一，用户可以修改。

#### Scenario: 无 JD 创建快照
- **WHEN** 用户勾选点后直接保存，没有填写 JD 或标题，当天已有 2 份快照
- **THEN** 快照创建成功，标题为"当天日期 #3"，岗位与 JD 文本为空

#### Scenario: 抽屉只保留创建与入口
- **WHEN** 用户打开 `/workspace?tab=snapshot`
- **THEN** 抽屉显示创建快照卡片与「前往简历管理」入口，不显示快照列表、查看详情或删除按钮

#### Scenario: 从抽屉进入简历管理
- **WHEN** 用户在抽屉「快照」标签点击「前往简历管理」
- **THEN** 打开 `/resumes` 管理页

#### Scenario: 有未保存修改时从抽屉前往简历管理
- **WHEN** 当前简历有未保存的修改，用户在抽屉「快照」标签点击「前往简历管理」并在确认框取消
- **THEN** 仍停在当前简历的编辑页，修改没有丢失；确认后打开 `/resumes` 管理页

### Requirement: 导出为 Markdown 与纯文本
工作区 SHALL 通过 `GET /api/resumes/{user_id}/{resume_id}/export` 导出快照。`format=markup` 的内容保存为 `.md` 文件，`format=text` 的内容保存为 `.txt` 文件；文件内容 MUST 与接口响应的 `content` 字段完全一致。

#### Scenario: 导出 Markdown
- **WHEN** 用户选择 Markdown 导出一个快照
- **THEN** 下载的文件扩展名为 `.md`，内容与 `format=markup` 的响应一致

#### Scenario: 导出纯文本
- **WHEN** 用户选择纯文本导出一个快照
- **THEN** 下载的文件扩展名为 `.txt`，内容与 `format=text` 的响应一致

### Requirement: 无 Key 时工作区可用
工作区 MUST 在 LLM 不可用（`GET /api/ai/status` 的 `llm_available=false`）时对已登录用户完整可用，且 MUST NOT 显示「AI 增强」一级标签或任何 AI 相关报错；直接打开 `/workspace?tab=ai` 时 SHALL 显示简历信息库面板。LLM 可用（服务端配置密钥，或当前 provider 为本地/回环免 Key 模型使 `llm_available=true`）时，已登录用户的抽屉 SHALL 显示「AI 增强」一级标签与四个子功能，具体交互见 `workspace-ai`；AI 增强 MUST NOT 改变信息库面板（含录入与选点）、快照、导出入口及 `?tab=` 行为。

#### Scenario: 未配置可用 LLM
- **WHEN** `GET /api/ai/status` 返回 `llm_available=false`，已登录用户打开工作区并完成录入、选点、快照、导出
- **THEN** 每一步都成功，界面没有「AI 增强」入口或 AI 相关报错

#### Scenario: LLM 可用后显示 AI 区域且核心流程可用
- **WHEN** 用户已登录，服务端已配置密钥或使用本地免 Key 模型使 `GET /api/ai/status` 返回 `llm_available=true`，用户打开工作区
- **THEN** 抽屉顶部显示「AI 增强」与「简历信息库」一级标签，AI 增强包含 JD 匹配选点、缺口追问补点、完整简历导入、AI 草稿审阅，同时信息库面板的录入、选点与快照、导出仍可正常使用
