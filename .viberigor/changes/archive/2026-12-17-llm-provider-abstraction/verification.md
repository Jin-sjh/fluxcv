# 验证记录：LLM 统一抽象与多厂商适配

任务起点提交：b17f603

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | 先运行 `pytest -q tests/test_llm_errors.py`（`ModuleNotFoundError: app.services.llm_errors`）；实现后 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_llm_errors.py tests/test_llm_gateway.py`；全量 `cd backend && ./venv/Scripts/python -m pytest -q tests` | Verify 73 passed；全量 996 passed、1 skipped（115.94s），无失败 | 新增 `llm_errors.py`：四类 `KIND_*`、12 个 `CAUSE_*`、`CAUSE_TO_KIND`/`CAUSE_RETRYABLE`、固定 `FAILURE_TEXT`/`failure_text`、扩展 `GatewayError`（旧构造兼容，新增 cause/retryable/retry_after/http_status，retry_after 负值归 0）；`llm_gateway.py` 改为导入并重导出旧符号，删除重复定义；全套 1 skipped 为既有跳过 |
| 1.2 | 先运行 `pytest -q tests/test_llm_profiles.py`（`ModuleNotFoundError: app.services.llm_profiles`）；实现后 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_llm_profiles.py`；全量 `cd backend && ./venv/Scripts/python -m pytest -q tests` | Verify 50 passed（0.73s）；全量 1046 passed、1 skipped（111.80s），无失败 | 新增 `llm_profiles.py`：7 个 provider 合法值、6 个档案默认 Base URL/Key 规则/占位 Key、host 与回环自动识别（含 11434→ollama、8000→vllm、其他回环→custom）、`requires_api_key` 解析、模型规则（kimi-k2.6 / OpenAI 推理模型 / deepseek-reasoner）、`json_object` 仅 openai 默认 true；纯函数不读 settings；全量为任务 1.1 后新增 50 个测试，1 skipped 为既有跳过 |
| 1.3 | 先运行 `pytest -q tests/test_llm_adapter.py`（`ModuleNotFoundError: app.services.llm_adapter`）；实现后 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_llm_adapter.py`；全量 `cd backend && ./venv/Scripts/python -m pytest -q tests` 首次 1 失败（`test_no_business_module_builds_or_calls_a_client` 白名单未含新适配层），将 `llm_adapter.py` 加入白名单后重跑全量 | Verify 41 passed（0.99s）；全量 1087 passed、1 skipped（130.11s），无失败 | 新增 `llm_adapter.py`：`LLMRequest`/`LLMResponse`/`LLMUsage`/`LLMAdapter`、`OpenAICompatibleAdapter`（按能力构造 kwargs、同步 `with_options(timeout=...)`、响应与 usage 明细归一化、空 choices/content_filter 分类、温度拒绝单次无状态回退、SDK/httpx/未知异常映射矩阵含 `Retry-After` 秒数与 HTTP-date、`insufficient_quota` 不可重试、`LengthFinishReasonError`→`invalid_output`）；超出 Files 的必要改动为白名单补 `llm_adapter.py`（1.4 白名单要求提前落实） |
| 1.4 | 先写/更新 `tests/test_llm_gateway.py` 并运行 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_llm_gateway.py`（旧实现 8 failed：SDK 不可重试错误仍重试且无 cause/http_status、content_filter 未拦截、限流按 `_backoff` 而非 `Retry-After`、越过预算未直接超时、同步 401 仍重试）；实现网关重构后运行 Verify `cd backend && ./venv/Scripts/python -m pytest -q tests/test_llm_gateway.py tests/test_llm_errors.py tests/test_llm_profiles.py tests/test_llm_adapter.py tests/test_llm_purposes.py tests/test_llm_redact.py`；全量 `cd backend && ./venv/Scripts/python -m pytest -q tests` 首次 1 失败（旧 route kimi-k2.6 用例仍断言先带温度再回退），按设计 D7 改为断言已知档案首次不带温度且不回退后重跑全量 | Verify 193 passed（37.10s）；全量 1097 passed、1 skipped（115.18s），无失败 | 网关改为解析 profile、构造 `OpenAICompatibleAdapter` 并传递 `LLMRequest`（同步路径传剩余预算 `timeout`）；删除网关内温度特判与字符串分类；按 `cause.retryable` 决定是否重试（不可重试仅 1 次、不等待），可重试时优先用 `retry_after` 否则 `_backoff(i)`，等待越过总预算直接 `timeout`；保留 `_backoff`/`_pause_async`/`_pause_sync` 替换点、用途默认值、签名与旧用量字段；异步与同步异常 detail 均经 `redact(..., extra_secrets=...)` 后再入日志/异常/用量；新增测试覆盖 401/404/400 不重试、5xx 按用途重试、content_filter 不重试、Retry-After 等待与超预算超时、温度回退不占网关尝试、同步不可重试与脱敏。超出 Files 的必要改动：`test_llm_config_routes.py` 的 kimi-k2.6 用例按设计 D7 改写（全量门禁所需，完整路由断言留任务 2.4）；`test_llm_gateway.py` 的 `env` fixture 固定 OpenAI 档案相关 settings，避免本机 `.env`（moonshot/kimi-k2.6）污染断言，等待任务 2.1 的 `conftest.py` 隔离。同步脱敏与温度回退旧断言在实现前已通过，属保留行为约束测试 |
| 2.1 | 先改 `tests/conftest.py` 隔离 `FLUXCV_ENV_FILE` 并保存/恢复新字段与文件签名基线，新建 `tests/test_config_loading.py`、更新 `tests/test_model_config_service.py` 后运行 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_config_loading.py tests/test_model_config_service.py`（旧实现 fixture 因缺少 `FLUXCV_PROVIDER`/`FLUXCV_PRICING_FILE` 字段与 `_ENV_SIGNATURE` 基线全报错）；实现 `config.py` 后运行同一 Verify；再运行全量 `cd backend && ./venv/Scripts/python -m pytest -q tests` | Verify 13 passed、1 skipped（12.01s）；全量 1103 passed、1 skipped（139.93s），无失败 | `config.py`：先记录启动时的进程环境变量键集合，用 `load_dotenv(override=False)` 让进程环境变量优先于 `.env`；新增 `FLUXCV_PROVIDER`（默认 `auto`）与 `FLUXCV_PRICING_FILE` 字段；记录 `_ENV_SNAPSHOT`/`_ENV_SIGNATURE`（路径、mtime_ns、size）并实现 `refresh_settings_from_env_file()`：同路径文件变化时仅处理快照中出现过或本次出现的键，更新 `os.environ`/`settings` 对应字段，删除键清环境并恢复字段默认值，运行中非法 `FLUXCV_PROVIDER` 告警并忽略（保留上一个合法值），路径变化只重设基线不覆盖运行时，返回是否有应用变更；`conftest.py` 在导入 `app.config` 前把 `FLUXCV_ENV_FILE` 指向临时空文件、扩展 `_CONFIG_FIELDS`/`_ENV_VARS` 并保存/恢复文件签名与快照；`test_config_loading.py` 覆盖子进程同键冲突进程优先、`.env` 独有键（含 `LLM_PURPOSE_*`）生效、同路径刷新更新与返回、删除键恢复默认/清空、路径变化只重设基线、非法 provider 告警忽略；`test_model_config_service.py` 旧“强制覆盖”导入用例改名为 `test_env_file_is_read_at_import` 并清理子进程可能继承的配置键。测试验证本机真实 `.env` 未被读取（`test_env_file_only_keys` 使用默认 OpenAI Base URL） |
| 2.2 | 先更新 `tests/test_model_config_models.py`、新建 `tests/test_llm_service_provider.py` 并运行 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_model_config_models.py tests/test_llm_service_provider.py`（旧实现按预期失败：`provider` 字段缺失、本地免 Key 抛 `LLMException`、非法 `FLUXCV_PROVIDER` 启动未失败）；实现模型字段、客户端 Key/占位解析与启动校验后运行同一 Verify，再运行 Verify `cd backend && ./venv/Scripts/python -m pytest -q tests/test_model_config_models.py tests/test_llm_service_provider.py tests/test_llm_gateway.py`；最后全量 `cd backend && ./venv/Scripts/python -m pytest -q tests` | 先运行 67 passed（23.59s）；Verify 114 passed（62.38s）；全量 1139 passed、1 skipped（183.29s），无失败 | `models/model_config.py` 为 `ModelConfigRequest` 增加可选 `provider`：None/空白归 `None`（省略保持原值），7 个合法值经 `validate_provider_value` 规范化，非法值固定错误“服务提供商无效”且不回显输入；`llm_service.py` 用 profile 解析 Key 需求：需要 Key 且无 → `LLMException`，不需 Key → 已保存 Key 或占位 `"not-needed"`，`get_*client` 建客户端前调用 `refresh_settings_from_env_file()` 并在有变更时 `reset_clients()`，保留缓存与 `create_async_client(api_key, base_url=None)` 签名及 `max_retries=0`；`main.py` 启动时调用 `validate_provider_value(settings.FLUXCV_PROVIDER)`（非法直接 `ValueError`，消息不回显输入），lifespan 日志输出解析后的 provider、是否需要 Key、是否可用（不含密钥）。测试用桩替换 `llm_service` 中的 `AsyncOpenAI`/`OpenAI` 构造器，避免真实客户端 SSL/网络初始化；启动校验用子进程导入 `app.main` 且使用临时 `DATA_DIR`/`FLUXCV_ENV_FILE` |
| 2.3 | 先更新 `tests/test_model_config_service.py`、`tests/test_llm_config_routes.py` 并运行 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_model_config_service.py tests/test_llm_config_routes.py`（旧实现按预期失败：`save_config` 不支持 `provider`、`/api/config` 缺新字段、非法 provider 未返回 422 等）；实现后运行 Verify `cd backend && ./venv/Scripts/python -m pytest -q tests/test_model_config_service.py tests/test_llm_config_routes.py tests/test_llm_service_provider.py` 与全量 `cd backend && ./venv/Scripts/python -m pytest -q tests` | Verify 75 passed、1 skipped（26.81s）；全量 1153 passed、1 skipped（118.56s），无失败 | `model_config.save_config` 新增可选 `provider`（None/空白保持原值，合法值规范化后写入 `FLUXCV_PROVIDER`），保存/清除后同步运行时 `settings`/`os.environ`、更新 `config` 文件的快照与签名基线（保存后 `refresh_settings_from_env_file()` 返回 False）、`reset_clients()`；`routes/config.py` 的 `_config_payload` 增加 `provider`（原始配置值，空回退 `auto`）、`requires_api_key`、`llm_available`，各配置路由入口先 `_sync_config()` 刷新外部 `.env` 变化并在变更时重置客户端，`POST /api/config` 传递 `provider`，校验错误映射新增 `provider` → “服务提供商无效”；测试覆盖 GET/POST/DELETE 新字段与旧字段兼容、保存 provider 写盘/运行时/基线/重置、省略/空白保持原值、非法 provider 422 固定文案不回显且不落盘、本地 provider（ollama/vllm/custom 回环）无 Key 保存与 `llm_available=true`、清除密钥后本地仍可用/远程 `llm_available=false`、配置接口入口同步外部文件变化、保存后第二读取者按旧签名刷新看到新值。更新既有精确 `config` 字典断言与校验用例 |
| 2.4 | 先更新 `tests/test_llm_config_routes.py`、`tests/test_llm_gateway.py`（新增 `provider`/`instructor_model` 校验、单模型/无 body 双模型/草稿双模型、401/404 改 SDK 异常与 429/400/上下文超限/超时/连接失败/内容拦截/温度拒绝固定文案、部分失败顶层错误、本地 provider 无 Key、瞬态客户端判定、双模型并发与两条用量行、`check_connection` provider/瞬态/免 Key 占位/缺 Key 不建客户端用例）并在旧实现上运行 `backend\venv\Scripts\python -m pytest -q tests/test_llm_config_routes.py tests/test_llm_gateway.py`（旧实现多项失败：缺 `provider`/`instructor_model`/`results`、无双模型测试与瞬态新判定、路由仍按字符串匹配）；实现后运行同一 Verify，再全量 `backend\venv\Scripts\python -m pytest -q tests` | Verify 118 passed（33.32s）；全量 1178 passed、1 skipped（130.90s），无失败 | `models/model_config.py`：`TestConnectionRequest` 增加可选 `provider`（合法值规范化、非法固定“服务提供商无效”）与 `instructor_model`（空白/非法固定“模型名称格式无效”）；`llm_gateway.check_connection` 新增 `provider` 参数：`api_key`/`base_url`/`provider` 全为 None 走缓存客户端（可仅覆盖 `model`），否则按有效 provider/base_url 解析档案、取请求 Key→已保存 Key→免 Key 占位 `"not-needed"`，用 `create_async_client(resolved_key, effective_base_url)` 一次性客户端并在 `finally` 关闭；需要 Key 且无 Key 时直接写 `not_configured` 用量行并抛 `GatewayError`、不创建客户端；空回复按成功返回；网关入口加 `_sync_config()` 按文件签名刷新并重置客户端；`routes/config.py` 实现目标解析（无 `model` 测已保存默认+非空且不同的结构化输出模型；`model`+不同 `instructor_model` 测草稿双模型；仅 `model` 或相同只测单模型）、`asyncio.gather` 并发逐目标收集、`perf_counter` 计算整数 `latency_ms`、按 cause 映射固定中文文案（`model_not_found` 含目标模型名）、`results` 组装与顶层规则（全成功 `response="连接成功"`、`model_used` 主模型、不设 `error_type`；失败取首个失败项 kind，单模型 `error` 为该项固定文案，双模型为 `"{默认模型|结构化输出模型}（{model}）：{固定文案}"`），删除全部上游字符串匹配，路由只记录 `exc.kind` 不记录上游文本；测试覆盖 D7 各场景（含清除 Key 后 degraded 路由双模型错误、模型配置路由双模型保存后测试） |
| 2.5 | 先新增 `tests/test_llm_no_text_classification.py` 静态扫描，并在 `test_resume_selection.py`、`test_experience_structure.py`、`test_gap_fill.py` 增加分类异常与文本提示测试，运行 `backend\venv\Scripts\python -m pytest -q tests/test_resume_selection.py tests/test_experience_structure.py tests/test_gap_fill.py tests/test_llm_no_text_classification.py`（旧实现 17 项失败：Key 预检查在本地/无 Key 场景仍提前 503、含提示词的上游文本被误判 invalid_output、静态扫描命中 `_INVALID_OUTPUT_HINTS`/字符串分类/`temperature` 探测）；实现后运行同一 Verify 与全量 `backend\venv\Scripts\python -m pytest -q tests` | Verify 338 passed（24.27s）；全量 1215 passed、1 skipped（141.67s），无失败 | `modules/resume_selection/llm.py` 删除 `_INVALID_OUTPUT_HINTS`、`_classify`、`LLMException`/`settings` 导入与 `call_llm` 开头的 Key 预检查，只按 `GatewayError.kind` 映射（`not_configured`→503，其他→502 原 kind），未知异常脱敏日志后归 `upstream_error`；`modules/data_entry/experience_service.py` 删除 `_INVALID_OUTPUT_HINTS`、`_classify`，`GatewayError` 映射不变，未知异常脱敏日志后 `_failed("upstream_error")`；`gap_fill` 的 `validation.invalid_output` 保持不变（经由 `call_llm` 分类异常驱动）；新增静态扫描测试覆盖：`backend/app` 无 `_INVALID_OUTPUT_HINTS`、除 `llm_adapter.py` 的 `temperature` 探测外不按 `"401"`/`"404"`/`"connect"`/`"validation error"` 等上游文本做成员匹配、`resume_selection/llm.py` 不做 Key 预检查、业务模块不直接做上游文本匹配；新增动态测试覆盖:多种 GatewayError cause（auth/model/bad_request/rate_limit/connection/upstream）均 502 `upstream_error`、`invalid_output`/`timeout` 映射保持、含旧提示词的上游文本不再被当成 `invalid_output`、无保存 Key 时 `call_llm` 不再预检查、本地免 Key 提供商在 `call_llm` 与 `resume-selection`/`gap-fill`/`experience/structure` 路由不做 503 |
| 2.6 | 先扩展 `tests/test_llm_usage.py` 与 `tests/test_llm_gateway.py`（旧调用新字段默认值、`total_tokens` 求和、扩展字段与显式费用、旧行可读与 `summarize` 结构、`FLUXCV_PRICING_FILE`/默认路径/缓存签名/公式与 6 位小数/缺失非法无匹配为 null/零费率/无提示词回答密钥、写入失败不影响、网关完整 usage/provider/latency/outcome_reason/同步路径）并在旧实现运行 `backend\venv\Scripts\python -m pytest -q tests/test_llm_usage.py tests/test_llm_gateway.py`（旧实现 30 项失败：缺新字段与价格表函数/网关未写扩展字段）；实现后运行同一 Verify 与全量 `backend\venv\Scripts\python -m pytest -q tests` | Verify 81 passed（29.19s）；全量 1239 passed、1 skipped（123.77s），无失败 | `llm_usage.py`：`record` 新增可选 `total_tokens`（未给时最终 prompt+completion 求和含估算）、`reasoning_tokens`、`cached_tokens`、`latency_ms`、`provider`、`outcome_reason`、`cost`、`currency`，旧字段与 `tokens_estimated` 语义不变、旧行可读、`summarize` 结构不变；本地价格表按 `FLUXCV_PRICING_FILE`（非空字符串优先）或 `app_config.ENV_PATH.parent/llm-pricing.json` 查找，按 `(path, mtime_ns, size)` 缓存读取结果，`resolve_pricing` 精确匹配 `(provider, model)` 且校验数字费率（拒绝 bool/非数字），`estimate_cost` 按 `(prompt*input + completion*output)/1_000_000` 保留 6 位小数，缺失/非法 JSON/无匹配返回 null 不抛错；`record` 未显式给 cost 且提供 provider/model 时自动按价格表计算 cost 与 currency；`llm_gateway.py` 的 `_Call` 记录开始时间、提取 `LLMUsage` 的 total/reasoning/cached，`finish` 写入墙钟整数 `latency_ms`、解析后档案 id `provider`、失败 cause 为 `outcome_reason`（成功 null）、完整 usage 与自动费用；异步与同步路径、`check_connection` 缺 Key 分支均传 provider/outcome_reason；usage 行不含提示词/回答/密钥，写入失败只记类型日志不影响业务 |
| 2.7 | 更新 `backend/API.md`（各调用 LLM 接口的可用性说明改为需要可用 LLM/本地免 Key；第 8 节 `/api/config` 新字段 `provider`/`requires_api_key`/`llm_available`、provider 取值、`POST /api/config` 的 `provider` 校验与“服务提供商无效”、进程环境变量优先与文件签名刷新、`/api/test-connection` 的 `provider`/`instructor_model`/目标规则/缓存与一次性客户端/`results`/顶层规则/按 cause 的固定文案表、用途表说明、用量新增字段与价格表格式/路径/缓存/公式/null 规则、环境变量示例与本地服务 Base URL）与 `backend/.env.example`（`FLUXCV_PROVIDER=auto` 与注释、ollama/vLLM 本地无 Key 示例、`FLUXCV_PRICING_FILE` 注释、进程环境变量优先说明、无真实密钥）；按 Verify 检索 `FLUXCV_PROVIDER\|FLUXCV_PRICING_FILE\|instructor_model\|llm_available\|results` | 两个文件均命中且与 2.1–2.6 实现契约一致（API.md 14 行、.env.example 5 行）；本任务仅文档与示例注释，无新测试（行为已由 2.1–2.6 测试证明） | 更新 `backend/API.md` 第 3/4/7/8 节与“环境变量配置”块、`backend/.env.example`；未写真实密钥 |
| 3.1 | `frontend/src/types/index.ts` 增加 `ProviderId`、`ModelConfig`/`ModelConfigData` 的 `provider`/`requiresApiKey`/`llmAvailable`、`ModelConfigRequest.provider`、`TestConnectionRequest.provider`/`instructor_model`、`TestConnectionResult`（`role`/`model`/`success`/`response`/`error`/`error_type`/`latency_ms`）与 `TestConnectionResponse.results`；`useModelConfig.ts` 映射三个新字段（旧响应缺字段时回退）、保存请求带 `provider`（`ModelConfigSaveInput.provider` 暂可选以让 3.1 任务独立通过类型检查，3.2 弹窗会始终传入）、清除密钥响应缺字段时按 `requiresApiKey` 保留 `llmAvailable`；运行 `cd frontend && npx tsc --noEmit`、`npm run lint` | 首次 tsc 因弹窗尚未传 `provider` 1 错误，改为可选并条件传递后 `npx tsc --noEmit` 退出码 0、0 错误；`npm run lint` 退出码 0、0 错误/0 警告 | 仅前端类型与 hook 映射，未改页面与弹窗样式；`frontend/dist` 被本地 dev 运行产生的改动未提交 |
| 3.2 | `frontend/src/app/workspace/page.tsx` 的 AI 可用性改为 `config.llm_available === true`（保留无令牌不探测、令牌变化重听、探测失败隐藏）；`model-config-modal.tsx` 增加 provider 下拉（自动识别/OpenAI/Moonshot/DeepSeek/Ollama/vLLM/自定义）与建议 Base URL 回填规则（当前为空或仍等于切换前建议值时替换，否则保留用户输入）、本地 provider/回环地址免 Key 提示与密钥状态文案（清除密钥后本地 `llmAvailable` 仍为 true 时显示未配置但 AI 可用）、测试连接发送草稿 `provider`/`base_url`/`api_key`/`model`/`instructor_model`（空白不传）、结果区逐模型显示默认/结构化输出模型成功/失败固定提示与耗时并兼容旧顶层字段、保存传 `provider`、清除确认文案兼容本地免 Key、长模型名用 `min-w-0`+`break-words`；自测状态清单与阶段 5 浏览器走查路径（假数据覆盖）：(1) 弹窗首次打开 `isLoaded` 前后与配置迟到同步；(2) provider 切换建议 URL 替换/保留；(3) Ollama/vLLM/回环显示免 Key 提示、已保存本地无 Key 状态文案；(4) 单模型/双模型成功、部分失败逐模型固定文案、旧响应无 `results` 回退；(5) 测试中按钮禁用且失败保留草稿；(6) 保存中/保存失败/操作错误、清除密钥确认/取消、清除后工作区 AI 仍可用；(7) 无管理令牌/探测失败隐藏 AI 区、375px 窄屏与长模型名不溢出。阶段 5 浏览器路径：首页→模型配置弹窗→各 provider/测试/保存/清除；工作区→配置管理令牌后 AI 入口显隐与清除本地密钥回归；运行 `npx tsc --noEmit`、`npm run lint`、`npm run build` | `npx tsc --noEmit` 退出码 0、0 错误；`npm run lint` 退出码 0、0 错误/0 警告；`npm run build` 退出码 0，生成 `/`、`/workspace`、`/workspace/resume` 静态路由 | 按现有 shadcn/ui 组件与弹窗样式实现，未加新颜色/间距体系、无新依赖；构建后已按前端规则还原 `frontend/dist` 到 HEAD（用户确认后执行 `git restore` + `git clean`），未提交 dist |
| 3.3 | 隔离端到端联调：在临时目录创建 `isolated.env`（空）、临时 `DATA_DIR` 与 `llm-pricing.json`，启动本机 mock OpenAI 兼容端点与两个隔离后端进程 A/B（共享临时 `FLUXCV_ENV_FILE`/`DATA_DIR`，`FLUXCV_ADMIN_TOKEN=<临时令牌>`，清除继承的真实 `FLUXCV_*`/`LLM_PURPOSE_*`/模型变量）；临时脚本 `<临时目录>/fluxcv_llm_e2e.py` 调用真实 HTTP 接口，不读取真实 `backend/.env` 与 `backend/data/`；覆盖：初次 GET config、A 保存本地 ollama 无 Key、B 跨进程刷新、无 body 双模型测试、草稿双模型测试、部分失败顶层错误、清除 Key 后本地仍可用、改 openai 无 Key 后远程 503 与连接测试 not_configured；另检查临时用量文件字段与敏感内容；运行 `backend\venv\Scripts\python.exe -X utf8 <临时目录>/fluxcv_llm_e2e.py`、后端全量 `backend\venv\Scripts\python -m pytest -q tests`、前端检查与构建（3.2 同一源码已通过）、还原 dist 并核对 `git status` | 联调脚本退出码 0，输出 `ALL E2E CHECKS PASSED`；后端全量 1239 passed、1 skipped（127.53s）；`git status --short` 干净（无 `.env`、`backend/data/`、`frontend/dist` 改动） | 证据见下方“CP3 验收对照”与“隔离端到端联调记录（3.3）”；仅更新 `verification.md`，未改业务代码；mock 端点仅本机回环地址与临时文件 |

## 规格一致性

检查时间：2026-12-17　轮次：第 1 轮 + 修复后第 2 轮复查
改动范围：b17f603..4c1b9c0，本变更 36 个文件（区间内另含并行变更 resume-editor 的归档/规格提交，不属于本变更范围，未纳入核对）
检查方式：按规格一致性检查逐条对照 `tasks.md`、5 份规格变更、`design.md` 与改动范围代码；前端按设计 D10 无自动化测试框架，弹窗与工作区场景以代码路径和阶段 5 浏览器 QA 记录核对

### 对照汇总

| 承诺来源 | 行数 | 符合 | 有问题 | 不适用 | 未核实 |
|---|---|---|---|---|---|
| 任务 | 14 | 14 | 0 | 0 | 0 |
| 需求（新增、修改） | 13 | 13 | 0 | 0 | 0 |
| 需求（删除） | 0 | 0 | 0 | 规格变更无 REMOVED 小节 | 0 |
| 需求（改名） | 0 | 0 | 0 | 规格变更无 RENAMED 小节 | 0 |
| 场景 | 65 | 65 | 0 | 0 | 0 |
| 设计决定 | 10 | 10 | 0 | 0 | 0 |
| 规格外行为 | — | — | 0 | — | — |

### CRITICAL

无。

### WARNING

- **W1** 设计 D6 / 需求“配置持久化与跨进程可见”要求刷新把 `.env` 变化写入运行时配置，但运行时刷新把非字符串类型字段写成原始字符串
  - 位置：`backend/app/config.py:152-160`（修复前直接 `setattr(settings, name, value)`）。`Settings.DATA_DIR` 是 `Path`、`DEBUG` 是 `bool`；`backend/API.md:699` 已把 `# DATA_DIR=C:/path/to/data` 列为 `.env` 可配置项。另一进程修改 `.env`（例如保存模型配置）后，刷新会把 `settings.DATA_DIR` 设为 `str`，随后 `llm_usage.record` 中 `settings.DATA_DIR / FILE_NAME` 抛 `TypeError`（只捕获 `OSError`），会打断业务调用，违背用量记录的“写入失败不影响结果”与跨进程刷新承诺
  - 归因：实现 → 阶段 4（规格与设计口径清楚，代码未按字段类型落入运行时值）
  - 修法：刷新应用单个 `.env` 键时按 `Settings.model_fields` 的字段类型转换（如 `TypeAdapter(info.annotation).validate_python(value)`），转换失败记录告警并保持上一个值；在 `backend/tests/test_config_loading.py` 增加 `.env` 中 `DATA_DIR`、`DEBUG` 刷新后类型正确的测试
  - 处理：已修复（提交 `8e97e08`；`backend/app/config.py:152-162` 增加字段类型转换与非法值告警；`backend/tests/test_config_loading.py::test_refresh_coerces_env_values_to_setting_types` 先失败后通过，`tests/test_config_loading.py tests/test_model_config_service.py tests/test_llm_config_routes.py` 84 passed、1 skipped）；第 2 轮复查记为符合

### SUGGESTION

无。

### 未核实

无。

### 第 2 轮复查

复查范围：`8e97e08..4c1b9c0`（W1 修复提交与代码审查第 1 轮修复提交）。逐项重读修复后的 `backend/app/config.py`、`backend/app/services/llm_adapter.py`、`frontend/src/components/model-config-modal.tsx` 及相关测试：

- W1（字段类型转换）：已修复，标记为符合（提交 `8e97e08`）；`DATA_DIR`/`DEBUG` 在刷新后保持 `Path`/`bool`，非法值告警并保持上一个值。
- 审查第 1 轮修复仅纠正实现，不新增或改变规格场景的对外行为：刷新跳过未变化的 `.env` 键（新增/变更/删除键继续应用，非法 provider 告警与路径变化重设基线不变）；`BadRequestError` 温度判定按结构化字段优先；前端 `auto` 建议 Base URL 为默认 OpenAI 地址。所有需求、场景、设计决定仍为符合。
- 规格外行为：未发现。

### 结论

第 1 轮：没有 CRITICAL，WARNING 1 个（W1，已修复）；SUGGESTION 0 个。第 2 轮复查：CRITICAL 0、WARNING 0、SUGGESTION 0、未核实 0。本检查未运行测试，验收证据见本文件后续各节。

## 回归验证

失败项逐个对照测试基线，标明是新增还是历史遗留。

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|
| 静态检查 | `cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint`；`tests/test_llm_no_text_classification.py` | 阶段 5 修复后：tsc 退出码 0（0 错误）；lint 输出 `No ESLint warnings or errors`；静态扫描测试随全量通过 | 无 | 无 |
| 单元 | `cd backend && ./venv/Scripts/python -m pytest -q tests` | 1242 passed、1 skipped（315.10s，阶段 5 W1 与审查修复后全量复跑） | 无 | 无 |
| 集成 | `tests/test_llm_config_routes.py tests/test_llm_gateway.py` 及隔离联调脚本；审查修复后相关 6 个测试文件 | 118 passed（CP3）；阶段 5 审查修复后 `test_config_loading.py test_model_config_service.py test_llm_adapter.py test_llm_gateway.py test_llm_config_routes.py test_llm_no_text_classification.py` 189 passed、1 skipped；隔离联调 `ALL E2E CHECKS PASSED` | 无 | 无 |
| 兼容性回归 | 后端全量（含旧用量行可读、`summarize` 结构、旧连接测试字段、业务 503/502 契约、旧请求校验） | 1242 passed、1 skipped | 无 | 无 |
| 端到端 | 隔离 A/B 双进程 + mock OpenAI 端点脚本（任务 3.3）；阶段 5 浏览器 QA（隔离后端 + mock 端点 + 静态前端） | CP3 `ALL E2E CHECKS PASSED`（见联调记录）；阶段 5 浏览器 QA 路径全部通过（见 QA） | 无 | 无 |
| 性能与安全 | 密钥/上游文本脱敏、无提示词回答密钥入用量、用量写入失败不影响业务、鉴权与 CORS 既有测试；浏览器 QA 检查密钥不回显与错误无上游原文 | 全部通过；联调响应/日志/用量不含临时密钥或提示词；QA 弹窗不回显密钥、错误文案为固定中文 | 无 | 无 |
| 提交信息 | `sh tools/check-commit-msg.sh --range b17f603..HEAD`（`core.hooksPath=tools/git-hooks` 已启用） | 退出码 0，区间内提交全部符合；最终提交由启用中的 commit-msg 钩子校验 | 无 | 无 |

阶段 5 修复轮次记录：W1 修复提交 `8e97e08`（`test_config_loading.py` 新增类型转换测试，先失败后通过）；审查第 1 轮修复提交 `4c1b9c0`（`test_model_config_service.py`、`test_llm_adapter.py` 各新增回归测试，先失败后通过，相关 6 个测试文件 189 passed、1 skipped）。阶段 5 未产生新增失败，测试基线无历史遗留失败。

## CP3 验收对照

| 验收 | 证据 |
|---|---|
| 1 无上游文本分类 | `tests/test_llm_no_text_classification.py` 静态扫描 `_INVALID_OUTPUT_HINTS` 与 `"401"`/`"404"`/`"connect"`/`"validation error"` 等成员匹配、`temperature` 探测仅在 `llm_adapter.py`；`test_llm_adapter.py` 按 SDK 异常/状态码映射；`test_llm_gateway.py` 按 cause 重试；`test_llm_config_routes.py` 按 cause 固定文案 |
| 2 适配器与能力档案 | `tests/test_llm_profiles.py`、`tests/test_llm_adapter.py`、`tests/test_llm_gateway.py` 覆盖 OpenAI/Moonshot/DeepSeek/Ollama/vLLM/custom 差异、kimi-k2.6 省略温度、o 系列/`max_completion_tokens`、未知模型默认能力、温度拒绝单次回退、`json_mode`/`response_format` |
| 3 本地模型无 Key | `tests/test_llm_service_provider.py`、`tests/test_llm_config_routes.py`（本地保存/连接测试/清除密钥后仍可用）、`tests/test_resume_selection.py`/`test_experience_structure.py`/`test_gap_fill.py`（本地免 Key 不 503）；隔离联调：A 保存 ollama 无 Key `llm_available=true`、双模型连接测试成功、`POST /api/experience/structure` 200；改 openai 无 Key 后该业务接口 503 `LLM_NOT_CONFIGURED` |
| 4 统一错误模型 | `tests/test_llm_errors.py`、`tests/test_llm_adapter.py`、`tests/test_llm_gateway.py` 覆盖 9 类 SDK 异常/状态码、cause/kind/retryable/http_status/retry_after、只重试可重试原因、Retry-After 与总预算、不可重试仅一次 |
| 5 业务错误契约不变 | `tests/test_resume_selection.py`、`tests/test_experience_structure.py`、`tests/test_gap_fill.py` 覆盖 503/502 与 `details.reason` 四类及多个 cause 归 `upstream_error`；隔离联调 503 响应 `{"code":"LLM_NOT_CONFIGURED"}` |
| 6 连接测试 | `tests/test_llm_config_routes.py`：无 body 默认+结构化双模型、草稿 `model`+`instructor_model`、单模型只传 `model`、部分失败顶层 `结构化输出模型（old-instructor）：...`、固定错误文案、空回复成功、kimi 已知档案不发温度、`results` 与旧顶层字段；隔离联调双模型成功与部分失败响应记录见下 |
| 7 配置优先级与可见性 | `tests/test_config_loading.py` 子进程进程环境变量优先与文件签名刷新；`tests/test_llm_config_routes.py` 第二读取者刷新、非法 provider 不落盘、不回显密钥；隔离联调 A 保存后运行中的 B `GET /api/config` 返回新 provider/模型/base_url 且 `llm_available=true` |
| 8 用量与费用 | `tests/test_llm_usage.py`（旧调用新字段默认、`total_tokens` 求和、扩展字段/费用 6 位小数、价格表路径/缓存/缺失非法为 null、旧行可读与 `summarize` 结构不变、不含提示词回答密钥、写入失败不影响）；`tests/test_llm_gateway.py`（完整 usage、provider、latency_ms、outcome_reason、同步路径）；隔离联调用量文件含 `total_tokens`/`latency_ms`/`provider`/`outcome_reason`，不含提示词文本 |
| 9 前端 | `frontend/src/types/index.ts`、`useModelConfig.ts`、`model-config-modal.tsx`、`workspace/page.tsx` 改动；`npx tsc --noEmit` 0 错误、`npm run lint` 0 错误/0 警告、`npm run build` 通过生成 `/`、`/workspace`、`/workspace/resume`；已还原 `frontend/dist`，`git status --short` 干净 |
| 10 全量回归与文档 | 后端全量 `pytest -q tests` 1239 passed、1 skipped（127.53s，测试全打桩不调用真实 LLM、不读写真实 `backend/data`）；`backend/API.md` 14 处、`backend/.env.example` 5 处关键字检索与实现一致 |

## 隔离端到端联调记录（3.3）

命令：`backend\venv\Scripts\python.exe -X utf8 <临时目录>/fluxcv_llm_e2e.py`；使用临时 `isolated.env`、临时 `DATA_DIR`、临时 `llm-pricing.json`，清除继承的 `FLUXCV_*`/`LLM_PURPOSE_*`/模型环境变量；两个 uvicorn/FastAPI 进程 A、B 共享同一临时 `.env` 与数据目录；mock 端点为 `http://127.0.0.1:<mockport>/v1`（非 missing 模型返回 200 聊天响应，`*missing*` 返回 404）。

| 步骤 | 响应摘要（脱敏） |
|---|---|
| 初始 A/B `GET /api/config` | `success=true`，`config={base_url:"https://api.openai.com/v1", default_model:"gpt-4o-mini", instructor_model:"gpt-4o-mini", has_api_key:false, provider:"auto", requires_api_key:true, llm_available:false}` |
| A `POST /api/config` 本地 provider 无 Key | `success=true`，`config={base_url:"http://127.0.0.1:<mockport>/v1", default_model:"mock-good", instructor_model:"mock-instructor", has_api_key:false, provider:"ollama", requires_api_key:false, llm_available:true}`；临时 `.env` 写入 `FLUXCV_PROVIDER=ollama`、`FLUXCV_BASE_URL=<mock>`、模型名，无真实密钥 |
| B `GET /api/config`（跨进程刷新） | `provider="ollama"`、`default_model="mock-good"`、`instructor_model="mock-instructor"`、`base_url=<mock>`、`requires_api_key:false`、`llm_available:true`，证明运行中其他进程看到 A 的保存 |
| A `POST /api/test-connection` 无 body（双模型） | `success=true`、`response:"连接成功"`、`model_used:"mock-good"`、无顶层 `error_type`；`results` 按顺序为 `{role:"default", model:"mock-good", success:true, latency_ms:<非负整数>}` 与 `{role:"instructor", model:"mock-instructor", success:true, latency_ms:<非负整数>}` |
| A 草稿 `provider`/`base_url`/`model`/`instructor_model` | `success=true`；`results` 为 `default:draft-default` 与 `instructor:draft-instructor` 均成功，使用一次性客户端且临时 `.env` 未被改写 |
| A 部分失败（`model=mock-good`, `instructor_model=missing-model`） | `success=false`、`error_type:"upstream_error"`、`error:"结构化输出模型（missing-model）：模型 'missing-model' 不存在或不可用"`；`results[0].success=true`，`results[1]={success:false, error:"模型 'missing-model' 不存在或不可用", error_type:"upstream_error"}` |
| A `DELETE /api/config/api-key`（本地免 Key） | `success=true`、`message:"API 密钥已清除"`、`config.has_api_key=false`、`requires_api_key=false`、`llm_available=true` |
| 清除密钥后 A `POST /api/experience/structure` | HTTP 200，`{project:{name:"示例项目", organization:"示例组织", role:"开发者", time:"2024", type:"project"}, points:[{line:"完成示例工作", tags:[], metric:null}]}`，证明本地免 Key 业务调用正常 |
| A 改 `provider=openai` 无 Key 后 `POST /api/config` | `config={provider:"openai", requires_api_key:true, has_api_key:false, llm_available:false, ...}` |
| 上述配置下 A `POST /api/experience/structure` | HTTP 503，`{status:"error", code:"LLM_NOT_CONFIGURED", message:"The LLM is not configured: set FLUXCV_API_KEY", details:{}}` |
| 上述配置下 A `POST /api/test-connection` 单模型 `{"model":"mock-good"}` | `success=false`、`error:"未提供 API 密钥"`、`error_type:"not_configured"`、`results[0]={role:"default", model:"mock-good", success:false, error:"未提供 API 密钥", error_type:"not_configured"}`，未创建客户端 |
| 临时 `DATA_DIR/llm_usage.jsonl` 检查 | 记录可逐行解析，含 `purpose`/`model`/`outcome`/`outcome_reason`/`provider`/`total_tokens`/`latency_ms` 字段，覆盖成功（`outcome_reason` 为 null）、`upstream_error`/`model_not_found` 与 `not_configured`；全文不含提示词“主导校园二手平台重构”或临时密钥（`missing-model` 仅作为模型名出现） |

前端还原记录：构建后按用户确认执行 `git restore --source=HEAD --staged --worktree -- frontend/dist` 与 `git clean -fd -- frontend/dist`，随后 `git status --short` 为空（无 `.env`、`backend/data/`、`frontend/dist` 误改）。

## 审查

审查范围：`b17f603..8e97e08`（本轮代码审查前 HEAD），独立子 agent 只读审查（未参与实现）；修复提交 `4c1b9c0` 后交回同一审查者复查（范围 `8e97e08..4c1b9c0`）。

| 意见 | 来源 | 处理 |
|---|---|---|
| [WARNING][引入] `backend/app/config.py:203-208` 刷新会对新快照所有键逐一调用 `_apply_env_change`（含未变键），而 `backend/app/services/model_config.py:103` 保存时省略 `instructor_model` 仅把当前进程 `settings.INSTRUCTOR_MODEL` 设为 `default_model`、`.env` 的 `INSTRUCTOR_MODEL` 行保持旧值；外部 `.env` 变更触发刷新时会把这个运行时值改回文件旧值，保存响应与其他进程看到的 `instructor_model` 不一致；依据：design D6、spec llm-management / 配置持久化与跨进程可见、API.md | 子 agent 第 1 轮 #1 | 成立，已修复（提交 `4c1b9c0`）：`backend/app/config.py:203-206` 刷新只处理旧快照与本次文件值不同的键（新增、变更、删除），未变化的键不再覆盖运行时值；新增回归测试 `tests/test_model_config_service.py::test_external_refresh_does_not_revert_omitted_instructor_runtime_fallback`（先失败后通过）；相关 6 个测试文件 189 passed、1 skipped |
| [WARNING][引入] `frontend/src/components/model-config-modal.tsx:183-199` 切换 provider 只在上一个建议 Base URL 非空且当前 Base URL 等于它时替换 URL，而 `auto` 建议值为空；默认配置（`auto` + `https://api.openai.com/v1`）切到 `ollama`/`vllm` 不更新 Base URL，保存后会以显式本地 provider + OpenAI 地址发请求（占位密钥被拒）且配置显示可用；依据：产物未覆盖（design D10 未覆盖 auto 初始 URL 恰为其他 provider 默认地址的场景）、spec workspace-ai / 本地模型免 Key | 子 agent 第 1 轮 #2 | 成立，已修复（提交 `4c1b9c0`）：`frontend/src/components/model-config-modal.tsx:56-61` 将 `auto` 的建议 Base URL 设为 `https://api.openai.com/v1`，默认配置切到 Ollama/vLLM 时按 D10 规则回填本地地址，自定义 Base URL 仍保留；`npx tsc --noEmit` 通过；浏览器复验见 QA |
| [SUGGESTION][引入] `backend/app/services/llm_adapter.py:168-175` `_is_temperature_rejection` 对 `BadRequestError` 在 `param`/`code` 已给出其他字段时仍用消息文本含 `temperature` 判定，与 design D2“结构化字段缺失时才回退检查错误文本”不一致，可能把其他 400 误判为温度被拒并额外请求一次；依据：design D2 / 验收 1、2 | 子 agent 第 1 轮 #3 | 成立，已修复（提交 `4c1b9c0`）：`backend/app/services/llm_adapter.py:168-179` 仅当 `param` 为 `temperature` 或 `code` 命中温度码时判定，`param`/`code` 已有其他值时直接判否，两者均缺失才检查文本；新增回归测试 `tests/test_llm_adapter.py::test_structured_bad_request_with_other_param_does_not_fall_back_to_text_probe`（先失败后通过）；相关测试 189 passed、1 skipped |
| 复查：第 1 轮 3 项（WARNING 2、SUGGESTION 1）已确认解决，复查未发现新问题；刷新变化键判定不破坏新增/删除/非法 provider 告警与路径变化重设基线，前端 `auto` 建议值不改其他 provider 切换行为，温度判定保留既有结构化与文本回退分支 | 子 agent 第 2 轮复查 | 无需处理；门禁提示：CRITICAL 0 条、WARNING 0 条、SUGGESTION 0 条 |

门禁提示（第 1 轮）：CRITICAL 0 条、WARNING 2 条、SUGGESTION 1 条；3 项均已修复并经同一审查者第 2 轮复查通过。

## 验收条件

逐条对应 `proposal.md` 的验收条件；阶段 4 证据见“CP3 验收对照”，阶段 5 复验使用本轮实际运行的命令与 QA 记录。

| 验收条件 | 阶段 5 证据 | 状态 |
|---|---|---|
| 1 无按上游文本分类 | `tests/test_llm_no_text_classification.py` 静态扫描（全量套件通过）；`tests/test_llm_adapter.py` SDK 异常映射；审查修复 #3 后温度结构化字段优先，回归测试通过 | 通过 |
| 2 适配层请求构造与能力档案 | `tests/test_llm_profiles.py`、`tests/test_llm_adapter.py`、`tests/test_llm_gateway.py` 全量通过（含 kimi-k2.6 省略温度、OpenAI 推理模型 `max_completion_tokens`、未知模型温度拒绝单次回退） | 通过 |
| 3 本地模型无 Key | 后端测试全量通过；隔离联调记录（本地 provider `llm_available=true`、双模型连接成功、业务接口 200）；浏览器 QA：默认 `auto` 切 `Ollama` 自动回填本地 Base URL，无 Key 测试连接两条成功、保存后 `/workspace` 显示 AI 增强 | 通过 |
| 4 统一错误模型 | `tests/test_llm_errors.py`、`test_llm_adapter.py`、`test_llm_gateway.py` 全量通过；浏览器 QA 部分失败与未配置密钥固定文案符合 | 通过 |
| 5 业务错误契约不变 | `tests/test_resume_selection.py`、`test_experience_structure.py`、`test_gap_fill.py` 全量通过；隔离联调 503 `LLM_NOT_CONFIGURED` 与四类 `details.reason` | 通过 |
| 6 连接测试逐模型结果 | `tests/test_llm_config_routes.py`、`test_llm_gateway.py` 全量通过；浏览器 QA：无 body/草稿双模型成功、`missing-model` 部分失败显示 `结构化输出模型：missing-model 模型 'missing-model' 不存在或不可用` 且无上游原文 | 通过 |
| 7 配置优先级与可见性 | `tests/test_config_loading.py`（含 W1 修复后的类型转换测试）、`test_model_config_service.py`、`test_llm_config_routes.py` 全量通过；不改写真实 `.env` | 通过 |
| 8 用量记录与费用 | `tests/test_llm_usage.py`、`test_llm_gateway.py` 全量通过；隔离联调用量文件核对记录见上（不含提示词与密钥） | 通过 |
| 9 前端配置弹窗与工作区可用性 | `npx tsc --noEmit` 0 错误、`npm run lint` 0 错误/0 警告、`npm run build`（指向隔离后端）通过；浏览器 QA 覆盖本地免 Key 测试/保存、密钥不回显与清除二次确认、需要 Key 未配置时 `/workspace` 隐藏 AI 增强、清除管理令牌隐藏；`frontend/dist` 已还原 | 通过 |
| 10 后端全量通过、文档同步 | 阶段 5 修复后全量 `pytest -q tests` 见“回归验证”；`backend/API.md`、`backend/.env.example` 已在任务 2.7 更新并随全量静态扫描通过 | 通过 |

## QA

环境：独立隔离后端（`127.0.0.1:8100`，临时 `FLUXCV_ENV_FILE`、临时 `DATA_DIR`、`FLUXCV_ADMIN_TOKEN=<临时令牌>`，清除继承的 `FLUXCV_*`/`LLM_PURPOSE_*`/模型环境变量）+ 本机 mock OpenAI 兼容端点（`http://127.0.0.1:8911/v1`，模型名含 `missing` 返回 404，其余返回 200 聊天响应与 usage）+ 以 `NEXT_PUBLIC_API_URL=http://127.0.0.1:8100` 构建的静态前端（`http://localhost:3100`，`output: export`）；使用真实浏览器（Chromium）操作，不读写真实 `backend/.env` 与 `backend/data/`。验证结束后已停止隔离服务、删除前端构建产物并执行 `git restore --source=HEAD --staged --worktree -- frontend/dist` 与 `git clean -fd -- frontend/dist`，`git status --porcelain` 为空。

| 路径 | 操作与预期 | 结果 |
|---|---|---|
| 首页配置弹窗与本地免 Key | 输入临时管理令牌保存并重新加载后打开“模型配置”；从默认 `auto` 切到 `Ollama`，确认 Base URL 自动回填 `http://localhost:11434/v1`（审查 #2 修复）；改 Base URL 为 `http://127.0.0.1:8911/v1`、默认模型 `mock-good`、结构化输出模型 `mock-instructor`，不填密钥点“测试连接” | 通过：出现两条成功行（`默认模型：mock-good 连接成功`、`结构化输出模型：mock-instructor 连接成功`）；保存成功、弹窗关闭 |
| 工作区 AI 可见性（本地） | 保存 Ollama 无 Key 配置后进入 `/workspace`；另以隔离接口写入本地配置并重开弹窗核对状态 | 通过：`/workspace` 显示“AI 增强（JD 匹配选点、缺口追问补点、导入抽取、AI 草稿审阅）”；弹窗显示“服务器未配置密钥（本地服务无需密钥，AI 功能仍可使用）”，无“清除 API 密钥”按钮 |
| 双模型部分失败 | 将结构化输出模型改为 `missing-model` 点“测试连接”；恢复 `mock-instructor` 并保存 | 通过：显示“连接失败”，两条结果分别为 `默认模型：mock-good 连接成功` 与 `结构化输出模型：missing-model 模型 'missing-model' 不存在或不可用`；页面无英文上游原文；恢复保存成功 |
| 保存与不回显密钥 | 在密钥输入框输入临时测试密钥保存后重开弹窗 | 通过：API 密钥输入框为空（placeholder 为“留空则保持已保存的密钥”），显示“服务器已配置”与“清除 API 密钥”按钮，未回显密钥 |
| 清除密钥（需 Key 的远端 provider） | 在 `OpenAI` 已保存密钥状态下点击“清除 API 密钥”并确认 | 通过：出现二次确认“确认清除 / 服务器上已保存的 API 密钥？需要密钥的服务商清除后将无法调用模型，需重新填写密钥；本地免 Key 服务不受影响。”；确认后状态变为“服务器未配置”，`/workspace` 隐藏“AI 增强”且无错误提示，核心工作区正常；弹窗点“测试连接”返回“连接失败 — 未提供 API 密钥（10 ms）”，未发起上游请求 |
| 清除管理令牌 | `/workspace` 可见“AI 增强”时点击“清除管理令牌” | 通过：“AI 增强”立即隐藏、“清除管理令牌”按钮消失，无错误对话框或额外提示，核心工作区仍可用 |
| 控制台 | 本地免 Key 配置访问 `/workspace` 后读取浏览器控制台 | 通过：0 条 error |

### 无障碍

未做专项无障碍检查：本次界面改动仅把 `auto` 的建议 Base URL 设为默认 OpenAI 地址，未新增或改动自定义交互控件与文案结构；既有弹窗与按钮沿用原有组件。如后续做无障碍验收再按无障碍能力补充。

## 未覆盖的范围

- 未连接真实 OpenAI/Moonshot/DeepSeek/Ollama/vLLM 服务：外部网络错误、真实限流/额度/超时行为以 SDK 异常模拟、本机 mock 端点与隔离联调验证；真实服务的端到端压测不在本次范围。
- 未做前端组件自动化测试、专项无障碍与性能剖析：项目无前端测试框架；阶段 5 以真实浏览器 QA 覆盖主要路径，构建产物未做包体/首屏专项测量。
- 并行变更 `resume-editor` 的文件与归档提交不在本任务范围，未纳入审查与回归。
- 阶段 6 交付已完成（规格同步、PR #27 已合并）；阶段 7 归档后补充归档路径与测试基线更新。

## 交付

### 规格同步报告

同步变更：`llm-provider-abstraction`；范围：`specs/` 下 5 个能力；动笔前逐能力定性均为“合并”（正式规格均存在，无新建、退役、已同步或阻塞）。正式规格 Purpose 均沿用原文（规格变更未另写 Purpose，无待修改项）。

| 能力 | 正式规格 | 结果 | 新增需求 | 修改需求 | 删除 | 改名 |
|---|---|---|---|---|---|---|
| `llm-management` | `.viberigor/specs/llm-management/spec.md` | 合并 | 厂商档案与请求适配；配置持久化与跨进程可见；连接测试逐模型结果（3） | 统一调用入口；超时与重试；密钥边界；输出校验与失败分类；用量记录；现有行为不变（6） | 无 | 无 |
| `workspace-ai` | `.viberigor/specs/workspace-ai/spec.md` | 合并 | 无 | AI 增强入口按 Key 显示（1；按 `llm_available` 口径更新，新增“本地模型免 Key 时显示 AI 入口”，原“未配置 Key 时隐藏”改写为“LLM 不可用时隐藏”） | 无 | 无 |
| `core-workspace` | `.viberigor/specs/core-workspace/spec.md` | 合并 | 无 | 无 Key 时工作区可用（1；按 `llm_available` 口径更新两个场景） | 无 | 无 |
| `resume-selection` | `.viberigor/specs/resume-selection/spec.md` | 合并 | 无 | LLM 失败的处理（1；增加“本地模型免密钥可调用”） | 无 | 无 |
| `gap-fill` | `.viberigor/specs/gap-fill/spec.md` | 合并 | 无 | LLM 失败（1；增加“本地模型免密钥可调用”） | 无 | 无 |

门禁前待处理：无（无阻塞能力、无新建 TBD Purpose、无退役能力）。

自检：用临时脚本逐份解析正式规格和 5 份规格变更，结果 `ALL_OK`——无 `## ADDED/MODIFIED/REMOVED/RENAMED Requirements` 残留；需求数量 11/7/7/9/8，无重名；每条需求含 SHALL 或 MUST、至少一个场景、每个场景有 WHEN/GIVEN 与 THEN；规格变更的 9/1/1/1/1 个需求块与正式规格同名块逐字一致；未提及内容与顺序保持不变；每份正式规格 Purpose 仍在。

### 变更说明（给使用者）

**改了什么**
- 支持 OpenAI、Moonshot、DeepSeek、OpenAI 兼容自定义服务与本地 Ollama/vLLM；新增 `FLUXCV_PROVIDER`（默认 `auto`，可按 Base URL 主机识别，也可显式指定）。
- 模型配置弹窗新增“服务提供商”选择；本地 provider（Ollama/vLLM/回环地址）无需 API Key 即可保存、测试连接与正常调用 LLM；配置支持通过 `FLUXCV_ENV_FILE` 指向的 `.env` 跨进程刷新；`GET /api/config` 新增 `provider`、`requires_api_key`、`llm_available`（不返回密钥或占位密钥）。
- 连接测试支持逐模型结果：未传 `model` 且默认模型与结构化输出模型不同时同时测试两者，草稿传 `model` + `instructor_model` 可测两个草稿模型；返回 `results` 数组与固定中文错误文案，不包含上游原文、地址或密钥。
- 统一错误模型：SDK 异常按类型/状态码归类为 `not_configured`/`timeout`/`upstream_error`/`invalid_output` 与细分原因；只重试可恢复原因（超时、连接失败、限流、5xx/未知上游、无效输出），鉴权/模型不存在/参数错误/上下文超限/内容拦截不重试；429 遵守 `Retry-After` 且不越过总超时；未知模型 temperature 被拒时适配层去温度回退一次且不占网关尝试次数。
- 用量 `DATA_DIR/llm_usage.jsonl` 保留旧字段，新增 `total_tokens`、`reasoning_tokens`、`cached_tokens`、`latency_ms`、`provider`、`outcome_reason`、`cost`、`currency`；配置本地价格表（`FLUXCV_PRICING_FILE`，缺省为 `.env` 同目录 `llm-pricing.json`）时估算费用，缺失/非法时不报错；旧用量行仍可读取，`summarize` 返回结构不变；用量写入失败不影响业务。
- 工作区 AI 区域按 `llm_available` 显示：保存了密钥或使用本地免 Key 模型时显示，需要密钥且未配置时隐藏；业务接口错误契约保持 503 `LLM_NOT_CONFIGURED` / 502 `LLM_FAILED` 与 `details.reason`。

**对使用的影响**
- 现有 `.env` 中的 `FLUXCV_API_KEY`、`FLUXCV_BASE_URL`、模型名继续有效，无需迁移；`FLUXCV_PROVIDER` 不填时为 `auto`。本地模型需在服务端设为 `ollama`/`vllm` 或填写回环 Base URL，才按免 Key 处理。
- `POST /api/config` 与 `DELETE /api/config/api-key` 的响应新增 `provider`、`requires_api_key`、`llm_available`；`POST /api/test-connection` 新增 `results` 字段，旧顶层字段与旧客户端兼容。`POST /api/config` 的 `api_key`/`base_url` 留空行为保持不变，新增可选 `provider`（非法值固定 422“服务提供商无效”）。
- 行为变化：401/404/400/上下文超限/内容拦截不再重试；429 按 `Retry-After` 等待并可因总超时直接结束；`POST /api/test-connection` 不带 `model` 时可能同时测试两个模型；本地免 Key 模型不再返回 503，而需要密钥且未配置时仍返回 503。
- 配置优先级变为进程环境变量 > `.env` > 默认值；另一进程保存 `.env` 后，运行中的进程在下次配置接口或 LLM 调用时自动检测文件变化并刷新，无需重启；`.env` 删除键（非进程环境变量提供）会恢复默认或清空。

**升级注意**
- 生产部署若在 `.env` 中设置了 `FLUXCV_PROVIDER`，请使用允许的 7 个值（`auto`、`openai`、`moonshot`、`deepseek`、`ollama`、`vllm`、`custom`），非法值会导致启动报错或保存被拒。
- 首次使用本地模型时，请在配置弹窗选择对应 provider 或填写回环 Base URL；仅修改模型名不会自动切换为免 Key。
- 如需费用估算，按 `backend/API.md` 的 `llm-pricing.json` 结构提供本地价格表；不提供时费用为空，不影响调用与用量统计。

### 交付状态

| 项目 | 状态 | 实际记录与说明 |
|---|---|---|
| 规格同步 | 已完成 | 5 个能力合并到 `.viberigor/specs/`，自检 `ALL_OK` |
| 变更说明 | 已完成 | 见本节“变更说明（给使用者）”；项目无 CHANGELOG，未新建文件 |
| 本地提交 | 已完成 | 规格同步、交付记录与执行记录本地提交（提交信息 `docs(llm): 同步正式规格并记录交付`） |
| 推送 | 已完成 | 分支 `feat/llm-provider-abstraction` 已推送至 `origin/feat/llm-provider-abstraction`；分支基于 `origin/main` 重放本任务 22 个提交（排除并行 `resume-editor` 提交与共享 `workflow-state.md`），重放分支验证：后端全量 1242 passed、1 skipped，`npx tsc --noEmit`、`npm run lint`、`npm run build` 均通过，提交信息检查退出码 0 |
| 开 PR | 已完成 | 以 Jin-sjh 创建 [PR #27](https://github.com/SinanHammer/fluxcv/pull/27)（base `main`，head `feat/llm-provider-abstraction`），描述按项目注册的通用 PR 模板填写（无项目自有模板） |
| CI 与审批 | 不适用 | 项目未配置 CI；PR 由 Jin-sjh 创建并在用户明确同意后合并 |
| 合并 | 已完成 | 用户明确同意后执行 `gh pr merge 27 --merge`：PR 状态 `MERGED`，merge commit `62bd62e`（2026-12-17T08:40:48Z），`f2861ed` 已进入 `origin/main` |
| 发布及发布后验证 | 未做 | 项目无发布流程配置，用户未要求发布 |
| 范围外问题 | 本任务未新增 | `.viberigor/issues.md` 无本任务新增待提交条目；本任务修复/行为见阶段 5 记录 |
