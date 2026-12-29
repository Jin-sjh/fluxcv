# Design

## Context

变更 D 在变更 A（发布底座）、B（PostgreSQL 存储）、C（账号治理）之上补首个公网首发所需的积分计费层。阶段 1/2 只读核实的关键现状事实：

- **LLM 网关**：`app/services/llm_gateway.py` 是全部业务大模型调用的唯一入口；`structured`/`text`/`text_sync` 经 `_run_async` 或同步循环创建 `_Call`，在 `finally` 中调用 `_Call.finish(outcome, outcome_reason)`；`check_connection` 走 `connection_test` 用途（无密钥覆盖路径单独构造 `_Call` 写失败用量）。`_Call.finish` 目前调用 `llm_usage.record`，不接收用户身份，也没有余额校验。
- **用量记录**：`app/services/llm_usage.py` 的 `record` 只写 `llm_usage_events` 元数据（无提示词、回答或密钥；无 usage 时按字符数估算并标记 `tokens_estimated`），自行开事务，**永不抛错且无返回值**；`database.insert_llm_usage` 也自己开连接。既有“用量写入失败不影响业务结果”必须保留。
- **用途表**：`llm_purposes.py` 共 7 个用途；实际代码中只有 5 个是活动业务用途：`resume_selection`、`gap_fill`、`experience_structuring`、`resume_import`、`resume_import_suggestions`。`point_tagging` 仅保留在用途表，当前没有任何调用方；`connection_test` 是运维面管理员连接测试，不计费。
- **业务调用点**：
  - `modules/resume_selection/service.py` 的 `select(user_id, ...)` 经 `modules/resume_selection/llm.py` 的 `call_llm` 连续调用 3 次（需求解析、项目选择、点选择），当前 `call_llm` 不接收也不传 `user_id`；`call_llm` 只重新抛出 `ResumeSelectionException`，其余 `GatewayError` 转成 502/503，兜底 `except Exception` 也会把任何新异常吞成 `LLM_FAILED upstream_error`。
  - `modules/gap_fill/service.py` 的 `ask`/`answer` 已有 `user_id`，但调用 `call_llm` 未传。
  - `modules/data_entry/experience_service.py` 的 `structure_experience(raw_input)` 没有 `user_id`；路由 `routes/data_entry/experience.py` 的 `POST /api/experience/structure` 没有身份依赖（所在路由器已挂会话面依赖，但路由未取 `identity`）。
  - `modules/resume_import/service.py` 的 `extract_experience(user_id, ...)` 和 `analyze_suggested_updates(user_id, text)` 已有 `user_id`，但调 `llm_gateway.structured` 未传；`extract_experience` 的 `GatewayError` 分支和兜底 `except Exception` 会把新异常吞成 502。
  - `modules/resume_import/suggestion_tasks.py` 的 `SuggestionTaskManager.create(user_id, text)` 先建记录与 `asyncio.create_task`，后台 `_run` 调 `analyze_suggested_updates`；`_run` 捕获 `GatewayError` 并按 `_VALID_REASONS`（当前 4 值）映射失败原因，`CancelledError` 之外的普通异常落到 `upstream_error`。
- **账号与删除**：`services/accounts.py` 的 `find_account_by_user_id` 返回含 `is_demo`、`status` 的账号字典；`delete_account` 在一个 `get_connection()` 事务中先 `_lock_account`（`SELECT ... FOR UPDATE`），再按 `_DELETABLE_USER_TABLES`（当前 4 张表）删除业务数据、删 `accounts`、写 `account_events`，`account_events` 在删除后保留；演示账号删除抛 409 `DEMO_ACCOUNT_PROTECTED`。`ensure_demo_account` 只同步 `is_demo` 和密码哈希。
- **存储与迁移**：`db/migrations.py` 当前版本 2、9 张表（8 张业务表 + `schema_migrations`），版本 1/2 已发布；`apply_migrations` 在 `pg_advisory_xact_lock` 下按版本顺序在**一个事务**中执行全部语句并写 `schema_migrations`，失败整体回滚并抛脱敏 `RuntimeError`。`get_connection()` 以 `with connection.transaction()` 包住整个 `with` 块，退出提交、异常回滚。`psycopg` 只允许在 `app/db/connection.py` 导入。
- **测试硬编码**：`tests/conftest.py` 的 `_BUSINESS_TABLES` 与 `tests/db_helpers.py` 的 `BUSINESS_TABLES` 为 8 张业务表；`test_db_migrations.py` 的 `_ALL_TABLES`/`_EXPECTED_TABLES` 为 9 张、版本断言 `[1, 2]`、CLI `schema version: 2`、`schema_migrations` 计数 2、失败注入迁移版本 3；`test_db_isolation.py`/`test_database_startup.py`/`test_backup_db_scripts.py` 有种子、启动版本输出、`SNAPSHOT_TABLES` 与恢复后计数 `schema_migrations=2` 的硬编码。
- **两层门**：`security.py` 的 `AuthGate` 在路由和请求体解析前按精确 `(method, path)` 分流：`PUBLIC_REQUESTS`、`PUBLIC_GET_PATTERNS`、`OPS_REQUESTS`（当前 11 条，含 6 条账号治理）、其余走会话面；运维面先校验管理令牌（未配置 503 `ADMIN_TOKEN_NOT_CONFIGURED`、错误/缺失 401 `UNAUTHORIZED`），会话面 `verify_token` 校验 JWT、账号状态、`password_version`、`active_sessions`，失败 401。业务路由在 `routes/__init__.py` 用 `_session` 或路由内 `Depends(require_current_user)` 取 `identity`，路径/请求体 `user_id` 用 `ensure_own_identity` 校验 403 `ACCESS_DENIED`。
- **前端**：Next 静态导出（`output: 'export'`，`frontend/dist` 已忽略），无新页面；工作区 `app/workspace/page.tsx` 在 `ResumeEditor` 的 `headerActions` 放 `LogoutButton`、`ChangePasswordButton` 和“功能”按钮；`ai-errors.ts` 集中 `AI` 固定中文错误映射（`fixedLlmReasonMessage`/`aiErrorMessage`/`suggestionTaskErrorMessage`），`use-resume-import.ts` 的 `startSuggestionTask` 创建失败时目前硬编码 `SUGGESTION_FAILED_MESSAGE`，轮询终态用 `fixedLlmReasonMessage(result.reason)`；`api-client.ts` 按 `admin`/`business`/`auth` 面分流凭据与 401/503 事件，402 既不是登录失效也不是管理令牌事件；`types/index.ts` 的 `SuggestionFailureReason` 为 4 值联合；`/admin/accounts` 由 `AdminAccountsView` 实现，加载 `listAdminAccounts` + `listAdminAccountEvents`，监听 `ADMIN_TOKEN_CHANGED_EVENT` 与 `storage` 键 `fluxcv_admin_token`，加载失败清空旧列表，使用 Geist 令牌与可换行布局。
- **配置**：`config.py` 的 Pydantic `Settings` 启动校验环境变量，`refresh_settings_from_env_file` 对 `.env` 改动做热更新（无效值警告并忽略，过程环境优先）；现有数值字段用 `Field(..., gt=0)` 等约束，但热更新路径目前只按字段类型用 `TypeAdapter` 校验，未复用 `Field` 约束。

引用归档 `knowledge.md` 的经验并落到本方案：

- `postgres-storage`：迁移版本只能追加（新增版本 3，不改版本 1/2 已发布 DDL）；迁移测试/备份/隔离/启动硬编码表清单、版本、种子与快照计数必须一次同步（见 D8）；迁移失败单事务回滚且不残留表/版本；并发首次写入需要唯一键/行锁保护（钱包首次开立必须防重复发放）；测试库 `_test` 保护、逐测试 `TRUNCATE` 和真实 PG 备份恢复脚本保持。
- `user-auth` / `api-access-control`：鉴权必须先于路由与请求体解析（新运维路径精确登记 `OPS_REQUESTS` 并挂 `require_admin_token`，畸形 JSON 无令牌先 401）；管理令牌与会话面不得混用；`GET /api/credits/balance` 只认会话且只返回本人；登录/管理页 401/503 事件语义不变；Windows 真实浏览器 QA 避免 `next dev` 与 `next build` 互相改写 `frontend/dist`。
- `llm-management`：网关仍是唯一入口与超时/重试唯一所有者；同步/异步路径失败记账都在 `finally` 中完成；既有测试在客户端层打桩且不配置密钥，改动不能破坏这些测试对网关本身的覆盖；日志与错误只输出固定类别/脱敏文本，绝不带提示词、回答或密钥；任何写入 `.env` 的值按文本校验，非法配置忽略/启动拒绝。
- `account-governance`：新增运维接口必须同时登记 `OPS_REQUESTS` 与路由依赖；删除与演示账号保护已有事务/错误类/视图白名单模式可复用；管理页要覆盖加载/空/错误/提交中/禁用/刷新、令牌变更时清理对话框；存储表/版本/备份测试同步方式沿用。
- `geist-design-system`：工作区头部新增余额展示要注意 390px 窄屏不横向溢出；使用现有颜色/圆角令牌（不要依赖 CSS 变量透明度类）；静态构建前不能同时跑 `next dev`。

## Goals / Non-Goals

**Goals:**

- 迁移版本 3 以纯增量 DDL 新建 `credit_wallets` 与 `credit_transactions`，版本 2 库原地升级保留全部存量数据，重复迁移幂等，失败整次回滚。
- 普通账号在首次需要时幂等开立钱包并按 `FLUXCV_SIGNUP_CREDITS`（默认 100，整数范围 0..1,000,000）发放一次初始积分；0 时只建钱包不留 `signup` 流水；并发首次访问不重复发放；迁移前旧普通账号同样适用；演示账号不开钱包、免扣。
- 5 个活动业务用途全部在成功调用后按 `max(1, ceil(total_tokens/1000))` 扣费，并原子写入一条 `usage` 积分流水、关联用量事件；失败/取消不扣费；同一调用内部重试只扣一次；`connection_test` 不扣费；`point_tagging` 不新增调用、不纳入本次计费接入。
- 普通账号余额 < 1 时在调用上游前返回 402 `INSUFFICIENT_CREDITS`；选点、缺口追问/回答、经历整理、导入抽取原样返回 402；后台建议任务创建前 402 不建任务、执行时不足以 `failed` 且 `reason=insufficient_credits` 结束；余额可为负，恢复到 ≥ 1 前继续 402。
- 余额扣减与积分流水写入同一事务，并发成功调用无丢失扣费；运维面 3 个接口（列表、流水查询、调整）与 1 个会话面余额接口契约清晰、字段白名单、两层门正确；删除普通账号在同一事务清理积分数据。
- 工作区顶部余额展示与刷新、演示免扣标识、统一“积分不足”中文提示且保留输入；`/admin/accounts` 展示余额/免扣、调整对话框与流水查看，既有治理行为不变。
- 全量后端回归、真实 PostgreSQL v2→v3 升级与单 worker API QA、真实浏览器 QA、独立只读代码审查和前端 lint/tsc/build 有可复核证据。

**Non-Goals:**

- 不做在线支付、订阅、套餐商品表、兑换码、自助充值、订单或 new-api 管理 API/账号同步（后续独立变更）。
- 不新增 `point_tagging` 调用路径；不按套餐/模型/用途限制调用权限；不做预扣/退款机制。
- 不改变用户名 + 密码认证、JWT 契约、两层门开关与错误码、LLM 用途表/超时/重试/密钥边界、`llm_usage_events` 字段、既有业务响应结构。
- 不新增业务页面或静态路由；不新增第三方依赖；不实现多管理员角色体系或操作人审计字段。
- 不删除 `llm_usage_events`（既有行为无 user_id 关联）；不改变旧 `DELETE /api/profile/{user_id}` 与 `Database.delete_user` 的删除范围。

## Impact Analysis

- **直接修改点（后端）**：
  - `backend/app/db/migrations.py`：追加迁移版本 3（`credits_billing`），新建 2 张表和索引。
  - `backend/app/services/credits.py`（新增）：积分服务（常量、格式校验、钱包开立/查询、余额准入、扣费事务、运维列表/流水/调整、视图白名单、流水构建）。
  - `backend/app/models/credits.py`（新增）：运维调整请求模型 `AdminCreditAdjustRequest`（会话/列表响应沿用字典白名单，不引入重复响应模型）。
  - `backend/app/routes/credits.py`（新增）与 `backend/app/routes/admin_credits.py`（新增）+ `routes/__init__.py`：会话余额路由（`/api/credits/balance`，`_session`）与运维面 3 个路由（`/api/admin/credits`、`/api/admin/credit-transactions`、`/api/admin/credits/adjust`，`_admin`）；内容以精确路径注册，避免动态路径绕过 `OPS_REQUESTS`。
  - `backend/app/security.py`：`OPS_REQUESTS` 增加 3 条精确 `(method, path)`；模块文档列出积分运维接口；会话余额路径保持默认会话面。
  - `backend/app/exceptions.py`：新增 `InsufficientCredits`（402 `INSUFFICIENT_CREDITS`，`details={"balance", "required": 1}`，`log_level="warning"`）；`DemoAccountProtected` 扩展可选消息（默认保持“演示账号不可删除”，积分调整传“演示账号不可调整积分”，错误码/状态码不变）。
  - `backend/app/config.py`：新增 `FLUXCV_SIGNUP_CREDITS: int = Field(default=100, ge=0, le=1_000_000, alias="FLUXCV_SIGNUP_CREDITS")`；热更新路径参照现有 `FLUXCV_PROVIDER` 显式分支（通用 `TypeAdapter` 不会复用 `Field` 的 `ge`/`le` 约束），按文本解析整数并校验 0..1,000,000，非法值警告并忽略、保留旧值（见 D2）。
  - `backend/app/database.py`：保留 `insert_llm_usage(row)` 既有签名与“自己开事务”行为（既有测试 monkeypatch 依赖它）；新增“在给定连接内插入用量行并返回 id”的辅助函数供扣费事务使用。
  - `backend/app/services/llm_usage.py`：拆出纯行构建函数 `build_row(...)`（归一化 token 估算与 `total_tokens`、费用、时间戳），`record(...)` 继续基于 `build_row` 自行写事务、永不抛错、无返回值；供网关与积分服务共用同一份 token 归一化与扣费基数。
  - `backend/app/services/llm_gateway.py`：`_Call` 保存 `user_id`；`_run_async`/`structured`/`text`/`text_sync` 增加仅关键字参数 `user_id: Optional[str] = None`；计费用途且带 `user_id` 时在尝试上游前做余额准入，成功结束时调用积分服务执行合并事务，失败/取消/非计费用途/无用户时沿用 `llm_usage.record`；`check_connection` 不变（无 user_id、`connection_test` 不计费）。
  - 业务调用方：`modules/resume_selection/llm.py` 的 `call_llm` 增加 `user_id` 透传并在兜底异常前重新抛出 `FluxCVException`（含 `InsufficientCredits`/`AccountNotFound`）；`modules/resume_selection/service.py` 的 `select` 三次调用传 `user_id`；`modules/gap_fill/service.py` 的 `ask`/`answer` 传 `user_id`；`modules/data_entry/experience_service.py` 的 `structure_experience(raw_input, *, user_id)` 传 `user_id` 并重新抛出 `FluxCVException`；`routes/data_entry/experience.py` 增加 `identity: dict = Depends(require_current_user)` 并传 `identity["user_id"]`；`modules/resume_import/service.py` 的 `extract_experience`/`analyze_suggested_updates` 传 `user_id`，`extract_experience` 重新抛出 `FluxCVException`。
  - `modules/resume_import/suggestion_tasks.py`：`SuggestionTaskManager.__init__` 增加可选注入依赖 `ensure_can_call: Optional[Callable[[str], None]] = None`（默认使用 `credits.ensure_can_call`），`create` 在记录任务或创建 `asyncio.Task` 之前调用该依赖做余额准入（不足抛 402、不写记录/句柄）；`_run` 捕获 `InsufficientCredits` 映射 `insufficient_credits`；`_VALID_REASONS` 增加该值；`models/resume_import.py` 的 `SuggestionFailureReason` 增加 `"insufficient_credits"`。
  - `backend/app/services/accounts.py`：`_DELETABLE_USER_TABLES` 增加 `credit_wallets`、`credit_transactions`（在 `accounts` 删除之前同事务删除）；其余账号治理行为不变。
  - 测试：新增积分服务/接口/并发/失败注入/计费测试；同步更新 `conftest.py`、`db_helpers.py`、`test_config_loading.py`、`test_db_migrations.py`、`test_db_isolation.py`、`test_database_startup.py`、`test_backup_db_scripts.py`、`test_admin_auth.py`、`test_session_gate.py`、`test_demo_account.py`、`test_experience_structure.py`、`test_llm_call_sites.py`、`test_gap_fill.py`、`test_resume_import_suggestion_tasks.py` 等 LLM/业务调用测试（见 D8）。
- **直接修改点（前端）**：
  - `frontend/src/types/index.ts`：`CreditBalanceResponse`、积分管理类型（`AdminCreditAccount`、`AdminCreditListResponse`、`CreditTransactionAction`、`AdminCreditTransaction`、`AdminCreditTransactionListResponse`、`AdminCreditAdjustRequest`、`AdminCreditAdjustResponse`）；`SuggestionFailureReason` 增加 `"insufficient_credits"`。
  - `frontend/src/lib/api-client.ts`：新增 `getCreditBalance()`（业务面）与 `listAdminCredits()`、`listAdminCreditTransactions(userId?, limit?)`、`adjustAdminCredits(userId, delta, reason)`（运维面）；在成功调用可计费 AI 接口与收到 402 `INSUFFICIENT_CREDITS` 时通知余额刷新。
  - `frontend/src/lib/credits-events.ts`（新增）：`CREDITS_CHANGED_EVENT` 与 `notifyCreditsChanged()`（避免 `api-client` 与组件循环依赖）。
  - `frontend/src/components/credits-balance.tsx`（新增）与 `app/workspace/page.tsx`：工作区头部余额展示、刷新按钮、焦点/可见性/事件刷新、错误重试态。
  - `frontend/src/app/workspace/ai-errors.ts` 与 `use-resume-import.ts`（及需要统一提示的 AI 面板）：新增 `INSUFFICIENT_CREDITS_MESSAGE`、402 与 `insufficient_credits` 映射；建议任务创建失败改用 `suggestionTaskErrorMessage(err)`；轮询到终态后通知余额刷新。
  - `frontend/src/components/admin-accounts-view.tsx`：加载积分列表、显示余额/免扣、调整对话框、流水查看对话框、演示账号无调整入口、令牌变更清理新对话框状态。
  - 不新增页面/路由；`frontend/dist` 静态导出路由数不变。
- **上下游与接口影响**：
  - HTTP 新增 4 个端点（下表），既有 AI 端点新增 402 语义、`POST /api/experience/structure` 改按当前会话用户计费、后台建议任务新增失败原因；既有成功响应结构和既有错误码不变。`GET /api/admin/accounts`、`GET /api/admin/account-events` 等既有运维响应不变。
  - 内部：业务模块 → `llm_gateway` 增加 `user_id` 传递；`llm_gateway` → `credits`/`llm_usage` 新内部依赖；`routes/data_entry/experience.py` 新依赖 `require_current_user`；其余路由的 `ensure_own_identity`/会话依赖不变。`llm_gateway` 仍是唯一大模型入口，密钥/模型配置/用途超时重试不变。
  - 数据库：新增 `credit_wallets`、`credit_transactions`；`llm_usage_events`、`accounts`、`account_events` 不变；无外键，沿用现有按 `user_id` 逻辑关联，账号删除事务显式删除新表；`tools/backup-db.sh`/`restore-db.sh` 用 `pg_dump`/`pg_restore` 自动包含新表（脚本无需表清单改动，测试快照表清单更新）。
  - 前端：新增业务面余额 GET 与运维面 3 个方法；管理页仍只走 `admin` 面、不包 `SessionGate`；业务 402 不触发会话失效事件，运维 401/503 仍只触发管理令牌事件。
- **存量数据与状态影响**：
  - 版本 2 库原地升级：全部账号（含状态/停用信息、密码哈希、会话版本、`is_demo`）、`account_events`、JSONB 文档、`llm_usage_events` 保持原样，新表初始为空。不写回填脚本。
  - 存量普通账号在升级后首次读取余额/AI 调用/运维列表查询/调整（首次需要）时开立钱包并按当时 `FLUXCV_SIGNUP_CREDITS` 发放一次初始积分；这是首次需要的惰性发放，不是注册时发放，也不是迁移时批量发放。存量演示账号（`is_demo=true`）不开钱包、不发放、免扣。
  - 存量 `llm_usage_events` 行没有积分流水对应，属正常历史数据；新成功调用按 `credit_transactions.usage_event_id` 关联。账号被运维删除后其钱包与积分流水清除，治理事件保留，历史用量行保留（无用户标识）。
  - 生产部署在应用迁移版本 3 前按既有流程执行 `tools/backup-db.sh` 留备份；旧应用代码可在版本 3 库上运行（新表未被其读写），但会失去计费准入与扣费，见「Rollback」。

## Decisions

### D1 迁移版本 3 的结构（纯增量）

在 `MIGRATIONS` 追加 `(3, "credits_billing", [...])`，不改版本 1/2 语句：

1. `CREATE TABLE credit_wallets (user_id text PRIMARY KEY, balance integer NOT NULL DEFAULT 0, created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now())`
2. `CREATE TABLE credit_transactions (id bigserial PRIMARY KEY, user_id text NOT NULL, action text NOT NULL CHECK (action IN ('signup', 'usage', 'admin_adjust')), delta integer NOT NULL CHECK (delta <> 0), balance_after integer NOT NULL, reason text, purpose text, model text, total_tokens integer, usage_event_id bigint, created_at timestamptz NOT NULL DEFAULT now())`
3. `CREATE INDEX credit_transactions_created_at_idx ON credit_transactions (created_at, id)`
4. `CREATE INDEX credit_transactions_user_id_created_at_idx ON credit_transactions (user_id, created_at, id)`
5. `CREATE UNIQUE INDEX credit_transactions_usage_event_id_key ON credit_transactions (usage_event_id) WHERE usage_event_id IS NOT NULL`

- `credit_wallets` 不设非负约束：允许单次成功扣费超过调用前余额导致余额为负；余额是否可调用由服务层按 `balance >= 1` 判定。`delta <> 0` 保证 `signup`（仅在初始积分 > 0 时才写）、`usage`（负值）、`admin_adjust`（服务层校验非零）都没有零变动流水；`usage_event_id` 部分唯一索引保证一条用量事件至多对应一条 `usage` 流水（也是对重复扣费的数据库层防线）。`action` 约束保证流水动作白名单。
- 不设 `accounts`/`llm_usage_events` 外键：与既有表模式一致；删除账号由 `accounts.delete_account` 在同一事务删除积分两表，`account_events` 保留。流水冗余记录 `purpose`/`model`/`total_tokens` 支持运维追溯，不含提示词、回答或密钥。
- 索引覆盖：按时间全局倒序查询、按 `user_id` 过滤再按时间倒序查询；`ORDER BY created_at DESC, id DESC` 可利用对应索引反向扫描，和 `account_events` 既有写法一致。
- 迁移失败由现有 `apply_migrations` 单事务整体回滚，错误经既有 `_MIGRATION_FAILED_MESSAGE` 脱敏。
- 被放弃的选项：把余额放进 `accounts` 新列（流水与余额高耦合、缺少独立更新时间与未来多钱包扩展）；用 JSONB 存流水（不可索引约束、金额一致性难保证）；记录小数积分（需求明确整数积分）；为 `credit_transactions` 建外键（删除顺序与既有模式不一致且不增加并发保护）。降级脚本不做（迁移体系只向前，回退靠备份/兼容旧应用，见 Rollback）。

### D2 钱包首次开立、初始积分与演示账号

- 初始积分配置 `FLUXCV_SIGNUP_CREDITS` 默认 100，整数范围 0..1,000,000（上限与运维调整单次 `|delta|` 上限一致，且远低于 PostgreSQL `integer` 上限）；启动时 Pydantic 校验拒绝负数/非整数/非法文本/超过上限（`ValidationError` 使启动失败）；热更新 `.env` 时在 `_apply_env_change` 增加显式分支（通用 `TypeAdapter(int)` 只按类型转换，不执行 `Field(ge/le)` 约束），按文本解析整数并校验 0..1,000,000，非法值记录警告并忽略（保留上一有效值），不输出其他配置。钱包开立读取当时进程内 `settings.FLUXCV_SIGNUP_CREDITS`；已开立钱包不受之后改配置影响（不会追发或追扣）。配置为 0 时只创建余额 0 钱包、不写 `signup` 流水。
- 首次需要的情形：会话余额读取、AI 调用余额准入、运维积分列表、运维调账。注册只创建账号，不自动开钱包；启动 `ensure_demo_account` 不触碰积分。演示账号（账号行 `is_demo=true`）任何路径都不开钱包、不发放、返回免扣。
- 钱包开立统一通过锁定账户行的内部函数（在调用方事务中）：
  1. `SELECT is_demo FROM accounts WHERE user_id = %s FOR UPDATE`；无行 → `AccountNotFound(user_id)`；若 `is_demo` → 返回免扣，不写钱包。
  2. 尝试 `INSERT INTO credit_wallets (user_id, balance) VALUES (%s, %s) ON CONFLICT (user_id) DO NOTHING RETURNING balance`（初始值为 `FLUXCV_SIGNUP_CREDITS`）。插入成功且初始值 > 0 时，同事务插入一条 `credit_transactions(action='signup', delta=初始值, balance_after=初始值)`；初始值 = 0 不写流水。插入冲突时 `SELECT balance FROM credit_wallets WHERE user_id = %s FOR UPDATE` 读取既有余额。
  3. 调用方事务提交；同一账户行的 `FOR UPDATE` 串行化并发首次访问，`ON CONFLICT DO NOTHING` 作为附加保护，确保只发一次初始积分且不出现两个 `signup` 流水。
- 会话余额接口（get/ensure）在一个事务内完成开立与读取并提交；即使配置为 0 也提交钱包行，返回余额 0。AI 调用的余额准入先通过独立事务开立钱包并提交，再判断余额（保证配置为 0 时首次调用仍开立 0 余额钱包且不留 `signup` 流水，随后 402 不会回滚钱包）。运维列表 `GET /api/admin/credits` 在一个事务内读取全部账号并逐个为普通账号开立钱包（首次查询即“首次需要”，会落 `signup` 流水；列表事务失败则全部回滚）；演示账号返回 `balance=null, exempt=true`。运维调账与余额检查/调整在同一事务内（见 D4），失败不留任何调整痕迹。
- 演示账号识别只看 `accounts.is_demo`（与账号治理一致）：即使历史上意外存在钱包行，演示账号余额接口仍返回 `balance=null, exempt=true`，不读写该钱包，调账仍 409。账号治理停用普通账号不阻止运维列表/调账；停用/删除账号的旧会话在 `AuthGate` 已 401，无法访问余额接口或 AI 接口。
- 被放弃的选项：注册时立即开钱包并发放（需改注册事务且与“首次需要时开立”提案不符，回滚注册更复杂）；迁移时批量给所有存量账号发积分（会固定历史时刻配置值且迁移变重）；演示账号也开 0 余额钱包（与“演示账号不开钱包”及删除/列表免扣语义冲突）；用无锁 `SELECT` 后 `INSERT`（并发首次访问可能唯一冲突或双发 `signup`，postgres-storage 经验已有先例）。

### D3 扣费规则、准入语义与用量/流水原子性

- **计费范围**：网关模块定义 `BILLABLE_PURPOSES = {"resume_selection", "gap_fill", "experience_structuring", "resume_import", "resume_import_suggestions"}`（当前 5 个活动业务用途）。仅当 `outcome == "ok"`、调用传入 `user_id` 且用途在该集合内才进入计费流程；`connection_test` 不在集合内，不计费；`point_tagging` 不在集合内且无调用方，不新增调用，不进入本次计费接入（后续若启用须在本集合和规格中显式增加）。`user_id` 对网关是可选关键字参数：所有 5 个业务调用点必须传当前登录用户；低层网关单测/同步工具不带 `user_id` 时保持仅写用量、不扣费（与既有测试兼容，业务 HTTP 测试验证调用点确实传入并扣费）。
- **准入（上游调用前）**：网关在 `_sync_config()` 与用途解析之后、构造 `_Call`/发起任何上游请求之前，若用途属于 `BILLABLE_PURPOSES` 且 `user_id` 非空，调用 `credits.ensure_can_call(user_id)`：按 D2 开立/读取钱包；演示账号直接放行（免扣）；普通账号余额 `< 1` 时抛 `InsufficientCredits(balance, required=1)`，错误码 402 `INSUFFICIENT_CREDITS`，details 含 `balance` 与 `required: 1`。402 在构造 `_Call` 前抛出，因此不写用量事件、不调用上游、不写 `usage` 积分流水/不扣费（首次准入若尚未开立钱包仍按 D2 开立并按配置写最多一条 `signup`，余额不足拒绝本身不写积分流水）。余额充足（≥1）或演示账号才继续原网关逻辑。顺序上与既有密钥配置判定的关系：余额不足先于连接/未配置密钥返回 402；余额充足时仍按原逻辑返回 503 `LLM_NOT_CONFIGURED` 或其他既定错误。并发调用不预扣，两个并发请求可能都看到余额 1 并都成功，扣费后余额可为负（见 D4，符合“无预扣、余额可负”）。
- **单位与金额**：整数积分，1 积分 = 1,000 总 token。`cost = max(1, (total_tokens + 999) // 1000)`（等价 `ceil(total_tokens / 1000)`）；`total_tokens` 取用量行归一化后的值：优先上游返回的 `total_tokens`，缺失时用 `prompt_tokens + completion_tokens`，缺 usage 时沿用 `llm_usage.build_row` 的字符估算（并标 `tokens_estimated=true`）。0 token 也至少扣 1。扣费与用量行使用同一份 `build_row` 结果，避免两处估算不一致。
- **成功扣费与失败免扣**：同一网关调用内重试直到最终成功只触发一次 `_Call.finish("ok")`，按最终响应 token 扣一次；`not_configured`、`timeout`、`upstream_error`、`invalid_output`、`cancelled` 等非 `ok` 结果走用量-only 写入，不扣费、不写 `usage` 积分流水。失败免扣不等于失败调用不留任何积分痕迹：调用已通过准入后，首次需要时仍可能已按 D2 开立普通账号钱包并写一条 `signup`（余额不变、无 `usage` 流水），之后同一账户的失败调用不再写积分表；用例断言“失败不写积分流水”须区分首次 `signup` 与后续 `usage`。用户再次发起的调用各自独立计费；`resume_selection` 的一次 HTTP 请求包含 3 次网关调用，每次成功各扣一次（第一/第二次成功已扣，后续若 402 不退款）。取消/超时由现有 `finally: call.finish` 记账，语义不变。
- **用量与流水原子事务（关键取舍）**：对普通账号的成功计费调用，新增 `credits.record_usage_and_charge(...)` 在**单个** `get_connection()` 事务内依次执行：锁定账号行 `FOR UPDATE`（缺失则抛 `AccountNotFound`）→ 若 `is_demo` 只插入用量行并提交（免扣）→ 普通账号确保/锁定钱包（D2，通常准入已开立）→ 在事务内插入 `llm_usage_events` 并取回 `id` → `UPDATE credit_wallets SET balance = balance - cost, updated_at = now() WHERE user_id = %s RETURNING balance` → 插入 `credit_transactions(action='usage', delta=-cost, balance_after=新余额, purpose, model, total_tokens, usage_event_id=id)`。任一步失败（含约束冲突或注入异常）整事务回滚：余额不变、无积分流水、用量行也不写入；网关捕获异常只记录异常类型日志，**业务结果仍正常返回**（延续“用量写入失败不影响业务结果”的既有契约；代价是数据库写失败时该次成功调用可能未扣费也未留用量，记录为残余风险，公网单 worker 下认证本身依赖同一数据库，故障窗口极小）。非计费用途/无用户/失败结果继续走 `llm_usage.record` 的既有独立事务和“永不抛错”行为；为了兼容既有测试，`insert_llm_usage(row)` 独立函数保留，合并事务使用新增的带连接插入函数。
- **余额为负与后续拒绝**：单次扣费后只要余额为负或 0 即 `< 1`，后续普通 AI 调用准入 402；运维调增到 ≥1 后恢复。调减规则不允许使普通账号余额为负（见 D6），因此负余额只会由成功调用产生。演示账号始终免扣且不读余额。
- **错误传播**：`InsufficientCredits` 是 `FluxCVException` 子类，不是 `GatewayError`；三个包装层（`resume_selection.llm.call_llm`、`experience_service`、`resume_import.extract_experience`）在 `GatewayError` 之后、兜底 `except Exception` 之前增加 `except FluxCVException: raise`，保证 402（以及 `AccountNotFound` 等）原样冒泡而不会被吞成 502 `LLM_FAILED upstream_error`；`gap_fill` 经 `call_llm` 自动获得同样行为；`resume_import.analyze_suggested_updates` 不吞异常，传给后台任务管理。`routes` 层不捕获，由 `main.py` 既有 `FluxCVException` 处理器输出 `{status:"error", code, message, details}`。
- **被放弃的选项**：把计费放在业务模块（每处重复实现且容易漏扣、破坏“网关唯一入口”）；扣费失败使业务请求 500（上游已产生成本，用户重试会造成双倍上游调用；与既有“用量失败不影响业务结果”冲突；AC5 只要求状态一致）；预扣/失败退款（提案明确不设，需额外汇总/释放事务与取消补偿）；用量写入与积分扣费分两个事务（用量 id 与扣费解耦，注入用量写失败时会出现“扣了但没有用量可追溯”或“用量无流水”，不满足 AC5“任一步失败余额与流水均保持调用前状态”的统一原子性）；只在 `llm_usage.record` 里扣费（无法返回/保证事务与唯一索引）；给 `credit_transactions` 加唯一 `usage_event_id` 外不约束用量存在（已用事务与部分唯一索引保证成功计费路径成对）。

### D4 并发与事务边界

- 所有会读/改钱包或删除账号的事务统一先锁定 `accounts` 目标行（`SELECT ... WHERE user_id = %s FOR UPDATE`），再按需锁定/创建 `credit_wallets` 行；全局锁顺序为 account → wallet，与 `delete_account` 既有先 `_lock_account` 再删表的顺序一致，避免死锁。`credit_wallets` 余额更新使用 `UPDATE ... SET balance = balance - cost ... RETURNING balance`（或加 delta）相对更新并持有行锁，不使用客户端读-改-写；`balance_after` 取自 `RETURNING`。
- 各操作事务边界：
  - 余额读取/首次开立：一个事务（锁账号 → ensure wallet → 读余额 → 提交）。
  - AI 准入：独立事务开立钱包并提交（D2），随后在 Python 判断余额抛 402；不跨上游调用持锁。
  - 成功扣费：D3 的单一合并事务（锁账号 → 钱包 → 写用量 → 扣余额 → 写流水 → 提交）；并发成功调用靠行锁串行化，最终余额 = 初始余额 - 各次扣费之和，流水条数/扣费总额一致，无丢失更新。
  - 运维列表：一个事务（按既有账号排序读取全部账号并加锁 → 逐个普通账号 ensure wallet → 返回白名单视图）；失败整次回滚；账号数量小规模，锁持有时间短。
  - 运维调账：一个事务（锁账号，未知 404/演示 409 → 确保钱包（首次会写 `signup`，与调账同事务）→ 校验调减后余额不 `< 0`，否则抛 422 使整个事务回滚（首次开立也不落库，保证失败时余额/流水不变）→ 相对更新余额 `RETURNING` → 插入 `admin_adjust` 流水 → 提交）。正调整允许从负余额继续为负（仅“调减”必须不导致负余额）；调减按 `delta < 0` 判定，要求 `current_balance + delta >= 0`。
  - 运维删除账号：复用 `delete_account` 单事务，除现有 4 张表外先删 `credit_transactions`、`credit_wallets`，再删 `accounts`、写 `account_events`；任何一步失败整体回滚，治理事件保留。
- 事务使用现有 `get_connection()`（psycopg 事务上下文提交/回滚）；同步 DB 调用沿用现有服务/路由模式（单 worker 小规模，不引入异步 DB 层）。禁止在事务外先查后改余额；禁止在持有事务锁期间 await 上游 LLM（准入事务在调用上游前提交）。
- 被放弃的选项：`SERIALIZABLE` 隔离级别重试（复杂度和错误语义成本高于按账户行锁）；只锁钱包不锁账号（与删除账号/调账并发时锁顺序不一致且可能给已删账号写余额）；应用层内存计数器（单 worker 也无法跨请求事务一致，且不落库）；账户级分布式锁/Redis（不引入新依赖，PostgreSQL 行锁足够）。

### D5 网关与业务调用方改造

- 网关签名/上下文：
  - `_run_async(..., *, user_id: Optional[str] = None, ...)` 与 `_Call` 保存 `user_id`；`structured`/`text`/`text_sync` 增加 keyword-only `user_id: Optional[str] = None`。`_Call.finish(outcome, outcome_reason)` 根据 `outcome == "ok" and self.user_id is not None and self.purpose.name in BILLABLE_PURPOSES` 决定走 `credits.record_usage_and_charge(...)`（传入已归一化的用量参数与 `user_id`），否则走 `llm_usage.record(...)`。`finish` 内捕获积分/用量写入异常（记录类型日志），确保不改变业务返回值；`_run_async` 的超时/重试/取消/失败分类与 `finally` 结构不变。
  - `check_connection` 继续只调 `_run_async("connection_test", ...)` 且不传 `user_id`；无密钥覆盖路径仍手工 `_Call.finish(not_configured)`，不扣费。`text_sync` 若被调用方传 `user_id` 且用途可计费也应同样准入+扣费（统一实现，无现有业务同步计费调用方）。`llm_purposes.py` 不修改。
- 调用点改造：
  - `resume_selection/llm.py`：`call_llm(..., user_id: Optional[str] = None)` → `llm_gateway.structured(..., user_id=user_id)`；在 `except ResumeSelectionException: raise` 后增加 `except FluxCVException: raise`，再处理 `GatewayError` 与兜底异常。`resume_selection/service.py` 的 `select(user_id, ...)` 三次 `call_llm` 都传 `user_id=user_id`。
  - `gap_fill/service.py`：`ask`/`answer` 调 `call_llm(..., user_id=user_id)`。
  - `data_entry/experience_service.py`：`structure_experience(raw_input: str, *, user_id: str)` 调 `llm_gateway.structured("experience_structuring", ..., user_id=user_id)`；`except FluxCVException: raise` 放在 `GatewayError` 之后、兜底异常之前。路由 `routes/data_entry/experience.py` 的 `structure_experience` 增加 `identity: dict = Depends(require_current_user)` 并传 `user_id=identity["user_id"]`；不接收客户端 `user_id`，无法替他人计费。
  - `resume_import/service.py`：`extract_experience` 调 `llm_gateway.structured("resume_import", ..., user_id=user_id)` 并增加 `except FluxCVException: raise`；`analyze_suggested_updates` 调 `llm_gateway.structured("resume_import_suggestions", ..., user_id=user_id)`，不捕获异常。现有 `PointLibraryService().snapshot(user_id)`/空可建议点提前返回等前置逻辑不变：无点可建议时不调用 LLM、不扣费。
  - `suggestion_tasks.py`：`SuggestionTaskManager.__init__` 增加可选依赖 `ensure_can_call: Optional[Callable[[str], None]] = None`，存为 `_ensure_can_call`（缺省取 `credits.ensure_can_call`；与既有 `runner`/`clock` 注入方式一致，纯内存单测可注入 no-op 或抛 `InsufficientCredits` 的桩，避免无账户行时访问数据库）。`create` 在 `_closing` 检查与 `_purge_expired` 后、写 `_records` 与 `asyncio.create_task` 之前调用 `self._ensure_can_call(user_id)`；演示账号放行；普通账号余额不足抛 `InsufficientCredits` 402，路由直接返回且无任务记录/句柄；普通账号成功则任务照常创建（此时不扣费，实际 LLM 调用时再检查并扣）。`_run` 增加 `except InsufficientCredits: _finish_failed(..., "insufficient_credits")`（独立分支，位于兜底 `except Exception` 之前，与 `except GatewayError` 并列；因 `InsufficientCredits` 不是 `GatewayError` 子类）并记录不含原文的日志；`_VALID_REASONS` 加 `insufficient_credits`；其他异常仍映射 `upstream_error`。
  - 其余调用点（无）：`connection_test` 运维面不变；`point_tagging` 不新增调用。
- 被放弃的选项：只改路由层做准入/扣费（后台任务、服务直调绕开；每个接口需重复实现且无法覆盖 3 次内部调用）；在网关外再建一层 `billing_gateway`（增加入口，违背网关唯一入口）；把 `InsufficientCredits` 继承 `GatewayError`（会被现有 `GatewayError` 分支吞成 502/503）；在 `suggestion_tasks` 只在 `_run` 检查（任务已创建并 202 返回后才失败，不符合“创建前 402 不创建任务”）。

### D6 API 契约、校验与两层门

**会话面**（`routes/credits.py`，`prefix="/api/credits"`，`dependencies=_session`）：

| Method | Path | 请求 | 成功响应 |
|---|---|---|---|
| GET | `/api/credits/balance` | 无路径/查询/请求体 | 200 `{"balance": int \| null, "exempt": bool}` |

- 普通账号返回最新余额整数与 `exempt=false`；演示账号 `balance=null, exempt=true`（不暴露钱包，前端按 `exempt` 显示免扣）。只使用 `request.state` 解析出的 `identity["user_id"]`，不接受任何客户端指定用户；无需 `ensure_own_identity`。被停用/删除账号的旧 JWT 由 `AuthGate` 401；仅管理令牌访问该路径按默认拒绝走会话面 → 无 Bearer 会话 401。

**运维面**（`routes/admin_credits.py`，`prefix="/api/admin"`，`dependencies=_admin`；全部精确路径加入 `OPS_REQUESTS`）：

| Method | Path | 请求 | 成功响应 |
|---|---|---|---|
| GET | `/api/admin/credits` | 无 | 200 `{"accounts": CreditAccountView[], "total": int}`，按 `accounts.created_at DESC, user_id ASC` |
| GET | `/api/admin/credit-transactions` | `?user_id=` 可选；`?limit=1..200` 默认 50 | 200 `{"transactions": CreditTransactionView[], "count": int}`，按 `created_at DESC, id DESC` |
| POST | `/api/admin/credits/adjust` | `{"user_id": str, "delta": int, "reason": str}` | 200 `{"success": true, "balance": int, "transaction": CreditTransactionView}` |

- `CreditAccountView` 字段白名单：`{user_id, username, status, is_demo, exempt, balance, created_at}`；普通账号 `balance` 为整数、`exempt=false`；演示账号 `balance=null`、`exempt=true`、`is_demo=true`；`created_at` 为 UTC ISO；**不含** `password_hash`、`password_version`、`active_sessions`、管理令牌或任何凭据。该 GET 会按 D2 为普通账号幂等开立钱包（首次发放 `signup`），属提案“运维查询”首次需要；响应返回提交后的余额。
- `CreditTransactionView` 字段白名单：`{id, user_id, action, delta, balance_after, reason, purpose, model, total_tokens, usage_event_id, created_at}`；`action` 为 `signup|usage|admin_adjust`；`reason/purpose/model/total_tokens/usage_event_id` 按动作可为 `null`；不含提示词、回答、密钥或管理令牌。查询 `limit` 由路由 `Query(default=50, ge=1, le=200)` 与服务层同时校验（服务直调也返 422 `VALIDATION_ERROR`）；`user_id` 过滤可选，提供时必须是 `^[A-Za-z0-9_-]{1,64}$`（非法 422 `VALIDATION_ERROR`, details `{"field":"user_id"}`），合法但无记录或不存在返回空列表/count=0（不 404）。
- 调整请求 `AdminCreditAdjustRequest`（`models/credits.py`，`extra="forbid"`）：`user_id: str`、`delta: StrictInt`、`reason: str`。服务层校验与错误：
  - `user_id` 不符格式 → 422 `VALIDATION_ERROR` `details={"field":"user_id"}`；
  - `delta` 缺失/非整数/布尔/字符串由 Pydantic 返回 FastAPI 默认 422；`delta == 0` 或 `abs(delta) > 1_000_000` → 422 `VALIDATION_ERROR` `details={"field":"delta"}`；
  - `reason` 去首尾空白后必须非空且 ≤ 200 字符，否则 422 `VALIDATION_ERROR` `details={"field":"reason"}`；入库为去空白文本；
  - 账号不存在 → 404 `ACCOUNT_NOT_FOUND`（复用 `AccountNotFound`）；演示账号 → 409 `DEMO_ACCOUNT_PROTECTED`（消息“演示账号不可调整积分”，reuse `DemoAccountProtected` 可选 message，默认删除消息不变）；`delta < 0` 且 `当前余额 + delta < 0` → 422 `VALIDATION_ERROR` `details={"field":"delta"}`，该事务整体回滚，余额与积分流水均不变（包括首次开立也不提交，见 D4）。
- 422 两种响应形状沿用既有约定（Pydantic 默认 `{"detail":[...]}` 与服务层 `FluxCVException` 的 `{"status":"error","code":"VALIDATION_ERROR",...}`）；前端 `formatAPIErrorMessage` 已兼容。鉴权由 `AuthGate` 在请求体解析前按精确 `(method, path)` 判定，路由再挂 `require_admin_token`：缺失/错误令牌 401 `UNAUTHORIZED`、未配置令牌 503 `ADMIN_TOKEN_NOT_CONFIGURED`；无令牌带畸形 JSON 的 `POST /api/admin/credits/adjust` 先 401 而非 422；仅业务会话令牌访问运维积分路径不会通过管理令牌门；管理令牌不能访问业务余额路径。`InsufficientCredits` 统一输出 `{status:"error", code:"INSUFFICIENT_CREDITS", message:"积分不足，请联系管理员调整后再试", details:{balance:int, required:1}}`，`log_level="warning"` 避免刷错误日志。
- 被放弃的选项：在 `GET /api/admin/accounts` 直接加余额字段（会改变既有账号治理响应契约与测试，且与“新增运维积分列表”提案不一致；由管理页合并两个白名单列表）；动态 `/api/admin/credits/{user_id}`（精确 `OPS_REQUESTS` 无法登记，会落到会话面）；调整原因可选（提案要求必填，且便于人工收款套餐追溯）；余额接口返回额外昵称/用户名（只返回需求要求的最小字段，减少泄露面）。

### D7 前端展示、错误映射与管理页

- **余额展示组件**（`components/credits-balance.tsx`，挂到 `app/workspace/page.tsx` 的 `ResumeEditor` `headerActions` 中 `LogoutButton`/`ChangePasswordButton` 附近，保持窄屏可换行/紧凑不横向溢出）：
  - 状态：初始加载（轻量占位/skeleton，不遮挡编辑）；成功普通账号显示 `N 积分`（负值也显示真实负数，如 `-2 积分`）；演示账号显示“免扣”徽标（不显示数字）；读取失败保留上一次成功值（若有）并显示轻量内联“积分读取失败”+“重试”按钮，不阻断编辑、不弹窗；请求用递增序号丢弃过期响应；手动刷新按钮（`aria-label="刷新积分"`）在加载中禁用并显示加载态。
  - 刷新触发：组件挂载；`window` 的 `focus` 与 `visibilitychange`（变为 visible）；监听 `CREDITS_CHANGED_EVENT`（`lib/credits-events.ts` 的 `notifyCreditsChanged`）；点击刷新。`api-client` 在可计费 AI 方法成功返回后、以及收到 402 `INSUFFICIENT_CREDITS` 时调用通知；后台建议任务在 `use-resume-import.ts` 轮询到终态（`succeeded`/`failed`）后调用通知；另 `runExtract` 成功后的扣费由 `api-client` 通知。不轮询余额；仅使用业务面 `getCreditBalance()`（401 走既有会话失效，402 不可能在该接口出现，不触发管理令牌事件）。
- **错误映射**（`app/workspace/ai-errors.ts`）：
  - 新增导出 `INSUFFICIENT_CREDITS_MESSAGE = "积分不足，请联系管理员调整后再试"`（与后端 message 一致）。
  - `LLM_FAILURE_MESSAGES` 增加 `insufficient_credits: INSUFFICIENT_CREDITS_MESSAGE`；`fixedLlmReasonMessage` 自动覆盖。
  - `fixedLlmError`: 在 422/503/502 判断前增加 `if (error.status === 402 && error.code === "INSUFFICIENT_CREDITS") return INSUFFICIENT_CREDITS_MESSAGE;`；`aiErrorMessage` 因此让选点、缺口追问/回答、经历整理、导入抽取等现有使用 `aiErrorMessage` 的面板统一显示该固定提示。`suggestionTaskErrorMessage`：`APIError` 为 402 `INSUFFICIENT_CREDITS` 时返回该固定提示；保留 404/`SUGGESTION_TASK_NOT_FOUND` 的中断文案与其他失败文案。
  - `use-resume-import.ts`：`startSuggestionTask` 的创建 catch 改为 `setSuggestionError(suggestionTaskErrorMessage(err))`（402 显示积分不足，其余保持原 `SUGGESTION_FAILED_MESSAGE`）；终态 `failed` 用 `fixedLlmReasonMessage(result.reason)`，`insufficient_credits` 显示同一固定提示；各分支不清空当前输入/对话/提取结果，不跳登录页（402 不在 `api-client.notifyAuthFailure` 的 401/503 分支），不崩溃。
  - 检查所有 AI 面板（`jd-match-panel`、`gap-fill-panel`、`import-panel`、`resume-import-panel`、`draft-review-panel` 等）的错误展示路径，确保没有绕过 `aiErrorMessage`/固定映射把 402 的原始 message 或其它文本外泄；保留既有 422/502/503 文案与 404 任务过期语义。
- **管理页 `/admin/accounts`**（扩展 `components/admin-accounts-view.tsx`，不新增页面/路由）：
  - 加载：`Promise.all([listAdminAccounts(), listAdminAccountEvents(50), listAdminCredits()])` 并统一 loading/error/递增序号；任一失败按既有规则清空列表与事件（同时清空积分数据）显示错误+重试；401/503 触发既有管理令牌事件并清理所有对话框（含调整/流水）与输入。
  - 展示：每行在既有信息旁显示普通账号 `N 积分` 或演示账号“免扣”徽标；账号数据与积分列表按 `user_id` 合并；若积分列表缺少某账号（并发新增/删除）按未知显示占位并刷新后消失。保留既有状态徽标、活跃会话数、停用信息、治理事件区。
  - 操作：非演示账号行增加“调整积分”按钮打开 `Dialog`：整数变动输入（文本输入 + `inputMode="numeric"` 或等效，客户端校验 `^[+-]?\d+$`、非零、`|delta| <= 1_000_000`；负号/正号可选）、原因必填（去空白非空 ≤200 字）、提交中禁用输入与确认按钮、内联显示客户端/服务端 `APIError.message`（含 422 调减超余额、409）；成功后关闭对话框、显示“已调整 username 积分，当前余额 N”提示并重新加载积分列表与（若打开）流水；演示账号无“调整积分”入口（按钮不渲染，显示“演示账号免扣，不可调整积分”说明），后端 409 仍保留。行增加“流水”按钮打开流水查看 `Dialog`：调用 `listAdminCreditTransactions(user_id, 100)`，展示 loading / error+重试 / 空说明 / 列表（时间、动作中文标签、delta 带正负号、balance_after、reason、用途/模型/token 数可读展示、usage_event_id）；关闭按钮不阻塞；演示账号可显示空流水或禁用查看（无钱包），不伪造数据。既有停用/解封/撤销/删除确认、`pending` 禁用、`changed=false` 提示、键盘可达与移动端布局保持不变；调整与既有动作互斥（任一提交中禁用相关按钮防重复提交）。令牌变更/跨标签 `storage` 重载时清理调整与流水对话框状态。
  - 被放弃的选项：新增独立 `/admin/credits` 页面（违反不新增路由/页面约束）；修改 `AdminAccount` 类型把余额塞进账号接口（改变既有接口）；用 `window.prompt` 收集调整信息（无法校验/内联错误/可访问性差）；用浮点 `<input type="number">` 直接提交（易出现小数/本地化解析问题，使用文本严格解析整数）。

### D8 测试、fixtures 与验证设计

- **迁移与隔离测试同步**：
  - `test_db_migrations.py`：`_ALL_TABLES`/`_EXPECTED_TABLES` 加 `credit_wallets`、`credit_transactions`（共 11 张：10 业务 + `schema_migrations`）；迁移名称列表加 `(3, "credits_billing")`；版本断言由 2 改 3：`apply_migrations() == 3`（含幂等用例、advisory lock 返回 `{"version": 3}`、v1 升级恢复完整 `MIGRATIONS` 后与失败注入前基线）、版本列表 `[1, 2, 3]`（v1→当前升级、字符串检查与相关启动/隔离断言）、CLI 输出 `schema version: 3` 且 `schema_migrations` 计数 3；失败注入 `test_failed_migration_rolls_back_new_tables_and_versions` 的 broken 迁移版本由 3 改为 4（先 `apply_migrations()==3`，失败后版本保持 `[1, 2, 3]`、临时表不存在）；`test_failed_account_governance_migration_rolls_back_cleanly` 的 v1-only/失败 v2 断言保持 1。新增：v1→v3/v2→v3 原地升级（先按版本 1/2 DDL 建库并插入账号、治理事件、业务 JSON、用量行，再 `apply_migrations()` 到 3；断言存量不变、新表为空、重复迁移幂等）；v3 语句失败整次回滚（临时注入失败语句/约束冲突，断言无新表/无新版本/版本仍为 2）；新表约束/索引（零 delta 拒绝、重复 `usage_event_id` 唯一拒绝、动作白名单）。
  - `conftest.py`：`_BUSINESS_TABLES` 加两表（逐测试 `TRUNCATE`）；`_CONFIG_FIELDS`/`_ENV_VARS` 加 `FLUXCV_SIGNUP_CREDITS`（恢复默认 100）；新增可复用的账号/钱包测试辅助（如需）。
  - `db_helpers.py`：`BUSINESS_TABLES` 加两表；新增钱包/积分流水查询辅助（`wallet_rows`/`credit_transaction_rows`）与预开钱包辅助（供既有 digest 用例在快照前完成首次开立/`signup`）供断言。
  - `test_db_isolation.py`：`_insert_one_row_in_every_business_table` 增加 `credit_wallets` 与 `credit_transactions` 种子（如普通账号余额 100、`action='signup', delta=100, balance_after=100`，满足 `delta <> 0` 与动作白名单），`test_every_business_table_is_writable_with_one_row` 断言 10 张业务表各 1 行，`versions == [1, 2, 3]`；`test_database_startup.py` 启动子进程输出断言由 `"2 1 1"` 改为 `"3 1 1"`、迁移版本列表 `[1, 2, 3]`；`test_backup_db_scripts.py`：`SNAPSHOT_TABLES` 加两表（共 11 张含 `schema_migrations`），`_seed_sample_database_rows` 增加钱包/积分流水种子（满足 `delta <> 0`/动作白名单），`expected_counts["schema_migrations"] = 3`，恢复后逐表比对含新表；具备 PostgreSQL 18 客户端工具环境时执行真实 `pg_dump`/`pg_restore` 往返。
- **配置与测试适配**：
  - 配置测试（`test_config_loading.py` 或新增测试）：`FLUXCV_SIGNUP_CREDITS` 默认 100、过程环境优先、启动子进程拒绝负数/非整数/超 1,000,000 文本、热更新合法值生效且非法值（负数/非整数/超上限）警告并保留旧值、删除后恢复默认 100；`_CLEAN_KEYS` 加该键避免进程环境干扰。
  - `test_resume_import_suggestion_tasks.py`：既有 `TestSuggestionTaskManager` 9 处 `SuggestionTaskManager(runner=...).create("u1", ...)` 无账号行，统一通过新增 `ensure_can_call=lambda user_id: None` 注入保留纯内存单测；新增注入 checker 抛 `InsufficientCredits` 的用例，断言 `create` 抛错且不写 `_records`/`_handles`、不调用 runner/LLM；HTTP 路由测试用真实数据库验证余额不足 402 不建任务、执行中不足 `failed`+`reason=insufficient_credits`。
  - `test_experience_structure.py:152-171` 服务直调用例随签名改为 `ExperienceService.structure_experience("原始经历", user_id=...)` 并断言 `user_id` 透传（该用例已打桩 `experience_service.llm_gateway.structured`，不需账号行）；`test_llm_call_sites.py:36-45` 及其他直接调用 `structure_experience` 且走真实网关的用例先创建测试账号并传其 `user_id`（或改为经 HTTP 路由/打桩），`test_gap_fill_call_llm_uses_gap_fill_purpose` 保持无 `user_id` 的纯用量路径并另补带账号 `user_id` 的扣费用例。
  - 计费准入与既有 `business_digest` 断言：真实网关路径的既有用例中，`test_gap_fill.py:771-777`（无 Key 503）、`:780-793`（上游失败 502）、`:808-826`（GatewayError 502）与 `test_resume_import_suggestion_tasks.py:437-464`/`:645-683`（后台任务创建/真实网关调用）会在首次准入或 `manager.create` 时开立钱包并写 `signup`，成功真实网关调用另写 `usage` 流水并扣余额，直接打破原先“业务表完全不变”摘要。处理：失败类用例在 `before` 快照前先用 `db_helpers` 预开钱包（或调用 `GET /api/credits/balance`），再断言失败调用后业务摘要不变、积分表无新增（无 `usage` 流水、余额不变）；成功真实网关用例预开钱包后将摘要排除 `llm_usage_events`/`credit_wallets`/`credit_transactions`，并单独断言用量行、`usage` 流水、扣费与余额；其余在网关/服务层整体打桩（`llm_gateway.structured`、`selection_service.call_llm`、`gap_service.call_llm`/`FakeGapLLM`）的既有 `business_digest` 用例不经过准入，行为不变。首次 `signup` 属 AC2“首次需要”的预期写入，不算失败扣费。
- **积分服务与并发/失败注入测试**（新增，如 `test_credits_service.py`）：
  - 钱包：首次余额读取默认 100 + 恰一条 `signup`；重复读取不变；`FLUXCV_SIGNUP_CREDITS=0` 余额 0 无流水；并发首次访问只一条 `signup`；已有普通账号适用；演示账号无钱包/exempt；`delete_account` 清理钱包/流水并保留事件、旧 `DELETE /api/profile` 不动积分。
  - 计费：普通账号成功调用按上游 total/无 usage 估算/`total_tokens` 优先值扣 `max(1, ceil/1000)` 并恰一条 `usage` 流水且 `usage_event_id` 指向用量行、purpose/model/total 一致；重试成功只扣一次；失败/取消不扣、不写 `usage` 流水（首次准入可能已开钱包并写 `signup`；用量-only 仍记录）；演示账号成功不扣不建钱包；`connection_test` 不扣；余额可负且后续准入 402；账户缺失行为。
  - 原子性与并发：注入用量插入/余额更新/流水插入任一步失败，断言余额与流水（及该事务用量行）保持调用前状态且业务结果正常返回；并发多线程成功扣费后余额 = 初始 - 各次之和、流水条数与总额一致、`usage_event_id` 唯一、`balance_after` 链一致；并发准入不重复发放。
  - 运维服务：列表字段白名单/排序/内容（普通余额、演示 `null`+`exempt`）、首次列表开立钱包；流水排序/limit/user_id 过滤/非法 user_id 422；调整正负、首次开立+调整、reason 必填/长度、delta 零/边界/超 1e6、未知 404、演示 409、负余额调减 422 且余额流水不变。
- **网关、调用点与 HTTP 测试**（新增/更新 `test_llm_gateway.py`、`test_llm_usage.py`、`test_llm_call_sites.py`、各业务模块测试）：
  - 网关：带 `user_id` 的可计费用途成功扣费；余额 < 1 时不调用上游（桩客户端调用计数 0）返回 `InsufficientCredits`；`not_configured`/`timeout`/`upstream_error`/`invalid_output`/取消不扣；重试只扣一次；`check_connection`/`connection_test` 不扣；不带 `user_id` 的既有网关单测保持只写用量（如 `test_llm_gateway` 既有打桩测试无需都建钱包）；`text_sync` 行为；用量写入失败/计费写失败仍返回业务结果且不泄露密钥。
  - 调用点：5 个用途通过业务路径传当前 `user_id` 并扣费（可捕获网关参数或真实 DB 断言）；`POST /api/experience/structure` 需登录会话、按会话身份计费、无 user_id 字段；`suggestion_tasks` 创建前余额不足 402 且无任务/无上游调用，执行时不足 `failed`+`reason=insufficient_credits`，正常成功扣费；`resume_selection` 3 次调用各自扣费与中途 402 语义；各业务入口 402 原样返回而非 502/503；既有失败/成功响应结构不变。
  - HTTP：余额接口本人数据、普通/演示、停用/删除旧会话 401、仅管理员令牌 401；三个运维接口 401/503/仅会话 401/畸形 JSON 无令牌先 401、字段白名单不含凭据、分页/过滤/调整错误码与原子性；`OPS_REQUESTS` 集合含新 3 条且既有路由扫描/门禁测试同步；账号治理删除测试覆盖新增两表与回滚；前端/后端敏感信息扫描（提示词、回答、密钥、连接串不进入积分流水、响应、日志、测试输出）。
- **前端验证**：`cd frontend && npm run lint`（0 错 0 警告）、`npx tsc --noEmit`、`npm run build`（静态导出 7 路由不新增；构建前停止 `next dev`）；类型/API/错误映射单元测试如既有 `api-error.test.ts` 模式可补；真实浏览器走查工作区余额展示/刷新/加载失败重试/演示免扣、5 类 AI 面板 402 固定提示且保留输入不跳登录、建议任务 402 与 `insufficient_credits`、管理页余额/调整（校验、提交中禁用、成功刷新、错误内联、演示无入口）/流水查看、既有治理动作与令牌 401/503/跨标签、390px 无横向溢出。
- **真实 PostgreSQL 与单 worker QA**：本地 PostgreSQL 18 上从版本 2 库升级到版本 3（含存量账号与业务数据），启动单 worker 后端与构建后的前端，用真实 HTTP/浏览器覆盖计费、余额不足 402、后台任务、运维调整/流水/删除、演示账号免扣；API 与浏览器证据如实记入 `verification.md`，未经执行的项目不伪造。

## Compatibility

- **数据库**：版本 3 纯增量（仅新建两表与索引），版本 1/2 DDL、既有表字段/约束/存量数据与 JSONB 文档语义不变；旧应用在版本 3 库上可读写既有表（新表未使用）但失去计费语义（见 Rollback）。迁移 runner 的 advisory lock、单事务、`schema_migrations` 与错误脱敏不变；`psycopg` 仍只在 `connection.py` 导入。备份脚本无需改逻辑，自动包含新表；测试快照计数同步到 11 张表/3 个迁移。
- **API 与鉴权**：既有认证/会话/JWT/账号治理/点库/快照/导出/LLM 用量接口路径、成功响应结构与既有错误码不变；仅按要求新增 4 个端点、在 AI 调用余额不足时新增 402 `INSUFFICIENT_CREDITS`、经历整理改按会话用户计费、建议任务新增 `reason=insufficient_credits`；`GET /api/admin/accounts` 等既有运维响应不变。`PUBLIC_REQUESTS`、`PUBLIC_GET_PATTERNS`、既有 `OPS_REQUESTS` 条目与 401/503 语义不变，新增 3 条精确运维路径；管理令牌与会话面不混用。
- **LLM 与用量**：网关用途表（7 个用途）及超时/重试/温度/环境变量覆盖/非法配置拒绝不变；`connection_test` 不计费；`llm_usage_events` 字段、估算标记、费用估算、`summarize` 与“用量写入失败不影响业务结果”不变（仅成功计费调用与用量/流水同事务，写入失败也不影响业务结果）；`point_tagging` 无调用方、不接入本次计费也不新增调用；密钥/提示词/回答不出现在响应、日志、用量或积分流水。
- **配置**：新增可选 `FLUXCV_SIGNUP_CREDITS` 默认 100、整数范围 0..1,000,000（与 `integer` 列和调整上限兼容），未配置时行为确定；非法启动值（负数、非整数、超上限、非法文本）拒绝，非法运行时 `.env` 改动警告并保留旧值（显式数值分支，与 `FLUXCV_PROVIDER` 热更新风格一致）；既有配置变量、过程环境优先与热更新语义不变；示例文件只写占位/默认说明，不输出真实密钥。
- **前端**：不新增页面/路由与静态导出路由数；既有路径、`?tab=`、localStorage 键名与导航不变；新增余额组件与管理页扩展使用现有 Geist 令牌与组件，既有 401/503 事件分流（业务 401→登录失效，运维 401/503→管理令牌事件）不变，402 不触发任何门事件；`/admin/accounts` 既有动作与跨标签行为保持。
- **账号/数据边界**：演示账号免扣/不可删除保持，新增不可调整（409）；普通账号首次需用时惰性发放，后续调整/套餐人工发放；旧 `DELETE /api/profile/{user_id}` 与 `Database.delete_user` 行为不变；运维删除账号清理范围由 4 表扩为 4 表 + 2 积分表（同一事务），治理事件保留。

## Regression Scope

- 既有后端全量 pytest（认证 API/账号存储/令牌/会话门与两层门/演示账号/管理令牌路由扫描与无凭据 401 扫描/数据库迁移/隔离/启动/PostgreSQL 存储与 `Database.delete_user`/备份恢复脚本/LLM 网关与各用途失败分类/用量记录/选点/缺口/经历整理/导入/建议任务/点库/快照/导出）。
- 重点回归：`test_admin_auth.py` 与 `test_session_gate.py`（新增 3 条运维路径与 1 条会话路径的 401/503/门隔离/畸形 JSON 顺序）、`test_demo_account.py`（免扣不改账号治理）、`test_account_governance.py`（删除事务新增两表/回滚）、`test_config_loading.py`（`FLUXCV_SIGNUP_CREDITS` 校验与热更新）、`test_llm_gateway.py`/`test_llm_usage.py`（打桩客户端与用量失败不抛错契约）、`test_llm_call_sites.py`/`test_experience_structure.py`/`test_gap_fill.py`/`test_resume_import_suggestion_tasks.py`（5 个用途传用户/计费、`structure_experience` 签名与透传、`SuggestionTaskManager` 可注入准入、创建 402 与失败原因、既有 `business_digest` 适配）、`test_db_migrations.py`/`test_db_isolation.py`/`test_database_startup.py`/`test_backup_db_scripts.py`（11 张表/版本 3/计数/种子/失败注入版本 4）。
- 既有前端页面（`/`、`/login`、`/register`、`/workspace`、`/resumes`、`/admin/accounts`）lint/tsc/build 与浏览器 smoke：工作区核心入口在无 Key/余额不足时仍可用且 402 提示保留输入；登录/注册/修改密码/登出、管理页既有停用/解封/撤销/删除与令牌门行为不变；390px 无横向溢出；静态导出路由数不变。
- 真实 PostgreSQL 18 v2→v3 升级后既有注册/登录/点库/简历读写/账号治理/旧 `DELETE /api/profile` 正常；新积分与后台任务、运维调整在单 worker 真实服务上可复核。

## Rollback

- **数据库/生产数据**：迁移前按发布流程执行 `tools/backup-db.sh` 生成带校验备份；`restore-db.sh` 恢复要求在停服窗口对空库执行、校验和匹配、单事务原子（已由 `test_backup_db_scripts.py` 契约测试与本机 PG18 真实往返验证；生产主机演练仍属发布前检查项，不在本变更伪造通过）。迁移 v3 失败由 `apply_migrations` 单事务整体回滚，版本保持 2、无新表/无半写数据，服务启动失败但数据不变；修复后重启自动重试。若必须回到版本 2 schema，停服并用迁移前备份恢复（会丢失备份后新增的账号/简历/积分数据，需事先评估）。
- **应用代码回退**：本变更按检查点分组本地提交，可整体或按组 revert；新增 3 个运维路径与路由、`OPS_REQUESTS` 登记、前端余额组件/管理页扩展属同一变更组。**风险**：保留版本 3 schema 但部署旧应用代码时，旧代码不认识积分表，也没有 402/扣费逻辑，AI 调用将不再检查余额与扣费（计费失效），且旧版 `delete_account` 不会清理积分两表（可能留下孤儿钱包/流水）；因此存在计费要求时优先正向修复并保持新代码运行，只有确认可接受该后果或同时停止对外服务时才回退应用；若需恢复严格计费且可接受数据丢失，则停服恢复迁移前备份并部署旧代码。回退前发布检查清单加入“确认是否存在积分消费/人工调整记录与停用/删除账号处置”。
- **前端回退**：`frontend` 静态产物可回退到上一构建；后端新增接口保持向后兼容，旧前端不调用新接口不报错（后端仍会扣费并可能返回 402，旧前端 `aiErrorMessage` 会把 402 走 `formatAPIErrorMessage` 显示后端 message，不崩溃、不触发门事件）；新前端搭配旧后端时余额接口 401/404 会显示读取失败重试提示，管理页积分加载失败显示错误，不影响既有功能。
- **配置回退**：移除 `FLUXCV_SIGNUP_CREDITS` 回到默认 100；已开立钱包与流水不受配置变更影响，不会追发。

## Checkpoints

变更已按用户授权推进，以下检查点在每个点完成后把小结写入 `.viberigor/state/workflow-state.md` 并保留本地提交作为恢复点，不等待额外确认（除非出现需用户裁决的偏差；推送/PR/合并/发布仍仅在用户当次明确同意后执行）：

1. **CP1（迁移 v3、积分服务与存储基线）**：迁移版本 3 DDL/索引、`services/credits.py`（校验、钱包开立、余额、准入、扣费事务、运维列表/流水/调整、视图）、`models/credits.py`、异常、`config.py` 新配置与热更新校验、`accounts.py` 删除两表、测试夹具与迁移/隔离/启动/备份硬编码同步；验证：新增积分服务/事务/并发/失败注入测试、迁移/隔离/启动/备份单元测试通过（真实备份往返留到 CP4）。恢复点本地提交。
2. **CP2（网关计费、业务调用点与接口）**：`llm_usage` 行构建/事务插入辅助、`llm_gateway` 准入/扣费/用户上下文、5 个调用点与 `experience` 路由身份、`suggestion_tasks` 创建检查/`insufficient_credits`、包装层 402 透传、会话余额路由与 3 个运维路由、`OPS_REQUESTS`、错误映射；验证：网关/调用点/HTTP/门禁/演示账号/账号治理相关测试通过，随后全量后端 pytest 通过（全量耗时较长，按现有命令真实执行并记录）。恢复点本地提交。
3. **CP3（前端工作区与管理页）**：类型/API/credits 事件、余额组件与工作区头部刷新/错误态、错误映射与建议任务提示、管理页余额/调整/流水/既有动作保持；验证：`npm run lint`、`npx tsc --noEmit`、`npm run build` 通过。恢复点本地提交。
4. **CP4（验证、规格与交付前）**：阶段 5 规格一致性、全量回归、真实 PostgreSQL 18 v2→v3 单 worker API QA、真实浏览器 QA、安全/凭证扫描、独立只读代码审查并修复；阶段 6 同步正式规格（新建 `credits-billing`，修改 9 个能力）与 `backend/API.md`/`README.md`/架构/术语/环境变量示例/规则；验证：`verification.md` 证据齐全、提交信息检查与 `git diff --check` 通过。恢复点本地提交。

## Risks / Trade-offs

- **计费与用量原子合并事务的失败代价**：成功 LLM 调用后写用量/扣费事务失败会整体回滚且业务结果仍返回，导致该次成功调用未扣费也未留用量（免费调用窗口）。缓解：使用同一 PostgreSQL 事务/行锁，异常只记类型日志；认证本身依赖同库，数据库不可用时请求早已在鉴权失败；测试注入每一步失败验证无部分状态；此取舍保留“用量写入失败不影响业务结果”并满足 AC5，列入残余风险供评审确认。
- **并发不预扣导致短暂超额**：两个并发请求都看到余额 1 可同时成功，余额变负；后续调用被 402 阻止直到调增 ≥1。符合提案“不设预扣、余额可负”；单 worker 小规模并发有限；若未来需要严格不透支，应另立变更做预扣/结算。
- **首次访问并发/重复发放**：账户行 `FOR UPDATE` + `ON CONFLICT DO NOTHING` + `signup` 与钱包同事务，避免重复发放和唯一冲突；测试并发首次读取。
- **运维列表 GET 触发钱包开立**：`GET /api/admin/credits` 是幂等初始化读，首次会为普通账号写 `signup`；已在 D2/D6 明示。若需要只读不写列表需另议（当前提案明确“运维查询”属首次需要）。
- **演示账号保护与存量数据**：演示账号不开钱包；即使异常存在钱包也不计费不调整（409）；迁移不批量发积分，旧普通账号首次才发，避免把配置变更追发到历史账号。
- **402 透传遗漏**：包装层统一 `except FluxCVException: raise` 放在兜底 `except Exception` 前，后台任务显式捕获 `InsufficientCredits`；HTTP 测试覆盖选点/缺口/经历整理/导入与建议任务创建/执行 402，防止被吞成 502/503 或 `upstream_error`。
- **门禁与路由漂移**：3 条运维路径精确登记 `OPS_REQUESTS` 且路由器同组挂 `_admin`；无凭据 401 扫描、畸形 JSON 先 401、仅会话访问 401、仅管理员令牌访问业务余额 401；会话余额不接受客户端 user_id。
- **敏感数据泄露**：积分流水仅存 purpose/model/token 数/usage 事件 id/运维原因，无提示词/回答/密钥；视图函数白名单排除密码哈希/会话/令牌；日志只记异常类型与既有安全用户标识；测试/QA 验证响应、流水、日志、前端构建不含密钥/连接串/提示词。运维调整原因由管理员输入，限长 200 字，不写日志。
- **积分/金额校验**：`delta` 严格整数（拒绝浮点/布尔/字符串）、非零、绝对值 ≤1e6；调减不可致负；`FLUXCV_SIGNUP_CREDITS` 限定 0..1e6；数据库 `CHECK` 与部分唯一索引兜底；初始/调整上限远低于 int32 上限，单次扣费 cost 由服务端从 token 计算，客户端不能传金额。
- **测试与存储硬编码失败**：提前同步 `conftest`/`db_helpers`/迁移/隔离/启动/备份表清单、版本、计数、种子与失败注入版本（4）；真实 PG18 备份恢复与 QA 在具备环境执行并如实记录，未执行项不伪造。
- **前端窄屏与错误态回归**：余额组件在 390px 可换行/截断不溢出；余额读取失败保留编辑、提供重试；402 固定提示不触发会话失效/管理令牌事件且保留输入；管理页加载失败清空旧列表与所有对话框、401/503 清理状态、演示无调整入口；构建前停止 `next dev` 避免 `frontend/dist` 冲突。
- **回退后计费失效**：保留 v3 schema 回退旧应用会绕过计费且旧删除逻辑不清理积分表；Rollback 明示优先正向修复或停服恢复备份，并在发布前检查清单确认积分记录与处置。

## Open Questions

- 无阻塞开放问题。以下为已作默认决定、不影响任务清单的事项：
  - 演示账号余额接口 `balance` 使用 `null` + `exempt=true`（不返回伪造整数 0）；前端按 `exempt` 显示“免扣”。若后续需要统一整数字段可另立规格，当前与“不开钱包”一致。
  - `GET /api/admin/credits` 对普通账号首次开立钱包并发放初始积分（提案将运维查询列为首次需要）；后续若需要纯只读列表，应在独立变更中重新定义并回填/迁移策略。
  - `FLUXCV_SIGNUP_CREDITS` 范围定为 0..1,000,000，热更新非法值忽略保留旧值而非使运行中服务崩溃；启动时非法值仍拒绝，与既有 `.env` 热更新风格一致。
  - `text_sync` 增加可选 `user_id` 并复用同一准入/扣费实现以保持网关入口对称，当前无业务同步计费调用方；若后续新增须在规格中列明用途。
  - `point_tagging` 保持用途表预留、无调用方、不纳入 `BILLABLE_PURPOSES` 与本次规格变更；启用它需独立变更并显式加入计费集合。
