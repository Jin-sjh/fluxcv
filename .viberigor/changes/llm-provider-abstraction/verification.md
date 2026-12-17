# 验证记录：LLM 统一抽象与多厂商适配

任务起点提交：b17f603

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | 先运行 `pytest -q tests/test_llm_errors.py`（`ModuleNotFoundError: app.services.llm_errors`）；实现后 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_llm_errors.py tests/test_llm_gateway.py`；全量 `cd backend && ./venv/Scripts/python -m pytest -q tests` | Verify 73 passed；全量 996 passed、1 skipped（115.94s），无失败 | 新增 `llm_errors.py`：四类 `KIND_*`、12 个 `CAUSE_*`、`CAUSE_TO_KIND`/`CAUSE_RETRYABLE`、固定 `FAILURE_TEXT`/`failure_text`、扩展 `GatewayError`（旧构造兼容，新增 cause/retryable/retry_after/http_status，retry_after 负值归 0）；`llm_gateway.py` 改为导入并重导出旧符号，删除重复定义；全套 1 skipped 为既有跳过 |
| 1.2 | 先运行 `pytest -q tests/test_llm_profiles.py`（`ModuleNotFoundError: app.services.llm_profiles`）；实现后 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_llm_profiles.py`；全量 `cd backend && ./venv/Scripts/python -m pytest -q tests` | Verify 50 passed（0.73s）；全量 1046 passed、1 skipped（111.80s），无失败 | 新增 `llm_profiles.py`：7 个 provider 合法值、6 个档案默认 Base URL/Key 规则/占位 Key、host 与回环自动识别（含 11434→ollama、8000→vllm、其他回环→custom）、`requires_api_key` 解析、模型规则（kimi-k2.6 / OpenAI 推理模型 / deepseek-reasoner）、`json_object` 仅 openai 默认 true；纯函数不读 settings；全量为任务 1.1 后新增 50 个测试，1 skipped 为既有跳过 |
| 1.3 | 先运行 `pytest -q tests/test_llm_adapter.py`（`ModuleNotFoundError: app.services.llm_adapter`）；实现后 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_llm_adapter.py`；全量 `cd backend && ./venv/Scripts/python -m pytest -q tests` 首次 1 失败（`test_no_business_module_builds_or_calls_a_client` 白名单未含新适配层），将 `llm_adapter.py` 加入白名单后重跑全量 | Verify 41 passed（0.99s）；全量 1087 passed、1 skipped（130.11s），无失败 | 新增 `llm_adapter.py`：`LLMRequest`/`LLMResponse`/`LLMUsage`/`LLMAdapter`、`OpenAICompatibleAdapter`（按能力构造 kwargs、同步 `with_options(timeout=...)`、响应与 usage 明细归一化、空 choices/content_filter 分类、温度拒绝单次无状态回退、SDK/httpx/未知异常映射矩阵含 `Retry-After` 秒数与 HTTP-date、`insufficient_quota` 不可重试、`LengthFinishReasonError`→`invalid_output`）；超出 Files 的必要改动为白名单补 `llm_adapter.py`（1.4 白名单要求提前落实） |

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
