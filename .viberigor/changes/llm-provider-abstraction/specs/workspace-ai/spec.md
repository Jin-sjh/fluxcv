# Spec Delta

## MODIFIED Requirements

### Requirement: AI 增强入口按 Key 显示
当服务端 LLM 可用时，工作区 SHALL 显示可展开的 AI 增强区域，包含 JD 匹配选点、缺口追问补点、导入抽取与 AI 草稿审阅；LLM 不可用时 MUST NOT 显示 AI 入口或 AI 相关报错。工作区 SHALL 以 `GET /api/config` 的 `success` 与 `config.llm_available` 作为显示依据（`llm_available` 为 `true` 表示已保存密钥或当前 provider 不需要密钥，如本地 Ollama/vLLM/回环地址）；本地没有管理令牌时 MUST NOT 发起该配置探测。保存或清除管理令牌后工作区 SHALL 重新判断，无需刷新页面。AI 区域 MUST NOT 改变既有四个核心入口与 `?tab=` 行为。

#### Scenario: 配置 Key 后显示 AI 入口
- **WHEN** 服务端已配置 `FLUXCV_API_KEY` 且 `GET /api/config` 返回 `config.llm_available=true`，用户在浏览器中保存管理令牌后打开工作区
- **THEN** 工作区显示可展开的 AI 增强区域；展开后可见 JD 匹配选点、缺口追问补点、导入抽取、AI 草稿审阅，同时录入、手动选点、快照、导出仍可正常使用

#### Scenario: 本地模型免 Key 时显示 AI 入口
- **WHEN** `GET /api/config` 返回 `success=true`、`config.has_api_key=false`、`config.llm_available=true`（当前 provider 为不需要密钥的本地服务）
- **THEN** 工作区显示可展开的 AI 增强区域，用户无需填写密钥即可使用 AI 功能

#### Scenario: LLM 不可用时隐藏
- **WHEN** `GET /api/config` 返回 `success=true` 且 `config.llm_available=false`（当前 provider 需要密钥但未配置），用户打开工作区
- **THEN** 页面不显示 AI 增强区域或任何 AI 报错；用户仍能完成录入、手动选点、创建快照和导出

#### Scenario: 保存管理令牌后无需刷新
- **WHEN** 首次打开工作区时本地没有管理令牌，用户随后在令牌弹窗保存有效令牌，且服务端 `config.llm_available=true`
- **THEN** 无需刷新页面即可显示 AI 增强区域

#### Scenario: 清除管理令牌后隐藏
- **WHEN** 工作区已显示 AI 增强区域，用户清除管理令牌
- **THEN** AI 增强区域隐藏，不额外发起配置探测或弹出新的错误提示

#### Scenario: 配置探测失败不影响核心流程
- **WHEN** 工作区加载时 `GET /api/config` 返回 401、403、网络失败或其他错误
- **THEN** 页面不显示 AI 增强区域，也不在 AI 区域展示错误；录入、手动选点、快照、导出仍按既有行为可用
