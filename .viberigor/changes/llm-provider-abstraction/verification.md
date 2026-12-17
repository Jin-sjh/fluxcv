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

## 规格一致性

## 回归验证

失败项逐个对照测试基线，标明是新增还是历史遗留。

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|
| 静态检查 | | | | |
| 单元 | | | | |
| 集成 | | | | |
| 兼容性回归 | | | | |
| 端到端 | | | | |
| 性能与安全 | | | | |
| 提交信息 | | | | |

## 审查
