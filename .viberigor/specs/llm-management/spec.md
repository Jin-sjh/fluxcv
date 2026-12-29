# llm-management Specification

## Purpose
统一管理后端所有大模型调用：只经过一个入口，超时、重试、错误分类、用量记录和用途配置都在那里。密钥只在服务端读取，不进入接口响应、日志和用量记录。业务模块只关心业务结果。

## Requirements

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

### Requirement: 超时与重试
网关 SHALL 在一层统一执行超时和重试：超时是该用途的总时长（含重试和等待），尝试次数不超过该用途的配置；只重试可恢复的失败原因（超时、连接失败、限流、上游 5xx/未知上游错误、结构化输出无效），鉴权失败、模型不存在、请求参数错误、上下文超限和内容拦截 MUST NOT 重试。重试之间默认等待 2 秒、再等 4 秒；上游返回 `Retry-After` 时 SHALL 按该时长等待，且等待与重试 MUST NOT 越过用途总超时，越过时直接分类为超时。创建 SDK 客户端时 MUST 关闭 SDK 自身的重试，使尝试次数只由网关决定；适配层为兼容“模型拒绝 temperature”在一次尝试内做的去温度回退不算一次重试，也不等待。

#### Scenario: 尝试次数受限
- **WHEN** 上游每次都失败且属于可重试原因，用途的最多尝试次数为 2
- **THEN** 只发起 2 次请求，然后返回上游错误分类

#### Scenario: 总超时
- **WHEN** 一次调用的总时长超过用途的超时
- **THEN** 调用被取消，分类为超时，不再重试

#### Scenario: 不可重试错误不重试
- **WHEN** 上游返回 401 鉴权失败、404 模型不存在或 400 请求参数错误
- **THEN** 只发起 1 次请求，不再等待或重试，业务接口返回 502 `LLM_FAILED` 且 `details.reason` 为 `upstream_error`

#### Scenario: 限流遵守 Retry-After
- **WHEN** 上游返回 429 且响应头 `Retry-After` 为 3 秒，用途还剩尝试次数且总超时足够
- **THEN** 网关等待 3 秒后再发起下一次尝试；等待会超过总超时则不发起下一次并以超时结束

#### Scenario: 温度被拒只回退一次
- **WHEN** 未知模型首次请求因 temperature 被上游拒绝，随后去掉 temperature 的请求成功
- **THEN** 同一次网关尝试内只额外调用一次且不等待，最终返回成功

### Requirement: 密钥边界
API 密钥 MUST 只保存在服务端 `.env`（或仅用于单次测试的临时内存参数），MUST NOT 持久化到浏览器存储。接口响应、错误详情、日志和用量记录 MUST NOT 包含密钥值，也 MUST NOT 包含形如 `Bearer xxx` 或 `sk-...` 的令牌；网关日志 SHALL 把这些内容及本次临时传入的任意形态密钥替换为 `***`。`POST /api/config` SHALL 接受可选的 `api_key`、`base_url`、`provider` 并写入 `.env`；`DELETE /api/config/api-key` SHALL 清除密钥；`POST /api/test-connection` SHALL 接受可选的 `api_key`、`base_url`、`model`、`provider`、`instructor_model` 作为本次临时测试参数。所选 provider 不需要密钥时（Ollama/vLLM/回环地址），网关 SHALL 使用内部占位密钥调用 SDK，不把它当作真实密钥保存或回显；只有 provider 需要密钥且未配置时才按未配置处理。配置读取、保存和清除响应 SHALL 返回 `provider`（配置原始值）、`requires_api_key`、`llm_available` 与既有字段，MUST NOT 返回任何密钥或占位密钥。

#### Scenario: 日志中不出现密钥
- **WHEN** 上游错误信息里含有已保存密钥或本次连接测试临时传入的密钥（包括非 `sk-` 形态）
- **THEN** 日志里该密钥被替换为 `***`，原始错误不出现在任何接口响应中

#### Scenario: 保存配置写入密钥与地址
- **WHEN** 受管理令牌保护的 `POST /api/config` 带有合法 `api_key`、`base_url`、`provider`、`default_model` 和 `instructor_model`
- **THEN** 后端 `.env` 与运行时配置更新，响应中的 `has_api_key` 为 `true`、`provider` 为保存的配置值、`requires_api_key` 与 `llm_available` 与所选 provider 一致，响应不包含密钥；后续连接测试和 LLM 调用无需重启即使用新值

#### Scenario: 保存时密钥留空不覆盖
- **WHEN** 已配置密钥后 `POST /api/config` 的 `api_key` 省略、为 `null` 或仅含空白
- **THEN** `.env` 与运行时中的原密钥保持不变

#### Scenario: 配置保存校验失败不落盘
- **WHEN** `POST /api/config` 提交含换行的 `api_key`、非法 `base_url`、非法 `provider` 或不符合模型名规则的模型
- **THEN** 返回 422 和固定中文错误消息（非法 provider 为“服务提供商无效”），消息与日志不包含提交的密钥，`.env` 与运行时配置保持不变

#### Scenario: 清除密钥
- **WHEN** 受管理令牌保护的 `DELETE /api/config/api-key` 被调用
- **THEN** `.env` 中不再保留旧密钥值，`has_api_key` 变为 `false`，Base URL、provider 与模型名保留；若当前 provider 需要密钥，后续 LLM 调用按未配置密钥分类为 `not_configured` 且 `llm_available` 为 `false`，重复调用仍成功；若当前 provider 不需要密钥，`llm_available` 保持 `true` 且 LLM 仍可调用

#### Scenario: 弹窗清除密钥需要二次确认
- **WHEN** 用户在模型配置弹窗点击清除密钥并取消，或确认清除
- **THEN** 取消时不发送清除请求且配置不变；确认后调用清除接口，密钥输入框清空并显示“未配置”，Base URL 与模型名保留

#### Scenario: 弹窗不回显已有密钥
- **WHEN** 后端已配置密钥时打开模型配置弹窗
- **THEN** 密钥输入框为空并显示“服务器已配置”；不修改密钥直接保存不会覆盖或清除已有密钥

#### Scenario: 连接测试使用未保存的表单值
- **WHEN** `POST /api/test-connection` 带有 `api_key`、`base_url`、`model`、`provider` 或 `instructor_model`，或省略请求体
- **THEN** 显式给出字段时只使用这些临时值测试且不修改 `.env`、运行时配置或客户端缓存；字段省略时回退服务器已保存的值；`api_key` 为空或仅空白时回退已保存密钥；provider 不需要密钥时不要求填写密钥；都需要密钥且都没有密钥时返回 200 和“未提供 API 密钥”

#### Scenario: 连接测试错误不回显密钥
- **WHEN** 使用临时密钥或已保存密钥进行连接测试且上游失败
- **THEN** 接口返回固定中文错误消息，响应、错误详情、日志和用量记录中都不出现该密钥

#### Scenario: 配置读取接口不回显密钥
- **WHEN** 调用 `GET /api/config`
- **THEN** 响应包含 `has_api_key` 布尔值与 `base_url`、`provider`、`default_model`、`instructor_model`、`requires_api_key`、`llm_available`，不包含密钥

#### Scenario: 本地模型无密钥可保存和调用
- **WHEN** `POST /api/config` 选择 `ollama` 或 `vllm`（或 Base URL 为本机回环地址），不提供 `api_key`，随后连接测试并调用 LLM
- **THEN** 保存成功，`has_api_key` 为 `false`、`requires_api_key` 为 `false`、`llm_available` 为 `true`；连接测试与正常 LLM 调用成功，不返回 503 `LLM_NOT_CONFIGURED`，响应与日志不出现内部占位密钥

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

### Requirement: 删除无调用方的旧方法
`OpenAICompatibleClient` 的 `generate_stream`、`generate_async`、`generate_json`、`generate_json_async`，以及同步的 `JDParser.parse` SHALL 被删除；删除前 MUST 确认无调用方。

#### Scenario: 删除后仍可导入
- **WHEN** 删除这些方法后启动应用并运行全量测试
- **THEN** 应用可以导入，测试通过

### Requirement: 厂商档案与请求适配
系统 SHALL 按配置的 provider（`auto`、`openai`、`moonshot`、`deepseek`、`ollama`、`vllm`、`custom`）与 Base URL、模型名解析厂商档案和模型能力，不要求业务模块或路由感知厂商差异。`auto` SHALL 根据 Base URL 主机名识别，无法识别时使用通用 OpenAI 兼容档案；显式 provider 覆盖主机名识别。能力档案 SHALL 决定是否发送 temperature、发送该值时是调整、固定还是省略、token 上限字段名（`max_tokens` 或 `max_completion_tokens`）以及是否支持 `response_format` JSON 模式。`FLUXCV_PROVIDER` 默认 `auto`；启动时或保存时非法取值 MUST 被拒绝。新增 OpenAI 兼容厂商 SHALL 只需增加档案，不修改路由与业务模块；非 OpenAI 兼容协议通过同一适配契约扩展，不在本能力首版范围内。

#### Scenario: 自动识别厂商档案
- **WHEN** `FLUXCV_PROVIDER` 为 `auto` 且 Base URL 为 `https://api.moonshot.cn/v1`、模型为 `kimi-k2.6`
- **THEN** 解析为 Moonshot 档案，请求不发送 `temperature`，不触发温度回退，仍发送 `max_tokens`

#### Scenario: 推理模型的 token 字段
- **WHEN** 使用 OpenAI 档案且模型为 `o1` 或 `gpt-5` 系列
- **THEN** 请求不发送 `temperature`，token 上限使用 `max_completion_tokens` 字段

#### Scenario: JSON 模式按档案决定
- **WHEN** 调用方显式要求 JSON 模式，档案支持 `json_object`
- **THEN** 请求携带 `response_format: {"type": "json_object"}`；档案不支持时请求不携带该字段，结构化解析仍由提示词与 JSON 提取兜底

#### Scenario: 未知模型温度被拒
- **WHEN** 未知模型的档案允许调整温度，首次请求因 temperature 被上游拒绝且去掉 temperature 后成功
- **THEN** 本次调用成功，只额外重试一次，不跨调用记忆该模型的能力

#### Scenario: 非法 provider
- **WHEN** 启动时 `FLUXCV_PROVIDER` 为非法值，或 `POST /api/config` 提交非法 `provider`
- **THEN** 启动时报错不进入服务；接口返回 422 固定消息“服务提供商无效”

### Requirement: 配置持久化与跨进程可见
配置加载优先级 SHALL 为进程环境变量 > `.env` > 代码默认值；`.env` 中未被进程环境变量设置的键 SHALL 进入运行时配置（包括 `LLM_PURPOSE_*` 覆盖）。保存或清除配置 SHALL 原子写入 `.env`、更新当前进程运行时值并重置 LLM 客户端缓存；其他进程在配置接口或 LLM 调用的下一个请求 SHALL 通过文件签名（路径、mtime_ns、大小）检测到 `.env` 变化并刷新运行时值，不覆盖进程环境变量提供的键。`.env` 中被删除且未被进程环境变量设置的键 SHALL 恢复默认值或清空。可选价格表路径由 `FLUXCV_PRICING_FILE` 指定，未设置时取 `.env` 同目录的 `llm-pricing.json`。

#### Scenario: 进程环境变量优先
- **WHEN** 进程环境变量设置 `DEFAULT_MODEL=env-model`，同时 `.env` 写有 `DEFAULT_MODEL=file-model`
- **THEN** 服务端运行时与 `GET /api/config` 使用 `env-model`

#### Scenario: 保存后另一读取者看到
- **WHEN** 进程 A 通过 `POST /api/config` 保存新模型或密钥写入 `.env`，进程 B 未被设置对应进程环境变量且仍持有旧基线
- **THEN** 进程 B 在下一次配置接口或 LLM 调用前检测到文件变化，刷新运行时并重置客户端，读到新值且无需重启

#### Scenario: 删除键恢复默认
- **WHEN** `.env` 中删除 `FLUXCV_BASE_URL` 或 `FLUXCV_API_KEY` 且进程环境变量未设置它们
- **THEN** 下一次刷新后 Base URL 恢复默认值、密钥为空，`has_api_key` 为 `false`

#### Scenario: 运行中非法 provider 忽略
- **WHEN** 另一个进程把 `.env` 中的 `FLUXCV_PROVIDER` 写成非法值，其他合法键同时变化
- **THEN** 刷新记录告警并保持上一个合法 provider，其余合法键照常生效

### Requirement: 连接测试逐模型结果
`POST /api/test-connection` SHALL 保留 `success`、`timestamp`、`config`（`base_url` 与主模型 `model`）、`error`、`response`、`model_used`、`error_type` 这些既有顶层字段，并新增 `results` 数组，逐项包含 `role`、`model`、`success`、`response`、`error`、`error_type`、`latency_ms`。未传 `model` 时 SHALL 测试已保存的默认模型与结构化输出模型（后者非空且与默认模型不同时，角色分别为 `default` 与 `instructor`）；传 `model` 且传非空 `instructor_model` 且两者不同时 SHALL 测试这两个草稿模型；只传 `model` 时保持只测该模型。两个目标 SHALL 并发执行，任一失败不影响收集另一结果；顶层 `success` 仅在所有目标成功时为 `true`。调用成功即算连接成功，不要求回复内容非空。错误提示 MUST 为固定中文文案，按失败原因映射，不包含上游原文、地址或密钥；测一个模型失败时顶层 `error` 为该固定文案，测两个模型失败时 SHALL 指明是默认模型还是结构化输出模型及对应模型名和原因。连接测试 MUST NOT 修改配置或文件；每次测试调用记录一条用量行。

#### Scenario: 未传模型测两个模型
- **WHEN** 已保存的默认模型与结构化输出模型不同，请求体为空
- **THEN** 两个模型都被测试并出现在 `results`（角色 `default` 和 `instructor`），两者都成功时顶层 `success` 为 `true`、`response` 为“连接成功”、`model_used` 为默认模型，`config` 仍只含 `base_url` 与主模型

#### Scenario: 测试草稿的双模型
- **WHEN** 请求体带 `model` 与不同的 `instructor_model`（以及可选的 `provider`、`base_url`、`api_key`）
- **THEN** 两个草稿模型都被测试并返回两条 `results`，`.env`、运行时配置与客户端缓存不被修改

#### Scenario: 只传模型保持单模型
- **WHEN** 请求体只带 `model` 而未带 `instructor_model`
- **THEN** 只测试该模型，`results` 只有一条 `role` 为 `default` 的记录，行为与变更前兼容

#### Scenario: 部分失败
- **WHEN** 默认模型成功而结构化输出模型返回 404 模型不存在
- **THEN** 顶层 `success` 为 `false`、`error_type` 为 `upstream_error`、`error` 同时包含“结构化输出模型”、该模型名与固定提示“模型 '<名称>' 不存在或不可用”，`results` 同时包含成功与失败项，不出现上游原文或密钥

#### Scenario: 空回复仍算成功
- **WHEN** 上游请求正常返回但 `content` 为空字符串
- **THEN** 该目标 `success` 为 `true`，连接测试成功

#### Scenario: 本地模型免密钥测试
- **WHEN** 当前 provider 不需要密钥（如 `ollama` 或回环 Base URL）且没有保存密钥，请求体不带 `api_key`
- **THEN** 连接测试照常发请求并返回成功，不出现“未提供 API 密钥”

#### Scenario: 固定错误提示
- **WHEN** 上游依次返回 401 鉴权失败、429 限流、400 参数错误、上下文超限或连接超时
- **THEN** `results` 与顶层 `error` 使用对应固定中文提示，不包含上游原始错误文本、地址或密钥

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