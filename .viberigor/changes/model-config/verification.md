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

<实测的路径和结果。没有浏览器工具时写“未做真实浏览器验证”，并写明用什么代替。做了无障碍专项时，结果放在本节末尾的三级标题“### 无障碍”下。>

## 验收条件

对应 `proposal.md` 的验收条件，逐条给出证据。

| 验收条件 | 证据（测试名、命令输出或可观察结果） | 结论 |
|---|---|---|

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
