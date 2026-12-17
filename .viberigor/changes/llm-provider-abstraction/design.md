# Design

## Context

现状与依据（行号按当前 `main`，阶段 1 提交 `8f2ec88`）：

- 业务调用链是 `modules/* → routes → app/services/llm_gateway.py → llm_service.py → openai SDK`。网关对外只有 `structured`、`text`、`text_sync`、`check_connection` 四个函数（`backend/app/services/llm_gateway.py:263-369`），业务模块不直接碰客户端。
- 网关没有厂商抽象：`_request_kwargs` 总是带 `temperature`（`llm_gateway.py:163-175`），被拒后由 `_create_async_with_fallback` / `_create_sync_with_fallback` 按错误文本是否含 `"temperature"` 重试（`llm_gateway.py:182-202`）；没有 provider/模型能力的概念。
- 错误只在网关分成四类 `not_configured` / `timeout` / `upstream_error` / `invalid_output`（`llm_gateway.py:37-73`）。细分原因靠字符串匹配：`routes/config.py:150-166` 匹配 `"401"`、`"404"`、`"model"`、`"temperature"`、`"connect"`；`resume_selection/llm.py:28,45-53` 和 `data_entry/experience_service.py:36,57-61` 匹配 `_INVALID_OUTPUT_HINTS`。
- 本地模型没有无 Key 路径：`llm_service.py:55-56,72-73` 与 `resume_selection/llm.py:65-66` 都要求 `settings.FLUXCV_API_KEY` 非空；`GET /api/config` 只返回 `has_api_key`（`routes/config.py:77-83`），工作区用 `has_api_key === true` 判断 AI 入口（`frontend/src/app/workspace/page.tsx:131`）。
- 配置持久化：`model_config.py:72-124` 把配置原子写进 `.env`，同时改当前进程 `settings` / `os.environ` 并 `reset_clients()`；`app/config.py:15-27` 启动时手工解析 `.env` 并写入 `os.environ`，再 `load_dotenv(override=True)`，即 `.env` 强制覆盖进程环境变量，且运行中的其他进程看不到保存后的变更。
- 连接测试：`routes/config.py:98-169` 只测默认模型（除非请求显式给 `model`），空回复按成功；临时测试带任意覆盖时 `llm_gateway.check_connection` 用一次性 `llm_service.create_async_client(api_key, base_url)` 并在 `finally` 关闭（`llm_gateway.py:338-369`）。
- 用量：`llm_usage.record` 只记录 prompt/completion token（`llm_usage.py:29-64`），不读 `completion_tokens_details` / `prompt_tokens_details`，没有耗时、provider 和费用。
- SDK 事实：`backend/venv` 安装的是 `openai 3.70.0`。异常层级含 `APIError → APIStatusError → AuthenticationError / PermissionDeniedError / NotFoundError / BadRequestError / RateLimitError / InternalServerError / UnprocessableEntityError`，以及 `APITimeoutError`、`APIConnectionError`、`ContentFilterFinishReasonError`、`LengthFinishReasonError`（`openai` 包实际导出）；`CompletionUsage` 字段含 `prompt_tokens`、`completion_tokens`、`total_tokens`、`prompt_tokens_details.cached_tokens`、`completion_tokens_details.reasoning_tokens`（`openai.types.CompletionUsage` 实测）。现有客户端已设 `max_retries=0`（`llm_service.py:58-62,75-79,93-96`）。
- 前端现状：模型配置弹窗字段为密钥 / Base URL / 默认模型 / 结构化输出模型（`model-config-modal.tsx:245-370`），测试连接发送 `api_key`、`base_url`、`model`（`150-175`）并只读顶层 `success/error/response`；`useModelConfig.ts:63-78` 保存时把空的结构化输出模型填成默认模型。
- 测试现状：`backend/tests/test_llm_gateway.py` 用 `types.SimpleNamespace` 假响应（`27-33`），断言温度/`max_tokens`/`response_format`（`139-168,251-279`）；`test_llm_config_routes.py:509-573` 用普通 `RuntimeError("Error code: 401/404/...")` 测固定中文提示；`test_no_business_module_builds_or_calls_a_client`（`test_llm_gateway.py:373-387`）只允许 `llm_service.py` 和 `llm_gateway.py` 出现 SDK 调用。
- 归档经验：
  - `archive/2026-12-15-llm-management/knowledge.md`：超时只能有一个所有者，总预算要覆盖重试与退避；测试全部打桩、不用真实 Key。本次保持网关单一超时/重试所有者，适配层不自己 sleep 或重试。
  - `archive/2026-12-16-workspace-ai/knowledge.md`：对外错误只给分类和固定中文提示，上游原文只进脱敏日志。本次路由改为按 `cause` 映射固定文本，不再看 `detail`。
  - `archive/2026-12-16-model-config/knowledge.md`：密钥边界、`.env` 原子写入、临时连接测试走一次性客户端并关闭、缓存失效；QA 用隔离 env/data 副本和 mock LLM。本次继续沿用这些边界。

## Goals / Non-Goals

**Goals:**
- 协议无关的 LLM 请求 / 响应 / 用量 / 错误契约；OpenAI SDK 只做传输层。
- 厂商 / 模型差异由可声明的能力档案表达，新增 OpenAI 兼容厂商只加档案；非 OpenAI 兼容协议预留同一适配契约。
- 本地模型（Ollama/vLLM/回环地址）无 Key 可用；可用性不再等同于 `FLUXCV_API_KEY` 非空。
- 错误按 SDK 异常类型/状态码映射，路由和业务模块不做上游文字匹配；超时、重试、退避仍只在网关。
- 连接测试覆盖默认与结构化输出模型；配置优先级明确且保存后对其他进程可见；用量补充 reasoning/cached token、耗时、provider、费用估算。

**Non-Goals:**
- 不做多套配置 / 多 profile 切换、前端布局重做、流式输出、工具调用、多模态、embedding/rerank。
- 首版不实现 Anthropic 原生 Messages、Gemini 原生协议等非 OpenAI 兼容适配器。
- 不引入 LiteLLM 或新的第三方 LLM SDK；不做在线价格拉取。
- 不调用真实 LLM 做测试，不提交 `.env`、密钥或修改 `backend/data/` 业务数据。
- 不改变业务接口路径、错误码、`details.reason` 四类取值和用途表默认值。

## Impact Analysis

- **Direct changes**:
  - 新增 `backend/app/services/llm_errors.py`：`GatewayError`（业务模块继续从 `llm_gateway` 导入）、公共 `KIND_*` 与细分 `CAUSE_*`、映射表、固定文案、`failure_text`。
  - 新增 `backend/app/services/llm_profiles.py`：`ProviderProfile`、`ModelCapabilities`、`TemperaturePolicy`、内置档案、host 识别、模型规则解析、回环地址与 Key 需求判断、`api_key_placeholder`、provider 校验。
  - 新增 `backend/app/services/llm_adapter.py`：`LLMRequest`、`LLMResponse`、`LLMUsage`、`LLMAdapter` 协议、`OpenAICompatibleAdapter`（请求构造、温度回退、usage 提取、finish_reason 处理、SDK 异常分类）。
  - 修改 `backend/app/services/llm_gateway.py`：只做用途解析、client/adapter 装配、超时/重试/退避（含 `retry_after`）、结构化解析、脱敏日志、用量记录、`check_connection`；保留对外四个函数签名、`_pause_async` / `_pause_sync` / `_backoff` 名称供测试替换。
  - 修改 `backend/app/services/llm_service.py`：按 provider 档案解析 Key 需求与占位 Key；保留 `get_async_openai_client`、`get_sync_openai_client`、`create_async_client(api_key, base_url=None)`、`reset_clients` 签名。
  - 修改 `backend/app/services/llm_usage.py`：`record` 增加可选字段（总 token、reasoning/cached token、耗时、provider、结果原因、费用/币种）并兼容旧调用；新增本地价格表读取与费用估算；`summarize` 返回键不变。
  - 修改 `backend/app/config.py`：加载改为进程环境变量优先于 `.env`（`load_dotenv(override=False)`），记录启动时的进程环境变量键集合与 `.env` 快照；新增 `FLUXCV_PROVIDER`、`FLUXCV_PRICING_FILE`；新增按 `.env` 文件签名（路径、mtime_ns、size）刷新的 `refresh_settings_from_env_file()`，只更新非进程环境变量提供的键，文件里删除的键恢复默认值，非法 provider 忽略并告警。
  - 修改 `backend/app/services/model_config.py`：`save_config` 支持可选 `provider`；保存/清除后更新 `.env`、`settings`、`os.environ`、文件签名并 `reset_clients()`；调用前按文件签名同步外部进程写入的配置。
  - 修改 `backend/app/models/model_config.py`：新增 provider 合法值校验与 `PROVIDER_ERROR` 固定文案；`ModelConfigRequest`、`TestConnectionRequest` 增加可选 `provider`；`TestConnectionRequest` 增加可选 `instructor_model`（草稿中的结构化输出模型，供弹窗测试未保存值）。
  - 修改 `backend/app/routes/config.py`：`_config_payload` 增加 `provider`（原始配置值）、`requires_api_key`、`llm_available`；连接测试测试默认与结构化输出模型并返回 `results`；错误提示按 `cause` 的固定表生成；清除所有上游文字匹配。
  - 修改 `backend/app/modules/resume_selection/llm.py`、`backend/app/modules/data_entry/experience_service.py`：删除 `_INVALID_OUTPUT_HINTS` / `_classify` 字符串匹配和 `call_llm` 的 Key 预检查；只按 `GatewayError.kind` 映射 503/502。
  - 修改 `backend/app/main.py`：启动时校验 `FLUXCV_PROVIDER` 合法（非法直接 `ValueError`，不带着坏配置启动），日志输出解析后的 provider 和可用性（不含 Key）。
  - 修改 `backend/API.md`、`backend/.env.example`。
  - 前端：`frontend/src/types/index.ts`（配置与连接测试新字段）、`frontend/src/hooks/useModelConfig.ts`、`frontend/src/components/model-config-modal.tsx`（provider 选择、免 Key 提示、发送草稿的 `instructor_model`、逐模型测试结果）、`frontend/src/app/workspace/page.tsx`（AI 可用性改读 `llm_available`）。
  - 测试：`backend/tests/test_llm_gateway.py`（更新 SDK 客户端白名单加入 `llm_adapter.py`，新增错误映射/重试/重试间隔/本地无 Key/用量测试）、新增 `test_llm_profiles.py` 与 `test_llm_adapter.py`（覆盖 6 个档案的差异、错误映射、请求构造）、`test_llm_config_routes.py`（401/404 等改用 SDK 异常类型，更新 config 精确断言和双模型断言，新增 provider、本地无 Key、双模型连接测试）、`test_model_config_service.py`、`test_llm_usage.py`、`conftest.py`（用空临时 `FLUXCV_ENV_FILE` 隔离本机 `.env`）。
  - 规格变更：`llm-management`（统一入口白名单、错误分类、重试、密钥边界、连接测试、用量、密钥边界文案）、`workspace-ai`（AI 入口按可用性显示）、`core-workspace`（无 Key 表述改为未配置可用 LLM）、`resume-selection` 与 `gap-fill`（“未配置 Key”改为需要 Key 的服务未配置）。
- **Upstream / downstream and interfaces**:
  - `GET /api/config` 响应 `config`：新增 `provider`（**配置里的原始值**：`auto` 或显式档案 id，不回传自动解析后的档案）、`requires_api_key`（当前 provider/base_url 是否需要密钥）、`llm_available`（布尔）；既有 `base_url`、`default_model`、`instructor_model`、`has_api_key` 不变。类别：兼容（只增字段）。依赖方：`frontend/src/hooks/useModelConfig.ts`、`frontend/src/app/workspace/page.tsx`、`backend/tests/test_llm_config_routes.py`。
  - `POST /api/config` 请求：新增可选 `provider`（省略/空白保持当前值；非法值 422 `服务提供商无效`）；响应 `config` 同上新增字段。类别：兼容。依赖方：模型配置弹窗。
  - `POST /api/test-connection` 请求：新增可选 `provider` 与 `instructor_model`；响应保留 `success`、`timestamp`、`config {base_url, model}`、`error`、`response`、`model_used`、`error_type`，新增 `results` 数组（每项 `role`、`model`、`success`、`response`、`error`、`error_type`、`latency_ms`）。行为变化：未传 `model` 时同时测试已保存的默认模型与结构化输出模型（不同时）；传 `model` 且同时传 `instructor_model` 且两者不同时，测试草稿的两个模型；只传 `model`（旧调用方）保持只测单模型。两者都成功顶层才 `success=true`。类别：兼容 + 行为变化（已由提案确认；单模型配置或只传 `model` 的调用行为不变）。依赖方：模型配置弹窗、现有配置路由测试。
  - 业务接口（`resume-selection`、`gap-fill`、`experience/structure`）错误契约：503 `LLM_NOT_CONFIGURED`、502 `LLM_FAILED` 与 `details.reason` 四类不变。行为变化：需要 Key 的 provider 未配置仍 503；本地免 Key provider 配置后不再返回 503。依赖方：工作区 AI 前端（只按 `reason` 显示固定提示）。
  - 环境变量 / `.env`：新增 `FLUXCV_PROVIDER`（默认 `auto`）与 `FLUXCV_PRICING_FILE`（可选）；既有 `FLUXCV_API_KEY`、`FLUXCV_BASE_URL`、`DEFAULT_MODEL`、`INSTRUCTOR_MODEL`、`LLM_PURPOSE_*` 不变。类别：行为变化——进程环境变量优先于 `.env`（原为 `.env` 强制覆盖）；已有只写 `.env` 或只写进程变量的部署不受影响，同时写两处且值不同的部署以进程变量为准（已由提案确认）。依赖方：`app/config.py`、部署环境、测试 `conftest.py`。
  - 内部契约：`llm_gateway` 四个函数签名、`GatewayError(kind, detail)` 构造、`.kind` / `.detail` 保持；`GatewayError` 新增 `cause`、`retryable`、`retry_after`、`http_status`。`llm_service` 四个函数签名保持。类别：兼容（只增属性）。依赖方：`resume_selection/llm.py`、`experience_service.py`、`tests/test_llm_*.py`。
  - 用量文件 `DATA_DIR/llm_usage.jsonl`：追加字段，旧行可读，`summarize` 返回结构不变。类别：兼容。依赖方：读取用量文件的脚本/人工排查。
- **Existing data and state**:
  - `backend/.env` 既有配置无需迁移；新变量可选；仍不进入版本库。已有的真实密钥不读取、不打印、不提交。
  - `DATA_DIR/llm_usage.jsonl` 旧行保留，新行多字段；不重写旧文件。
  - 价格表文件可选，不存在时费用为 `null`；不新建必填数据文件。
  - 运行期状态：`settings`、`llm_service` 客户端缓存与 `.env` 文件签名/快照；保存/清除配置或检测到 `.env` 变更后重置客户端。
  - 不涉及 `backend/data/` 业务数据、不改快照/档案/点库结构；`frontend/dist` 属于本地开发产物，不提交。

## Decisions

### D1. 服务层拆分与依赖方向

- 新增 `llm_errors.py`、`llm_profiles.py`、`llm_adapter.py`，放在 `backend/app/services/`，沿用现有扁平命名（`llm_*.py`）。
- 职责：`llm_errors` 定义错误与文案（不依赖其他 app 模块）；`llm_profiles` 只做数据与解析（纯函数，不读 settings）；`llm_adapter` 负责 SDK 适配（只依赖 `openai`、`httpx`、`llm_errors`、`llm_profiles`，不导入网关/服务）；`llm_service` 客户端工厂 + Key 解析（依赖 `config`、`llm_profiles`、`llm_errors`）；`llm_gateway` 编排。依赖方向保持 `routes → modules → services`，无环；无跨调用可变状态，客户端缓存只由 `llm_service` 持有。
- `test_no_business_module_builds_or_calls_a_client` 白名单扩为 `llm_service.py`、`llm_adapter.py`、`llm_gateway.py`，并更新 `llm-management` 规格场景；业务模块仍不得出现客户端构造或 `chat.completions`。
- 放弃：把适配代码全部塞进 `llm_gateway.py`（职责混杂、单文件过大）；把 adapter 放进 `llm_service.py`（客户端工厂与协议适配耦合）。不选每家一个适配器类：目标厂商均为 OpenAI 兼容协议，差异是参数与能力而非传输协议。

### D2. 适配契约

- `LLMRequest`（frozen dataclass）：`model`、`messages`、`temperature: Optional[float]`、`max_tokens: Optional[int]`、`json_mode: bool`、`timeout: Optional[float]`（仅同步路径用于 `client.with_options(timeout=...)`）。
- `LLMUsage`：`prompt_tokens`、`completion_tokens`、`total_tokens`、`reasoning_tokens`、`cached_tokens`，全部可空。`LLMResponse`：`content: str`、`finish_reason: Optional[str]`、`usage: LLMUsage`。
- `LLMAdapter` 协议：`provider: str`、`async chat(request) -> LLMResponse`、`chat_sync(request) -> LLMResponse`。首版唯一实现 `OpenAICompatibleAdapter(profile, async_client_getter, sync_client_getter)`；客户端由 `llm_service` 获取，适配器不自行 `OpenAI(...)`，便于沿用现有测试打桩方式。
- 适配器建请求：按模型能力档案决定是否发送 `temperature`、token 上限字段名、是否发送 `response_format`：
  - 温度策略：`adjustable` 发送调用方给的温度；`omit` 不发送；`fixed(value)` 发送固定值（枚举保留，首版内置规则未使用）。
  - token 字段：默认 `max_tokens`；OpenAI 推理模型用 `max_completion_tokens`。
  - `response_format`：仅当 `json_mode=True` 且档案 `supports_json_object=True` 时发送 `{"type":"json_object"}`；否则不发送，结构化输出仍由提示词 + `extract_json_from_content` 兜底（现有 `structured()` 本来就传 `json_mode=False`）。
- 响应归一化：`content = response.choices[0].message.content or ""`（缺 `choices`/`message` 视为 `upstream_error`）；`finish_reason` 用 `getattr(..., None)` 兼容测试假对象；`finish_reason == "content_filter"` 抛 `cause=content_filter`；usage 用 `getattr` 逐层读取，缺失为 `None`，不因假对象缺 `usage` 报错。
- 温度回退（无状态）：仅在适配器内部保留现有兼容行为——每次调用最多判断一次“温度被拒”，去掉 `temperature` 重试一次，不跨调用记忆、不写任何缓存/持久化；成功则本次返回成功，仍失败才映射 `cause=temperature_rejected`。识别顺序：SDK `BadRequestError` 先看结构化的 `param/code`（含 `body.error.param`、`body.error.code`）；结构化字段缺失时，以及为兼容现有非 SDK `RuntimeError` 测试，才回退检查错误文本是否含 `temperature`。这是适配层的协议兼容探测，不参与公共 `kind`/`cause` 分类，不进入路由或业务模块（对应验收 1 的括号澄清与验收 2）。
- `structured()` 仍按现有行为传 `json_mode=False`，`response_format` 只在调用方显式 `json_mode=True` 且档案支持时发送（当前业务只有 `text(..., json_mode=True)` 会用到，测试覆盖该分支）。`supports_json_object` 是能力档案的一部分，不为它改动 `structured()` 的现有行为。
- 放弃：仅靠档案不做运行时回退（未知模型仍会失败）；记住温度被拒的模型（引入跨调用状态和清理逻辑，验收只要求单次调用回退一次）；把温度回退做成通用重试循环（会多计一次尝试和退避，违背当前单次内部回退语义）。

### D3. Provider 档案与自动识别

| id | 名称 | 默认 Base URL | 是否要求 Key | 自动识别 host | 模型能力规则 |
|---|---|---|---|---|---|
| `openai` | OpenAI | `https://api.openai.com/v1` | 是 | `api.openai.com` | `^o[134](-|$)`、`^gpt-5`：温度 `omit`、token 字段 `max_completion_tokens`；默认 `max_tokens`、支持 `json_object` |
| `moonshot` | Moonshot (Kimi) | `https://api.moonshot.cn/v1` | 是 | `api.moonshot.cn` | `^kimi-k2\.6`：温度 `omit`；默认 `max_tokens`、`json_object` 不支持（保守） |
| `deepseek` | DeepSeek | `https://api.deepseek.com/v1` | 是 | `api.deepseek.com` | `^deepseek-reasoner`：温度 `omit`；默认 `max_tokens`、`json_object` 不支持（保守） |
| `ollama` | Ollama | `http://localhost:11434/v1` | 否 | 回环 host 且端口 11434 | 默认 `adjustable`、`max_tokens` |
| `vllm` | vLLM | `http://localhost:8000/v1` | 否 | 仅显式选择或回环地址回退 | 默认 `adjustable`、`max_tokens` |
| `custom` | 自定义 OpenAI 兼容 | —（沿用已填 Base URL） | 远程需要；回环地址免 Key | 无法匹配的远程 host；未命中 ollama 的回环 host | 默认 `adjustable`、`max_tokens` |

- 配置值增加 `FLUXCV_PROVIDER`，取值 `auto`（默认）或上表档案 id。`auto`/空白按 Base URL host 解析；显式 provider 覆盖 host 识别（用于端口不标准的 vLLM 或自定义）。非法值在启动和 API 校验时拒绝。
- 回环判定：`urlsplit(base_url).hostname` 属于 `localhost`、`127.0.0.1`、`::1`。`requires_api_key` 计算规则：`ollama`/`vllm` 恒为否；`custom` 在回环地址为否、远程为是；`openai`/`moonshot`/`deepseek` 恒为是。
- 免 Key 时传给 SDK 的占位密钥统一为 `"not-needed"`（`api_key_placeholder`），不是真实密钥，不参与脱敏替换规则之外的展示；`llm_redact` 不会把占位符当密钥输出到响应（响应本来就不含 key）。若用户为本地服务保存了 key，照常传给 SDK。
- 模型规则按正则顺序匹配，首个命中的覆盖 base 能力；未知模型用 base 能力；能力只由档案 + 模型名决定，没有运行时学习状态。
- 放弃：按模型名模糊判断所有厂商（会把普通 OpenAI 模型的 temperature 也去掉）；把 JSON 模式支持对全部厂商默认打开（未验证的厂商可能 400）；为每个厂商维护独立配置结构（超出单配置范围）。

### D4. 统一错误模型与重试

`GatewayError` 保留 `.kind` 为对外四类，新增 `.cause`、`.retryable`、`.retry_after`、`.http_status`；构造保持 `GatewayError(kind, detail="")` 可用：省略 `cause` 时若 `kind` 是合法 cause 则取同值，否则取 `upstream_error`；`retryable` 按 cause 表推导；`http_status`/`retry_after` 默认 `None`。

- `http_status`：来自 SDK 的 `APIStatusError.status_code`；`timeout`、`connection_error`、`not_configured`、`invalid_output`、非 SDK 未知异常为 `None`；`temperature_rejected` 若来源于带状态的 SDK 异常则取该状态码，否则 `None`。
- `retry_after`：只从 `RateLimitError.response.headers["retry-after"]` 解析；纯数字按秒（允许小数），HTTP-date 用 `email.utils.parsedate_to_datetime` 转成距当前时间的秒数，负值归 0；其他异常、缺失或解析失败为 `None`。

| cause | 来源 | public kind | retryable | http_status | 备注 |
|---|---|---|---|---|---|
| `not_configured` | 档案要求 Key 且无 Key | `not_configured` | 否 | `None` | 不发请求 |
| `timeout` | `APITimeoutError`、`httpx.TimeoutException`、网关总超时 | `timeout` | 是 | `None` | 尝试次数受用途限制 |
| `connection_error` | `APIConnectionError`、`httpx.TransportError`（非超时） | `upstream_error` | 是 | `None` | |
| `rate_limited` | `RateLimitError`（429） | `upstream_error` | 默认是；`code == "insufficient_quota"` 时否 | 429 | 读 `Retry-After` |
| `auth_failed` | `AuthenticationError`（401）、`PermissionDeniedError`（403） | `upstream_error` | 否 | 401/403 | |
| `model_not_found` | `NotFoundError`（404） | `upstream_error` | 否 | 404 | 连接测试文案含模型名 |
| `bad_request` | `BadRequestError`（400）、`UnprocessableEntityError`（422）及其他 4xx | `upstream_error` | 否 | 对应状态码 | |
| `temperature_rejected` | 适配层识别温度被拒（含通用异常文本兼容） | `upstream_error` | 否 | SDK 异常取状态码，否则 `None` | 去掉温度重试一次后仍失败才抛出 |
| `context_length` | `BadRequestError` 且 `body.error.code`/`exc.code` 为上下文超限值（如 `context_length_exceeded`） | `upstream_error` | 否 | 400 | 只读结构化 code，不按自由文本匹配 |
| `content_filter` | `finish_reason == "content_filter"` 或 `ContentFilterFinishReasonError` | `upstream_error` | 否 | `None`/对应状态码 | |
| `invalid_output` | 结构化解析失败（空内容、非 JSON、模型校验失败）；`LengthFinishReasonError` | `invalid_output` | 是 | `None` | 保持现有结构化重试语义 |
| `upstream_error` | `InternalServerError`（5xx）、其他 `APIStatusError`、`APIError`、未知异常 | `upstream_error` | 是 | 有状态码则填，否则 `None` | 保持普通 `RuntimeError` 测试的可重试语义 |

- 公共 kind 映射：`not_configured → not_configured`；`timeout → timeout`；`invalid_output → invalid_output`；其余 → `upstream_error`。业务模块继续只拿 `.kind`，映射 503 / 502 和 `details.reason`，现有断言不变。
- 重试等待：`retry_after` 存在时使用 `max(retry_after, 0)`（并受总预算限制），否则用现有 `_backoff(i)`（2 秒、4 秒）。若等待会越过总超时（异步 `asyncio.wait_for` 总预算、同步 monotonic deadline），直接以 `timeout` 结束，不再发起下一次。`not_configured` 与不可重试原因不等待、不重试。
- 保留网关现有总超时预算语义与 `_pause_async`/`_pause_sync`/`_backoff` 可替换点；适配层内部温度回退不占用一次网关尝试，也不等待。
- 脱敏：异步和同步路径都把 `detail` 经 `llm_redact.redact(..., extra_secrets=...)` 后写入日志与 `GatewayError.detail`；路由不再读取 `detail`。
- 放弃：把细分 cause 暴露到业务接口 `details.reason`（破坏现有四类契约和前端映射）；保留路由字符串匹配作为兜底（继续让协议差异泄漏到路由）。

### D5. 本地模型与可用性

- `llm_available` = `bool(FLUXCV_API_KEY)` 或当前 provider 档案不要求 Key。`GET/POST/DELETE /api/config` 的 `config` 同时返回 `has_api_key`（是否保存了密钥）、`provider`（原始配置值 `settings.FLUXCV_PROVIDER or "auto"`，不是自动识别后的档案 id）与 `requires_api_key`（当前 Base URL/provider 是否要求密钥），保留旧字段语义。
- `llm_service` 建客户端时用档案解析：需要 Key 且没有 → 抛 `LLMException`（网关转 `not_configured`）；不要求 Key → 用已保存 Key 或占位 Key `"not-needed"`；`create_async_client` 调用方传入已解析的 key（占位符或真实 key），签名不变。
- `routes/config.py` 的 `_config_payload` 先调用配置刷新，再按 `settings.FLUXCV_PROVIDER` + `settings.FLUXCV_BASE_URL` 解析档案计算 `requires_api_key` / `llm_available`；用量里的 `provider` 用解析后的档案 id（如自动识别到的 `openai`/`moonshot`/`ollama`）。
- 前端 `workspace/page.tsx:131` 改为 `response.config?.llm_available === true`；`useModelConfig` 把三个新字段映射进 `ModelConfig`；弹窗根据 `requiresApiKey` 显示“本地服务可不填密钥”提示，仍允许填写/清除密钥。无管理令牌或配置探测失败时仍隐藏 AI 区域。
- 放弃：用 `has_api_key` 的语义改成“可用”（会让已有客户端/测试对“是否存了密钥”的语义混乱，且无法区分本地免 Key 与真无 Key）；全局放开无 Key 调用（远程 OpenAI 等仍必须要求 Key）。

### D6. 配置加载、持久化与跨进程可见性

- 优先级：进程环境变量 > `backend/.env` > 代码默认值。`config.py` 在导入时先记录 `_PROCESS_ENV_KEYS = set(os.environ)`，然后 `load_dotenv(ENV_PATH, override=False)`（只补进程里没有的键，`.env` 中的 `LLM_PURPOSE_*` 等非 `Settings` 键也进入 `os.environ` 供既有读取方使用）；`Settings` 继续用 pydantic-settings 读取环境。去掉手工逐行覆盖 `os.environ` 和 `override=True`。
- 跨进程刷新：`config.py` 记录启动加载的 `(ENV_PATH, mtime_ns, size)` 与上次文件键值快照。`refresh_settings_from_env_file()` 在文件签名变化且路径未变时，读取 `.env`：对不在 `_PROCESS_ENV_KEYS` 中的键——文件里存在就更新 `os.environ` 与 `settings` 对应属性；文件里被删除就删除 `os.environ` 中的键并把 `settings` 属性恢复为字段默认值（或 `None`）；只处理 `.env` 快照里出现过或本次出现的键，不碰其他运行时值。更新签名与快照并返回是否有相关变更。`FLUXCV_PROVIDER` 在运行中若被改成非法值：记录告警并忽略该键（保持上一个合法值），其他键照常应用；启动时读到非法 `FLUXCV_PROVIDER` 仍直接失败。路径变化时只刷新基线签名与快照，不覆盖运行时值（测试替换 `ENV_PATH` 时保持现有 monkeypatch 语义）。
- 调用点：`routes/config.py` 各处理入口、`llm_gateway` 每次调用开始时、`llm_service.get_*client` 建客户端前调用刷新；返回有变更时 `reset_clients()`。保存/清除配置后 `model_config` 同步设置当前进程的 `os.environ`/`settings`、写文件、更新基线签名与快照并 `reset_clients()`，不等待下次刷新。
- 测试隔离：`backend/tests/conftest.py` 在导入 `app.config` 前把 `FLUXCV_ENV_FILE` 指向临时空 `.env`，`_ENV_VARS` 增加 `FLUXCV_PROVIDER`、`FLUXCV_PRICING_FILE`，避免本机真实 `backend/.env` 污染无 Key 测试；需要 env 文件的测试继续用自身临时文件。
- `save_config` 新增可选 `provider`：None/空白保持当前值，合法值写入 `FLUXCV_PROVIDER`；`clear_api_key` 不清 provider。`.env` 原子写入、注释保留、密钥为空不覆盖的现有逻辑不变。
- 放弃：把配置迁移到新的 JSON 文件（会破坏“写 `.env`”的现有规格和测试，增加迁移）；保留强制 `.env` 覆盖（与部署环境变量冲突，且跨进程仍不可见）；只在启动时读取文件（多 worker 看不到保存后的配置）。

### D7. 连接测试

- 请求：`TestConnectionRequest` 增加可选 `provider`（省略回退已保存值）和可选 `instructor_model`（弹窗草稿里的结构化输出模型）；`api_key`、`base_url`、`model` 回退规则不变（临时非空值优先，空白回退已保存）。
- 测试目标（确定 `role` 和 `model` 列表）：
  - 未传 `model`：测已保存的 `DEFAULT_MODEL`（`role="default"`）；若已保存 `INSTRUCTOR_MODEL` 去空白后非空且与默认模型不同，再测 `INSTRUCTOR_MODEL`（`role="instructor"`）；相同只测一次。
  - 传了 `model` 且传了非空的 `instructor_model` 且与 `model` 不同：测 `model`（`role="default"`）与 `instructor_model`（`role="instructor"`），用于弹窗测试未保存的草稿值。
  - 传了 `model` 但未传 `instructor_model`（旧调用方）或两者相同：只测 `model`（`role="default"`），保持单模型语义。
- 执行：每个目标分别调用 `llm_gateway.check_connection`，外层为每个目标包一层捕获（或 `asyncio.gather(..., return_exceptions=True)`），保证一个失败不影响另一个结果收集，也不会留下未取回的任务异常。两个目标并发（`asyncio.gather`），各自受 `connection_test` 用途 30 秒 1 次超时限制；每次调用都会写一条 `connection_test` 用量行，双模型测试产生两条，这是预期行为。路由用 `time.perf_counter()` 计算每个目标的 `latency_ms`。
- 一次性客户端判定：只有请求显式提供 `api_key`、`base_url` 或 `provider`（非 None）时才使用一次性客户端；仅覆盖 `model` / `instructor_model` 时仍走缓存客户端（只换模型名），这样无请求体的双模型测试仍打桩 `get_async_openai_client`，不会被强制走 `create_async_client`。
- 传给 `check_connection` 的临时参数只放请求里显式给出的值（不把回退后的已保存值当临时值传）：`api_key=request.api_key`、`base_url=request.base_url`、`provider=request.provider`、`model=目标模型（仅当与 settings 默认模型不同或需要覆盖时）`。`llm_gateway.check_connection` 签名新增 `provider: Optional[str] = None`：
  - `api_key is None and base_url is None and provider is None`：走缓存客户端（`model` 可覆盖）。
  - 否则：按有效 provider/base_url 解析档案，取有效 Key（请求 key → 已保存 key → 免 Key 占位符）；用 `llm_service.create_async_client(resolved_key, effective_base_url)`（保持两个位置参数，兼容现有测试桩）创建一次性客户端并在 `finally` 关闭。`model` 单独传入不触发一次性客户端。
- 免 Key：按有效 provider/base_url 解析档案；档案要求 Key 且没有有效 Key → 不发请求，结果按 `not_configured` 生成“未提供 API 密钥”；不要求 Key → 以占位 Key `"not-needed"` 调用。调用成功即成功，不要求 `content` 非空。
- 固定文案表（按 cause）：`not_configured` → “未提供 API 密钥”；`timeout` → “连接超时，请检查 API 端点是否正确”；`auth_failed` → “API 密钥无效或已过期”；`model_not_found` → `模型 '{model}' 不存在或不可用`；`temperature_rejected` → “模型不支持当前 temperature 参数”；`rate_limited` → “请求过于频繁或额度不足，请稍后重试”；`bad_request` → “请求参数被服务拒绝，请检查模型名称与配置”；`context_length` → “输入内容超出模型上下文长度限制”；`content_filter` → “模型返回内容被安全策略拦截”；`connection_error` → “无法连接到 API 端点，请检查网络或 URL 是否正确”；`upstream_error` → “连接失败，请检查服务端配置或稍后重试”。
- 响应：保持 `success`、`timestamp`、`config {base_url, model}`、`error`、`response`、`model_used`、`error_type`；`config.model` 取主模型（显式 `model` 或已保存 `DEFAULT_MODEL`），`config.base_url` 取有效 Base URL。新增 `results`（按目标顺序，每项 `role`、`model`、`success`、`response`、`error`、`error_type`、`latency_ms`；`error_type` 为公共 kind，失败时 `error` 为固定文案，`response` 在成功时为 `"连接成功"`，其余为 `null`）。顶层：
  - 全部成功：`success=true`、`response="连接成功"`、`model_used=主模型`、`error=null`，不设 `error_type`。
  - 存在失败：`success=false`；`error_type` 为第一个失败项的公共 kind；只测一个模型时 `error` 直接等于该项固定文案（保持旧断言）；测两个模型时 `error` 为 `"{默认模型|结构化输出模型}（{model}）：{该项固定文案}"`，指明模型与原因；`results` 同时列出成功与失败项。
- 现有 `test_llm_config_routes.py` 中 401/404 用例改为抛 `openai.AuthenticationError` / `openai.NotFoundError`；`test_test_connection_retries_without_temperature_on_model_rejection`（moonshot/kimi-k2.6）改为断言已知档案首次请求就不带 `temperature`、不触发回退，未知模型的回退另由网关/适配层测试覆盖；双模型场景的调用次数、`config` 精确字典和顶层错误断言按新规则更新（属于提案确认的行为变化）。

### D8. 业务模块错误映射

- `resume_selection/llm.py`：删除 `_INVALID_OUTPUT_HINTS`、`_classify` 和 `call_llm` 开头的 `settings.FLUXCV_API_KEY` 检查。`call_llm` 捕获 `GatewayError`：`kind == "not_configured"` → `_not_configured()`；其他 → `_failed(exc.kind)`。未被网关包装的异常只记脱敏日志并映射 `upstream_error`（不做文本匹配，不暴露原文）。`create_instructor_response_async` 签名与 `CALL_TIMEOUT_SECONDS`、`MAX_ATTEMPTS` 保留。
- `experience_service.structure_experience`：删除 `_INVALID_OUTPUT_HINTS`、`_classify`；捕获 `GatewayError` 用同一映射（`not_configured` → 503，其余 `_failed(exc.kind)`）；未知异常记脱敏日志 → `_failed("upstream_error")`。
- `gap_fill` 的 `validation.invalid_output` 是输出清洗规则，不属于网关错误分类，不改。

### D9. 用量与费用

- `llm_usage.record` 增加可选关键字参数：`total_tokens`、`reasoning_tokens`、`cached_tokens`、`latency_ms`、`provider`、`outcome_reason`、`cost`、`currency`；旧调用只传原有参数仍可用。行内必有旧字段；新字段在未提供时写 `null`（旧字段语义保持：`tokens_estimated` 在 prompt 或 completion 任一缺失估算时为 true）。`total_tokens` 未提供时用最终 `prompt_tokens + completion_tokens`（含估算值）；`outcome` 保持现有（`ok` 或公共 kind）；失败时 `outcome_reason = cause`，成功为 `null`。
- 价格表：读 `settings.FLUXCV_PRICING_FILE`，未设置时默认取 `ENV_PATH.parent / "llm-pricing.json"`（即 `backend/llm-pricing.json`；按 `ENV_PATH` 所在目录解析，不依赖进程工作目录），文件不存在则不算费用。格式：
  ```json
  {
    "moonshot": {
      "kimi-k2.6": {"input_per_1m": 0, "output_per_1m": 0, "currency": "CNY"}
    }
  }
  ```
  按解析后的 provider id 与模型名精确查找；文件缺失、非法 JSON、项缺失或费率非数字时费用和币种为 `null`，不抛错、不影响业务；按 `(path, mtime_ns, size)` 缓存。计算：`cost = (prompt_tokens * input_per_1m + completion_tokens * output_per_1m) / 1_000_000`，保留 6 位小数。费用基于 token（含估算 token 时同样是估算值）。
- 网关在每次调用结束时写入 `latency_ms`（从开始处理到最终结果的墙钟毫秒，整数，含重试与等待）、`provider`（解析后的档案 id）、`outcome_reason`；成功响应记录 `total_tokens`、`reasoning_tokens`、`cached_tokens`。`summarize` 不改返回结构。
- 放弃：把费用写死在内置价格表（价格变动快且不覆盖本地模型）；把 reasoning token 计入 completion token 之外重复计费（保留原始字段，费用只用 prompt/completion 费率，必要时价格表扩展）。

### D10. 前端模型配置

- 沿用现有 shadcn/ui `Dialog`、`Input`、`Select`、`Button`、`Card`、`Badge` 与弹窗现有样式，不加新颜色/间距体系。状态与数据位置：
  - `useModelConfig` 继续是服务端配置的唯一来源；新增 `provider`、`requiresApiKey`、`llmAvailable` 字段映射；保存请求增加 `provider`；`instructorModel` 留空仍按现有规则填为默认模型；不清除已有密钥逻辑不变。
  - 弹窗内 `draft` 增加 `provider`；提供 provider 下拉（自动识别 / OpenAI / Moonshot / DeepSeek / Ollama / vLLM / 自定义）。切换 provider 时，若 Base URL 当前为空或仍等于切换前的建议值，则替换为新 provider 的建议 Base URL，否则保留用户输入。按所选 provider 或回环 Base URL 本地显示“本地服务可不填密钥”提示；最终以服务端返回的 `requiresApiKey` 为准。
  - 测试连接发送 `provider`、`base_url`、`api_key`、`model: draft.defaultModel` 与草稿的结构化输出模型（`instructor_model: draft.instructorModel`，空白则不传），确保测的是未保存的草稿值；测试结果区显示逐模型结果（默认模型 / 结构化输出模型各自的成功/失败与固定提示），同时保留现有成功/失败卡片样式；测试中按钮禁用、失败不丢输入。
  - 保存/清除/加载/无令牌/配置探测失败/超长模型名等状态沿用现有行为；清除密钥后若 `llm_available` 仍为 true（本地免 Key provider），弹窗显示未配置密钥但工作区 AI 保持可用。
- 前端状态清单（阶段 3 写成场景、阶段 5 浏览器验证）：弹窗首次加载（`isLoaded` 前后）、无配置/空字段、provider 切换、测试中、单模型/双模型测试成功与部分失败、保存中/保存失败、清除密钥确认与取消、无管理令牌/配置探测失败、长模型名与窄屏（现有 dialog 的 max-h/overflow 与 `sm:` 断点；至少检查 375px 宽度下字段与按钮不溢出）。
- 放弃：新增全局状态或本地存储保存 provider（服务端 `.env` 已是唯一来源）；为前端单独请求 provider 目录接口（内置列表与后端保持同步，后续加档案时同步常量）。

## Compatibility

- 旧 `.env` 与进程环境变量继续有效；新增变量可选。改变的是两者冲突时的优先级（进程环境变量优先），已写入提案并在阶段 1 由用户确认；运行中删除 `.env` 键会恢复默认值，非法 `FLUXCV_PROVIDER` 在运行中忽略并告警、启动时拒绝。
- `/api/config` 只增字段；旧前端/脚本忽略新字段仍可用。`/api/test-connection` 旧字段保留；旧单模型配置（默认模型等于结构化输出模型）或只传 `model` 的请求保持单模型语义；双模型配置（未传 `model` 或同时传 `model` 与 `instructor_model`）下新增第二模型的测试与 `results`，属于提案确认的行为变化。
- 业务接口 503/502、`LLM_NOT_CONFIGURED`/`LLM_FAILED` 与 `details.reason` 四类不变；本地免 Key 时从原先 503 变为可调用，属于提案目标。
- 用量旧字段与旧行可读；`GatewayError` 旧构造和 `.kind`/`.detail` 保留；`llm_service` 函数签名保留，现有测试打桩形式（替换 `get_async_openai_client` / `get_sync_openai_client` / `create_async_client`）继续有效。
- 规格变更涉及：`llm-management`（统一入口白名单加入 `llm_adapter.py`、无 Key 判定、错误分类、重试、连接测试、用量、配置字段）、`workspace-ai`（AI 入口按 `llm_available` 显示）、`core-workspace`（无 Key 表述按可用性口径）、`resume-selection` 与 `gap-fill`（“未配置 Key”改为需要 Key 的服务未配置）。阶段 3 逐份写清被替换的需求块。
- 旧测试需要调整的地方：`test_no_business_module...` 白名单加入 `llm_adapter.py`；`routes/config` 的精确 `config` 字典断言补新字段；模拟 401/404 的普通异常改为 SDK 异常类型；kimi-k2.6 温度用例按“已知档案不发 temperature”改写；双模型连接测试的调用次数与顶层断言更新；`conftest.py` 用空 `FLUXCV_ENV_FILE` 隔离本机 `.env` 并补新配置字段。业务接口错误码与 `details.reason` 断言不改。
- 验收 1 的口径澄清：适配层为兼容温度被拒所做的一次回退探测（识别 `param`/`code`，结构化字段缺失或非 SDK 异常时看文本）只用于决定是否去温度重试，不参与 `kind`/`cause` 分类；网关、路由、业务模块不再出现任何上游文本分类。该括号澄清同步写进提案验收 1。

## Regression Scope

- 后端全量 `pytest -q tests`：重点覆盖 `test_llm_gateway.py`、`test_llm_config_routes.py`、`test_model_config_service.py`、`test_llm_usage.py`、`test_resume_selection.py`、`test_experience_structure.py`、`test_gap_fill.py`、`test_workspace_ai_flow.py`、`test_characterization.py`、`test_admin_auth.py`，以及新增 `test_llm_profiles.py`、`test_llm_adapter.py`。
- 自动化验收覆盖：
  - 验收 1：静态检查测试（扫描 `backend/app` 中除 `llm_adapter.py` 外的 app 代码不出现按上游文本分类的 `"401"`/`"404"`/`"model"`/`"connect"`/`"validation error"` 等匹配）+ 路由/模块错误映射测试；`temperature` 兼容探测只允许出现在 `llm_adapter.py` 并有单测。
  - 验收 2/4：`test_llm_profiles.py` 矩阵覆盖 openai/moonshot/deepseek/ollama/vllm/custom 的温度策略、token 字段、JSON 模式、Key 要求；`test_llm_adapter.py` 对 SDK 异常类逐一断言 cause/kind/retryable/http_status/retry_after；网关测试覆盖可重试次数、不可重试只请求一次、`Retry-After` 生效、总超时不越过、温度仅回退一次。
  - 验收 3/6/9：配置路由测试覆盖本地免 Key 保存/测试/调用、需要 Key 时 503、无 body 双模型、草稿 `model`+`instructor_model` 双模型、部分失败顶层错误、空回复成功、provider 字段与旧字段；前端检查 + 隔离接口联调。
  - 验收 5：现有业务接口 503/502 与 `details.reason` 测试断言保持；新增 auth/model/bad_request 等细分原因仍映射为 `upstream_error` 的 502。
  - 验收 7：`test_model_config_service.py` 用子进程验证进程环境变量优先于 `.env`；保存后用第二个读取者模拟文件签名变化刷新看到新值；删除键恢复默认；校验失败不落盘；非法 provider 拒绝。
  - 验收 8：`test_llm_usage.py` 断言新字段、旧调用兼容、旧行读取、价格表存在/缺失/非法、`summarize` 不变。
- 前端：`npm run lint`、`npx tsc --noEmit`、`npm run build`（之后还原清理 `frontend/dist`），首页模型配置弹窗和工作区 AI 入口的可用性刷新（保存管理令牌、保存/清除密钥、探测失败）。
- 手动/隔离环境验证（不触真实 Key）：复制 `DATA_DIR` 与临时 `FLUXCV_ENV_FILE`，mock LLM 或本机不可达端口覆盖 provider 保存、连接测试双模型结果、本地免 Key 配置、清除密钥回归；不读取或提交用户真实 `backend/.env`。
- 兼容性回归：旧 `.env` 直接启动（不设新变量）；旧用量行读取；无 Key 时业务接口仍 503。

## Rollback

- 纯代码与配置结构变动，无数据库或存量业务数据迁移；回退方式为撤销本变更提交（`git revert` 回到任务起点提交）。`.env` 新增的可选键对旧代码无影响；已追加的新用量字段旧代码读取时忽略（`summarize` 只取原字段）；已写入 `.env` 的 `FLUXCV_PROVIDER` 旧代码忽略；可选价格表 `backend/llm-pricing.json` 与 `FLUXCV_PRICING_FILE` 旧代码不读取，可保留或删除。
- 配置优先级变化可通过恢复旧 `config.py` 回退；回退前若部署同时使用进程变量与 `.env`，需确认值一致。
- 前端构建产物不提交；本地 `frontend/dist` 由开发/构建产生，按前端规则还原，不涉及回滚。
- 本任务不触碰生产数据或外部系统状态，无需备份/恢复演练。

## Checkpoints

- **CP1（适配层与网关）**：任务 1–3 完成后停下确认。`llm_errors.py`、`llm_profiles.py`、`llm_adapter.py` 与网关重构完成，新增单测与现有 `test_llm_gateway.py` 全绿，业务接口错误映射、路由/配置/前端尚未改。验证：`pytest -q tests/test_llm_profiles.py tests/test_llm_adapter.py tests/test_llm_gateway.py tests/test_llm_purposes.py`。
- **CP2（配置、路由、模块、用量）**：任务 4–7 完成后停下确认。配置读写/刷新、连接测试双模型/草稿、业务模块去字符串匹配、用量扩展完成，后端全量测试与静态检查通过。验证：`pytest -q tests` 及静态检查测试。
- **CP3（前端与集成）**：任务 8–9 完成后停下确认。前端类型、hook、弹窗、工作区可用性更新，前端检查与构建通过并还原 `frontend/dist`；隔离环境接口验证通过。验证：`npm run lint`、`npx tsc --noEmit`、`npm run build`、隔离后端接口联调。

## Risks / Trade-offs

- 档案对厂商行为的假设不全（如某些兼容服务的温度、JSON 模式） → 保守默认 + 未知模型每次调用最多一次温度回退；档案规则做成数据表，补充只改档案。
- 既有测试用普通 `RuntimeError` 模拟上游错误，失去文本分类后会落到 `upstream_error` → 需要改的测试集中在配置路由的 401/404 用例并改为 SDK 异常；网关测试的通用异常仍为可重试 `upstream_error`，保持原断言。
- 双模型连接测试增加一次上游调用和耗时 → 并发执行，单次仍受 `connection_test` 30 秒预算；双模型各写一条用量行；失败时顶层错误同时给出模型与原因。
- 配置跨进程刷新依赖文件 mtime/size 签名（同一秒内同长度的写入可能漏检） → 写入使用原子替换改变 mtime；关键入口每次请求检查文件 stat；文档说明多进程场景。若未来需要强一致，再引入版本号/数据库（超出本变更）。
- 进程环境变量与 `.env` 冲突时以进程变量为准，可能让页面保存的值不生效 → 属于已确认的优先级语义，配置弹窗保存后立即生效仅对当前进程；部署需避免同时设置同名环境变量。
- 价格表依赖本地文件，过期或缺失导致费用为空或不准 → 仅作估算，未知留空，不在线抓取；格式在 API.md 说明。
- 免 Key 本地端点让服务端按配置地址发请求（SSRF 面扩大） → 配置接口仍受管理令牌保护、Base URL 校验 scheme/无凭据/长度；连接测试只访问管理员填写的地址；不新增开放接口。
- 前端 provider 建议 Base URL 常量与后端档案可能漂移 → 后端保存时以显式 provider 档案为准，前端仅做填表建议；阶段 4 同步维护两处列表并加后端档案完整性测试。
- `openai` SDK 版本升级可能改变异常结构/usage 字段 → 设计基于实测 3.70.0；测试用真实 SDK 异常类构造样例，升级时测试先失败提示适配层需要复核。

## Open Questions

None
