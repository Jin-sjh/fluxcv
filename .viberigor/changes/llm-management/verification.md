# 验证记录：llm-management

任务起点提交：9009f9c（main，PR #8 合并后）。实现提交：5806e6a；补充测试：60ade6d。

## 任务验证

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `pytest tests/test_llm_purposes.py` | 8 passed | 实现前在收集阶段报错（模块不存在，红）。用途表 10 个，默认值与设计一致；环境变量覆盖只影响对应用途；非法值报 ValueError。 |
| 1.2 | `pytest tests/test_llm_redact.py` | 4 passed | 脱敏在调用时读取密钥，不缓存。 |
| 1.3 | `pytest tests/test_llm_usage.py` | 5 passed | 追加 JSONL；目录按需创建；估算标记；按用途汇总；写入失败只记日志。 |
| 2.1 | `pytest tests/test_llm_gateway.py` | 通过（见验收 1、5、6、7） | 实现前红。实现中发现：密钥检查放在网关外会挡住测试桩，改为由客户端获取函数抛出 LLMException，网关再映射为 not_configured（设计里未写的细节，已在代码注释中说明）。 |
| 2.2 | `pytest tests/test_llm_gateway.py -k connection` | 3 passed | 连接测试 30 秒、1 次、温度 0、max_tokens 10。 |
| 3.1 | `pytest tests/test_resume_selection.py tests/test_gap_fill.py`；`tests/test_llm_call_sites.py` | 全部通过 | 现有测试 patch 的名字保留（设计第 11 条）。gap-fill 调用传入 purpose="gap_fill"。 |
| 3.2 | `pytest tests/test_llm_call_sites.py` | 3 passed | experience_structuring、gap_star、jd_analysis 的用途分别经网关；同步的 JDParser.parse 已删除。 |
| 3.3 | `pytest tests/test_characterization.py`（generate 路由 match_score 88 的断言） | 通过 | 此处曾失败一次：网关在网关内检查密钥，而该测试只桩了客户端、没有密钥，因此回退到兜底。已改为由客户端获取函数判断密钥，测试未改。语义匹配的迁移未能用测试覆盖，原因见 I-002。 |
| 4.1 | `pytest tests/test_llm_config_routes.py tests/test_characterization.py` | 通过（17 个） | POST /api/config 忽略 api_key 和 base_url，.env 中的密钥行不变；测试连接无请求体，只用服务端配置。 |
| 4.2 | `npx eslint` 涉及文件；`tsc` 语义检查（临时配置排除三个残留文件） | 见“回归” | 未运行 build（见 frontend 规则）。 |
| 5.1 | grep 旧方法名；全量测试 | 无残留调用；全量 709 passed | 删除 generate_stream、generate_async、generate_json、generate_json_async、create_instructor_response（同步和异步）、get_llm_client、OpenAICompatibleClient。 |
| 5.2 | `pytest tests/test_llm_gateway.py -k business`；`git check-ignore backend/data/llm_usage.jsonl` | 通过；已忽略 | 扫描 backend/app：只有 llm_service.py 和 llm_gateway.py 直接用 SDK 客户端。API.md 第 13 节、.env.example 已更新。 |
| 5.3 | 冒烟脚本（见下） | 通过 | 在演示数据副本上运行，LLM 用桩替换，backend/data 无改动。 |

## 规格一致性

## Verification Report: llm-management

| Dimension | Status |
|---|---|
| Completeness | 13/13 任务已勾选；`llm-management` 8 条 ADDED 需求都有实现；无 MODIFIED、REMOVED、RENAMED |
| Correctness | 8/8 条需求有对应代码；20 个场景逐个对照，全部有测试覆盖（见下表） |
| Coherence | 设计的决策都已遵循；下面列出 4 处与设计文字的出入，均已在代码或文档中说明 |

本检查读取文件和搜索代码，并参考了上面的测试结果。

| 需求 | 实现 | 测试 |
|---|---|---|
| 统一调用入口 | `services/llm_gateway.py`、`services/llm_service.py`（仅作为客户端工厂） | `test_no_business_module_builds_or_calls_a_client`、`test_text_sync_*`、`test_check_connection_*` |
| 用途配置 | `services/llm_purposes.py` | `test_llm_purposes.py` 全部；`test_structured_success_returns_model`（INSTRUCTOR_MODEL）、`test_text_passes_*`（DEFAULT_MODEL） |
| 超时与重试 | `llm_gateway._run_async`、`_backoff` | `test_retries_follow_purpose_attempts_with_backoff`、`test_three_attempt_purpose_backs_off_2_then_4`、`test_total_timeout_cancels_and_is_not_retried`、`test_total_timeout_includes_backoff_wait`、`test_sdk_retries_are_disabled_on_clients` |
| 密钥边界 | `llm_redact.py`、`routes/config.py`、`models/common.py` | `test_upstream_text_with_key_is_redacted_in_logs`、`test_post_config_ignores_key_and_base_url`、`test_test_connection_uses_only_server_settings`、`test_test_connection_error_never_echoes_the_key`、`test_get_config_reports_only_a_flag` |
| 输出校验与失败分类 | `llm_gateway._parse_structured`、`GatewayError` | `test_not_configured_makes_no_request`、`test_bad_output_is_invalid_output`（4 个输入）、`test_upstream_*`、`test_total_timeout_*` |
| 用量记录 | `services/llm_usage.py`、`llm_gateway._Call` | `test_record_appends_one_json_line_with_fields`、`test_estimate_when_usage_missing`、`test_summarize_by_purpose`、`test_write_failure_is_logged_not_raised`、`test_failure_writes_usage_row`、`test_success_writes_usage_with_reported_tokens` |
| 现有行为不变 | 迁移后的各调用点 | 现有测试全部通过；`test_resume_selection.py` 与 `test_gap_fill.py` 的 503 和 502 断言不变 |
| 删除无调用方的旧方法 | `services/llm_service.py`、`jd_parser.py` | 见任务 5.1 的 grep；全量测试通过 |

### 出入（设计与实现的不同，均已记录）

1. `check_connection` 的签名是 `check_connection(messages)`，设计写的是 `check_connection(purpose)`。实际实现固定用途 `connection_test`，接收消息列表。
2. 网关的 `structured` 增加了可选参数 `max_attempts`，供 `call_llm` 保留它原有的 `max_retries` 参数。`call_llm` 增加了 `purpose` 参数（默认 `resume_selection`，gap-fill 传 `gap_fill`）。设计里没有这两个参数，但它们是保持现有测试与签名不变所必需的。
3. `GatewayError` 带有 `detail` 属性，内容是脱敏后的上游文字，只供路由映射为友好提示（连接测试的 401、404、超时等）。它不进入异常的 `details`，也不被日志原样输出。设计里没有提到这个属性。
4. 密钥检查放在客户端获取函数里（`llm_service` 抛出 LLMException，网关映射为 not_configured），而不是网关开头的一次判断。原因见任务 3.3。

### CRITICAL
无。

### WARNING
1. 语义匹配（`enhanced_matcher._calculate_semantic_score`）的迁移没有端到端的测试。它的 prompt f-string 在发出请求之前就抛错（I-002，本变更之前已存在），所以这条路径一直没有调用 LLM。迁移后的 `text_sync` 由 `test_llm_gateway.py` 直接测试。下一步修 I-002 时需要补这条路径的测试。
2. 设计第 3 条提到的 `point_tagging` 用途本变更不调用，只在用途表里预留（设计已说明）。

### SUGGESTION
1. `llm_gateway.py` 中 `_model_name` 等几处的内部结构可以再简化，但不影响行为。
2. `check_connection` 的签名与设计文字的差异可以同步到设计文档，以代码为准。

### Assessment
No critical issues（2 warning 已记录，3 suggestion）。本检查不含运行测试；测试结果见“任务验证”和“回归”。

## 回归

- 全量 `cd backend && ./venv/Scripts/python -m pytest -q tests`：720 passed（变更前 658，本变更新增 62）。
- 静态检查 `python -m compileall -q app tests`：通过。
- 前端类型检查（临时配置，排除三个残留文件，与 baseline 同口径）：243 个错误，与基线（2026-12-12）的 243 相同；错误文本里没有涉及 apiKey、TestConnectionRequest、api_key、testConnection、getConfigForAPI、ModelConfig、updateModelConfig 的条目。
- 前端 Lint：全项目 78 个问题（基线记录 76 个错误、3 个警告，共 79）。涉及文件单独比较：41 → 40。没有新增。
- 未运行 `npm run build`（前端规则：会改写已入库的 frontend/dist）。
- `git status --short backend/data` 为空；`backend/data/llm_usage.jsonl` 被 `.gitignore` 忽略。

## 冒烟（任务 5.3）

在演示数据副本（`scratchpad/smoke/data`）上运行 TestClient，网络被阻断，LLM 用桩替换：
- GET /api/config → `has_api_key: False`；
- POST /api/test-connection（无密钥）→ “未提供 API 密钥”；
- 设置桩密钥后 POST /api/test-connection → success True，model_used 为 gpt-4o-mini；
- 用量文件新增 1 行，文件中不含密钥字符串。
backend/data 无改动。

## 验收证据

| # | 验收标准 | 证据 |
|---|---|---|
| 1 | 所有调用点经统一入口，业务模块不直接构造客户端 | `test_no_business_module_builds_or_calls_a_client`（扫描 backend/app）；任务 5.2 的 grep 结果 |
| 2 | 现有 gap-fill、选点、数据录入、简历生成测试通过，错误码和响应不变 | 全量 709 passed；`test_resume_selection.py`、`test_gap_fill.py`、`test_characterization.py` 未改动 |
| 3 | 用途配置：指定模型和超时；未配置回到 DEFAULT_MODEL / INSTRUCTOR_MODEL；非法配置报错 | `test_defaults_match_current_behaviour`、`test_env_override_only_touches_its_purpose`、`test_invalid_override_is_rejected`（4 个输入）；`test_structured_success_returns_model`、`test_text_passes_*` 检查模型名 |
| 4 | 响应、错误详情、日志、用量文件不含密钥；布尔状态可返回（含审查后：连接测试失败文字固定，模型名换行注入被 422 拒绝） | `test_test_connection_error_never_echoes_the_key`、`test_upstream_text_with_key_is_redacted_in_logs`（含 caplog 与用量文件断言）、`test_get_config_reports_only_a_flag`、冒烟脚本中的用量文件检查 |
| 5 | 每次调用（成功或失败）追加记录，字段齐全，估算标记，按用途汇总有测试 | `test_success_writes_usage_with_reported_tokens`、`test_failure_writes_usage_row`、`test_record_appends_one_json_line_with_fields`、`test_estimate_when_usage_missing`、`test_summarize_by_purpose`；超时的行见 `test_total_timeout_cancels_and_is_not_retried` |
| 6 | 超时、上游错误、输出不对、未配置各自分类；业务模块看不到原始上游文字 | `test_not_configured_makes_no_request`、`test_bad_output_is_invalid_output`、`test_retries_follow_purpose_attempts_with_backoff`、`test_total_timeout_*`；`test_call_llm_upstream_error_hides_the_original_text`、`test_route_upstream_failure_is_502_without_the_upstream_text` |
| 7 | 总尝试次数和总超时受用途配置限制（含退避等待） | `test_retries_follow_purpose_attempts_with_backoff`（2 次、间隔 2 秒）、`test_three_attempt_purpose_backs_off_2_then_4`、`test_total_timeout_includes_backoff_wait` |
| 8 | pytest 覆盖，LLM 全部打桩；API.md 同步 | 全量 709 passed；网络守卫 `_no_network`（tests/conftest.py）；`backend/API.md` 第 13 节；`.env.example` 已更新 |

## 代码审查

由没有参与开发的子 agent 独立审查（只读，给代码和规格，不给结论）。它报告了 8 条，我逐条核实：

| 发现 | 严重度 | 核实结果与处理 |
|---|---|---|
| 1. 模型名可注入换行，写出 `.env` 的额外行（如 `FLUXCV_BASE_URL`），从而把服务端密钥发到攻击者地址 | 重要 | 成立。已修复：模型名限定为 `[A-Za-z0-9._:/-]`，1–100 字符，否则 422；测试用换行输入，断言 422 且 `.env` 不变 |
| 2. `call_llm` 外层 `wait_for` 先于网关的 45 秒超时触发，导致超时记为 `cancelled`，而不是 `timeout`；`timeout` 参数被忽略 | 重要 | 成立。已修复：去掉外层 `wait_for`，超时参数作为网关的单次覆盖传入；测试断言用量文件里是 `timeout` |
| 3. `text_sync` 在无密钥时记为 `ok` | 重要 | 成立。已修复：外层捕获 GatewayError 再设结果；测试断言为 `not_configured` |
| 4. 同步路径没有跨尝试的总截止时间；SDK 的超时异常被归为 `upstream_error` | 重要 | 成立。已修复：同步路径用截止时间，每次尝试只用剩余时间，退避会超过截止时间时直接按超时结束；SDK 的 `APITimeoutError` 和 httpx 超时归为 `timeout`。测试覆盖三种情况 |
| 5. 非法覆盖在加载时不报错；`model_copy` 不校验 | 重要 | 成立。已修复：覆盖通过校验构造（`with_overrides`）；应用启动时调用 `validate_all()`，非法环境变量在启动时报错；测试覆盖 |
| 6. `call_llm` 的通用分支把原始异常写入日志，未脱敏 | 次要 | 成立。已修复：经 `redact` |
| 7. 连接测试的失败文字原样包含上游文字（已脱敏，但不符合“不回显上游文字”） | 次要 | 成立。已修复：固定文字“连接失败，请检查服务端配置或稍后重试”；详情只写日志 |
| 8. 优化与简历生成的错误文字由原始异常文字变为错误类别名 | 次要 | 属实，是对外可见的文字变化。已修复为固定中文文字（`failure_text`）：未配置、超时、AI 服务失败、格式不正确。这是有意的变化，见下 |

审查的“已核对无误”部分（客户端只在 llm_service 构造、用途表与设计一致、退避顺序、密钥读取、前端不发送密钥）与我的检查一致。

前端：审查指出 `frontend/src/lib/crypto.ts` 已无引用，可以删除。本次未删除，等用户决定。

### 有意的响应文字变化（需要你知道）

`optimization` 的四处错误文字和 `POST /api/resume/generate` 的 500 详情，原来是原始异常文字（可能含上游内容），现在是固定中文文字。字段名和状态码不变。

## 回归（修复后）

- 全量 `pytest -q tests`：720 passed。
- `compileall` 通过。
- 前端没有再改动，之前的 Lint 和类型检查结果仍然有效。

## 交付

### 变更说明（本项目没有 CHANGELOG，记在这里）

- 统一大模型调用：新增网关 `app/services/llm_gateway.py`，所有调用经它，统一超时、重试、失败分类、用量记录和日志脱敏。
- 用途配置：10 个用途，每个的模型、超时、尝试次数、温度有默认值，可用 `LLM_PURPOSE_*` 环境变量覆盖；非法值启动时报错。
- 用量：每次调用追加一行到 `DATA_DIR/llm_usage.jsonl`（不含提示词、回答和密钥），已加入 `.gitignore`。
- 密钥：只从服务端环境变量读取。`POST /api/config` 只接收模型名（字母、数字和 `._:/-`），不再写入密钥或端点；`POST /api/test-connection` 无请求体，只测服务端配置。
- 删除无调用方的旧代码：`generate_stream`、`generate_async`、`generate_json`、`generate_json_async`、同步的 `create_instructor_response`、`get_llm_client`、`OpenAICompatibleClient`、`JDParser.parse`（同步）。
- 前端：配置弹窗改为只读显示服务端是否已配置密钥，端点只读，只能改模型名；浏览器不再保存密钥，旧的 localStorage 副本在加载时删除。
- 对外变化：
  - `POST /api/config` 与 `POST /api/test-connection` 的请求体少了 `api_key`、`base_url`、`model`（前端已同步）。
  - 优化与简历生成的错误文字由原始异常改为固定中文提示（见审查记录）。
  - 原来没有总超时的几处调用（数据录入、JD 解析、gap_star、简历生成、优化）现在有 120 秒上限。

### 规格同步

- 新建主规格 `.viberigor/specs/llm-management/spec.md`：8 条需求，20 个场景（由增量规格原样合并，因为这是新能力，只有 ADDED）。
- 自检：无增量标题残留；每条需求有 SHALL 或 MUST 和至少一个场景；需求名不重复。

### PR 描述

标题：`refactor(llm): 统一大模型网关、用途配置与用量记录`

正文：
```
## 变更内容
- 新增 LLM 网关（超时、重试、失败分类、用量记录、日志脱敏），所有业务调用经它
- 用途配置 10 个，可用环境变量覆盖；非法值启动时报错
- 用量记录追加到 DATA_DIR/llm_usage.jsonl，不含提示词、回答和密钥
- 密钥只从服务端读取；配置接口不再接收密钥和端点；测试连接只测服务端配置
- 删除无调用方的旧 LLM 方法
- 前端配置弹窗改为只读服务端状态，不再保存密钥

## 对外变化
- POST /api/config、POST /api/test-connection 请求体字段减少（前端已同步）
- 优化与简历生成的错误文字改为固定中文提示
- 原无总超时的调用加了 120 秒上限

## 验证
- 后端全量 pytest 720 passed（基线 658）；LLM 全部打桩，网络请求被守卫阻断
- 独立审查 8 条，已修 7 条，1 条为有意变化
- 前端：Lint 涉及文件 41→40，类型检查错误数与基线相同；未运行 build

🤖 Generated with [Claude Code](https://claude.com/claude-code)
```

### 范围外问题

- 新记 I-015：`frontend/src/lib/crypto.ts` 已无引用，待决定删除。
- I-002 到 I-011、I-013、I-014 仍是“全部暂缓”（用户之前的决定）。本变更的语义匹配路径仍受 I-002 影响，修它时需要补这条路径的测试。
- 待用户决定：是否把这些问题提交到问题跟踪系统。

### 提交与推送

- 本地提交：9009f9c 之后的 6 个提交，最新为阶段 5 记录。
- 尚未创建分支，尚未推送。推送与开 PR 需要你明确同意。
