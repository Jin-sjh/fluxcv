# Spec Delta

## MODIFIED Requirements

### Requirement: LLM 失败
LLM 调用失败时 SHALL 不写点库：未配置可用 LLM（所选 provider 需要密钥但未配置）返回 503 `LLM_NOT_CONFIGURED`，本地免 Key provider 配置后正常调用不因没有 `FLUXCV_API_KEY` 返回 503；超时、上游错误和输出格式不对返回 502 `LLM_FAILED`，`details` 只含失败类别，不回显上游的原始错误文字。

#### Scenario: 没配 Key
- **WHEN** 当前 provider 需要密钥且没有配置 API Key 时调用任一接口
- **THEN** 返回 503 `LLM_NOT_CONFIGURED`，点库文件不变

#### Scenario: 本地模型免密钥可调用
- **WHEN** 当前 provider 为本地免密钥服务（如 `ollama`）且没有配置 API Key 时调用任一接口
- **THEN** 正常调用 LLM，不因没有 `FLUXCV_API_KEY` 返回 503 `LLM_NOT_CONFIGURED`

#### Scenario: 上游失败
- **WHEN** LLM 调用超时或出错
- **THEN** 返回 502 `LLM_FAILED`，点库文件不变，响应里没有上游的原始错误文字
