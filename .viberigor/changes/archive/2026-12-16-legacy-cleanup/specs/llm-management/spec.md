# Spec Delta

## MODIFIED Requirements

### Requirement: 统一调用入口
所有大模型调用 SHALL 经过 `app/services/llm_gateway.py` 提供的四个函数之一：`structured`（结构化输出，异步）、`text`（纯文本，异步）、`text_sync`（纯文本，同步）、`check_connection`（连接测试）。业务模块 MUST NOT 直接构造 OpenAI 客户端或直接调用其聊天接口；`app/services/llm_service.py` 只作为网关的内部实现。

#### Scenario: 业务模块不直接调用客户端
- **WHEN** 检查 `backend/app` 下除网关和 `llm_service.py` 以外的模块
- **THEN** 没有直接构造 `OpenAI` 或 `AsyncOpenAI`、也没有直接调用 `chat.completions` 的代码

#### Scenario: 同步路径仍是同步的
- **WHEN** 使用保留用途调用 `text_sync`
- **THEN** 调用同步返回字符串，不改变网关的同步接口

### Requirement: 用途配置
每次调用 SHALL 指定一个用途（`resume_selection`、`gap_fill`、`point_tagging`、`experience_structuring`、`connection_test`）。每个用途的模型、超时、最多尝试次数、默认温度来自用途表，并可由环境变量覆盖。结构化输出的默认模型是 `INSTRUCTOR_MODEL`，纯文本和连接测试的默认模型是 `DEFAULT_MODEL`。已退役的 `jd_analysis`、`gap_star`、`semantic_match`、`resume_tailor`、`optimization` MUST NOT 出现在用途表中。未知用途 MUST 报错且不调用模型。

#### Scenario: 默认值与现有行为一致
- **WHEN** 不设置任何覆盖
- **THEN** `resume_selection` 的超时为 45 秒、最多 2 次尝试；`connection_test` 的超时为 30 秒、最多 1 次尝试；`connection_test` 的温度为 0

#### Scenario: 环境变量覆盖
- **WHEN** 设置某用途的超时环境变量为 60
- **THEN** 该用途的超时为 60 秒，其他用途不变

#### Scenario: 非法配置
- **WHEN** 超时配置为 0 或负数，或最多尝试次数为 0
- **THEN** 加载配置时报错，不进入服务

#### Scenario: 未知用途
- **WHEN** 调用时传入不在用途表里的用途
- **THEN** 抛出错误，不调用模型

#### Scenario: 已退役用途按未知用途拒绝
- **WHEN** 调用时传入 `jd_analysis`、`gap_star`、`semantic_match`、`resume_tailor` 或 `optimization`
- **THEN** 抛出未知用途错误，不调用模型，也不记录用量

### Requirement: 现有行为不变
保留业务接口（核心工作区、工作区 AI、点库与标签、场景模板与结构、选点、缺口追问、快照、导出、用户档案以及模型配置与连接测试）的请求、响应、错误码和测试断言 SHALL 保持不变；旧流程接口（resume-gen、optimization 及旧 `/api/jd/analyze`、`/api/match/*`、`/api/chat*`、`/api/gap/*`）已删除，不再属于本需求的承诺范围。`POST /api/experience/structure` 按 `workspace-ai` 契约改为 JSON `{raw_input}` 并返回项目信息与多条点草稿；`call_llm` 的签名不变，只改为调用网关。密钥边界、模型用途配置机制与 `GET /api/config` 的响应结构不变。

#### Scenario: 选点接口行为不变
- **WHEN** 没有配置密钥时调用简历选点接口
- **THEN** 仍返回 503 `LLM_NOT_CONFIGURED`，与变更前一致

#### Scenario: 旧密钥继续有效
- **WHEN** `.env` 中已有 `FLUXCV_API_KEY`
- **THEN** 服务端继续使用它，无需迁移

#### Scenario: 导入抽取接口按新契约
- **WHEN** 调用 `POST /api/experience/structure` 并提交 JSON `{raw_input}`
- **THEN** 按 `workspace-ai` 契约返回项目信息与多条点草稿；未配置密钥时返回 503 `LLM_NOT_CONFIGURED`，其余保留接口行为不变
