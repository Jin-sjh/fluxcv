# Spec Delta

## MODIFIED Requirements

### Requirement: 无 Key 时工作区可用
工作区 MUST 在 LLM 不可用（`GET /api/ai/status` 的 `llm_available=false`）时对已登录用户完整可用，且 MUST NOT 显示「AI 增强」一级标签或任何 AI 相关报错；直接打开 `/workspace?tab=ai` 时 SHALL 显示简历信息库面板。LLM 可用（服务端配置密钥，或当前 provider 为本地/回环免 Key 模型使 `llm_available=true`）时，已登录用户的抽屉 SHALL 显示「AI 增强」一级标签与四个子功能，具体交互见 `workspace-ai`；AI 增强 MUST NOT 改变信息库面板（含录入与选点）、快照、导出入口及 `?tab=` 行为。

#### Scenario: 未配置可用 LLM
- **WHEN** `GET /api/ai/status` 返回 `llm_available=false`，已登录用户打开工作区并完成录入、选点、快照、导出
- **THEN** 每一步都成功，界面没有「AI 增强」入口或 AI 相关报错

#### Scenario: LLM 可用后显示 AI 区域且核心流程可用
- **WHEN** 用户已登录，服务端已配置密钥或使用本地免 Key 模型使 `GET /api/ai/status` 返回 `llm_available=true`，用户打开工作区
- **THEN** 抽屉顶部显示「AI 增强」与「简历信息库」一级标签，AI 增强包含 JD 匹配选点、缺口追问补点、完整简历导入、AI 草稿审阅，同时信息库面板的录入、选点与快照、导出仍可正常使用
