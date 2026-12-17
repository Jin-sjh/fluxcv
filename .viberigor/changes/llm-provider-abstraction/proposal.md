# Proposal

## Why

现有的 LLM 管理只在“所有调用经过网关”这一层统一了入口，但没有统一的厂商抽象：网关把 OpenAI SDK 的接口当成协议本身，参数拼装、响应解析、错误分类和兼容回退都直接写在网关和路由里。

具体问题：

- 协议差异靠特判和字符串匹配处理：`llm_gateway.py` 总是发送 `temperature`，被拒后按错误文本里是否含 `temperature` 重试；`routes/config.py` 按 `401`、`404`、`model`、`connect` 等子串判断错误类型；`resume_selection/llm.py` 和 `experience_service.py` 按错误文本提示判断 `invalid_output`。换一家服务或模型就要改路由或业务模块。
- 本地模型（Ollama/vLLM）没有可用的无 Key 路径：`llm_service.py` 与 `call_llm` 强依赖 `FLUXCV_API_KEY`，没有 Key 直接按未配置处理；前端用 `has_api_key` 判断 AI 是否可用，配置本地模型后 AI 入口仍不显示。
- 配置、连接测试和用量不完整：连接测试只测默认模型，不测结构化输出模型；配置保存写 `.env`，且 `config.py` 启动时强制用 `.env` 覆盖进程环境变量，运行中的其他进程或 worker 看不到保存后的变更；用量记录只取 prompt/completion tokens，忽略 reasoning/cached tokens、耗时和费用。
- 每遇到一个模型兼容问题只能加一处特判（如 kimi-k2.6 只接受 `temperature=1`），无法沉淀为可复用的能力描述。

需要一层统一的 LLM 抽象：请求、响应、用量和错误是协议无关的，厂商差异变成可声明的能力档案；之后新增厂商先加档案，遇到非 OpenAI 兼容协议时再实现同一个适配契约，路由和业务模块不需要再改。

## Classification

- **Type**: refactor（统一适配层）+ feature（本地模型与多厂商能力档案、连接测试与用量完善）
- **Level**: L3。C3：跨网关、客户端、配置持久化、路由、业务模块与前端；R3：修改公共错误/配置契约和核心 LLM 调用链，涉及密钥与外部服务。

## What Changes

- 新增协议无关的 LLM 适配契约：适配器接收归一化请求（模型、消息、温度策略、token 上限、是否 JSON 模式），返回归一化响应（内容、finish_reason、完整 usage）。网关只负责用途配置、超时、重试、脱敏和用量记录，不再直接拼 SDK 参数。
- 基于现有 `openai` SDK 实现唯一的 `OpenAICompatibleAdapter`；OpenAI SDK 只作为 HTTP/协议传输层（已关闭 SDK 重试）。不引入 LiteLLM 或每家一个适配器类。
- 新增可声明的厂商/模型能力档案：内置 OpenAI、Moonshot（Kimi）、DeepSeek、Ollama、vLLM 和自定义 OpenAI 兼容档案。档案声明默认 Base URL、是否需要 API Key、温度策略（发送 / 固定 / 省略）、token 上限字段（`max_tokens` / `max_completion_tokens`）、是否支持 `response_format`、是否推理模型等。按配置的 `provider`，否则按 Base URL/模型名自动解析；未知模型使用“通用 OpenAI 兼容”档案。
- 新增本地模型支持：Ollama/vLLM 或本机回环地址的服务不要求 API Key，用占位 key 调用 SDK；只有所选档案要求密钥且未配置时才返回 `not_configured`。`GET /api/config` 保留 `has_api_key`，新增表示“当前配置可用”的字段；前端据此决定是否显示/启用 AI 能力与是否要求填写 Key。
- 统一错误模型：网关异常携带协议无关的原因（如 `not_configured`、`auth_failed`、`model_not_found`、`rate_limited`、`bad_request`、`context_length`、`content_filter`、`timeout`、`connection_error`、`upstream_error`、`invalid_output`）以及 `retryable`、`retry_after`、`http_status`，由 SDK 异常类型和状态码映射；路由、业务模块不再匹配上游文字。对外业务错误契约保持现状：503 `LLM_NOT_CONFIGURED`、502 `LLM_FAILED` 的 `details.reason` 仍只取 `not_configured`/`timeout`/`upstream_error`/`invalid_output` 四类；连接测试按具体原因输出固定中文提示。
- 重试策略收紧为按原因判断：只重试可恢复的原因（超时、连接失败、限流、上游 5xx、结构化输出无效），遵守 `Retry-After` 且不超过用途总超时；鉴权失败、模型不存在、请求参数错误等只请求一次。
- 修复配置与连接测试：`POST /api/test-connection` 在不指定 `model` 时同时测试默认模型和结构化输出模型（不同时），保留原有顶层响应字段并增加逐模型结果；模型返回空内容仍算成功；无 Key 的本地模型可测试、可保存。配置持久化明确优先级（进程环境变量优先于 `.env`，`.env` 作为持久化和启动默认值），保存后的配置对所有进程可见（按文件版本重载），仍写 `.env` 且保持原子写入。
- 扩充满意度更高的用量记录：在现有字段基础上补充 `total_tokens`、`reasoning_tokens`、`cached_tokens`、`latency_ms`、`provider`、`outcome_reason`，并按本地价格表估算费用（未知模型留空）；不记录提示词、回答和密钥。
- 现有 `FLUXCV_API_KEY`、`FLUXCV_BASE_URL`、`DEFAULT_MODEL`、`INSTRUCTOR_MODEL` 和 `LLM_PURPOSE_*` 继续生效，无需迁移；网关四个函数签名、`GatewayError` 与 `llm_service` 的测试打桩入口保持兼容。
- 不包含：多套配置/多 profile 切换、流式输出、工具调用、多模态/图片/语音、embedding/rerank、非 OpenAI 兼容协议的完整实现（Anthropic 原生 Messages、Gemini 原生协议等只预留适配契约，后续逐个适配）、前端布局重做。

## Existing Behavior To Preserve

- 所有 LLM 调用继续只经 `app/services/llm_gateway.py` 的四个入口（`structured`、`text`、`text_sync`、`check_connection`）；业务模块不得直接构造或调用 SDK 客户端。
- 用途表与默认值不变（`resume_selection` 45 秒 2 次 0.2、`gap_fill` 45 秒 2 次 0.2、`point_tagging` 120 秒 2 次 0.2、`experience_structuring` 120 秒 3 次 0.2、`connection_test` 30 秒 1 次 0）；`LLM_PURPOSE_*` 环境变量覆盖、未知/退役用途拒绝、启动校验不变。
- 业务接口契约不变：`POST /api/resume-selection/{user_id}`、`POST /api/gap-fill/{user_id}/questions`、`POST /api/gap-fill/{user_id}/answer`、`POST /api/experience/structure` 在 LLM 未配置时返回 503 `LLM_NOT_CONFIGURED`，其余失败返回 502 `LLM_FAILED` 且 `details.reason` 仍为四类之一；响应和错误详情不回显密钥或上游原文，日志经脱敏。
- `GET /api/config` 继续返回 `base_url`、`default_model`、`instructor_model`、`has_api_key`，不返回密钥；`POST /api/config` 继续写 `.env`（原子写入、省略或空白密钥不覆盖、校验失败不落盘）；`DELETE /api/config/api-key` 及其二次确认不变；`POST /api/test-connection` 的请求字段与顶层响应字段（`success`、`timestamp`、`config`、`error`、`response`、`model_used`、`error_type`）保持兼容。
- 现有 `.env` 中的配置无需迁移继续生效；旧用量行与 `summarize` 的返回结构保持兼容。
- 需要 Key 且未配置时，工作区仍隐藏 AI 增强区域且核心工作区（录入、手动选点、快照、导出）完全可用；清除密钥后行为不变。
- 测试全部打桩，不调用真实 LLM，不读写真实 `backend/data`；不提交 `.env` 或任何真实密钥。

## Acceptance Criteria

1. 网关、路由和业务模块中不再出现按上游错误文本做分类的代码（如 `"temperature"`、`"401"`、`"404"`、`"model"`、`"connect"`、`"validation error"` 等字符串匹配）；错误分类由适配层把 SDK 异常类型和状态码映射为统一原因，并有对应单元测试。（适配层为兼容温度被拒所做的一次回退探测除外，见验收 2；它只决定是否去掉温度重试，不参与 `kind`/`cause` 分类。）
2. 适配层统一构造请求：能力档案决定温度策略（如 kimi-k2.6 省略/固定温度）、token 上限字段和 `response_format`；未知模型被上游拒绝 temperature 时仍只回退一次；测试覆盖 OpenAI/Moonshot/DeepSeek/Ollama/vLLM 档案的差异。
3. 本地模型（Ollama/vLLM 或本机回环地址）在未设置 `FLUXCV_API_KEY` 时：`GET /api/config` 显示可用、`POST /api/test-connection` 成功、`structured`/`text` 正常调用，`POST /api/config` 无 Key 可保存；需要 Key 的 provider 未配置时仍分类为 `not_configured`，业务接口仍返回 503。
4. 统一错误模型：对 SDK 的 `AuthenticationError`、`PermissionDeniedError`、`NotFoundError`、`BadRequestError`、`RateLimitError`、`APITimeoutError`、`APIConnectionError`、`InternalServerError` 分别映射到对应原因、`retryable`、`http_status`、`retry_after`；只重试可重试原因，`Retry-After` 生效且总耗时不超过用途超时；不可重试原因只请求一次。
5. 业务错误契约不变：上述业务接口的 503/502 状态码、`code` 和 `details.reason` 四类取值与现状一致，现有相关测试断言不变。
6. 连接测试：未指定 `model` 且默认模型与结构化输出模型不同时，两个模型都被测试并在响应中逐模型返回结果；任一失败时顶层 `success=false` 且 `error` 指明对应模型及原因；原有顶层字段仍存在；模型返回空内容仍算成功。
7. 配置优先级与可见性：进程环境变量优先于 `.env`；`POST /api/config` 保存后写入 `.env`，当前进程立即生效，模拟的另一个读取进程按文件版本重载后看到新值；校验失败不落盘；密钥不回显。
8. 用量记录新增 `total_tokens`、`reasoning_tokens`、`cached_tokens`、`latency_ms`、`provider` 与费用字段（价格表有该模型时给出估算，否则为空）；旧字段与 `summarize` 兼容；用量文件不含提示词、回答和密钥。
9. 前端模型配置弹窗对本地/无需 Key 的 provider 可测试、可保存；工作区 AI 可用性按后端新的可用字段判断，需要 Key 且未配置时仍隐藏 AI 区域；`npx tsc --noEmit`、`npm run lint`、`npm run build` 通过并还原 `frontend/dist`。
10. 后端 `pytest -q tests` 全部通过（含新增用例）且不调用真实 LLM；`backend/API.md`、`backend/.env.example` 同步更新。

## Decisions Confirmed

- **协议层**：使用项目已安装的 `openai` SDK 作为唯一传输层，不在其上引入 LiteLLM 或每家一个适配器类；项目自己维护协议无关的请求/响应/错误契约与能力档案。
- **支持范围**：OpenAI 兼容服务（OpenAI、Moonshot、DeepSeek 等）和本地模型服务（Ollama/vLLM）；非 OpenAI 兼容协议后续按同一适配契约逐个适配。
- **配置形态**：保持单一当前生效配置，不做多套配置或多 profile 切换。
- **本地模型**：允许无 API Key 使用；是否要求 Key 由 provider 档案决定，而不是全局检查 `FLUXCV_API_KEY`。

## Capabilities

### New Capabilities
无。

### Modified Capabilities
- `llm-management`: 新增统一适配契约、厂商能力档案、本地模型无 Key 支持、统一错误模型与按原因重试、连接测试双模型、配置优先级与跨进程可见性、用量与费用扩展；修改“超时与重试”“密钥边界”“输出校验与失败分类”“用量记录”相关需求。
- `workspace-ai`: “AI 增强入口按 Key 显示”改为按 LLM 配置可用性显示；需要 Key 且未配置时仍隐藏 AI 区域。
- `core-workspace`: “无 Key 时工作区可用”按新的可用性口径调整：未配置可用 LLM 时不显示 AI 入口，本地无 Key 模型配置后显示 AI 区域。
- `resume-selection`: “LLM 失败的处理”中“未配置 Key”改为“LLM 未配置（所选服务需要密钥但未提供）”；本地无 Key 模型可正常调用。
- `gap-fill`: “LLM 失败”中“未配置 API Key”按同样口径调整。

## Impact

- **后端**：`backend/app/services/llm_gateway.py`、新增 LLM 适配与能力档案模块（如 `backend/app/services/llm/`）、`backend/app/services/llm_service.py`、`backend/app/services/model_config.py`、`backend/app/services/llm_usage.py`、`backend/app/config.py`、`backend/app/routes/config.py`、`backend/app/models/model_config.py`、`backend/app/modules/resume_selection/llm.py`、`backend/app/modules/data_entry/experience_service.py`、`backend/app/main.py`、`backend/API.md`、`backend/.env.example` 与相关测试。
- **前端**：`frontend/src/types/index.ts`、`frontend/src/lib/api-client.ts`、`frontend/src/hooks/useModelConfig.ts`、`frontend/src/components/model-config-modal.tsx`、`frontend/src/app/workspace/page.tsx`。
- **配置与数据**：`backend/.env` 仍是本地运行配置（不提交）；新增的可选价格表只读本地配置，不改变 `backend/data/` 中的业务数据；用量文件追加新字段，旧行可继续读取。
- **契约**：`/api/config` 响应新增可用性字段（向后兼容）；`/api/test-connection` 响应新增逐模型结果字段（向后兼容）；业务接口错误契约不变。
- **外部依赖**：继续使用现有 `openai` SDK，不新增第三方 LLM SDK；本地调用需要用户的 Ollama/vLLM 服务可达。
