# Spec Delta

## ADDED Requirements

### Requirement: 积分计费与余额准入
网关 SHALL 成为计费准入与扣费的唯一执行点：`structured`、`text`、`text_sync` 接受仅关键字可选参数 `user_id`；当用途属于活动计费用途且传入 `user_id` 时，在构造调用与发起上游请求前执行余额准入（普通账号余额小于 1 抛 402，演示账号放行），成功结束时按 `max(1, ceil(total_tokens/1000))` 扣费并写积分流水，失败、取消、非活动用途或未传 `user_id` 时仅按既有规则记录用量、不扣费。当前活动计费用途为 `resume_selection`、`gap_fill`、`experience_structuring`、`resume_import`、`resume_import_suggestions`；`connection_test` 不计费；`point_tagging` 无业务调用方、不新增调用也不纳入本次计费。业务模块 MUST NOT 自行实现余额检查或扣费。

#### Scenario: 携带用户的成功调用扣费
- **WHEN** 业务模块以当前登录用户 `user_id` 调用可计费用途并成功返回
- **THEN** 网关扣减 `max(1, ceil(total_tokens/1000))` 积分并写一条关联用量行的 `usage` 流水

#### Scenario: 余额不足在调用上游前拒绝
- **WHEN** 普通账号余额小于 1 时经业务接口触发可计费用途调用
- **THEN** 网关在发起任何上游请求前抛出 402 `INSUFFICIENT_CREDITS`，不写用量事件、不扣费，业务层原样返回 402

#### Scenario: 非活动用途与无用户不扣费
- **WHEN** 调用 `connection_test`、用途为 `point_tagging` 或未传 `user_id` 的网关调用成功
- **THEN** 不扣余额、不写积分流水，仅按既有规则记录用量

#### Scenario: 失败取消不扣费
- **WHEN** 携带 `user_id` 的可计费调用以 `not_configured`、`timeout`、`upstream_error`、`invalid_output` 或取消结束
- **THEN** 不扣余额、不写 `usage` 流水，仅按既有规则记录用量（首次准入可按积分规则开立钱包并写一条 `signup`）

#### Scenario: 内部重试只扣一次
- **WHEN** 一次网关调用内部重试后最终成功
- **THEN** 只按最终成功结果扣一次费并只写一条 `usage` 流水

#### Scenario: 演示账号免扣
- **WHEN** 携带演示账号 `user_id` 的成功可计费调用
- **THEN** 正常记录用量，不扣余额、不写积分流水、不创建钱包

## MODIFIED Requirements

### Requirement: 统一调用入口
所有大模型调用 SHALL 经过 `app/services/llm_gateway.py` 提供的四个函数之一：`structured`（结构化输出，异步）、`text`（纯文本，异步）、`text_sync`（纯文本，同步）、`check_connection`（连接测试）。业务模块 MUST NOT 直接构造 OpenAI 客户端或直接调用其聊天接口；`app/services/llm_service.py` 与 `app/services/llm_adapter.py` 只作为网关的内部实现，网关的业务模块调用方不感知厂商协议。`structured`、`text` 与 `text_sync` SHALL 接受仅关键字可选参数 `user_id`；活动计费用途的业务调用方 MUST 传入当前登录用户 `user_id`，计费余额准入、扣费与积分流水只由网关执行，业务模块 MUST NOT 自行实现计费逻辑。

#### Scenario: 业务模块不直接调用客户端
- **WHEN** 检查 `backend/app` 下除 `llm_gateway.py`、`llm_adapter.py` 和 `llm_service.py` 以外的模块
- **THEN** 没有直接构造 `OpenAI` 或 `AsyncOpenAI`、也没有直接调用 `chat.completions` 的代码

#### Scenario: 同步路径仍是同步的
- **WHEN** 使用保留用途调用 `text_sync`
- **THEN** 同步返回字符串，不改变网关的同步接口

#### Scenario: 业务调用携带当前用户
- **WHEN** 选点、缺口追问/回答、经历整理、导入抽取与后台建议任务调用网关可计费用途
- **THEN** 调用传入当前登录用户的 `user_id`，由网关完成余额准入与成功后的扣费

### Requirement: 输出校验与失败分类
网关 SHALL 把结构化输出解析为指定的模型，并把对外失败分为 `not_configured`、`timeout`、`upstream_error`、`invalid_output` 四类。网关与适配层 SHALL 按 SDK 异常类型、状态码和响应结构把上游失败映射为厂商无关的细分原因，再归并为这四类；路由和业务模块 MUST NOT 通过匹配上游错误文本判断失败类型。`invalid_output` 表示内容为空、不是合法 JSON 或不符合模型。原始上游文字 MUST NOT 放进异常的 `details`，只写脱敏日志。业务模块 MUST 只看到分类后的异常，以及网关抛出的业务异常（如余额不足的 `InsufficientCredits` 402、账号不存在的 `AccountNotFound`），这些业务异常 MUST 原样透传而不被归类为四类 LLM 失败。未配置的判定按 provider 是否需要密钥。不能确定原因的上游异常 SHALL 归为可重试的 `upstream_error`。

#### Scenario: 未配置密钥
- **WHEN** 当前 provider 需要密钥且没有配置可用密钥时调用任一函数
- **THEN** 分类为 `not_configured`，不发起请求

#### Scenario: 输出不合格
- **WHEN** 模型返回的内容不是合法 JSON
- **THEN** 分类为 `invalid_output`

#### Scenario: 下游只看到公共失败类别
- **WHEN** 上游分别返回 401 鉴权失败、404 模型不存在、400 请求参数错误、429 限流或 5xx 服务错误且业务接口调用失败
- **THEN** 业务接口均返回 502 `LLM_FAILED` 与 `details.reason = "upstream_error"`，不包含上游原文、地址或密钥

#### Scenario: 内容拦截不重试
- **WHEN** 模型返回 `finish_reason` 为 `content_filter`
- **THEN** 分类为 `upstream_error` 且只请求一次

#### Scenario: 余额不足不归为 LLM 失败
- **WHEN** 普通账号余额小于 1 时调用任一可计费业务接口
- **THEN** 接口返回 402 `INSUFFICIENT_CREDITS`，`details` 含当前余额与 `required: 1`，而不是 502/503

### Requirement: 用量记录
每次调用（成功、失败或超时）SHALL 向 PostgreSQL 的 `llm_usage_events` 表写入一行，保留时间、用途、模型、尝试次数、结果类别、提示和回答的 token 数以及 token 数是否为估算这些既有字段；同时 SHALL 补充总 token 数、reasoning token 数、cached token 数、耗时毫秒、解析后的 provider、失败细分原因（成功时为空）以及按本地价格表估算的费用与币种。响应没有 usage 时 token 数按字数估算并标记为估算。价格表缺失、非法或没有对应 provider/模型时费用与币种为空且不影响调用。已写入数据库的旧用量行 MUST 可继续被 `summarize` 读取，旧本地 `llm_usage.jsonl` MUST NOT 被读取；`summarize` 返回结构保持不变。写入失败 MUST NOT 影响业务结果；提示词、回答内容与密钥 MUST NOT 写入用量表。携带 `user_id` 的成功计费调用 SHALL 将用量行插入、余额扣减与 `usage` 积分流水写入同一 PostgreSQL 事务，任一步失败整体回滚（用量行也不写入）且业务结果仍正常返回；用量行的归一化 `total_tokens` 是扣费基数。

#### Scenario: 超时也记录
- **WHEN** 一次调用因超时被取消
- **THEN** `llm_usage_events` 表中多一行该调用的记录，结果类别为 `timeout`

#### Scenario: 估算标记
- **WHEN** 响应里没有 usage
- **THEN** 记录的 token 数被标记为估算，并作为成功计费调用的扣费基数

#### Scenario: 写入失败不影响结果
- **WHEN** 数据库用量写入失败（如写入注入错误）
- **THEN** 业务调用仍返回正常结果，只记录一条日志且日志不含连接串、凭据或提示词；成功计费调用同时回滚余额与积分流水，不留下部分状态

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

#### Scenario: 成功计费用的用量与流水原子关联
- **WHEN** 携带 `user_id` 的可计费用途成功调用
- **THEN** 用量行与一条 `usage` 积分流水在同一事务提交，流水 `usage_event_id` 等于该用量行 id，`balance_after` 等于扣后余额

### Requirement: 现有行为不变
保留业务接口（核心工作区、工作区 AI、点库与标签、场景模板与结构、选点、缺口追问、快照、导出、用户档案以及模型配置与连接测试）的请求、响应、错误码和测试断言 SHALL 保持不变，除本变更明确的积分计费新增语义（余额不足 402 `INSUFFICIENT_CREDITS`、经历整理按当前会话用户计费、后台建议任务新增 `insufficient_credits` 失败原因）外不改变既有失败语义；旧流程接口（resume-gen、optimization 及旧 `/api/jd/analyze`、`/api/match/*`、`/api/chat*`、`/api/gap/*`）已删除，不再属于本需求的承诺范围。`POST /api/experience/structure` 按 `workspace-ai` 契约改为 JSON `{raw_input}` 并返回项目信息与多条点草稿，且按当前登录会话用户计费；`call_llm` 改为调用网关并增加可选 `user_id` 参数透传。密钥边界、模型用途配置机制保持；`GET /api/config` 既有字段不变并新增 `provider`、`requires_api_key`、`llm_available`；业务接口本地免 Key 模型可正常调用，其余错误契约不变。

#### Scenario: 选点接口行为不变
- **WHEN** 当前 provider 需要密钥且没有配置密钥，且普通账号余额足够时调用简历选点接口
- **THEN** 仍返回 503 `LLM_NOT_CONFIGURED`，与变更前一致

#### Scenario: 旧密钥继续有效
- **WHEN** `.env` 中已有 `FLUXCV_API_KEY`
- **THEN** 服务端继续使用它，无需迁移

#### Scenario: 导入抽取接口按新契约
- **WHEN** 调用 `POST /api/experience/structure` 并提交 JSON `{raw_input}`
- **THEN** 按 `workspace-ai` 契约返回项目信息与多条点草稿；当前 provider 需要密钥且未配置时返回 503 `LLM_NOT_CONFIGURED`，余额不足时返回 402 `INSUFFICIENT_CREDITS`，其余接口行为不变

#### Scenario: 余额不足返回 402
- **WHEN** 普通账号余额小于 1 时调用任一可计费 AI 接口
- **THEN** 返回 402 `INSUFFICIENT_CREDITS` 而非 502/503，业务包装层不吞掉该错误
