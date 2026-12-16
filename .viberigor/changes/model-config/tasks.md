# Tasks

验证命令：后端 `cd backend && ./venv/Scripts/python -m pytest -q tests`；前端在 `frontend/` 下运行 `npx tsc --noEmit`、临时 tsconfig 语义检查（排除 `profile-panel-*`，对照基线 243 个已知错误）、`npm run lint`（对照基线，改动文件无新增）、`npm run build` 后还原 `frontend/dist`。测试与浏览器验证只用临时 `.env` 与临时 `DATA_DIR`，不读写真实 `backend/.env` 与 `backend/data/`。

## 1. 后端：配置模型、存储与接口（CP1）

- [x] 1.1 配置路径与持久化服务：写失败测试并实现临时 `.env` 路径覆盖、原子读写、保存/清除与运行时生效
  - Files: `backend/app/config.py`、`backend/app/services/model_config.py`（新建）、`backend/tests/test_model_config_service.py`（新建）
  - Steps: 先写会失败的测试，覆盖：`FLUXCV_ENV_FILE` 导入时覆盖 `ENV_PATH` 默认值不变；保存更新 `FLUXCV_API_KEY`/`FLUXCV_BASE_URL`/`DEFAULT_MODEL`/`INSTRUCTOR_MODEL` 并保留无关行；省略 `instructor_model` 不改写 `.env` 且运行时回退默认模型；Key 留空不覆盖；清除把有效与注释的 `FLUXCV_API_KEY=` 行清空（保留 `#`）并处理带空格键名/重复行，`os.environ` 与 `settings` 同步清空、重复清除幂等；临时文件同目录、权限受限、写失败时清理临时文件且原 `.env` 与运行时不变；成功后 `llm_service.reset_clients()`；新格式 `.env` 按启动加载逻辑读回。所有用例用 monkeypatch 临时路径并恢复 `settings`/`os.environ`/`ENV_PATH` 与客户端缓存。再改 `app/config.py` 支持进程环境变量 `FLUXCV_ENV_FILE`，新建服务实现原子写与运行时应用，使测试通过
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_model_config_service.py` 通过；全量测试不被夹具污染（临时路径外无改动）
  - Depends on: 无
- [x] 1.2 请求模型校验：保存与连接测试请求字段统一在 Pydantic 中校验
  - Files: `backend/app/models/model_config.py`（新建）、`backend/tests/test_model_config_models.py`（新建）
  - Steps: 先写失败测试，再实现保存请求与连接测试请求模型：Key 拒绝换行/控制字符/内部空白/超长并去除首尾空白，空白视为未提供；Base URL 拒绝控制字符/空白/超长/空串/非 `http(s)`/无主机/内嵌用户名密码；模型名沿用 `MODEL_NAME_PATTERN`；连接测试字段名为 `api_key`、`base_url`、`model`，显式空串或非法值报错，省略或 `null` 表示回退；错误消息为固定中文且不包含输入值
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_model_config_models.py` 通过
  - Depends on: 无
- [ ] 1.3 配置路由：保存、清除、连接测试接口与不含输入的错误响应
  - Files: `backend/app/routes/config.py`、`backend/tests/test_llm_config_routes.py`、`backend/tests/test_admin_auth.py`（必要时补充）
  - Steps: 先更新/新增失败测试，再实现路由级 `APIRoute` 子类把 `RequestValidationError` 映射为 422 固定中文消息（不含 `input`），保存接口调用 1.2 模型与 1.1 服务并返回含 `has_api_key` 的配置，新增 `DELETE /api/config/api-key` 幂等清除，连接测试接口接收可选请求体；保存/清除失败返回固定文案，不返回 `str(e)`、不记录异常原文或请求体；无请求体/空请求体保留原连接测试路径；删除旧测试中“忽略 `api_key`/`base_url`/请求体”的假设并更新断言。保留 `GET /api/config` 字段与 `test_test_connection_without_key_reports_error` 行为
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_llm_config_routes.py tests/test_admin_auth.py tests/test_characterization.py` 通过；新路由无令牌 401，畸形 JSON/缺字段/非法字段的 422 无输入回显
  - Depends on: 1.1、1.2
- [ ] 1.4 临时连接测试：网关独立客户端、模型覆盖与临时密钥脱敏
  - Files: `backend/app/services/llm_service.py`、`backend/app/services/llm_gateway.py`、`backend/app/services/llm_redact.py`、`backend/tests/test_llm_gateway.py`、`backend/tests/test_llm_redact.py`、（如需要）`backend/tests/test_llm_config_routes.py`
  - Steps: 先写失败测试，覆盖：无请求体仍走缓存客户端；提供任一临时字段时经网关使用一次性 `AsyncOpenAI(max_retries=0)`，不修改 `settings`/缓存/文件，测试后关闭客户端；临时 `base_url`、`model` 覆盖生效；临时 Key（含非 `sk-` 形态）在 `GatewayError.detail`、失败日志、响应、用量记录中均不出现；保存路径校验失败/写盘失败的响应与日志也不出现 Key；`connection_test` 超时/单次尝试/用量记录保持。再实现 `llm_service` 临时客户端构造、网关临时参数与 `extra_secrets`、脱敏函数扩展
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_llm_gateway.py tests/test_llm_redact.py tests/test_llm_config_routes.py` 通过
  - Depends on: 1.2、1.3
- [ ] 1.5 CP1：后端全量测试、清除后各接口行为与 Key 不泄露回归
  - Files: `backend/tests/conftest.py`（必要时补充夹具恢复）、相关后端测试
  - Steps: 确认测试夹具恢复 `settings`/`os.environ`/`ENV_PATH` 并重置客户端；核对清除后 `resume_selection` 仍返回 503 `LLM_NOT_CONFIGURED`，JD 分析/简历生成等保持既有降级 200；核对 `test_get_config_does_not_expose_key` 等既有测试；运行全量测试并记录通过数
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests` 全部通过，通过数不低于改动前基线；保存与连接测试两条路径均有 Key 不泄露断言
  - Depends on: 1.1、1.2、1.3、1.4

## 2. 前端：类型、接口与模型配置弹窗（CP2）

- [ ] 2.1 前端类型与 API 客户端扩展
  - Files: `frontend/src/types/index.ts`、`frontend/src/lib/api-client.ts`
  - Steps: 扩展 `ModelConfigRequest`（可选 `api_key`、`base_url`）与 `ModelConfigResponse.config`（`has_api_key`）；新增清除响应类型与 `apiClient.clearApiKey()`（`DELETE /api/config/api-key`）；`testConnection(params?)` 无参不发请求体，传入时按后端 snake_case 发送 `api_key`/`base_url`/`model`；保持旧调用兼容
  - Verify: `npx tsc --noEmit` 无新增错误；临时 tsconfig 语义检查对照基线 243 个错误、改动文件无新增；`npm run lint` 改动文件无新增
  - Depends on: 1.3、1.4
- [ ] 2.2 `useModelConfig` 与页面配置同步
  - Files: `frontend/src/hooks/useModelConfig.ts`、`frontend/src/app/page.tsx`
  - Steps: `saveConfig` 接受可选 Key/Base URL 请求值（Key 仅内存传递、不写 state 持久化或 localStorage），`instructor_model` 留空仍回退 `defaultModel`，保存成功用服务端响应更新 `hasApiKey`/URL/模型；新增清除 Key 方法；`page.tsx` 把 `isLoaded` 传给弹窗，移除导致草稿被重置的逐字段父状态回写路径
  - Verify: `npx tsc --noEmit` 无新增错误；临时 tsconfig 语义检查改动文件无新增；`npm run lint` 改动文件无新增
  - Depends on: 2.1
- [ ] 2.3 弹窗编辑、草稿状态机、测试连接与保存
  - Files: `frontend/src/components/model-config-modal.tsx`
  - Steps: Key 与 Base URL 改为可编辑（Key 用 `Input type="password"`、`autoComplete="new-password"`，永不回显，状态显示已配置/未配置）；打开时从服务端配置初始化草稿并清空 Key/测试结果/错误/确认状态；`isLoaded` 为 false 且用户未编辑时在配置到达后同步一次草稿，用户编辑后不再覆盖；任何字段变化（含仅填 Key）置 `hasChanges` 并清空旧测试结果；关闭/取消清空 Key 草稿与临时状态；测试连接发送草稿 `api_key?`、`base_url`、`model` 且不保存；保存仅在 Key 非空时发送 `api_key`，`instructor_model` 留空发送默认模型，成功后用服务端配置更新并关闭，失败显示可读错误并保留草稿
  - Verify: `npx tsc --noEmit` 无新增错误；临时 tsconfig 语义检查改动文件无新增；`npm run lint` 改动文件无新增；`npm run build` 通过后还原 `frontend/dist`
  - Depends on: 2.2
- [ ] 2.4 弹窗清除 Key 的内联二次确认
  - Files: `frontend/src/components/model-config-modal.tsx`
  - Steps: 已配置时显示“清除 API 密钥”，点击后内联显示确认说明与“确认清除/取消”；取消只收起确认不发请求；确认调用清除接口，成功更新 `hasApiKey` 为 false、清空 Key 草稿并保留 Base URL 与模型草稿；失败显示固定错误
  - Verify: `npx tsc --noEmit` 无新增错误；临时 tsconfig 语义检查改动文件无新增；`npm run lint` 改动文件无新增；`npm run build` 通过后还原 `frontend/dist`
  - Depends on: 2.3
- [ ] 2.5 CP2：前端检查与浏览器走查（临时环境）
  - Files: `.viberigor/changes/model-config/verification.md`（新建，记录证据）
  - Steps: 以 `FLUXCV_ENV_FILE` 指向临时 `.env` 副本并将 `DATA_DIR` 指向临时数据副本启动后端，前端走通：打开弹窗 Key 不回显；编辑 Key/Base URL/模型并用未保存值测试；保存生效无需重启；清除确认取消不发请求；确认清除后显示未配置且 Base URL/模型保留；`/resume` 无参连接测试不报错。检查 `git status` 确认真实 `backend/.env`（不入库）、`backend/data/`、`frontend/dist` 未被改动
  - Verify: 上述每一步有浏览器记录与网络请求/响应证据写入 `verification.md`；`npx tsc --noEmit`、临时 tsconfig 语义检查、`npm run lint`、`npm run build` 结果符合基线，构建后 `frontend/dist` 已还原
  - Depends on: 2.4、1.5

## 3. 文档、端到端验证与收尾（CP3）

- [ ] 3.1 同步接口与配置文档
  - Files: `backend/API.md`（第 13 节）、`backend/.env.example`
  - Steps: `API.md` 更新保存/连接测试/清除接口的请求字段、校验、错误格式、响应与 422 固定消息，删除“忽略 Key/Base URL/请求体”的旧描述；`.env.example` 增加可选 `FLUXCV_ENV_FILE` 注释及页面可写入/可清除密钥的说明，不写真实密钥示例
  - Verify: `grep -n "api-key\|test-connection\|FLUXCV_ENV_FILE" backend/API.md backend/.env.example` 与实现契约一致
  - No test needed: 仅文档与示例注释，行为由 1.3–1.5 与 2.5 测试证明
- [ ] 3.2 验收 1–8 逐条取证
  - Files: `.viberigor/changes/model-config/verification.md`
  - Steps: 对照 `proposal.md` 验收条件 1–8，逐条记录对应测试名、命令输出或浏览器走查证据；补充模拟重启（新格式 `.env` 按启动逻辑读回）与整组后端测试通过数；检查 `git status` 无 `.env`、`backend/data/`、`frontend/dist` 误改
  - Verify: 验收 1–8 每条都有可核对证据；后端全量 pytest 通过；前端各项检查与基线一致且 `frontend/dist` 已还原
  - Depends on: 1.5、2.5、3.1
