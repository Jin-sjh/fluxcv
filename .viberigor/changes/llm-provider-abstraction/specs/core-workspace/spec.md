# Spec Delta

## MODIFIED Requirements

### Requirement: 无 Key 时工作区可用
工作区 MUST 在 LLM 不可用（`GET /api/config` 的 `config.llm_available=false`）时完整可用，且 MUST NOT 显示 AI 入口或 AI 相关报错。LLM 可用（服务端配置密钥，或当前 provider 为本地/回环免 Key 模型使 `llm_available=true`）时，工作区 SHALL 显示可展开的 AI 增强区域，具体交互见 `workspace-ai`；AI 区域 MUST NOT 改变录入、手动选点、快照、导出四个核心入口及 `?tab=` 行为。

#### Scenario: 未配置可用 LLM
- **WHEN** 服务端 `config.llm_available=false`，用户打开工作区并完成录入、选点、快照、导出
- **THEN** 每一步都成功，界面没有 AI 相关入口或报错

#### Scenario: LLM 可用后显示 AI 区域且核心流程可用
- **WHEN** 服务端已配置密钥或使用本地免 Key 模型使 `config.llm_available=true`，用户保存管理令牌后打开工作区
- **THEN** 工作区显示可展开的 AI 增强区域，同时录入、手动选点、快照、导出仍可正常使用
