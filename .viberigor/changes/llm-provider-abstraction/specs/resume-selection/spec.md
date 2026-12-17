# Spec Delta

## MODIFIED Requirements

### Requirement: LLM 失败的处理
LLM 未配置（所选 provider 需要密钥但未配置）、调用失败、超时或整个响应结构不合规时，接口 MUST 返回错误，不返回部分结果，也不降级成规则选点。未配置可用 LLM 返回 503 `LLM_NOT_CONFIGURED`；本地免 Key provider 配置后正常调用，不因没有 `FLUXCV_API_KEY` 返回 503；其余失败返回 502 `LLM_FAILED`。每次 LLM 调用的总时间不超过 45 秒，最多 2 次尝试。错误的 `details` MUST 只含失败类别（`timeout`、`upstream_error`、`invalid_output`），不含上游的原始错误文本。响应里列表中的单个坏项不算整体失败，按各自的规则丢弃并告警。

#### Scenario: 没有配置 Key
- **WHEN** 当前 provider 需要密钥且 `FLUXCV_API_KEY` 为空，请求其他方面都合法
- **THEN** 返回 503 `LLM_NOT_CONFIGURED`

#### Scenario: 本地模型免密钥可调用
- **WHEN** 当前 provider 为本地免密钥服务（如 `ollama`）且 `FLUXCV_API_KEY` 为空，请求其他方面都合法
- **THEN** 正常调用 LLM 并返回选择结果，不返回 503 `LLM_NOT_CONFIGURED`

#### Scenario: 调用失败
- **WHEN** 第二层的 LLM 调用抛出异常
- **THEN** 返回 502 `LLM_FAILED`，不返回第一层已选出的结果

#### Scenario: 超时
- **WHEN** 一次 LLM 调用超过 45 秒
- **THEN** 返回 502 `LLM_FAILED`，`details` 为 `{"reason": "timeout"}`

#### Scenario: 不泄露上游错误
- **WHEN** 上游抛出的错误文本里带有地址和密钥片段
- **THEN** 响应里没有这些文本，只有失败类别

#### Scenario: 结构不合规
- **WHEN** LLM 返回的内容不是合法的对象
- **THEN** 返回 502 `LLM_FAILED`，`details` 为 `{"reason": "invalid_output"}`

#### Scenario: 单个坏项
- **WHEN** LLM 返回的点列表里有一项是字符串而不是对象
- **THEN** 这一项被丢弃并告警 `MALFORMED_ITEM`，请求仍返回 200
