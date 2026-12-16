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

检查时间：2026-12-16　轮次：第 1 轮
改动范围：8e05cd8..ca67043，共 24 个文件
检查方式：按规格一致性检查逐条对照（只读阅读与搜索，未运行测试）

### 对照汇总

| 承诺来源 | 行数 | 符合 | 有问题 | 不适用 | 未核实 |
|---|---|---|---|---|---|
| 任务 | 12 | 12 | 0 | 0 | 0 |
| 需求（新增、修改） | 1 | 1 | 0 | 0 | 0 |
| 需求（删除） | 0 | 0 | 0 | 不适用：本变更无删除类需求 | 0 |
| 需求（改名） | 0 | 0 | 0 | 不适用：本变更无改名类需求 | 0 |
| 场景 | 10 | 10 | 0 | 0 | 0 |
| 设计决定 | 7 | 7 | 0 | 0 | 0 |
| 规格外行为 | — | — | 0 | — | — |

逐类说明：12 项任务均打勾且“任务验证”有通过记录；唯一修改需求“密钥边界”及 10 个场景在 `backend/app/models/model_config.py`、`backend/app/services/model_config.py`、`backend/app/routes/config.py`、`backend/app/services/llm_gateway.py`、`backend/app/services/llm_redact.py`、`frontend/src/components/model-config-modal.tsx`、`frontend/src/hooks/useModelConfig.ts`、`frontend/src/lib/api-client.ts` 均有对应实现，后端场景有自动化测试，前端界面场景由临时环境浏览器 QA 覆盖（design 已声明前端无自动化测试框架）；设计决定 1–7 与 `Compatibility`/`Rollback` 条款逐项核对未发现采用放弃方案或偏离。反向检查未发现需要回写规格的规格外对外行为；`FLUXCV_ENV_FILE` 为测试/QA 隔离与路径统一配置，已在 `design.md`、`backend/API.md`、`backend/.env.example` 记录。

### CRITICAL

无

### WARNING

无

### SUGGESTION

- **S1** 设计 `design.md:91,113,125` 与测试基线 `baseline.md:12-13,45-46` 仍写“`npx tsc --noEmit` 因三个 `profile-panel-*` 残留文件失败、需临时 tsconfig 语义基线对照 243 个错误”，该前提已过时：历史提交 `4a5504d` 已清除 `profile-panel-old.tsx`、`profile-panel-backup.tsx`、`profile-panel-test.tsx` 并修复类型，本次 `npx tsc --noEmit` 直接完成全仓库语义检查且退出码 0、0 错误，任务验证表按实际结果记录。仅规划/基线文档事实过期，不影响本变更承诺与验收；可在后续文档清理时更新措辞。

### 未核实

无

### 结论

没有 CRITICAL，0 个 WARNING，1 个 SUGGESTION。本检查未运行测试，验收证据见本文件后续各节。

## 回归验证

失败项逐个对照测试基线，标明是新增还是历史遗留。

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|
| 静态检查 | `cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint`；`git diff --check 8e05cd8..HEAD` | tsc 退出码 0、0 错误；lint 退出码 0、0 错误、2 个既有警告（`frontend/src/app/chat/page.tsx:100`、`frontend/src/app/onboarding/page.tsx:229`），改动文件无消息；`git diff --check` 退出码 0；后端无 lint/类型检查配置 | 无 | lint 2 个既有警告；测试基线记录的 tsc 90 语法/243 语义错误与 lint 76 错误已在历史提交 `4a5504d` 等修复，当前实际为 0，基线记录过期（见规格一致性 S1） |
| 单元 | `cd backend && ./venv/Scripts/python -m pytest -q tests` | 898 passed、1 skipped（35.27s；含审查修复新增的 2 个回归测试；修复前为 896 passed、1 skipped） | 无 | 1 skipped 为 Windows 不适用的 POSIX 文件权限位用例（`test_atomic_write_uses_restricted_temp_permissions`），非失败 |
| 集成 | `cd backend && ./venv/Scripts/python -m pytest -q tests`（含 `test_llm_config_routes.py`、`test_admin_auth.py`、`test_characterization.py`、`test_llm_gateway.py`、`test_model_config_models.py`、`test_model_config_service.py`） | 898 passed、1 skipped；保存/清除/连接测试、管理令牌门禁、降级 LLM 行为、Key 不泄露断言全部通过 | 无 | 无 |
| 兼容性回归 | `pytest -q tests` 中特征测试与网关超时/重试/脱敏/降级；`cd frontend && npm run build`（之后还原 `frontend/dist`）；`git status --short --untracked-files=all -- backend/.env backend/data frontend/dist` | 全部通过；build 退出码 0，生成 `/`、`/chat`、`/onboarding`、`/resume`、`/warehouse`、`/workspace`、`/_not-found` 7 个静态路由；还原后相关状态 0 项，真实 `backend/.env` 不存在 | 无 | 无 |
| 端到端 | 任务 2.5 临时环境浏览器走查（`FLUXCV_ENV_FILE`、`DATA_DIR` 临时副本 + 本地 mock LLM，见“QA”） | 全部路径通过；阶段 5 审查仅新增后端回归测试（`9fdc692`），未改前端或运行时代码，走查结论仍适用 | 无 | 无 |
| 性能与安全 | 核对 `git diff --name-only 8e05cd8..HEAD -- backend/requirements.txt backend/requirements-dev.txt frontend/package.json frontend/package-lock.json`；全量 pytest 的 Key 脱敏/鉴权/固定错误断言；`git status --short --untracked-files=all -- backend/.env backend/data frontend/dist` | 依赖无改动；保存与连接测试两条路径的响应/错误详情/日志/用量均无 Key 泄露断言通过；新路由无令牌 401/503 门禁通过；临时 `.env` 与 `DATA_DIR` 副本隔离，真实 `.env` 不存在、`backend/data/` 与 `frontend/dist` 无改动；无新增性能目标 | 无 | 基线记录的 5 个前端依赖漏洞（本次未改依赖，未重跑 `npm audit`） |
| 提交信息 | `sh tools/check-commit-msg.sh --range 8e05cd8..HEAD`（执行时 HEAD 为 `9fdc692`） | 退出码 0，无错误输出；含审查修复提交 `9fdc692` | 无 | 无 |

没有运行的类别写明原因。

- CI：项目没有配置 CI，不适用。
- Git hook：本克隆 `core.hooksPath` 未设置（未修改 git 配置），已运行等效的提交信息检查命令并记录在上表。
- 基线说明：`baseline.md` 记录于 2026-12-11/12，其中前端 tsc/lint 的已知失败已被后续历史提交修复；本次以实际命令结果为准，未将过期基线误报为新增或历史失败。

## 审查

审查范围 `8e05cd8..ca67043`（第 1 轮）；复查范围 `ca67043..9fdc692`（第 2 轮）。审查者均为全新上下文的子 agent（只读，未建 worktree、未运行测试、未改文件）。

| 意见 | 来源 | 处理 |
|---|---|---|
| [WARNING][引入] `backend/tests/test_model_config_service.py:57-77`、`backend/tests/test_llm_config_routes.py:61-86` 中，保存路径的测试只断言了 `.env`、`settings` 已更新，以及 service 层通过 spy 记录到的 `reset_clients` 调用；路由级保存测试没有断言缓存失效，也没有测试在保存后实际发起下一次连接测试或 LLM 调用，并验证它们使用新的 Key、Base URL 和模型。目前只有 `verification.md` 的 QA 节通过人工走查覆盖“无需重启生效”，因此该场景 THEN 中的运行时生效部分缺少自动化证明。依据：spec llm-management 中的场景 保存配置写入密钥与地址、`design.md:90`（“客户端缓存失效后下一次调用使用新值”） | 子 agent 第 1 轮 #1 | 成立，已修复，`9fdc692`；新增约束型回归测试 `test_post_config_resets_clients_so_next_call_uses_saved_values`（保存前取得缓存客户端，保存后经无参 `POST /api/test-connection` 走真实路由/网关，断言新客户端使用新 Key/Base URL/模型且不复用旧客户端；缓存未重置或 settings 未更新时断言失败）。测试在现状实现下通过，补齐缺失的自动化证明；全量后端测试 898 passed、1 skipped |
| [WARNING][引入] `backend/tests/test_llm_gateway.py:282-325`、`backend/tests/test_llm_config_routes.py:325,356` 的临时连接测试用例都把 `llm_service.create_async_client` 整体替换成了 stub，而 `backend/app/services/llm_service.py:91-97` 新增的一次性客户端构造函数只在既有缓存客户端用例（`test_llm_gateway.py:192-194`）中被验证过 `max_retries == 0`；没有测试断言临时客户端也关闭了 SDK 自身的重试。依据：spec llm-management / Requirement 超时与重试（“创建 SDK 客户端时 MUST 关闭 SDK 自身的重试”）、`design.md:73`（一次性 `AsyncOpenAI(max_retries=0)`） | 子 agent 第 1 轮 #2 | 成立，已修复，`9fdc692`；新增回归测试 `test_transient_async_client_disables_sdk_retries`，直接调用 `llm_service.create_async_client` 断言 `max_retries == 0`、Key/Base URL 覆盖生效并关闭客户端；未关闭重试时断言失败。测试在现状实现下通过，补齐缺失的自动化证明；全量后端测试 898 passed、1 skipped |
| [SUGGESTION][引入] `frontend/src/components/model-config-modal.tsx:263` 的提示文案写着“保存或测试后不在页面保留”，但 `handleTestConnection`（该文件 150-176 行）测试成功后并不清空 `apiKeyInput`，新 Key 会继续留在弹窗输入框中，直到关闭弹窗或保存；提示与实际行为不一致。依据：`design.md:82-83` 决定 6（Key 只作为弹窗内存草稿，关闭或取消时清空） | 子 agent 第 1 轮 #3 | 不处理：保留测试成功后的 Key 草稿以支持“先测试再保存”；当前文案仅表述不够精确，不影响不持久化/不回显/关闭清空的验收与设计决定，可后续调整措辞 |
| [SUGGESTION][引入] `frontend/src/components/model-config-modal.tsx:190`、`frontend/src/hooks/useModelConfig.ts:73` 后端保存失败时，界面显示“保存失败: 保存配置失败”，前缀与固定消息重复；网络异常时还可能直接显示英文 `Failed to fetch` 或后备文案 `Failed to save config to backend`，建议统一为单一固定的中文错误。依据：`design.md:84`（“失败在弹窗显示可读错误”） | 子 agent 第 1 轮 #4 | 不处理：错误信息可读且包含固定中文失败消息，不影响验收场景；统一错误文案可作为后续界面整理项 |
| [SUGGESTION][引入] 规格变更的场景清单没有写出实现中已经对外出现的以下分支和响应：`backend/app/routes/config.py:187-192` 保存写盘失败时返回 HTTP 200 `{success:false, message:"保存配置失败"}`；`backend/app/routes/config.py:205-210` 清除失败时返回 HTTP 200 `{success:false, message:"清除 API 密钥失败"}`；`backend/app/models/model_config.py:76-81` 缺少 `default_model` 时映射为 422“模型名称格式无效”；`backend/app/models/model_config.py:54-57,116-124` 连接测试显式传入 `""` 或空白 `base_url`、`model` 时返回 422“API 端点格式无效”或“模型名称格式无效”。这些行为已在 `design.md:52-62,72` 与 `backend/API.md:578-622` 定义并有测试，建议补入规格场景，避免阶段 6 同步时遗漏。依据：spec llm-management 中的场景 配置保存校验失败不落盘、清除密钥、连接测试使用未保存的表单值（反向核对） | 子 agent 第 1 轮 #5 | 不处理（本阶段不改已确认规格变更）：这些分支已在 `design.md` 与 `backend/API.md` 定义并有测试，现有场景文字仍准确；阶段 6 同步正式规格时由用户确认是否补充为独立场景 |
| [SUGGESTION][引入] 三个提交改动了对应任务 Files 未列出的文件：`f1a98c1` 改了 `backend/app/routes/config.py`（任务 1.4 的 Files 未列出该文件，它属于任务 1.3 的 Files）；`a9d00ca` 改了 `frontend/src/components/model-config-modal.tsx`（属于任务 2.3 的 Files）；`ddf010c` 改了 `frontend/src/types/api.ts`（任务 2.1 的 Files 只列出 `types/index.ts` 与 `lib/api-client.ts`）。这些改动本身有对应行为说明，并且已在任务验证备注中说明，但 `tasks.md` 的 Files 归属与实际提交不一致。依据：`tasks.md` 任务 1.4、2.1、2.2 的 Files | 子 agent 第 1 轮 #6 | 不处理：均在对应任务验证备注中说明为同一行为的必要文件，行为归属明确，无需回改 `tasks.md` |
| [SUGGESTION][引入] `verification.md` 未记录项目规则要求的提交信息检查 `sh tools/check-commit-msg.sh --range 8e05cd8..HEAD` 及结果（经只读核对，14 个提交主题均符合 `<type>[(scope)][!]: <描述>`，未发现不合规）。依据：项目规则 `.viberigor/rules/project.md` 验证表“任何提交”行（产物未覆盖） | 子 agent 第 1 轮 #7 | 已处理：本轮在“回归验证”补充提交信息检查结果（`sh tools/check-commit-msg.sh --range 8e05cd8..HEAD` 退出码 0） |
| 无新问题 | 子 agent 第 2 轮 #0 | 第 2 轮独立审查仅核对 `ca67043..9fdc692`：W1 回归测试经核实会在缓存未重置/settings 未更新时失败，W2 测试会在 `max_retries` 未关闭时失败；两测试沿用现有隔离夹具、无新问题，W1/W2 关闭 |

子 agent 第 1 轮门禁提示：CRITICAL 0 条、WARNING 2 条、SUGGESTION 5 条；第 2 轮门禁提示：CRITICAL 0 条、WARNING 0 条、SUGGESTION 0 条。2 条 WARNING 已修复并复查通过；5 条 SUGGESTION 中 1 条已在验证记录处理、4 条不处理并写明理由。

## QA

临时环境：`FLUXCV_ENV_FILE=C:/Users/ThinkPad/AppData/Local/Temp/fluxcv-qa-2.5/.env`、`DATA_DIR=C:/Users/ThinkPad/AppData/Local/Temp/fluxcv-qa-2.5/data`（`backend/data/` 的副本）；后端 `uvicorn app.main:app` 监听 `127.0.0.1:8000`，本地 mock OpenAI 服务监听 `127.0.0.1:9999`，静态构建产物监听 `127.0.0.1:3000`。走查使用内置浏览器无障碍快照与资源请求记录，核对临时 `.env`、GET `/api/config`、后端访问日志与 mock 请求日志。

- 管理令牌门禁：首页首次 `GET /api/config` 401 弹出“请输入管理令牌”，保存令牌后重载 `GET /api/config` 200，弹窗打开显示 `服务器已配置`、API 密钥输入框为空、Base URL `http://127.0.0.1:9999/v1`、默认模型 `initial-model`、结构化模型 `initial-instructor`（Key 不回显）。
- 编辑草稿并测试未保存值：填写 Key `sk-qa-unsaved-secret-2222`、Base URL `http://127.0.0.1:9999/alt/v1`、默认模型 `qa-unsaved-model`、结构化模型 `qa-saved-instructor` 后“保存配置”变为可用；点击“测试连接”显示“连接成功！模型响应: 连接成功”，前端资源记录 `POST http://localhost:8000/api/test-connection`，后端日志 `POST /api/test-connection 200`，mock 日志 `{"path": "/alt/v1/chat/completions", "model": "qa-unsaved-model", "has_auth": true}`，说明测试使用未保存的 Key/Base URL/模型；测试后临时 `.env` 仍为初始值（未落盘）。
- 保存生效无需重启：点击“保存配置”后弹窗状态变为 closed、Key 输入框清空；后端日志 `POST /api/config 200`，临时 `.env` 更新为 `FLUXCV_API_KEY=sk-qa-unsaved-secret-2222`、`FLUXCV_BASE_URL=http://127.0.0.1:9999/alt/v1`、`DEFAULT_MODEL=qa-unsaved-model`、`INSTRUCTOR_MODEL=qa-saved-instructor`；`GET /api/config` 返回对应值与 `has_api_key: true`。未重启后端直接打开 `/resume` 点击“测试API”（无参调用），显示“连接成功！模型: qa-unsaved-model”，后端 `POST /api/test-connection 200`，mock 日志第二条为 `{"path": "/alt/v1/chat/completions", "model": "qa-unsaved-model", "has_auth": true}`。
- 清除二次确认取消：重新打开弹窗仍显示 `服务器已配置`、Key 输入框为空、已保存的 Base URL 与模型；点击“清除 API 密钥”显示确认说明与“取消/确认清除”，点击“取消”后确认区收起且“清除 API 密钥”恢复，性能记录中 `/api/config/api-key` 条目数前后均为 0，未发送清除请求。
- 确认清除：先在草稿把默认模型改为 `qa-draft-keep`，再点击“清除 API 密钥”→“确认清除”；后端日志 `DELETE /api/config/api-key 200`，弹窗显示 `服务器未配置`、Key 输入框为空、“清除 API 密钥”入口消失，Base URL 仍为 `http://127.0.0.1:9999/alt/v1`、草稿默认模型仍为 `qa-draft-keep`、结构化模型仍为 `qa-saved-instructor`；临时 `.env` 变为 `FLUXCV_API_KEY=` 且 Base URL/模型保留，`GET /api/config` 返回 `has_api_key: false`。
- 清除后 `/resume` 无参连接测试：打开 `/resume` 点击“测试API”，显示“连接失败: 未提供 API 密钥”，后端日志 `POST /api/test-connection 200`（无请求异常、未崩溃）。
- 工作区核对：`git status --short --untracked-files=all -- frontend/dist` 与 `-- backend/data` 均为 0 项；真实 `backend/.env` 不存在（`test -f backend/.env` 为 absent），QA 临时 `.env` 与数据副本仅位于系统临时目录。`npx tsc --noEmit` 退出码 0；`npm run lint` 退出码 0（2 个既有警告）；`npm run build` 退出码 0。
- 阶段 5 复核：审查修复仅新增后端回归测试（`9fdc692`），未改前端或运行时代码，以上 2.5 临时环境走查仍对应当前功能实现；阶段 5 重跑 tsc/lint/build 均通过且 `frontend/dist` 已还原。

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
| 7. 后端新增测试覆盖上述行为且全量测试通过；前端 `npx tsc --noEmit`、`npm run lint`、`npm run build` 不出现新增错误（构建后还原 `frontend/dist`） | 后端：`cd backend && ./venv/Scripts/python -m pytest -q tests` -> 阶段 5 最终 `898 passed, 1 skipped`（任务 3.2 时 `896 passed, 1 skipped in 32.55s`，审查修复新增 2 条回归测试；跳过项为 Windows 不适用 POSIX 权限位用例）。前端：`cd frontend && npx tsc --noEmit` 退出码 0、0 错误；`npm run lint` 退出码 0、0 错误、2 个既有警告；`npm run build` 退出码 0（7 个静态路由）；构建/检查后 `git status --short --untracked-files=all -- frontend/dist` 为 0 项 | 符合 |
| 8. `backend/API.md`、`backend/.env.example` 同步更新；不提交 `.env` 或真实密钥，不改动 `backend/data/` | 任务 3.1 grep 证据：`backend/API.md` 的 `FLUXCV_ENV_FILE`（560）、`DELETE /api/config/api-key`（584）、`POST /api/test-connection`（590、606）与 `backend/.env.example` 的 `FLUXCV_ENV_FILE`（11 行）命中；旧忽略描述已删除。工作区核对：`test -f backend/.env` 为 absent；`git status --short --untracked-files=all -- backend/.env backend/data frontend/dist` 为 0 项；QA 仅使用系统临时目录中的 `.env` 与数据副本 | 符合 |

## 未覆盖的范围

- 前端无自动化测试框架，弹窗/首页交互由任务 2.5 的临时环境浏览器走查覆盖；未做跨浏览器（仅本次内置浏览器）、读屏/高对比度/键盘逐项无障碍专项与移动端布局验证。
- 浏览器走查与后端测试使用本地 mock LLM 或打桩，未连接真实上游 LLM 服务；真实模型响应质量、真实网络抖动与上游超时未在本变更验证。
- 当前为 Windows 环境，`test_atomic_write_uses_restricted_temp_permissions` 被跳过，POSIX 0600 临时文件权限未在本机实测。
- 未在真实 `backend/.env` 上执行保存/清除（按要求只用临时副本）；已用临时 `.env` 新进程导入验证“模拟重启”读回。多 worker 进程运行时配置各自独立不在本变更支持范围（design 决策 3）。
- 未重跑 `npm audit`；依赖未改动，基线记录的 5 个前端依赖漏洞仍属历史遗留。
- `FLUXCV_ENV_FILE` 仅在进程导入时读取，运行期修改该环境变量需重启进程（设计如此）。

## 交付

变更说明：模型配置改为受 `FLUXCV_ADMIN_TOKEN` 保护的可写接口：`POST /api/config` 接受可选 `api_key`/`base_url` 并原子写入后端 `.env` 与运行时配置（Key 留空保持原值，`instructor_model` 省略不改写 `.env` 且运行时回退默认模型）；新增幂等 `DELETE /api/config/api-key` 清除 Key 并同步清空 `os.environ`、`settings` 与客户端缓存；`POST /api/test-connection` 支持临时 `api_key`/`base_url`/`model`，走一次性 `AsyncOpenAI(max_retries=0)`、不污染全局状态且关闭客户端，临时与已保存密钥在响应、错误详情、日志与用量记录中脱敏；`ENV_PATH` 支持进程级 `FLUXCV_ENV_FILE` 覆盖。前端弹窗支持 Key/Base URL 可编辑、草稿状态机与未保存值连接测试、保存后以服务端响应同步、清除 Key 内联二次确认且不回显 Key；`backend/API.md` 与 `backend/.env.example` 已同步。

| 步骤 | 状态 | 链接或说明 |
|---|---|---|
| 正式规格已同步 | 已完成 | `.viberigor/specs/llm-management/spec.md`：合并/替换“密钥边界”为 10 个场景，自检通过，其余 7 条需求未改动 |
| PR | 已合并 | https://github.com/SinanHammer/fluxcv/pull/20（作者 Jin-sjh，Merge commit，分支 `feat/model-config` 保留） |
| 合并 | 已合并 | `3deac91`；`git merge-base --is-ancestor 7ae4fc4 origin/main` 通过；本地 `main` 已快进到 `3deac91` |
| 发布 | 未发布 | 仓库无生产发布流程，不适用 |
| 发布后验证 | 未进行 | — |

本任务记下的范围外问题：无。
