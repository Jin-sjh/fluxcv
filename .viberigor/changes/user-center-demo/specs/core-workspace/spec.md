# Spec Delta

## MODIFIED Requirements

### Requirement: 工作区入口相互独立
核心工作区 SHALL 在简历编辑页的居中模态框提供单层一级入口「简历信息库」「AI 增强」（仅 AI 可用时）、「快照」，默认选中「简历信息库」；信息库的总览、档案、录入、手动选点 SHALL 合并为单一可滚动折叠面板，任一入口 MUST 可直接打开。`/workspace?tab=overview|profile|entry|ai|select|snapshot` 时模态框 MUST 自动展开：`overview` 显示信息库顶部，`profile` 展开档案区，`entry`/`select` 展开项目点库区，`ai`/`snapshot` 行为不变；无 `tab` 或未知值（含已移除的 `export`）时收起。模态框 SHALL 支持 Esc、遮罩、关闭按钮与 `tab` 消失关闭，关闭时删除 `tab`，主区仍可交互。切换入口或收起时 `tab` MUST 同步更新（收起时删除），面板内展开区段 MUST NOT 改写 `tab`。收起后再展开 MUST 保留区段展开、未提交表单、档案表单、勾选、AI 匹配结果与快照详情。导出菜单见 `resume-export`。

#### Scenario: 直接进入某个功能
- **WHEN** 用户没有录入任何经历，直接打开 `/workspace?tab=snapshot`
- **THEN** 模态框自动展开并显示快照入口的空状态，主区仍是简历编辑页，不跳转到录入

#### Scenario: 不带参数进入
- **WHEN** 用户打开 `/workspace`
- **THEN** 模态框收起，主区是简历编辑页

#### Scenario: 切换与收起同步地址栏
- **WHEN** 用户在模态框里切到「快照」，然后收起模态框
- **THEN** 地址栏的 `tab` 先变为 `snapshot`，收起后被删除

#### Scenario: 旧导出页签按未知值收起
- **WHEN** 用户打开 `/workspace?tab=export`
- **THEN** 模态框不展开、不显示导出页签、不报错，主区简历编辑页正常可用；点击「功能」时按当前一级入口展开并写回合法 `tab`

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

### Requirement: 导出为 Markdown 与纯文本
工作区编辑页顶部「导出」菜单 SHALL 通过 `GET /api/resumes/{user_id}/{resume_id}/export` 导出当前打开的简历快照：「Markdown (.md)」使用 `format=markup` 保存为 `.md` 文件，「Markdown (.txt)」使用 `format=text` 保存为 `.txt` 文件；文件内容 MUST 与接口响应的 `content` 字段完全一致，文件名 SHALL 使用与简历标题一致的净化标题加扩展名（标题净化后为空时用 `resume-<resume_id>`）。导出只针对当前打开的简历，不包含未保存的修改。

#### Scenario: 导出 Markdown
- **WHEN** 用户在编辑页顶部「导出」菜单选择 Markdown 导出当前简历
- **THEN** 下载的文件扩展名为 `.md`，文件名与当前简历标题一致，内容与 `format=markup` 的响应一致

#### Scenario: 导出纯文本
- **WHEN** 用户在编辑页顶部「导出」菜单选择纯文本导出当前简历
- **THEN** 下载的文件扩展名为 `.txt`，文件名与当前简历标题一致，内容与 `format=text` 的响应一致

#### Scenario: 只导出当前打开的简历
- **WHEN** 用户依次在编辑页打开两份不同的简历并各自点击导出
- **THEN** 每次只下载当前打开简历对应的一个文件，文件内容与文件名均对应当时打开的简历

### Requirement: 无 Key 时工作区可用
工作区 MUST 在 LLM 不可用（`GET /api/ai/status` 的 `llm_available=false`）时对已登录用户完整可用，且 MUST NOT 显示「AI 增强」一级入口或任何 AI 相关报错；直接打开 `/workspace?tab=ai` 时 SHALL 显示简历信息库面板。LLM 可用（服务端配置密钥，或当前 provider 为本地/回环免 Key 模型使 `llm_available=true`）时，已登录用户的模态框 SHALL 显示「AI 增强」一级入口与四个子功能，具体交互见 `workspace-ai`；AI 增强 MUST NOT 改变信息库面板（含录入与选点）、快照入口、编辑页顶部「导出」菜单及 `?tab=` 行为。无 Key 时顶部「导出」菜单的四种格式导出（见 `resume-export`）SHALL 仍可正常使用。

#### Scenario: 未配置可用 LLM
- **WHEN** `GET /api/ai/status` 返回 `llm_available=false`，已登录用户打开工作区并完成录入、选点、快照与顶部菜单导出
- **THEN** 每一步都成功，界面没有「AI 增强」入口或 AI 相关报错

#### Scenario: LLM 可用后显示 AI 区域且核心流程可用
- **WHEN** 用户已登录，服务端已配置密钥或使用本地免 Key 模型使 `GET /api/ai/status` 返回 `llm_available=true`，用户打开工作区
- **THEN** 模态框一级入口显示「AI 增强」与「简历信息库」「快照」，AI 增强包含 JD 匹配选点、缺口追问补点、完整简历导入、AI 草稿审阅，同时信息库面板的录入、选点、快照以及编辑页顶部菜单导出仍可正常使用
