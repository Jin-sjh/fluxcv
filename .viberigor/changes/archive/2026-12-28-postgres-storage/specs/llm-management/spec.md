# Spec Delta

## MODIFIED Requirements

### Requirement: 用量记录
每次调用（成功、失败或超时）SHALL 向 PostgreSQL 的 `llm_usage_events` 表写入一行，保留时间、用途、模型、尝试次数、结果类别、提示和回答的 token 数以及 token 数是否为估算这些既有字段；同时 SHALL 补充总 token 数、reasoning token 数、cached token 数、耗时毫秒、解析后的 provider、失败细分原因（成功时为空）以及按本地价格表估算的费用与币种。响应没有 usage 时 token 数按字数估算并标记为估算。价格表缺失、非法或没有对应 provider/模型时费用与币种为空且不影响调用。已写入数据库的旧用量行 MUST 可继续被 `summarize` 读取，旧本地 `llm_usage.jsonl` MUST NOT 被读取；`summarize` 返回结构保持不变。写入失败 MUST NOT 影响业务结果；提示词、回答内容与密钥 MUST NOT 写入用量表。

#### Scenario: 超时也记录
- **WHEN** 一次调用因超时被取消
- **THEN** `llm_usage_events` 表中多一行该调用的记录，结果类别为 `timeout`

#### Scenario: 估算标记
- **WHEN** 响应里没有 usage
- **THEN** 记录的 token 数被标记为估算

#### Scenario: 写入失败不影响结果
- **WHEN** 数据库用量写入失败（如写入注入错误）
- **THEN** 业务调用仍返回正常结果，只记录一条日志且日志不含连接串或凭据

#### Scenario: 新增用量字段
- **WHEN** 一次调用成功且上游 usage 含 reasoning 与 cached token 明细
- **THEN** 用量行包含 `total_tokens`、`reasoning_tokens`、`cached_tokens`、`latency_ms`、`provider`、`outcome_reason`、`cost`、`currency`，旧字段仍在，旧数据库行仍可读取且 `summarize` 结构不变

#### Scenario: 费用估算
- **WHEN** 本地价格表为当前 provider 与模型配置了每百万 token 的输入、输出费率且调用发生 token 消耗
- **THEN** 用量行写入按公式估算的费用与币种；价格表不存在、非法或没有匹配项时费用与币种为空且调用成功

#### Scenario: 失败记录细分原因
- **WHEN** 一次调用因结构化输出无效重试耗尽而失败
- **THEN** 用量行的结果类别为 `invalid_output`、`outcome_reason` 为 `invalid_output`、尝试次数正确且不含上游原文与密钥

#### Scenario: 不读取本地旧用量文件
- **WHEN** `DATA_DIR` 中保留旧 `llm_usage.jsonl` 行后调用 `summarize`
- **THEN** 统计只包含数据库中已写入的事件行，不包含旧本地文件内容，旧文件不被改写
