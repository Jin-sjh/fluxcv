# Design

## Context

变更 C 在既有用户名 + 密码认证体系（`user-auth`）与两层门（`api-access-control`）之上补账号治理层。现状事实（阶段 1/2 已只读核实）：

- `accounts` 表只有认证字段（`username_lower` 主键、`username`、`user_id` 唯一、`password_hash`、`password_version`、`active_sessions`、`is_demo`、`created_at`），没有状态、停用时间/原因或审计记录。
- `services/accounts.py` 的 `_COLUMNS` / `_row_to_account` 是账号读写唯一出口；`ensure_demo_account` 已在 `SELECT ... FOR UPDATE` 下同步 `is_demo` 与密码哈希，不触碰其他字段。
- `services/tokens.py` 的 `verify_token` 依次校验签名/过期、`ver == password_version`、`sid in active_sessions`，没有账号状态检查。
- `routes/auth.py` 的登录对不存在/密码错误/未启用的演示账号统一 401 `INVALID_CREDENTIALS` 并调用 `login_limiter.record_failure`；成功登录重置计数。
- `security.py` 的 `AuthGate` 在路由和请求体解析前按 `(method, path)` 精确集合分流：`PUBLIC_REQUESTS`、`OPS_REQUESTS`、其余走会话面。`OPS_REQUESTS` 目前 5 条，`GET /api/profiles` 在运维面且响应保持 `{"users": [{"user_id": ...}]}`。
- `app/db/connection.py` 的 `get_connection()` 用 `with connection.transaction()` 包住整个 `with` 块，正常退出提交、异常回滚；这是实现单事务治理动作的唯一连接入口。
- `db/migrations.py` 的 `apply_migrations` 在 `pg_advisory_xact_lock` 下按版本顺序执行全部语句并写 `schema_migrations`，整次调用在一个事务内；版本 1 已发布，只能追加版本 2。
- `Database.delete_user` 及 `DELETE /api/profile/{user_id}` 的既有行为是三项独立容错删除、只删档案/点库/简历快照、不删账号与点库备份，必须原样保留；治理删除另走独立事务函数。
- 前端 `frontend/src/app/layout.tsx` 全局挂载 `AdminTokenGate`（监听 `fluxcv:admin-token-required` / `fluxcv:admin-token-unconfigured`，并在同标签保存/清除令牌时派发 `fluxcv:admin-token-changed`；其跨标签 `storage` 监听只更新清除按钮状态，不派发变更事件），`api-client` 已按 `admin` / `business` / `auth` 三类面分流凭据与 401/503 事件；`/admin/accounts` 用 `admin` 面并监听令牌变更事件重载即可复用 401/503 行为，另需自行监听 `storage`（键 `fluxcv_admin_token`）处理跨标签变化。
- 前端为 Next 16 静态导出（`output: 'export'`，产物 `frontend/dist` 已忽略）；Geist 设计系统使用 `ink/body/hairline/canvas` 等令牌，390px 视口不得横向溢出。

引用归档 `knowledge.md` 的经验并落到本方案：

- `postgres-storage`：迁移版本只能追加、测试清库表列表（`conftest._BUSINESS_TABLES`、`db_helpers.BUSINESS_TABLES`、`test_db_migrations._ALL_TABLES/_EXPECTED_TABLES`）、迁移硬编码断言（`schema version: 1`、`versions == [1]`、失败注入用迁移版本 2、`test_db_isolation` 种子行与 `test_database_startup` 启动输出 `"1 1 1"`）、备份恢复表列表与快照计数（`test_backup_db_scripts.SNAPSHOT_TABLES` 含 `schema_migrations` 在 v2 后为 2 行、种子需含 `account_events` 与停用列）都要随新表/新列同步；迁移失败在单事务回滚；不伪造未验证项，真实 PG 往返需在具备 PG 工具的环境执行。
- `user-auth` / `api-access-control`：鉴权必须保持先于路由与请求体解析（网关按精确路径匹配，新接口必须登记 `OPS_REQUESTS` 且挂 `require_admin_token` 依赖）；两层门隔离（管理令牌不能访问业务接口、仅登录会话不能访问运维面）；不泄露凭据；Windows 下用真实浏览器走查时避免 `next dev` 与 `next build` 互相覆盖 `frontend/dist`。
- `geist-design-system`：Tailwind 透明度修饰符只对 hex 令牌可靠；管理页在窄屏用可换行布局避免横向溢出。

## Goals / Non-Goals

**Goals:**

- 迁移版本 2 以纯增量 DDL 为 `accounts` 增加状态/停用信息并新建 `account_events`，版本 1 数据库原地升级、重复执行幂等、失败整次回滚。
- 在单个数据库事务内完成停用、解封、撤销全部会话、删除账号四种治理动作，保证并发下的幂等与原子性，并写治理事件留痕。
- 让停用/删除账号的登录与既有 JWT 立即拒绝，同时保持既有认证接口、错误码、限流、用户名唯一性与 JWT 契约不变。
- 新增 6 个仅管理令牌可访问的运维面接口，登记 `OPS_REQUESTS`，不改变既有 5 个运维面接口与 `GET /api/profiles`。
- 提供 `/admin/accounts` 页面完成列表、状态标识、四类操作（停用可填原因、解封、撤销会话、删除二次确认、演示账号禁删）、治理事件查看与完整加载/空/错误/提交中/刷新状态，复用 `AdminTokenGate`。
- 全量后端回归、真实 PostgreSQL v1→v2 升级、单 worker 真实服务 API QA、真实浏览器 QA 与前端 lint/tsc/build 均有可复核证据。

**Non-Goals:**

- 不做普通用户自助注销、邮箱/短信找回密码、多管理员角色/管理员账号体系。
- 不查询或修改用户档案/点库/简历内容，不做治理列表搜索/分页、最后登录时间、重开注册开关。
- 不清理未按 `user_id` 关联的 `chat_sessions` 与上传 Logo 文件（保持现状）。
- 不新增环境变量、第三方依赖或外部服务；生产仍为单 worker。
- 不修改 `DELETE /api/profile/{user_id}`、`Database.delete_user`、`GET /api/profiles` 的既有行为。

## Impact Analysis

- **Direct changes**:
  - `backend/app/db/migrations.py`：追加迁移版本 2（`account_governance`）。
  - `backend/app/services/accounts.py`：扩展 `_COLUMNS` / `_row_to_account` 读取状态字段；新增账号视图、治理事件查询、四个事务动作与输入校验；`ensure_demo_account` 保持不改状态。
  - `backend/app/services/tokens.py`：`verify_token` 增加账号状态检查。
  - `backend/app/routes/auth.py`：登录在密码校验后拒绝停用账号并计限流。
  - `backend/app/models/account_admin.py`（新增）：治理动作请求模型 `AdminAccountActionRequest`。
  - `backend/app/routes/admin_accounts.py`（新增）+ `backend/app/routes/__init__.py`：运维面账号治理路由，`/api/admin` 前缀、`_admin` 依赖。
  - `backend/app/security.py`：`OPS_REQUESTS` 增加 6 个精确 `(method, path)`。
  - `backend/app/exceptions.py`：`AccountNotFound`(404 `ACCOUNT_NOT_FOUND`)、`DemoAccountProtected`(409 `DEMO_ACCOUNT_PROTECTED`)；输入校验沿用 422 `VALIDATION_ERROR`。
  - 后端测试：`tests/test_account_governance.py`（新增，服务/API/事务/事件/隔离）、`tests/test_accounts.py`、`test_auth_api.py`、`test_session_gate.py`、`test_demo_account.py`、`test_admin_auth.py`、`test_token_service.py`、`test_db_migrations.py`、`test_db_isolation.py`、`test_database_startup.py`、`test_backup_db_scripts.py`、`conftest.py`、`db_helpers.py`。
  - 前端：新增 `frontend/src/app/admin/accounts/page.tsx` 与 `frontend/src/components/admin-accounts-view.tsx`；`frontend/src/lib/api-client.ts` 增加 6 个治理方法与类型；`frontend/src/types/index.ts` 增加治理类型；`frontend/src/components/model-config-modal.tsx` 增加「账号管理」链接。
  - 文档：`backend/API.md`、`README.md`、`.viberigor/artifacts/project/architecture/architecture.md`、`domain-model.md`、`backend/.env.example`、`deploy/config.env.example` 的运维面说明；正式规格 `account-governance`（新）并同步 `user-auth`、`api-access-control`、`data-storage`。
- **Upstream / downstream and interfaces**:
  - 后端内部调用方：`routes/auth.py`、`services/tokens.py`、`security.AuthGate` 依赖 `accounts` 的返回结构；新增字段为向后兼容的字典键，既有键不变。
  - HTTP 契约：新增 6 个运维面端点与错误码；既有认证 4 个端点、`DELETE /api/profile/{user_id}`、`GET /api/profiles` 与其他 `/api` 路由的路径/方法/响应不变。
  - 前端调用方：`api-client` 新增 `admin` 面方法；`/admin/accounts` 只调这些方法，不进入 `SessionGate`，不触碰 `fluxcv_session` 与业务 401 跳转。
  - 数据库：`accounts` 增加 3 列（带默认值/可空），新表 `account_events` + 索引；备份脚本通过 `pg_dump` 自动包含，新 `SNAPSHOT_TABLES` 测试覆盖。
- **Existing data and state**:
  - 版本 1 存量账号升级后全部 `status='active'`、`disabled_at/disabled_reason=NULL`，原 `password_hash`/`password_version`/`active_sessions`/`is_demo`/`created_at` 不变，可直接登录。
  - 演示账号 `demo`（`user_demo_showcase`）升级后同为 `active`；若后续人工停用，重复启动不会自动解封。
  - 生产部署需在迁移前执行 `tools/backup-db.sh` 留备份；迁移 DDL 纯增量，旧应用可继续读取/写入版本 2 库（旧代码 INSERT 列出既有列，新列走默认值），但旧应用不识别 `status`（回退应用代码会重新放行已停用账号，见「Rollback」）。

## Decisions

### D1 迁移版本 2 的结构（追加，不改版本 1）

在 `MIGRATIONS` 追加 `(2, "account_governance", [...])`：

1. `ALTER TABLE accounts ADD COLUMN status text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'disabled')), ADD COLUMN disabled_at timestamptz, ADD COLUMN disabled_reason text`
2. `CREATE TABLE account_events (id bigserial PRIMARY KEY, user_id text NOT NULL, username text NOT NULL, action text NOT NULL CHECK (action IN ('disable', 'enable', 'revoke_sessions', 'delete')), reason text, created_at timestamptz NOT NULL DEFAULT now())`
3. `CREATE INDEX account_events_created_at_idx ON account_events (created_at, id)`

- `account_events` 不设外键，账号删除后事件保留（AC5/AC7）；同时冗余保存 `username`，删除后仍可追溯。
- 不记录“操作人”字段：当前只有单一管理令牌、无管理员账号体系（非目标），记录操作人只能写死常量或泄露令牌，无意义。
- 迁移失败由现有 `apply_migrations` 单事务整体回滚，错误经现有 `_MIGRATION_FAILED_MESSAGE` 脱敏。
- 被放弃的选项：新建独立 `account_status` 表（多一次连接/迁移复杂度，状态与账号强 1:1）；把停用信息塞进 JSONB（不可查询约束、易与账号字段漂移）；降级脚本（项目迁移体系只向前，回退靠备份/兼容旧应用）。

### D2 账号服务读写模型与事务边界

- `accounts.py` 拆成 `_INSERT_COLUMNS`（既有 8 列，写入时排除带默认值的新列）与 `_COLUMNS`（读取 11 列：`... status, disabled_at, disabled_reason`）；`_row_to_account` 增加 `status`（缺省按 `active`）、`disabled_at`、`disabled_reason`（ISO 时间戳或 `None`）。既有调用方只读原有键，不受影响。
- 新增只读视图函数（不暴露 `password_hash`、`password_version`、`active_sessions` 原始列表）：
  - `_account_view(account)` 返回 `{user_id, username, status, is_demo, created_at, disabled_at, disabled_reason, active_session_count}`，`active_session_count = len(active_sessions)`。
  - `list_accounts()`：`SELECT _COLUMNS FROM accounts ORDER BY created_at DESC, user_id ASC`，逐行转视图。
  - `list_account_events(limit)`：`SELECT id, user_id, username, action, reason, created_at FROM account_events ORDER BY created_at DESC, id DESC LIMIT %s`，`created_at` 转 UTC ISO。
- 四个动作各自在**一个** `with get_connection()` 事务内完成，先 `SELECT _COLUMNS FROM accounts WHERE user_id = %s FOR UPDATE` 锁定目标行（不存在抛 `AccountNotFound`；删除演示账号抛 `DemoAccountProtected`），再做更新/删除与事件插入，异常自然回滚整个事务。更新后用**变更后的行**构造响应视图（`UPDATE ... RETURNING` 的列集同 `_COLUMNS`，或同一事务内重查；无操作分支用锁行转换）：响应中的 `status/disabled_at/disabled_reason/active_session_count` 必须与随后 `GET /api/admin/accounts` 一致，不能返回锁行时的旧状态：
  - `disable_account(user_id, reason=None)`：若已 `disabled` → 无操作（`changed=False`，不写事件、不改 `disabled_at/disabled_reason`、不递增版本，响应返回当前锁行视图）；否则 `UPDATE accounts SET status='disabled', disabled_at=now(), disabled_reason=%s, password_version=password_version+1, active_sessions='[]'::jsonb WHERE user_id=%s RETURNING ...`，随后插入 `action='disable'` 事件，`changed=True`，响应 `account` 取自更新后的行（状态 `disabled`、活跃会话数 0）。
  - `enable_account(user_id, reason=None)`：若已 `active` → 无操作（`changed=False`，不写事件，返回当前锁行视图）；否则 `UPDATE accounts SET status='active', disabled_at=NULL, disabled_reason=NULL WHERE user_id=%s RETURNING ...`（不动密码哈希、`password_version`、`active_sessions`，旧会话保持失效，用户须重新登录），插入 `action='enable'` 事件，`changed=True`，响应取更新后的行。
  - `revoke_account_sessions(user_id, reason=None)`：若 `active_sessions` 为空 → 无操作（`changed=False`，不写事件、不递增版本，返回当前锁行视图；停用动作已清空 `active_sessions`，因此对已停用账号再次撤销通常落在该分支，按 AC7“重复无变化动作不新增重复事件”解释，不写事件）；否则 `UPDATE accounts SET password_version=password_version+1, active_sessions='[]'::jsonb WHERE user_id=%s RETURNING ...`（不动 `password_hash` 与 `status`，对仍残留活跃会话的停用账号同样生效），插入 `action='revoke_sessions'` 事件，`changed=True`，响应取更新后的行。
  - `delete_account(user_id, reason=None)`：`is_demo=true` → `DemoAccountProtected`；否则依次 `DELETE FROM user_profiles / point_libraries / point_library_backups / resume_snapshots WHERE user_id = %s`，`DELETE FROM accounts WHERE user_id = %s`，再 `INSERT INTO account_events (... action='delete' ...)`；返回 `changed=True, account=None`。任何一步失败（含事件插入失败）整个事务回滚，账号、业务数据与事件全部保持原状（AC5）。
- 输入校验（服务层，路由直接透传）：
  - `user_id` 必须匹配 `^[A-Za-z0-9_-]{1,64}$`，否则抛 `FluxCVException(code="VALIDATION_ERROR", status_code=422, details={"field": "user_id"})`；不直接复用 `validate_user_id`（它抛 400 `INVALID_USER_ID`，与提案 422 冲突）。
  - `reason` 可选：非字符串由 Pydantic 拒绝为 422；字符串去首尾空白后为空视为 `None`；超过 200 字符抛 422 `VALIDATION_ERROR`（`details={"field": "reason"}`）；入库为去空白后的文本。
  - `limit` 为整数，默认 50，范围 1–200，越界/非整数由 FastAPI 校验返回 422。
- `ensure_demo_account` 沿用现事务与 `SELECT ... FOR UPDATE` 逻辑，只同步 `is_demo` 和密码哈希，**不触碰** `status/disabled_at/disabled_reason/password_version/active_sessions`；新建演示账号走默认 `active`。
- 被放弃的选项：复用 `Database.delete_user` 并扩展成事务删除（会改变既有 `DELETE /api/profile/{user_id}` 与容错语义，违反“既有行为不变”）；把删除拆成多次 `get_connection()` 调用（无法原子回滚，违反 AC5）；用先查后改无锁（并发 disable/delete 会产生竞态与重复事件）。

### D3 登录与会话拒绝语义

- `tokens.verify_token`：在 `find_account_by_user_id` 命中后，增加 `if account["status"] != "active": raise InvalidSession()`（401 `UNAUTHORIZED`）。删除账号后 `find_account_by_user_id` 返回 `None` 已拒绝；停用账号同时被 `status`、递增后的 `password_version` 与清空的 `active_sessions` 三重拒绝；解封后旧版本号仍不匹配，旧 JWT 仍 401。JWT payload 格式、7 天有效期与签名算法不变。
- `routes/auth.py` 登录：保持既有顺序（先查限流 → 查账号与 `verify_password` → 失败记录限流并抛 401）。“密码正确但账号处于 `disabled`”与“演示账号未启用”并入同一拒绝分支：调用 `login_limiter.record_failure(...)` 后抛 `InvalidCredentials()`，响应与不存在/密码错误完全一致（401 `INVALID_CREDENTIALS`“用户名或密码不正确”），不签发令牌；这样停用账号也计失败次数并触发 429，不暴露账号状态。解封后成功登录重置计数。
- 注册：停用账号仍占用 `username_lower` 唯一键，现有 `create_account` 唯一冲突分支自然返回 409 `USERNAME_TAKEN`；治理删除后行消失，原用户名（任意大小写）可重新注册并获得新的自动 `user_id`。
- 被放弃的选项：返回专门的 `ACCOUNT_DISABLED` 403/401 错误码（泄露账号存在与状态，违反提案“统一提示”）；只在登录处拦截（已签发 7 天 JWT 仍能访问业务接口）；改 JWT payload 加入状态（破坏既有 payload 契约且旧令牌无法即时失效）。

### D4 运维面 API 契约

新增 `backend/app/routes/admin_accounts.py`，在路由包以 `prefix="/api/admin", dependencies=_admin` 挂载；全部精确路径加入 `OPS_REQUESTS`：

| Method | Path | 请求 | 成功响应 |
|---|---|---|---|
| GET | `/api/admin/accounts` | 无 | 200 `{"accounts": AccountView[], "total": int}`，按 `created_at DESC, user_id ASC` |
| GET | `/api/admin/account-events` | `?limit=1..200`（默认 50） | 200 `{"events": AccountEvent[], "count": int}`，按 `created_at DESC, id DESC` |
| POST | `/api/admin/accounts/disable` | `{"user_id": str, "reason"?: str \| null}` | 200 `{"success": true, "changed": bool, "account": AccountView}` |
| POST | `/api/admin/accounts/enable` | 同上 | 200 同上 |
| POST | `/api/admin/accounts/revoke-sessions` | 同上 | 200 同上 |
| POST | `/api/admin/accounts/delete` | 同上 | 200 `{"success": true, "changed": true, "account": null}` |

- `AccountView`：`{user_id, username, status: "active"\|\"disabled", is_demo, created_at, disabled_at, disabled_reason, active_session_count}`；**不含** `password_hash`、`password_version`、`active_sessions` 会话标识或管理令牌。
- `AccountEvent`：`{id, user_id, username, action: "disable"\|\"enable"\|\"revoke_sessions"\|\"delete", reason, created_at}`。
- 错误：账号不存在 404 `ACCOUNT_NOT_FOUND`；删除演示账号 409 `DEMO_ACCOUNT_PROTECTED`（账号与业务数据不变）；非法 `user_id`/原因/limit 422；缺失/错误/仅登录会话访问 401 `UNAUTHORIZED`；未配置管理令牌 503 `ADMIN_TOKEN_NOT_CONFIGURED`。鉴权由 `AuthGate` 在请求体解析前按精确 `(method, path)` 判定，路由再挂 `require_admin_token` 双重保证。
- 422 响应存在两种形状：请求体/查询参数的 Pydantic 校验失败返回 FastAPI 默认 `{"detail": [...]}`，服务层 `user_id` 格式与 `reason` 超长返回 `FluxCVException` 422 `{"status":"error","code":"VALIDATION_ERROR",...}`；沿用既有 auth 路由做法，不新增全局异常处理器，前端 `formatAPIErrorMessage` 已兼容两种形状（AC 只要求 422）。
- 路由模块只做请求接收、调用 `accounts.*` 与响应组装（符合 `backend.md` 分层）；响应没有 Pydantic 输出模型时不慎带出的内部键由 `_account_view` 白名单保证。
- 错误类加入 `exceptions.py`：`AccountNotFound(FluxCVException)` 404 `ACCOUNT_NOT_FOUND`（消息含被查 `user_id`）、`DemoAccountProtected(FluxCVException)` 409 `DEMO_ACCOUNT_PROTECTED`；均设 `log_level="warning"` 或默认 error 视既有惯例（业务拒绝用 warning，避免刷错误日志）。
- 被放弃的选项：动态路径 `POST /api/admin/accounts/{action}`（`AuthGate` 是精确 `(method, path)` 集合，动态路径不能登记进 `OPS_REQUESTS`，会落回会话面）；新建 Pydantic 响应模型（现有路由均返回 dict，新增模型会引入一层重复定义；以白名单视图函数约束字段）。

### D5 前端 `/admin/accounts`

- 类型（`types/index.ts`）：`AdminAccountStatus`、`AdminAccount`、`AdminAccountEvent`、`AdminAccountListResponse`、`AdminAccountEventListResponse`、`AdminAccountActionResponse`。
- API（`api-client.ts`，全部 `face="admin"`，附带 `X-Admin-Token`，401 触发 `fluxcv:admin-token-required`、503 `ADMIN_TOKEN_NOT_CONFIGURED` 触发 `fluxcv:admin-token-unconfigured`，不触发业务会话失效）：
  - `listAdminAccounts()`、`listAdminAccountEvents(limit = 50)`、`disableAdminAccount(userId, reason?)`、`enableAdminAccount(userId, reason?)`、`revokeAdminAccountSessions(userId, reason?)`、`deleteAdminAccount(userId, reason?)`，动作请求体只含非空 `reason`。
- 页面 `app/admin/accounts/page.tsx`（`"use client"`，静态导出友好，不包 `SessionGate`，不跳登录页）挂载 `AdminAccountsView` 组件：
  - 数据层：进入页面与 `ADMIN_TOKEN_CHANGED_EVENT`（同标签保存/清除令牌）时加载账号与最近事件；另监听 `window` 的 `storage` 事件（`key === "fluxcv_admin_token"` 或 `key === null`）重新加载，覆盖另一标签页保存/清除令牌（现有 `AdminTokenGate` 的 `storage` 监听不派发 `ADMIN_TOKEN_CHANGED_EVENT`）。加载用 `Promise.allSettled` 或顺序请求并统一 loading/error，用递增请求序号丢弃过期响应；动作成功后重新加载列表与事件，动作失败把 `APIError.message` 内联展示，不静默失败。
  - 状态：加载中（`role="status"` 文案）；加载失败（错误提示 + 「重试」按钮）；空列表（说明无账号，不显示操作表）；有数据时展示账号数、每个账号的用户名/`user_id`/状态徽标（启用/停用）/演示徽标/创建时间/停用时间与原因/活跃会话数。
  - 操作：每账号行内按钮——停用（打开对话框可填可选原因，确认提交）、解封（可直接提交或确认）、撤销全部会话（确认）、删除（打开二次确认对话框，说明不可恢复与清理范围，确认按钮「确认删除」）；演示账号删除按钮 `disabled` 并显示“演示账号不可删除”说明；任何动作提交中，该行按钮与对话框确认按钮禁用，防止重复提交；成功后内联提示并刷新（若响应 `changed=false` 提示“账号已是目标状态或无活跃会话，未产生变化”），失败在对话框/列表内联显示 `APIError.message`。
  - 治理事件区：展示最近 50 条事件的动作中文标签、用户名、`user_id`、时间、原因；空事件有说明。
  - 导航与可达性：页头返回首页链接；所有操作使用原生 `button`/现有 `Dialog`（已有焦点管理与 Escape 关闭），对话框内 `Enter` 不隐式提交删除，主要操作可纯键盘完成；窄屏（375/390px）卡片纵向堆叠、长 `user_id` 断行，不横向溢出。
  - 入口：`model-config-modal.tsx` 头部/底部增加 `<Link href="/admin/accounts">账号管理</Link>`（`next/link`），首页既有齿轮入口打开弹窗后可到达；不改普通用户主导航。
  - 被放弃的选项：复用 `SessionGate` 或放在 `/workspace` 内（管理页只认管理令牌，登录会话与运维令牌应解耦，避免 401 误跳业务登录页）；用 `window.prompt/confirm` 做输入与二次确认（无法内联展示错误与可访问性细节，删除确认用既有 `Dialog` 更清晰）；新增第三方 UI 库（沿用现有 `components/ui/*` 与 Geist 令牌）。

### D6 测试与验证设计

- 迁移测试：`test_db_migrations.py` 更新 `_ALL_TABLES/_EXPECTED_TABLES` 含 `account_events`；把该文件硬编码版本逐处更新：`apply_migrations()` 返回值/`versions == [1]`/列表 `[(1,...)]`/CLI `schema version: 1`/`schema_migrations` 计数 1 改为版本 2 与 `[(1, "create_storage_tables"), (2, "account_governance")]`（计数 2），失败回滚注入的 broken 迁移版本从 2 改为 3（否则真实 v2 存在后会被 `if version in applied: continue` 跳过而不抛错）；新增 v1→v2 升级测试（先用仅版本 1 DDL 建库并插入账号/业务数据，再运行 `apply_migrations` 到 2，断言数据不变、状态 `active`、事件表为空、重复迁移幂等、注入失败语句整次回滚不留下新列/新表）。同步 `test_db_isolation.py` 种子函数插入 `account_events` 一行并更新 `versions == [1]` 断言，`test_database_startup.py` 启动子进程输出（`"1 1 1"` 改为含最新版本 2）与版本列表断言，`test_backup_db_scripts.py` 的 `SNAPSHOT_TABLES` 加入 `account_events`、`schema_migrations` 期望行数改为 2、种子写入 `account_events` 与停用状态账号的新列值并在恢复后断言一致；具备 PG18 客户端工具时运行真实备份恢复往返。
- 服务/API 测试（新 `test_account_governance.py` 为主，必要时更新 `test_accounts`/`test_auth_api`/`test_session_gate`/`test_demo_account`/`test_admin_auth`/`test_token_service`）覆盖 AC1–AC8 后端部分：列表排序与字段白名单、6 路由无凭据 401/错误令牌 401/仅会话 401/未配置 503/畸形 JSON 先 401、停用/解封/撤销的会话失效与密码版本、动作响应中的状态/停用信息/活跃会话数与随后列表一致、登录拒绝与限流次数、注册唯一性/释放、删除 5 表清理与事件保留、事务回滚（monkeypatch 某步 DELETE/INSERT 抛错后验证数据全在）、演示账号禁删与启动不解封、动作幂等不重复写事件（含停用账号/无活跃会话撤销返回 `changed=false` 且不写事件）、事件排序/limit 校验、日志与响应不含密码哈希/令牌/连接串。
- 测试隔离：`conftest._BUSINESS_TABLES` 与 `db_helpers.BUSINESS_TABLES` 加入 `account_events`，逐测试 TRUNCATE；`test_backup_db_scripts.SNAPSHOT_TABLES` 加入 `account_events` 并验证新列/新表随备份恢复。
- 前端验证：`cd frontend && npm run lint`（0 错误 0 警告）、`npx tsc --noEmit`、`npm run build`（不与 `next dev` 同时运行）；真实浏览器 QA 走 `/admin/accounts` 全路径与错误/空/令牌 401/503 状态，覆盖同标签与跨标签令牌变化重载。
- 真实服务 QA：本地 PostgreSQL 18 准备 v1 库（含存量账号与业务数据），迁移到 v2 后单 worker uvicorn + 构建后的前端，用 HTTP 与浏览器验证 AC10；在具备 PG18 客户端工具环境执行备份恢复往返。

## Compatibility

- 迁移 v2 纯增量：`accounts` 旧列、主键、唯一约束不变；旧应用代码读写版本 2 库可工作（INSERT/select 不含新列时新列取默认 `active`/`NULL`），但旧应用不识别 `status`，已停用账号在旧应用上可按原密码重新登录（见「Rollback」）。无数据回填改写，升级后已有账号直接可登录。
- 既有 API 契约不变：`POST /api/auth/register|login|logout|change-password`、`DELETE /api/profile/{user_id}`、`GET /api/profiles`、既有 5 个运维面接口及 `PUBLIC_REQUESTS`/两层门/401/503 行为全部保持；`accounts` 字典新增键不改变既有键含义。
- JWT 契约不变：payload 仍是 `{sub, ver, sid, exp}`，HS256、7 天有效期；`verify_token` 新增状态检查只对停用/删除账号产生 401，对 `active` 账号行为与原先一致。
- 演示账号开关、密码同步、`user_id` 固定与未启用 401 语义不变，仅新增“启动不改变人工停用状态”的约束。
- 无新环境变量、依赖、路由前缀变化；前端现有 5 个页面行为不变，`/admin/accounts` 为新增静态页面。

## Regression Scope

- 既有后端全量 `pytest`（含认证 API、账号存储、令牌服务、会话门/两层门、演示账号、管理令牌 401 扫描与路由扫描、数据库迁移、PostgreSQL 存储 `Database.delete_user` 独立性、备份/恢复脚本）。
- 既有前端页面（首页/登录/注册/工作区/我的简历）的 lint、`tsc --noEmit`、`build` 与浏览器 smoke，重点确认模型配置弹窗与 `AdminTokenGate` 的 401/503/清除令牌行为未回退。
- 迁移测试与备份恢复测试中的表数量/版本/快照列表更新后，确认版本 1 数据库升级后 `Database.delete_user`、注册/登录/点库/简历读写均正常。
- 认证限流与登录失败计数、`GET /api/profiles` 响应、`DELETE /api/profile/{user_id}` 不改账号与备份的既有测试必须原样通过。

## Rollback

- **数据库/生产数据**：迁移前用 `tools/backup-db.sh` 生成带校验的备份（`pg_dump` 自动包含 v2 前全部表；部署流程已有）。回退应用代码而不降级 schema 时有一个安全后果：旧版代码不认识 `accounts.status`，也仍按原密码与 `password_version` 登录，而停用动作保留 `password_hash`，所以**已停用账号在旧版代码上会被重新放行**（可用原密码登录并签发新令牌）。因此存在停用账号或需要维持封禁语义时，优先正向修复并保持新代码运行；若无停用账号且确认可接受，才可部署旧版本镜像/代码（旧代码不读新列，写入走默认值）。若必须回到版本 1 schema 且维持停用语义，在停服窗口用 `tools/restore-db.sh <dump> <target_url>` 恢复迁移前备份（恢复脚本要求空库、校验和匹配、单事务原子，已由 `test_backup_db_scripts.py` 契约测试与本机 PostgreSQL 18 真实往返验证；生产主机演练仍属发布前检查项，不在本变更伪造通过）。回退前应评估备份时间点之后新增的账号/简历数据会丢失；发布前检查清单加入“回退应用代码前确认是否存在停用账号并记录处置（正向修复或停服恢复备份）”。
- **代码回滚**：本变更按任务分组提交，可整体 revert；`/admin/accounts` 与 6 个后端端点无既有调用方，删除/回滚不影响既有页面与接口；`OPS_REQUESTS` 与路由同属一个任务组一起回滚，避免登记与路由不一致。
- **迁移失败**：`apply_migrations` 单事务回滚全部版本 2 语句，版本仍为 1，服务启动失败但数据不变；修复后重启自动重试。回滚依据由迁移失败回滚测试与 v1→v2 升级测试验证。

## Checkpoints

变更已获用户授权按推荐默认连续完成，以下检查点在每个点完成后把小结写入 `workflow-state.md` 并保留本地提交作为恢复点，不等待额外确认（除非出现必须由用户裁决的偏差）：

1. **CP1（迁移与账号服务）**：迁移版本 2、`accounts` 状态字段/视图/四动作事务/事件、错误类、测试清库列表与迁移测试完成；验证：迁移与账号治理服务测试通过、`test_db_migrations.py` 通过。
2. **CP2（鉴权与运维面接口）**：`verify_token` 状态拒绝、登录拒绝与限流、6 个运维面路由与 `OPS_REQUESTS` 登记、`test_admin_auth`/`test_session_gate`/`test_demo_account` 更新；验证：相关后端测试通过、全量后端 pytest 通过。
3. **CP3（前端管理页与入口）**：类型/API 方法、`/admin/accounts` 页面与组件、模型配置弹窗链接完成；验证：`npm run lint`、`npx tsc --noEmit`、`npm run build` 通过。
4. **CP4（验证与交付前）**：真实 PostgreSQL 18 v1→v2 单 worker API QA、真实浏览器全路径 QA、规格一致性、独立审查与文档/规格同步；验证：阶段 5 证据写入 `verification.md`。

## Risks / Trade-offs

- 迁移在存量生产库上失败或数据被改写 → 纯增量 DDL + 单事务回滚 + v1→v2 升级测试覆盖存量数据不变；部署前备份并记录发布前检查项。
- 并发停用/解封/撤销/删除竞态或重复写事件 → 每动作单事务 `SELECT ... FOR UPDATE` 串行化同一账号；已停用/已启用/无会话撤销为幂等无操作且不写事件。
- 删除中途失败留下半删数据或事件丢失 → 5 张表删除、账号删除与事件插入同一事务，失败整体回滚；测试注入各步失败验证。
- 停用/删除后旧 JWT 仍可访问 → 状态检查 + 递增 `password_version` + 清空 `active_sessions` 三重失效，解封不恢复旧会话也不回退版本。
- 演示账号被误删或人工停用后启动自动解封 → 删除在服务事务内拒绝（409）；`ensure_demo_account` 只同步 `is_demo`/密码哈希，不触碰状态。
- 治理接口泄露密码哈希、会话令牌、管理令牌或连接串 → 视图函数白名单字段、事件列不含敏感值；鉴权失败日志只记录消息与路径（既有网关行为）；测试断言响应与日志无敏感串。
- 新接口未登记 `OPS_REQUESTS` 或误改既有路由导致门禁回归 → 精确 `(method, path)` 登记 6 条并保持既有 5 条；扩展无凭据 401 扫描与仅会话 401 用例；畸形 JSON 先 401 测试。
- 迁移测试/备份脚本因表结构硬编码失败 → 提前同步 `conftest`、`db_helpers`、`test_db_migrations`、`test_db_isolation`、`test_database_startup`、`test_backup_db_scripts` 的表/版本/种子/快照计数断言（含失败注入迁移版本改为 3）。
- 回退旧版应用重新放行停用账号 → Rollback 写明该安全后果与优先正向修复/停服恢复备份的处置，发布前检查确认停用账号。
- 前端管理页 401 误触业务会话失效或窄屏溢出 → 所有请求走 `admin` 面（不触发 `notifySessionExpired`）、不包 `SessionGate`；布局用可换行卡片与 `break-all` 展示 `user_id`，390px 浏览器检查无横向滚动；`next build` 前停止 `next dev`。
- 撤销无会话账号不递增 `password_version` 可能被并发签发绕过（极端竞态：撤销与并发登录同时发生）→ 登录与撤销各自更新同一账号行；若并发 `record_session` 在撤销无操作后追加旧版本 sid，`verify_token` 仍会因版本/状态校验或后续再次撤销覆盖；单 worker 小规模场景可接受，风险记录在案。

## Open Questions

- 无阻塞开放问题。以下为已作默认决定、不影响任务清单的事项：
  - 治理事件是否需要记录操作人/来源 IP：当前只有单一管理令牌、无管理员账号体系，按 Non-Goals 不记录，后续引入多管理员体系时再扩展；由产品/运维在变更 D/E 之后决定，不阻塞本变更。
  - 生产主机备份恢复演练：沿用变更 A/B 已登记的发布前检查项，需运维在目标主机执行，最晚发布前确认；不在本变更伪造通过，不影响编码任务。
