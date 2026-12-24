# Spec Delta

## MODIFIED Requirements

### Requirement: AI 增强入口按 Key 显示
当用户已登录且服务端 LLM 可用时，工作区模态框一级入口 SHALL 显示「AI 增强」，选中后显示 JD 匹配选点、缺口追问补点、完整简历导入与 AI 草稿审阅四个子功能（不再使用独立的可折叠卡片）；用户未登录或 LLM 不可用时 MUST NOT 显示「AI 增强」一级入口、AI 子功能入口或 AI 相关报错，直接打开 `/workspace?tab=ai` 时显示简历信息库面板。工作区 SHALL 以有效登录会话与 `GET /api/ai/status` 的 `llm_available` 作为显示依据（`llm_available` 为 `true` 表示已保存密钥或当前 provider 不需要密钥，如本地 Ollama/vLLM/回环地址；响应另含 `has_api_key`）；只有已登录时才发起该探测，未登录时 MUST NOT 发起。登录状态变化后工作区 SHALL 重新探测并更新显示，无需刷新页面。AI 增强 MUST NOT 改变简历信息库整合面板、快照、导出入口及 `?tab=` 行为。

#### Scenario: 登录后 LLM 可用时显示 AI 入口
- **WHEN** 用户注册或登录成功后打开工作区，服务端已配置 `FLUXCV_API_KEY` 且 `GET /api/ai/status` 返回 `llm_available=true`
- **THEN** 模态框一级入口显示「AI 增强」；选中后可见 JD 匹配选点、缺口追问补点、完整简历导入、AI 草稿审阅，同时简历信息库面板、快照、导出仍可正常使用

#### Scenario: 本地模型免 Key 时显示 AI 入口
- **WHEN** 已登录用户的 `GET /api/ai/status` 返回 `has_api_key=false`、`llm_available=true`（当前 provider 为不需要密钥的本地服务）
- **THEN** 模态框一级入口显示「AI 增强」，用户无需填写密钥即可使用 AI 功能

#### Scenario: LLM 不可用时隐藏
- **WHEN** 已登录用户的 `GET /api/ai/status` 返回 `llm_available=false`（当前 provider 需要密钥但未配置），用户打开工作区
- **THEN** 页面不显示「AI 增强」一级入口、AI 子功能入口或任何 AI 报错；用户仍能在信息库面板完成录入、选点、创建快照和导出

#### Scenario: 重新登录后无需刷新恢复
- **WHEN** 工作区因未登录或 LLM 不可用而没有显示「AI 增强」，用户随后完成登录，且 `GET /api/ai/status` 返回 `llm_available=true`
- **THEN** 无需刷新页面即可显示「AI 增强」一级入口

#### Scenario: 未登录不发起探测
- **WHEN** 用户未登录打开 `/workspace`
- **THEN** 前端不发起 `GET /api/ai/status` 探测，不显示「AI 增强」一级入口，也不出现 AI 相关报错

#### Scenario: 探测失败不影响核心流程
- **WHEN** 工作区加载时 `GET /api/ai/status` 返回 401、503、网络失败或其他错误
- **THEN** 页面不显示「AI 增强」一级入口，也不在 AI 区域展示错误；信息库面板、快照、导出仍按既有行为可用
