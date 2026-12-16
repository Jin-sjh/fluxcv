# llm-management Specification

## Purpose
统一管理后端所有大模型调用：只经过一个入口，超时、重试、错误分类、用量记录和用途配置都在那里。密钥只在服务端读取，不进入接口响应、日志和用量记录。业务模块只关心业务结果。

## Requirements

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

### Requirement: 超时与重试
网关 SHALL 在一层统一执行超时和重试：超时是该用途的总时长（含重试和等待），尝试次数不超过该用途的配置；重试之间等待 2 秒、再等 4 秒。创建 SDK 客户端时 MUST 关闭 SDK 自身的重试，使尝试次数只由网关决定。

#### Scenario: 尝试次数受限
- **WHEN** 上游每次都失败，用途的最多尝试次数为 2
- **THEN** 只发起 2 次请求，然后返回上游错误分类

#### Scenario: 总超时
- **WHEN** 一次调用的总时长超过用途的超时
- **THEN** 调用被取消，分类为超时，不再重试

### Requirement: 密钥边界
API 密钥 MUST 只保存在服务端 `.env`（或仅用于单次测试的临时内存参数），MUST NOT 持久化到浏览器存储。接口响应、错误详情、日志和用量记录 MUST NOT 包含密钥值，也 MUST NOT 包含形如 `Bearer xxx` 或 `sk-...` 的令牌；网关日志 SHALL 把这些内容及本次临时传入的任意形态密钥替换为 `***`。`POST /api/config` SHALL 接受可选的 `api_key`、`base_url` 并写入 `.env`；`DELETE /api/config/api-key` SHALL 清除密钥；`POST /api/test-connection` SHALL 接受可选的 `api_key`、`base_url`、`model` 作为本次临时测试参数。

#### Scenario: 日志中不出现密钥
- **WHEN** 上游错误信息里含有已保存密钥或本次连接测试临时传入的密钥（包括非 `sk-` 形态）
- **THEN** 日志里该密钥被替换为 `***`，原始错误不出现在任何接口响应中

#### Scenario: 保存配置写入密钥与地址
- **WHEN** 受管理令牌保护的 `POST /api/config` 带有合法 `api_key`、`base_url`、`default_model` 和 `instructor_model`
- **THEN** 后端 `.env` 与运行时配置更新，响应中的 `has_api_key` 为 `true`，响应不包含密钥；后续连接测试和 LLM 调用无需重启即使用新值

#### Scenario: 保存时密钥留空不覆盖
- **WHEN** 已配置密钥后 `POST /api/config` 的 `api_key` 省略、为 `null` 或仅含空白
- **THEN** `.env` 与运行时中的原密钥保持不变

#### Scenario: 配置保存校验失败不落盘
- **WHEN** `POST /api/config` 提交含换行的 `api_key`、非法 `base_url` 或不符合模型名规则的模型
- **THEN** 返回 422 和固定中文错误消息，消息与日志不包含提交的密钥，`.env` 与运行时配置保持不变

#### Scenario: 清除密钥
- **WHEN** 受管理令牌保护的 `DELETE /api/config/api-key` 被调用
- **THEN** `.env` 中不再保留旧密钥值，`has_api_key` 变为 `false`，Base URL 与模型名保留；后续 LLM 调用按未配置密钥分类为 `not_configured`，重复调用仍成功

#### Scenario: 弹窗清除密钥需要二次确认
- **WHEN** 用户在模型配置弹窗点击清除密钥并取消，或确认清除
- **THEN** 取消时不发送清除请求且配置不变；确认后调用清除接口，密钥输入框清空并显示“未配置”，Base URL 与模型名保留

#### Scenario: 弹窗不回显已有密钥
- **WHEN** 后端已配置密钥时打开模型配置弹窗
- **THEN** 密钥输入框为空并显示“服务器已配置”；不修改密钥直接保存不会覆盖或清除已有密钥

#### Scenario: 连接测试使用未保存的表单值
- **WHEN** `POST /api/test-connection` 带有 `api_key`、`base_url`、`model` 或省略请求体
- **THEN** 带有字段时只使用这些临时值测试且不修改 `.env`、运行时配置或客户端缓存；字段省略时回退服务器已保存的值；`api_key` 为空或仅空白时回退已保存密钥；都没有密钥时返回 200 和“未提供 API 密钥”

#### Scenario: 连接测试错误不回显密钥
- **WHEN** 使用临时密钥或已保存密钥进行连接测试且上游失败
- **THEN** 接口返回固定中文错误消息，响应、错误详情、日志和用量记录中都不出现该密钥

#### Scenario: 配置读取接口不回显密钥
- **WHEN** 调用 `GET /api/config`
- **THEN** 响应只包含 `has_api_key` 布尔值，不包含密钥

### Requirement: 输出校验与失败分类
网关 SHALL 把结构化输出解析为指定的模型，并把失败分为 `not_configured`、`timeout`、`upstream_error`、`invalid_output` 四类。`invalid_output` 表示内容为空、不是合法 JSON 或不符合模型。原始上游文字 MUST NOT 放进异常的 `details`，只写日志。业务模块 MUST 只看到分类后的异常。

#### Scenario: 未配置密钥
- **WHEN** 没有配置 `FLUXCV_API_KEY` 时调用任一函数
- **THEN** 分类为 `not_configured`，不发起请求

#### Scenario: 输出不合格
- **WHEN** 模型返回的内容不是合法 JSON
- **THEN** 分类为 `invalid_output`

### Requirement: 用量记录
每次调用（成功、失败或超时）SHALL 追加一行 JSON 到 `DATA_DIR` 下的 `llm_usage.jsonl`，包含时间、用途、模型、尝试次数、结果类别、提示和回答的 token 数，以及 token 数是否为估算。响应没有 usage 时 token 数按字数估算，并标记为估算。写入失败 MUST NOT 影响业务结果。

#### Scenario: 超时也记录
- **WHEN** 一次调用因超时被取消
- **THEN** 用量文件里多一行，结果类别为 `timeout`

#### Scenario: 估算标记
- **WHEN** 响应里没有 usage
- **THEN** 记录的 token 数被标记为估算

#### Scenario: 写入失败不影响结果
- **WHEN** 用量文件不可写
- **THEN** 业务调用仍返回正常结果，只记录一条日志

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
- **THEN** 按 `workspace-ai` 契约返回项目信息与多条点草稿；未配置密钥时返回 503 `LLM_NOT_CONFIGURED`，其余接口行为不变

### Requirement: 删除无调用方的旧方法
`OpenAICompatibleClient` 的 `generate_stream`、`generate_async`、`generate_json`、`generate_json_async`，以及同步的 `JDParser.parse` SHALL 被删除；删除前 MUST 确认无调用方。

#### Scenario: 删除后仍可导入
- **WHEN** 删除这些方法后启动应用并运行全量测试
- **THEN** 应用可以导入，测试通过
