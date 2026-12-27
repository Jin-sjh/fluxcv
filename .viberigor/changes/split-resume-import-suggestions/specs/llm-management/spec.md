# Spec Delta

## MODIFIED Requirements

### Requirement: 用途配置
每次调用 SHALL 指定一个用途（`resume_selection`、`gap_fill`、`point_tagging`、`experience_structuring`、`resume_import`、`resume_import_suggestions`、`connection_test`）。每个用途的模型、超时、最多尝试次数、默认温度来自用途表，并可由环境变量覆盖。结构化输出的默认模型是 `INSTRUCTOR_MODEL`，纯文本和连接测试的默认模型是 `DEFAULT_MODEL`。已退役的 `jd_analysis`、`gap_star`、`semantic_match`、`resume_tailor`、`optimization` MUST NOT 出现在用途表中。未知用途 MUST 报错且不调用模型。`resume_import_suggestions` 用于完整简历导入的后台现有点建议任务，默认 `INSTRUCTOR_MODEL`、总超时 600 秒、最多 3 次尝试、温度 0.2，可用 `LLM_PURPOSE_RESUME_IMPORT_SUGGESTIONS_TIMEOUT`、`LLM_PURPOSE_RESUME_IMPORT_SUGGESTIONS_MAX_ATTEMPTS`、`LLM_PURPOSE_RESUME_IMPORT_SUGGESTIONS_TEMPERATURE` 覆盖；`resume_import` 保持默认总超时 240 秒、最多 3 次尝试、温度 0.2，两条用途均不传思考开关参数。

#### Scenario: 默认值与现有行为一致
- **WHEN** 不设置任何覆盖
- **THEN** `resume_selection` 的超时为 45 秒、最多 2 次尝试；`connection_test` 的超时为 30 秒、最多 1 次尝试；`connection_test` 的温度为 0

#### Scenario: 导入用途默认值
- **WHEN** 不设置任何覆盖
- **THEN** `resume_import` 使用结构化输出默认模型 `INSTRUCTOR_MODEL`，超时为 240 秒、最多 3 次尝试、温度为 0.2

#### Scenario: 建议任务用途默认值
- **WHEN** 不设置任何覆盖
- **THEN** `resume_import_suggestions` 使用结构化输出默认模型 `INSTRUCTOR_MODEL`，超时为 600 秒、最多 3 次尝试、温度为 0.2

#### Scenario: 环境变量覆盖
- **WHEN** 设置某用途的超时环境变量为 60
- **THEN** 该用途的超时为 60 秒，其他用途不变

#### Scenario: 建议任务用途环境变量覆盖
- **WHEN** 设置 `LLM_PURPOSE_RESUME_IMPORT_SUGGESTIONS_TIMEOUT=90`、`LLM_PURPOSE_RESUME_IMPORT_SUGGESTIONS_MAX_ATTEMPTS=2` 与 `LLM_PURPOSE_RESUME_IMPORT_SUGGESTIONS_TEMPERATURE=0.5`
- **THEN** `resume_import_suggestions` 的超时为 90 秒、最多 2 次尝试、温度为 0.5，`resume_import` 不变

#### Scenario: 非法配置
- **WHEN** 超时配置为 0 或负数，或最多尝试次数为 0
- **THEN** 加载配置时报错，不进入服务

#### Scenario: 未知用途
- **WHEN** 调用时传入不在用途表里的用途
- **THEN** 抛出错误，不调用模型

#### Scenario: 已退役用途按未知用途拒绝
- **WHEN** 调用时传入 `jd_analysis`、`gap_star`、`semantic_match`、`resume_tailor` 或 `optimization`
- **THEN** 抛出未知用途错误，不调用模型，也不记录用量
