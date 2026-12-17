# Tasks

验证命令：后端 `cd backend && ./venv/Scripts/python -m pytest -q tests`（PowerShell：`backend\venv\Scripts\python -m pytest -q tests`）；前端 `cd frontend && npx tsc --noEmit`、`npm run lint`，构建变更再加 `cd frontend && npm run build`，之后按前端目录规则还原 `frontend/dist`。测试与联调只用临时 `FLUXCV_ENV_FILE`、临时 `DATA_DIR`、打桩 LLM 或本机 mock 端点，不读写真实 `backend/.env` 与 `backend/data/`；不提交 `frontend/dist`。前端没有测试框架，界面行为由检查点 CP3 与阶段 5 浏览器验证覆盖，不新增依赖。每个任务完成后在 `.viberigor/changes/llm-provider-abstraction/verification.md` 的“任务验证”里追加一行：命令、结果、失败或跳过说明。

## 1. 错误模型、能力档案与适配层（CP1）

- [x] 1.1 统一错误模型与固定文案
  - Files: `backend/app/services/llm_errors.py`（新建）、`backend/app/services/llm_gateway.py`、`backend/tests/test_llm_errors.py`（新建）、`backend/tests/test_llm_gateway.py`
  - Steps: 先写失败测试，覆盖：旧构造 `GatewayError(kind, detail)` 兼容且 `.kind`/`.detail` 保持；`cause` 省略时按同名或 `upstream_error` 推导；`kind` 四类映射（`not_configured`/`timeout`/`invalid_output`/其余 `upstream_error`）；`retryable` 按 cause 表（`rate_limited` 的 `insufficient_quota` 不可重试、`invalid_output` 可重试、auth/model/bad_request/context_length/content_filter/temperature_rejected 不可重试）；`failure_text` 固定中文且不含上游文本；`GatewayError` 增加 `cause`/`retryable`/`retry_after`/`http_status` 默认值。再实现 `llm_errors.py`，网关改为从该模块导入并重导出 `GatewayError`、`failure_text` 与 `KIND_*`，删除网关内重复定义
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_llm_errors.py tests/test_llm_gateway.py` 通过
- [x] 1.2 厂商档案与模型能力解析
  - Files: `backend/app/services/llm_profiles.py`（新建）、`backend/tests/test_llm_profiles.py`（新建）
  - Steps: 先写失败测试矩阵，覆盖：`auto`/`openai`/`moonshot`/`deepseek`/`ollama`/`vllm`/`custom` 合法值、默认 Base URL、host 自动识别（`api.openai.com`/`api.moonshot.cn`/`api.deepseek.com`/回环 11434）、回环判定（`localhost`/`127.0.0.1`/`::1`）、`requires_api_key`（ollama/vllm 否、custom 回环免远程要、openai/moonshot/deepseek 是）与占位密钥 `"not-needed"`；模型规则：`kimi-k2.6` 温度 omit、`o1`/`o3`/`o4`/`gpt-5` 温度 omit + `max_completion_tokens`、`deepseek-reasoner` 温度 omit、未知模型用档案默认；`supports_json_object` 只有 openai 默认 true；非法 provider 与大小写/空白处理。再实现纯函数 `resolve_profile(provider, base_url)`、`resolve_capabilities(profile, model)`、`resolve_requires_api_key(profile, base_url)`、`validate_provider_value(value)`，不读 settings
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_llm_profiles.py` 通过
  - Depends on: 无
- [x] 1.3 OpenAI 兼容适配器：请求构造、响应归一化与异常分类
  - Files: `backend/app/services/llm_adapter.py`（新建）、`backend/tests/test_llm_adapter.py`（新建）
  - Steps: 先写失败测试，覆盖：`LLMRequest`/`LLMResponse`/`LLMUsage` 形状；按能力构造 kwargs（adjustable 发送温度、omit 不发送、fixed 发送固定值、token 字段随档案、`json_mode` 且支持才发 `response_format`、同步路径 `timeout` 经 `with_options` 传入）；响应提取（content 为空字符串、缺 `finish_reason`、usage 缺字段/为 None、`completion_tokens_details.reasoning_tokens`、`prompt_tokens_details.cached_tokens`、缺 `choices` 归 `upstream_error`、`finish_reason=content_filter` 归 `content_filter`）；温度拒绝单次回退（SDK `BadRequestError` 的 `param`/`code` 分支与普通 `RuntimeError` 文本兼容分支；回退不等待、不算网关尝试；再次失败为 `temperature_rejected`；无跨调用记忆）；SDK 异常逐类映射（`AuthenticationError`/`PermissionDeniedError`/`NotFoundError`/`BadRequestError`+`context_length_exceeded`/`RateLimitError` 含数字与 HTTP-date `Retry-After`/`APITimeoutError`/`APIConnectionError`/`InternalServerError`/其他 `APIStatusError`/`ContentFilterFinishReasonError`/`LengthFinishReasonError`/未知异常）；`http_status` 取值。再实现适配器协议与 `OpenAICompatibleAdapter`，不导入网关
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_llm_adapter.py` 通过
  - Depends on: 1.1、1.2
- [x] 1.4 网关接入适配层并按失败原因重试
  - Files: `backend/app/services/llm_gateway.py`、`backend/tests/test_llm_gateway.py`
  - Steps: 先更新/新增失败测试：`test_no_business_module_builds_or_calls_a_client` 白名单加入 `llm_adapter.py`；网关测试覆盖 SDK 异常映射后只重试可重试原因（401/404/400 仅 1 次；5xx/超时/未知异常按尝试次数；`invalid_output` 保持可重试；`content_filter` 不重试）；`Retry-After` 等待生效且越过总超时直接按超时结束；温度回退由适配器完成、不增加网关尝试和退避；保留用途表默认值、超时预算、`_backoff`/`_pause_async`/`_pause_sync` 替换点、`structured`/`text`/`text_sync`/`check_connection` 签名、既有费用/用量旧字段与脱敏断言。再改网关：解析 profile、组装适配器、按 cause.retryable 与 `retry_after`/`_backoff` 计算等待、同步与异步都脱敏 detail；删除网关内温度特判与字符串错误分类
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_llm_gateway.py tests/test_llm_errors.py tests/test_llm_profiles.py tests/test_llm_adapter.py tests/test_llm_purposes.py tests/test_llm_redact.py` 通过
  - Depends on: 1.1、1.2、1.3

## 2. 配置、路由、业务模块与用量（CP2）

- [x] 2.1 配置加载优先级、文件签名刷新与测试隔离
  - Files: `backend/app/config.py`、`backend/tests/conftest.py`、`backend/tests/test_config_loading.py`（新建）、`backend/tests/test_model_config_service.py`
  - Steps: 先改 `conftest.py`：在导入 `app.config` 前把 `FLUXCV_ENV_FILE` 指向临时空文件，`_ENV_VARS` 增加 `FLUXCV_PROVIDER`、`FLUXCV_PRICING_FILE`，保存/恢复 `settings`、`os.environ`、`ENV_PATH`、文件签名基线；写失败测试：子进程同键冲突时进程环境变量优先；`.env` 独有键（含 `LLM_PURPOSE_*`）生效；同一路径修改 `.env` 后 `refresh_settings_from_env_file()` 更新 settings/os.environ 并返回相关变更；删除键恢复默认/清空；路径变化只重置基线不覆盖运行时；运行中写入非法 `FLUXCV_PROVIDER` 忽略并告警；`FLUXCV_PRICING_FILE` 读取。再实现 `config.py`：增加字段、`load_dotenv(override=False)`、记录 `_PROCESS_ENV_KEYS` 与文件签名/快照、`refresh_settings_from_env_file()`；同步更新 `test_model_config_service.py` 中依赖旧强制覆盖或字段集合的用例
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_config_loading.py tests/test_model_config_service.py` 通过，且测试不读取本机 `backend/.env`
  - Depends on: 无
- [x] 2.2 Provider 请求校验、启动校验与本地免 Key 客户端
  - Files: `backend/app/models/model_config.py`、`backend/app/services/llm_service.py`、`backend/app/main.py`、`backend/tests/test_model_config_models.py`、`backend/tests/test_llm_service_provider.py`（新建）
  - Steps: 先写失败测试：`ModelConfigRequest.provider` 可选，省略/空白保持原值，允许 7 个合法值，非法值为固定消息“服务提供商无效”且不回显输入；启动时 `FLUXCV_PROVIDER` 非法触发 `ValueError`；`llm_service.get_async_openai_client`/`get_sync_openai_client` 在 ollama/vllm/回环 custom 且无 Key 时用占位密钥 `"not-needed"` 建立并缓存客户端；openai/moonshot/deepseek 无 Key 时抛 `LLMException`；有 Key 时使用真实密钥；`reset_clients` 清缓存；`create_async_client(api_key, base_url=None)` 签名与 `max_retries=0` 不变。再实现模型字段、`llm_service` 的 profile 解析与 Key/占位解析、`main.py` 启动校验与日志
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_model_config_models.py tests/test_llm_service_provider.py tests/test_llm_gateway.py` 通过
  - Depends on: 1.2、2.1
- [ ] 2.3 配置保存/清除与 `GET/POST/DELETE /api/config` 新字段
  - Files: `backend/app/services/model_config.py`、`backend/app/routes/config.py`、`backend/tests/test_model_config_service.py`、`backend/tests/test_llm_config_routes.py`
  - Steps: 先写失败测试：`GET /api/config` 返回既有字段加 `provider`（配置原始值）、`requires_api_key`、`llm_available`，不返回密钥；`POST /api/config` 带 provider 写入 `.env`、更新运行时、更新签名快照并重置客户端；省略 provider 保持原值；非法 provider 422 且不落盘；保存后模拟第二个读取者按文件签名刷新看到新值；本地 provider 无 Key 可保存且 `llm_available=true`；清除密钥后本地 provider 仍 `llm_available=true`、需要 Key 的 provider 变 `not_configured`；配置接口入口先同步外部文件变化；更新旧测试中精确 `config` 字典断言。再改 `model_config.save_config`（可选 provider、刷新同步）与 `routes/config.py` 配置读写字段、`_config_payload`、provider 校验错误映射
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_model_config_service.py tests/test_llm_config_routes.py tests/test_llm_service_provider.py` 通过
  - Depends on: 2.1、2.2
- [ ] 2.4 连接测试：逐模型结果、草稿测试、缓存/一次性客户端与固定错误提示
  - Files: `backend/app/models/model_config.py`、`backend/app/routes/config.py`、`backend/app/services/llm_gateway.py`、`backend/tests/test_llm_config_routes.py`、`backend/tests/test_llm_gateway.py`
  - Steps: 先更新/新增失败测试：`TestConnectionRequest` 增加 `provider`、`instructor_model`（空白/非法校验固定消息）；401/404 用例改用 `openai.AuthenticationError`/`openai.NotFoundError`，新增 429/400/上下文超限/连接超时/内容拦截固定中文提示断言；只传 `model` 保持单模型；无请求体且默认与结构化模型不同时测两个模型（`results` 两条、顶层字段规则）；同时传草稿 `model`+`instructor_model` 时测两个草稿模型且不改 `.env`/缓存；`model` 单独覆盖走缓存客户端，`api_key`/`base_url`/`provider` 显式覆盖才用一次性 `create_async_client` 并在结束后关闭；本地 provider 无 Key 连接测试成功；空回复成功；部分失败顶层 `error` 含角色/模型名/固定原因；kimi-k2.6 已知档案首次请求不发 temperature；双模型测试写两条用量行且并发收齐结果；`check_connection` 新增 provider 参数与新的 transient 判定。再实现路由目标解析、并发收集、文案映射、`results` 组装与网关 `check_connection` 改动，删除路由内全部字符串匹配
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_llm_config_routes.py tests/test_llm_gateway.py` 通过
  - Depends on: 2.2、2.3
- [ ] 2.5 业务模块去掉字符串分类与 Key 预检查，接入统一错误映射
  - Files: `backend/app/modules/resume_selection/llm.py`、`backend/app/modules/data_entry/experience_service.py`、`backend/tests/test_resume_selection.py`、`backend/tests/test_experience_structure.py`、`backend/tests/test_gap_fill.py`、`backend/tests/test_llm_no_text_classification.py`（新建）
  - Steps: 先写失败测试：业务接口遇到 `GatewayError(kind="upstream_error")`（含原 401/模型不存在/参数错误来源）仍返回 502 `LLM_FAILED` 且 `details.reason` 为 `upstream_error`；`invalid_output`/`timeout` 映射不变；未配置可用 LLM 返回 503，本地免 Key 模型不返回 503；删除只靠 `_INVALID_OUTPUT_HINTS` 才通过的旧测试并改用分类异常驱动；新增静态扫描测试：`backend/app` 除 `llm_adapter.py` 外不出现 `_INVALID_OUTPUT_HINTS`、按 `"401"`/`"404"`/`"connect"`/`"validation error"` 等上游文本分类，`temperature` 探测只在 `llm_adapter.py`；再改两个模块：删除字符串分类与 `call_llm` 的 Key 预检查，按 `GatewayError.kind` 映射，未知异常记录脱敏日志后归 `upstream_error`。`gap_fill` 的 `validation.invalid_output` 保持不变
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_selection.py tests/test_experience_structure.py tests/test_gap_fill.py tests/test_llm_no_text_classification.py` 通过
  - Depends on: 1.4、2.2
- [ ] 2.6 用量扩展与本地价格表费用估算
  - Files: `backend/app/services/llm_usage.py`、`backend/app/services/llm_gateway.py`、`backend/tests/test_llm_usage.py`、`backend/tests/test_llm_gateway.py`
  - Steps: 先写失败测试：旧 `record(...)` 调用仍通过且旧字段语义不变；新增 `total_tokens`（未给时求和）、`reasoning_tokens`、`cached_tokens`、`latency_ms`、`provider`、`outcome_reason`（失败 cause、成功 null）、`cost`/`currency`；旧用量行可读、`summarize` 返回结构不变；价格表按 `FLUXCV_PRICING_FILE`/`ENV_PATH.parent/llm-pricing.json` 查找、按 `(path, mtime_ns, size)` 缓存、公式与 6 位小数、缺失/非法/无匹配为 null 不抛错；网关记录耗时、解析后的 provider、失败原因与完整 usage；写入失败不影响业务、无提示词/回答/密钥。再实现 `llm_usage` 扩展与网关传参
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_llm_usage.py tests/test_llm_gateway.py` 通过
  - Depends on: 1.4
- [ ] 2.7 同步接口与配置文档
  - Files: `backend/API.md`、`backend/.env.example`
  - Steps: `API.md` 更新 `/api/config` 新字段、`provider` 取值与校验、本地免 Key 说明、`/api/test-connection` 的 `provider`/`instructor_model`/`results`/双模型与固定错误提示、`FLUXCV_PROVIDER` 与 `FLUXCV_PRICING_FILE`、价格表格式与用量新增字段；`.env.example` 增加 `FLUXCV_PROVIDER`、`FLUXCV_PRICING_FILE` 注释与本地服务 Base URL 示例，不写真实密钥
  - Verify: `grep -n "FLUXCV_PROVIDER\|FLUXCV_PRICING_FILE\|instructor_model\|llm_available\|results" backend/API.md backend/.env.example` 与实现契约一致
  - No test needed: 仅接口文档与示例注释，行为由 2.1–2.6 的测试证明
  - Depends on: 2.4、2.6

## 3. 前端与集成验证（CP3）

- [ ] 3.1 前端类型、接口参数与 `useModelConfig` 扩展
  - Files: `frontend/src/types/index.ts`、`frontend/src/hooks/useModelConfig.ts`
  - Steps: `ModelConfigData`/`ModelConfig` 增加 `provider`、`requires_api_key`/`requiresApiKey`、`llm_available`/`llmAvailable`；`ModelConfigRequest` 增加可选 `provider`；`TestConnectionRequest` 增加可选 `provider`、`instructor_model`；`TestConnectionResponse` 增加 `results` 项类型（`role`/`model`/`success`/`response`/`error`/`error_type`/`latency_ms`）；`useModelConfig` 映射新字段，保存请求带 `provider`，保持密钥不回显、`instructor_model` 留空回退默认模型、清除密钥接口不变
  - Verify: `cd frontend && npx tsc --noEmit`、`npm run lint` 通过（改动文件无错误）
  - Depends on: 2.3、2.4
- [ ] 3.2 工作区 AI 可用性与模型配置弹窗
  - Files: `frontend/src/app/workspace/page.tsx`、`frontend/src/components/model-config-modal.tsx`
  - Steps: 工作区 AI 入口改为按 `config.llm_available === true` 显示（保留无令牌不探测、令牌变化重判、隐藏时不显示 AI 报错）；弹窗增加 provider 下拉（auto/openai/moonshot/deepseek/ollama/vllm/custom）与建议 Base URL 回填规则（空或仍等于上次建议值时替换，否则保留用户输入）；按所选 provider/回环地址显示本地免 Key 提示；测试连接发送草稿 `provider`/`base_url`/`api_key`/`model`/`instructor_model`，结果区逐模型显示成功/失败与固定提示、兼容旧顶层字段，测试中禁用按钮、失败保留草稿；保留清除密钥二次确认、不回显密钥、加载/保存/错误/长模型名/375px 窄屏不溢出；用假数据自测各状态并记录待阶段 5 浏览器走查路径
  - Verify: `cd frontend && npx tsc --noEmit`、`npm run lint`、`npm run build` 通过，之后还原清理 `frontend/dist`
  - Depends on: 3.1
- [ ] 3.3 端到端集成检查与本变更验收取证
  - Files: `.viberigor/changes/llm-provider-abstraction/verification.md`（继续记录）
  - Steps: 用临时 `FLUXCV_ENV_FILE` 与临时 `DATA_DIR` 启动隔离后端（不读取真实 `.env`/`data`），以本机 mock OpenAI 兼容端点或打桩验证本变更端到端路径：保存本地 provider 无 Key、`GET /api/config` 三个新字段、双模型/草稿连接测试 `results`、部分失败提示、清除密钥后本地仍可用/远程 503、跨进程刷新；逐条对照 `proposal.md` 验收 1–10 与 `specs/` 场景记录证据，补齐阶段前各组未覆盖的验收项；运行前端检查与构建后还原 `frontend/dist`；检查 `git status` 无 `.env`、`backend/data/`、`frontend/dist` 误改
  - Verify: 隔离端到端检查步骤有命令与响应记录；`cd frontend && npx tsc --noEmit && npm run lint && npm run build` 通过并已还原 `frontend/dist`；`verification.md` 中验收 1–10 每条有测试名、命令输出或隔离联调记录（后端全量回归在 CP2/CP3 检查点执行并记录）
  - Depends on: 2.7、3.2
