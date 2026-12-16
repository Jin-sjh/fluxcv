# 验证记录：模型配置（model-config）

任务起点提交：8e05cd8

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | 先 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_model_config_service.py`（实现前：6 失败、1 通过、1 跳过）；实现后同命令 | 7 通过、1 跳过（POSIX 权限用例在 Windows 跳过） | `test_cleared_env_file_reads_back_as_not_configured` 为约束类测试，实现前已通过；保存/清除/失败清理/导入路径覆盖均先看到失败 |
| 1.2 | 先 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_model_config_models.py`（实现前：30 失败、4 通过）；实现后同命令 | 34 通过，无警告 | 固定消息改用 `PydanticCustomError`，错误消息不带 `Value error, ` 前缀且不回显输入 |
| 1.3 | 旧路由临时运行 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_llm_config_routes.py`：17 失败、9 通过；恢复新路由后 `pytest -q tests/test_llm_config_routes.py tests/test_admin_auth.py tests/test_characterization.py` | 63 通过 | 9 个通过项为既有行为/约束（GET 配置、无请求体连接测试、无令牌被管理门禁拒绝等）；新增路由级 `APIRoute` 固定 422、保存/清除接入服务、保存/清除失败固定文案不记录异常原文 |
| 1.4 | 先 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_llm_redact.py tests/test_llm_gateway.py tests/test_llm_config_routes.py`（实现前：9 失败、61 通过）；实现后同命令 | 70 通过 | 新增 `redact(extra_secrets=())`、`llm_service.create_async_client`、网关临时客户端/模型覆盖/额外秘密脱敏与 `finally` 关闭；路由 `app/routes/config.py` 同属临时参数接线（任务 Files 漏列，按同一行为修改），临时参数走一次性客户端且不改设置/文件/缓存 |
| 1.5 | 新增清除后集成用例先临时把 1.1–1.4 实现文件还原到任务起点 `8e05cd8`（`config.py`、`routes/config.py`、`services/llm_gateway.py`、`llm_redact.py`、`llm_service.py` 还原，`models/model_config.py`、`services/model_config.py` 移除）运行 `pytest -q tests/test_llm_config_routes.py::test_cleared_key_restores_degraded_llm_route_behaviour`：失败（DELETE 路由 404）；恢复 HEAD 实现后目标 8 用例通过；全量 `cd backend && ./venv/Scripts/python -m pytest -q tests` | 896 通过、1 跳过（POSIX 权限用例在 Windows 跳过） | `tests/conftest.py` autouse 夹具 `_restore_config` 在每个用例后恢复 `settings`（Key/Base URL/两个模型/管理令牌/DATA_DIR）、`os.environ`（4 个配置变量与 `FLUXCV_ENV_FILE`）和 `app.config.ENV_PATH` 并 `reset_clients()`；新集成用例在 `DELETE /api/config/api-key` 后核对 `resume_selection` 503 `LLM_NOT_CONFIGURED`、JD 分析 200 空分析分数 0、简历生成 200 兜底、无请求体连接测试 200 `未提供 API 密钥`；既有 `test_get_config_does_not_expose_key`、`test_jd_analyze_without_llm_key_returns_empty_analysis`、`test_resume_generate_falls_back_when_llm_unavailable`、`test_test_connection_without_key_reports_error` 均通过；Key 不泄露断言：保存路径 `test_post_config_saves_key_base_url_and_models`（含响应不含 Key）、`test_post_config_validation_failure_does_not_touch_env_or_echo`、`test_post_config_malformed_json_does_not_echo_key`、`test_post_config_save_failure_returns_fixed_message_without_leaking`、`test_get_config_reports_only_a_flag`，连接测试路径 `test_test_connection_uses_unsaved_values_without_mutating_server_state`、`test_test_connection_temp_key_failure_never_echoes_in_response_logs_or_usage`、`test_test_connection_error_never_echoes_the_key` 及网关/脱敏用例；全量通过数高于基线记录 111 |
| 2.1 | `cd frontend && npx tsc --noEmit`；`npm run lint` | tsc 退出码 0，0 错误；lint 退出码 0，0 错误、2 个既有警告（`chat/page.tsx`、`onboarding/page.tsx`） | 扩展 `ModelConfigRequest`（可选 `api_key`/`base_url`，`instructor_model` 可选）、`ModelConfigData`/`ModelConfigResponse.config` 增加 `has_api_key`，新增 `ClearApiKeyResponse`、`TestConnectionRequest`、`TestConnectionResponse` 并在 `types/api.ts` 重新导出；`apiClient.updateModelConfig` 接受 `ModelConfigRequest` 返回 `ModelConfigResponse`，新增 `clearApiKey()`（`DELETE /api/config/api-key`），`testConnection(params?)` 无参不带请求体、传参按 snake_case 发送；无前端自动化测试框架，按任务 Verify 检查 |
| 2.2 | `cd frontend && npx tsc --noEmit`；`npm run lint` | tsc 退出码 0，0 错误；lint 退出码 0，0 错误、2 个既有警告 | `useModelConfig` 新增 `ModelConfigSaveInput`（含仅内存传递的 `apiKey?`），`saveConfig` 仅在 Key 非空时附带 `api_key`、总是发送草稿 `base_url`/`default_model`/`instructor_model`（留空回退 `defaultModel`），保存成功用服务端响应 `config` 同步 `hasApiKey`/URL/模型；新增 `clearApiKey()` 用清除响应同步状态；移除 `updateConfig` 逐字段回写；`page.tsx` 传 `isLoaded`、`onClearKey`，移除 `onConfigChange`；弹窗接口同步补齐 props（该文件任务 2.2 Files 漏列，为保持类型检查通过所需） |
| 2.3 | `cd frontend && npx tsc --noEmit`；`npm run lint`；`npm run build` | tsc 退出码 0，0 错误；lint 退出码 0，0 错误、2 个既有警告（`chat/page.tsx`、`onboarding/page.tsx`）；build 退出码 0，静态导出页面 `/`、`/chat`、`/onboarding`、`/resume`、`/warehouse`、`/workspace`、`/_not-found` | 弹窗实现草稿状态机：Key 与 Base URL 可编辑，Key 用 `type="password"` + `autoComplete="new-password"` 且不回显，状态由 `config.hasApiKey` 显示；打开时从服务端配置初始化草稿并清空 Key/测试/错误状态，`isLoaded` 晚到且用户未编辑时只同步一次，编辑后不再覆盖；任一字段（含仅 Key）变化置 `hasChanges` 并清空旧测试结果与错误；关闭/取消清空 Key 与临时状态；测试连接发送草稿 `api_key?`/`base_url`/`model` 不保存；保存仅 Key 非空时发送 `api_key`，失败保留草稿并显示可读错误，成功更新服务端配置后关闭。构建后已用 `git restore --source=HEAD -- frontend/dist` 与 `git clean -fd -- frontend/dist` 还原 `frontend/dist`（状态 0 项） |
| 2.4 | `cd frontend && npx tsc --noEmit`；`npm run lint`；`npm run build` | tsc 退出码 0，0 错误；lint 退出码 0，0 错误、2 个既有警告（`chat/page.tsx`、`onboarding/page.tsx`）；build 退出码 0，静态导出 7 个路由全部生成 | 弹窗已配置时显示“清除 API 密钥”，点击后内联显示确认说明与“取消/确认清除”；取消只收起确认不发请求；确认调用 `onClearKey`（`DELETE /api/config/api-key`），期间禁用按钮显示“清除中...”，成功清空 Key 草稿、收起确认、保留 Base URL/模型草稿并按草稿差异重算 `hasChanges`，父配置由清除响应同步 `hasApiKey=false`；失败显示固定文案“清除 API 密钥失败，请稍后重试”并保留确认与草稿；打开/关闭均重置清除确认状态。构建后已还原 `frontend/dist`（状态 0 项） |
| 2.5 | `cd frontend && npx tsc --noEmit`；`npm run lint`；`npm run build`；临时环境浏览器走查 | tsc 退出码 0，0 错误；lint 退出码 0，0 错误、2 个既有警告；build 退出码 0；浏览器走查全部路径通过（详见“QA”节） | 后端以 `FLUXCV_ENV_FILE` 指向临时 `.env` 副本、`DATA_DIR` 指向临时数据副本启动，前端以本次构建产物运行；覆盖打开不回显、未保存草稿测试连接、保存无需重启生效、清除取消不发请求、确认清除保留 Base URL/模型草稿、`/resume` 无参连接测试；走查后已还原 `frontend/dist`，真实 `backend/.env` 不存在且未被创建、`backend/data/` 无改动 |
| 3.1 | `grep -n "api-key\|test-connection\|FLUXCV_ENV_FILE" backend/API.md backend/.env.example`；`grep -n "忽略\|会被忽略\|无请求体" backend/API.md` | grep 命中 `backend/API.md` 的 `FLUXCV_ENV_FILE`（560 行）、`DELETE /api/config/api-key`（584 行）、`POST /api/test-connection`（590、606 行）与 `backend/.env.example` 的 `FLUXCV_ENV_FILE`（11 行）；旧“忽略 Key/Base URL/请求体”描述已删除（剩余“忽略”均为其他章节既有说明）；旧“无请求体”仅保留在 `DELETE /api/config/api-key` 的正确描述中 | 无测试需要：仅文档与示例注释。`API.md` 第 13 节补齐保存/连接测试/清除接口的请求字段、校验规则、成功/失败响应、422 固定错误格式与无输入回显说明，并新增管理令牌保护、`FLUXCV_ENV_FILE` 覆盖路径说明；`.env.example` 增加页面可写入/可清除密钥和可选 `FLUXCV_ENV_FILE` 注释，未写真实密钥 |
| 3.2 | `cd backend && ./venv/Scripts/python -m pytest -q tests`；模拟重启临时 `.env` 新进程导入 `app.config`（保存后与清除后各一次）；`cd frontend && npx tsc --noEmit`、`npm run lint`、`npm run build`；`git status --short --untracked-files=all -- backend/.env backend/data frontend/dist` | 后端 `896 passed, 1 skipped in 32.55s`；模拟重启保存后 `key_matches=True`、`has_api_key=True`、Base URL/默认模型/结构化模型为新值、`OTHER=keep-me` 保留，清除后 `key_present=False`、`has_api_key=False`、Base URL/模型保留；tsc 退出码 0、0 错误；lint 退出码 0、0 错误、2 个既有警告；build 退出码 0（7 个静态路由生成）；后端 `.env` 不存在，相关状态 0 项 | 已按 `proposal.md` 验收条件 1–8 在“验收条件”节逐条填入测试/命令/QA 证据；`frontend/dist` 构建后已 `git restore` 并 `git clean -fd` 还原 |

## 规格一致性

<`vr-spec-verify` 的汇总表、问题清单和结论。CRITICAL 写明如何修复；WARNING 写明已修复或留待用户确认的理由。检查不可用而改为手工检查时在这里注明。>

## 回归验证

失败项逐个对照测试基线，标明是新增还是历史遗留。

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|

没有运行的类别写明原因。

## 审查

| 意见 | 来源 | 处理 |
|---|---|---|

## QA

临时环境：`FLUXCV_ENV_FILE=C:/Users/ThinkPad/AppData/Local/Temp/fluxcv-qa-2.5/.env`、`DATA_DIR=C:/Users/ThinkPad/AppData/Local/Temp/fluxcv-qa-2.5/data`（`backend/data/` 的副本）；后端 `uvicorn app.main:app` 监听 `127.0.0.1:8000`，本地 mock OpenAI 服务监听 `127.0.0.1:9999`，静态构建产物监听 `127.0.0.1:3000`。走查使用内置浏览器无障碍快照与资源请求记录，核对临时 `.env`、GET `/api/config`、后端访问日志与 mock 请求日志。

- 管理令牌门禁：首页首次 `GET /api/config` 401 弹出“请输入管理令牌”，保存令牌后重载 `GET /api/config` 200，弹窗打开显示 `服务器已配置`、API 密钥输入框为空、Base URL `http://127.0.0.1:9999/v1`、默认模型 `initial-model`、结构化模型 `initial-instructor`（Key 不回显）。
- 编辑草稿并测试未保存值：填写 Key `sk-qa-unsaved-secret-2222`、Base URL `http://127.0.0.1:9999/alt/v1`、默认模型 `qa-unsaved-model`、结构化模型 `qa-saved-instructor` 后“保存配置”变为可用；点击“测试连接”显示“连接成功！模型响应: 连接成功”，前端资源记录 `POST http://localhost:8000/api/test-connection`，后端日志 `POST /api/test-connection 200`，mock 日志 `{"path": "/alt/v1/chat/completions", "model": "qa-unsaved-model", "has_auth": true}`，说明测试使用未保存的 Key/Base URL/模型；测试后临时 `.env` 仍为初始值（未落盘）。
- 保存生效无需重启：点击“保存配置”后弹窗状态变为 closed、Key 输入框清空；后端日志 `POST /api/config 200`，临时 `.env` 更新为 `FLUXCV_API_KEY=sk-qa-unsaved-secret-2222`、`FLUXCV_BASE_URL=http://127.0.0.1:9999/alt/v1`、`DEFAULT_MODEL=qa-unsaved-model`、`INSTRUCTOR_MODEL=qa-saved-instructor`；`GET /api/config` 返回对应值与 `has_api_key: true`。未重启后端直接打开 `/resume` 点击“测试API”（无参调用），显示“连接成功！模型: qa-unsaved-model”，后端 `POST /api/test-connection 200`，mock 日志第二条为 `{"path": "/alt/v1/chat/completions", "model": "qa-unsaved-model", "has_auth": true}`。
- 清除二次确认取消：重新打开弹窗仍显示 `服务器已配置`、Key 输入框为空、已保存的 Base URL 与模型；点击“清除 API 密钥”显示确认说明与“取消/确认清除”，点击“取消”后确认区收起且“清除 API 密钥”恢复，性能记录中 `/api/config/api-key` 条目数前后均为 0，未发送清除请求。
- 确认清除：先在草稿把默认模型改为 `qa-draft-keep`，再点击“清除 API 密钥”→“确认清除”；后端日志 `DELETE /api/config/api-key 200`，弹窗显示 `服务器未配置`、Key 输入框为空、“清除 API 密钥”入口消失，Base URL 仍为 `http://127.0.0.1:9999/alt/v1`、草稿默认模型仍为 `qa-draft-keep`、结构化模型仍为 `qa-saved-instructor`；临时 `.env` 变为 `FLUXCV_API_KEY=` 且 Base URL/模型保留，`GET /api/config` 返回 `has_api_key: false`。
- 清除后 `/resume` 无参连接测试：打开 `/resume` 点击“测试API”，显示“连接失败: 未提供 API 密钥”，后端日志 `POST /api/test-connection 200`（无请求异常、未崩溃）。
- 工作区核对：`git status --short --untracked-files=all -- frontend/dist` 与 `-- backend/data` 均为 0 项；真实 `backend/.env` 不存在（`test -f backend/.env` 为 absent），QA 临时 `.env` 与数据副本仅位于系统临时目录。`npx tsc --noEmit` 退出码 0；`npm run lint` 退出码 0（2 个既有警告）；`npm run build` 退出码 0。

## 验收条件

对应 `proposal.md` 的验收条件，逐条给出证据。

| 验收条件 | 证据（测试名、命令输出或可观察结果） | 结论 |
|---|---|---|
| 1. 页面保存 Key、Base URL、默认模型或结构化输出模型后，`.env` 与运行时配置同步更新；无需重启后端，后续连接测试或 LLM 调用立即使用新值 | 后端：`test_save_config_writes_key_and_base_url_and_applies_runtime`、`test_save_config_without_key_keeps_existing_key_and_instructor_omitted_falls_back`、`test_post_config_saves_key_base_url_and_models`。模拟重启（`FLUXCV_ENV_FILE` 指向临时 `.env`，保存后新进程按启动逻辑导入 `app.config`）：输出 `key_matches=True`、`has_api_key=True`、`base_url=https://restart.example/v1`、`default_model=restart-default`、`instructor_model=restart-instructor`，`OTHER=keep-me` 保留。浏览器 QA：保存后未重启，`/resume`“测试API”返回“连接成功！模型: qa-unsaved-model”，mock 记录新路径/新模型且带认证 | 符合 |
| 2. 任何接口响应、错误详情、日志和用量记录都不包含 Key 原文；`GET /api/config` 只返回 `has_api_key` 布尔值，不返回 Key | 后端：`test_get_config_does_not_expose_key`、`test_get_config_reports_only_a_flag`、`test_post_config_saves_key_base_url_and_models`、`test_post_config_validation_failure_does_not_touch_env_or_echo`、`test_post_config_malformed_json_does_not_echo_key`、`test_post_config_save_failure_returns_fixed_message_without_leaking`、`test_test_connection_uses_unsaved_values_without_mutating_server_state`、`test_test_connection_temp_key_failure_never_echoes_in_response_logs_or_usage`、`test_test_connection_validation_error_does_not_echo_input`、`test_test_connection_malformed_json_does_not_echo_key`、`test_test_connection_error_never_echoes_the_key`、网关 `test_upstream_text_with_key_is_redacted_in_logs`、`test_check_connection_transient_key_is_redacted_and_client_closed_on_failure`、脱敏 `test_extra_secrets_are_replaced_without_sk_shape`。浏览器 QA：GET `/api/config` 仅 `has_api_key`，弹窗 Key 输入框始终为空，界面/响应/日志检索无 Key 回显；Key 仅按设计保存在服务端 `.env` | 符合 |
| 3. 保存配置时 Key 字段留空不覆盖或清除已配置的 Key；填写新 Key 会更新；含换行的 Key/Base URL 或不符合现有规则的模型名被拒绝，且 `.env` 与运行时配置保持不变 | 后端：`test_post_config_blank_key_keeps_existing`（空串/空白/null）、`test_post_config_saves_key_base_url_and_models`、`test_post_config_validation_failure_does_not_touch_env_or_echo`、`test_post_config_malformed_json_does_not_echo_key`、`test_model_name_with_newline_is_rejected_and_env_unchanged`、`test_model_name_rules`；`test_model_config_models.py` 的 `test_save_request_blank_key_is_treated_as_omitted`、`test_save_request_rejects_invalid_key_without_echo`、`test_save_request_rejects_invalid_base_url`、`test_save_request_rejects_invalid_model_names` 等 34 项覆盖输入校验 | 符合 |
| 4. 测试连接使用弹窗当前未保存的 Key、Base URL、默认模型且不修改 `.env`；Key 留空时回退使用服务器已保存的 Key；错误提示不回显 Key | 后端：`test_test_connection_uses_unsaved_values_without_mutating_server_state`、`test_test_connection_blank_temp_key_falls_back_to_saved_key`、`test_test_connection_temp_base_url_falls_back_to_saved_model`、`test_test_connection_without_body_uses_server_settings`、`test_test_connection_without_server_key`、`test_test_connection_401_message`、`test_check_connection_transient_uses_one_off_client_and_closes`。浏览器 QA：用未保存草稿测试连接调用 mock 的 `/alt/v1/chat/completions`、模型 `qa-unsaved-model`、带认证，测试后临时 `.env` 仍为初始值；清除后无参测试显示“连接失败: 未提供 API 密钥”且返回 200 | 符合 |
| 5. 清除 Key 必须经过二次确认；取消时服务端配置与密钥不变；确认后 `GET /api/config` 的 `has_api_key` 为 `false`，后续 LLM 调用返回 503 `LLM_NOT_CONFIGURED`，Base URL 与模型名保留 | 前端/浏览器 QA：点击“清除 API 密钥”出现内联确认与“确认清除/取消”；取消请求记录为 0 且配置不变；确认触发 `DELETE /api/config/api-key 200`，弹窗显示“服务器未配置”、Key 输入框清空、Base URL 与草稿模型保留。后端：`test_delete_api_key_clears_and_is_idempotent`、`test_delete_api_key_requires_admin_token`、`test_clear_key_empties_active_and_commented_lines_and_runtime`、`test_cleared_key_restores_degraded_llm_route_behaviour`（清除后 `POST /api/resume-selection/{uid}` 为 503 `LLM_NOT_CONFIGURED`；JD 分析与简历生成按既有契约降级 200；无请求体连接测试返回“未提供 API 密钥”）。模拟重启清除后新进程：`key_present=False`、`has_api_key=False`，Base URL/模型保留 | 符合 |
| 6. 弹窗中的 Key、Base URL、默认模型、结构化输出模型字段均可编辑；Key 输入框不回显已有密钥；清除按钮有二次确认 | 浏览器 QA：打开弹窗显示“服务器已配置”，Key 输入框为空；编辑 Key/Base URL/默认模型/结构化模型后“保存配置”可用并成功保存；清除入口显示确认交互。代码见 `frontend/src/components/model-config-modal.tsx`（任务 2.3/2.4 验证记录，tsc/lint/build 通过） | 符合 |
| 7. 后端新增测试覆盖上述行为且全量测试通过；前端 `npx tsc --noEmit`、`npm run lint`、`npm run build` 不出现新增错误（构建后还原 `frontend/dist`） | 后端：`cd backend && ./venv/Scripts/python -m pytest -q tests` -> `896 passed, 1 skipped in 32.55s`（跳过项为 Windows 不适用 POSIX 权限位用例）。前端：`cd frontend && npx tsc --noEmit` 退出码 0、0 错误；`npm run lint` 退出码 0、0 错误、2 个既有警告；`npm run build` 退出码 0（任务 2.3–2.5 记录）；构建/检查后 `git status --short --untracked-files=all -- frontend/dist` 为 0 项 | 符合 |
| 8. `backend/API.md`、`backend/.env.example` 同步更新；不提交 `.env` 或真实密钥，不改动 `backend/data/` | 任务 3.1 grep 证据：`backend/API.md` 的 `FLUXCV_ENV_FILE`（560）、`DELETE /api/config/api-key`（584）、`POST /api/test-connection`（590、606）与 `backend/.env.example` 的 `FLUXCV_ENV_FILE`（11 行）命中；旧忽略描述已删除。工作区核对：`test -f backend/.env` 为 absent；`git status --short --untracked-files=all -- backend/.env backend/data frontend/dist` 为 0 项；QA 仅使用系统临时目录中的 `.env` 与数据副本 | 符合 |

## 未覆盖的范围

<没有验证到的行为、环境或数据，以及原因。>

## 交付

变更说明：<项目没有 CHANGELOG 时写在这里；有的话写“见 CHANGELOG”。>

| 步骤 | 状态 | 链接或说明 |
|---|---|---|
| 正式规格已同步 | | |
| PR | | |
| 合并 | | |
| 发布 | | |
| 发布后验证 | | |

本任务记下的范围外问题：无。
