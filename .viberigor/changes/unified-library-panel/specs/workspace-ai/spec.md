# Spec Delta

## MODIFIED Requirements

### Requirement: AI 增强入口按 Key 显示
当用户已登录且服务端 LLM 可用时，工作区抽屉顶部 SHALL 显示「AI 增强」一级标签，选中后显示 JD 匹配选点、缺口追问补点、导入抽取与 AI 草稿审阅四个子功能（不再使用独立的可折叠卡片）；用户未登录或 LLM 不可用时 MUST NOT 显示「AI 增强」一级标签、AI 子功能入口或 AI 相关报错，直接打开 `/workspace?tab=ai` 时显示简历信息库面板。工作区 SHALL 以有效登录会话与 `GET /api/ai/status` 的 `llm_available` 作为显示依据（`llm_available` 为 `true` 表示已保存密钥或当前 provider 不需要密钥，如本地 Ollama/vLLM/回环地址；响应另含 `has_api_key`）；只有已登录时才发起该探测，未登录时 MUST NOT 发起。登录状态变化后工作区 SHALL 重新探测并更新显示，无需刷新页面。AI 增强 MUST NOT 改变简历信息库整合面板、快照、导出入口及 `?tab=` 行为。

#### Scenario: 登录后 LLM 可用时显示 AI 入口
- **WHEN** 用户注册或登录成功后打开工作区，服务端已配置 `FLUXCV_API_KEY` 且 `GET /api/ai/status` 返回 `llm_available=true`
- **THEN** 抽屉顶部显示「AI 增强」一级标签；选中后可见 JD 匹配选点、缺口追问补点、导入抽取、AI 草稿审阅，同时简历信息库面板、快照、导出仍可正常使用

#### Scenario: 本地模型免 Key 时显示 AI 入口
- **WHEN** 已登录用户的 `GET /api/ai/status` 返回 `has_api_key=false`、`llm_available=true`（当前 provider 为不需要密钥的本地服务）
- **THEN** 抽屉顶部显示「AI 增强」一级标签，用户无需填写密钥即可使用 AI 功能

#### Scenario: LLM 不可用时隐藏
- **WHEN** 已登录用户的 `GET /api/ai/status` 返回 `llm_available=false`（当前 provider 需要密钥但未配置），用户打开工作区
- **THEN** 页面不显示「AI 增强」一级标签、AI 子功能入口或任何 AI 报错；用户仍能在信息库面板完成录入、选点、创建快照和导出

#### Scenario: 重新登录后无需刷新恢复
- **WHEN** 工作区因未登录或 LLM 不可用而没有显示「AI 增强」，用户随后完成登录，且 `GET /api/ai/status` 返回 `llm_available=true`
- **THEN** 无需刷新页面即可显示「AI 增强」一级标签

#### Scenario: 未登录不发起探测
- **WHEN** 用户未登录打开 `/workspace`
- **THEN** 前端不发起 `GET /api/ai/status` 探测，不显示「AI 增强」一级标签，也不出现 AI 相关报错

#### Scenario: 探测失败不影响核心流程
- **WHEN** 工作区加载时 `GET /api/ai/status` 返回 401、503、网络失败或其他错误
- **THEN** 页面不显示「AI 增强」一级标签，也不在 AI 区域展示错误；信息库面板、快照、导出仍按既有行为可用

### Requirement: JD 匹配选点与带入
工作区 JD 匹配 SHALL 接受去空白后非空且不超过 10000 字的 JD 与可选场景（不指定、`campus_recruit`、`internship`、`social_recruit`；不指定时不发送 `scenario`），调用 `POST /api/resume-selection/{user_id}`，只读展示 `jd_requirements`、按 `modules` 分组的项目与推荐点（含 `line`、`tags`、`metric`、`reason`、`matched_requirements`）、`uncovered_requirements`、`hints` 与 `warnings`。匹配 MUST NOT 写点库或创建快照。带入选点时 SHALL 重新获取点库，只合并仍存在且状态为 `confirmed`/`locked` 的推荐点到当前选择并打开信息库面板展开项目点库区；被排除项 SHALL 提示。已知 `LOW_POINT_COVERAGE`、`NOTHING_SELECTED` 提示码 SHALL 显示中文说明，未知码原样显示；`warnings` 显示消息内容。

#### Scenario: 展示只读匹配结果
- **WHEN** 用户输入 JD 并选择场景后提交匹配，接口返回要求、分组推荐点、未覆盖要求、提示与警告
- **THEN** 页面展示所有分区及推荐点的 line/tags/metric/理由/对应要求；不调用点库写入接口，不创建快照，点库与快照列表不变

#### Scenario: 不指定场景
- **WHEN** 用户未选择场景提交匹配
- **THEN** 请求只包含 `jd_text` 不包含 `scenario`，页面展示接口返回的默认场景结果

#### Scenario: 带入只保留可选点并合并当前选择
- **WHEN** 匹配结果中的推荐点 A 仍为 `confirmed`、B 为 `draft`、C 已归档或不存在，当前已选中 D，用户点击带入可用推荐点
- **THEN** 前端重新获取点库，只把 A 与 D 的 id 合并进选中集合，不包含 B/C，并打开信息库面板、展开项目点库区（地址栏 `tab=select`）；界面提示被排除数量；不写入点库、不创建快照

#### Scenario: 推荐点均不可带入
- **WHEN** 匹配结果中的推荐点在当前点库中都不可选或已不存在，用户点击带入
- **THEN** 当前选中集合不变，界面显示不可带入提示，不展开面板、不清空已有选择

#### Scenario: 未覆盖要求预填缺口追问
- **WHEN** 用户在某条未覆盖要求上点击补点入口
- **THEN** 切换到缺口追问子区，需求文本预填该要求内容，JD 文本预填本次匹配 JD；不发起写请求

### Requirement: AI 草稿审阅与确认
工作区 SHALL 列出点库中状态为 `draft` 或 `suggested` 的点并按项目分组展示，允许编辑 `line`（非空且不超过 2000 字）、`tags`（按中英文逗号分隔去重）与 `metric`（不超过 100 字，空转为 `null`）。保存 SHALL 调用 `PATCH /api/points/{user_id}/{point_id}`，只提交相对原始值实际变化的字段并携带 `expected_version`，无变化 MUST NOT 发送 PATCH。确认 SHALL 调用 `POST /api/points/{user_id}/{point_id}/status`（`action=confirm`、`actor=human`、`expected_version`）；存在未保存修改时 SHALL 先保存并用返回的新版本再确认。成功后 SHALL 刷新点库，点变为 `confirmed` 并可在信息库面板的项目卡中勾选；归档、受保护、版本冲突或不存在等拒绝 SHALL 显示错误并刷新点库，不绕过既有状态与来源规则。

#### Scenario: 列出并确认草稿点
- **WHEN** 点库中存在 `draft` 和 `suggested` 点以及 `confirmed`/`locked` 点，用户打开 AI 草稿审阅并直接确认一个草稿点
- **THEN** 审阅列表只包含 `draft` 与 `suggested` 点；确认不发 PATCH，只发状态确认请求并带当前 `expected_version`；成功后刷新点库，该点从审阅列表消失且在信息库面板的项目卡中可勾选

#### Scenario: 编辑脏字段后确认
- **WHEN** 用户修改一个 `suggested` 点的 `line`、`tags` 并清空 `metric` 后点击确认
- **THEN** 先向 PATCH 发送变化的字段（`metric` 显式为 `null`）与 `expected_version`，不发送未变化字段；Web 响应更新 version 与来源后，状态确认使用新 version；编辑 AI 点后来源按既有规则变为 `ai_edited_by_human`，确认后状态为 `confirmed`

#### Scenario: 归档或受保护点被拒绝并显示错误
- **WHEN** 审阅列表加载后该点被另一标签页或接口归档，用户在原页面点击保存或确认
- **THEN** 后端按既有规则返回 409（更新为 `POINT_PROTECTED`，确认为 `INVALID_STATUS_TRANSITION` 或版本冲突为 `VERSION_CONFLICT`）；页面显示错误提示并刷新点库，点保持后端状态不被绕过修改

#### Scenario: 版本冲突与部分成功提示
- **WHEN** 点被并发修改导致保存或确认返回 409 `VERSION_CONFLICT`；或保存成功但确认失败
- **THEN** 版本冲突显示错误并刷新点库获取最新版本；保存成功确认失败时提示修改已保存但尚未确认，并刷新行内版本与状态
