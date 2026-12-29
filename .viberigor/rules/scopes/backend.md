# 后端目录规则（`backend/`）

适用于 `backend/` 下的全部文件。依据：`backend/app/` 现有的导入关系、`app/config.py`、`app/database.py`、`app/db/`、`backend/.env.example`、`docker-compose.yml` 与 `tools/backup-db.sh`/`restore-db.sh`；前置阶段的 `.viberigor/artifacts/project/architecture/architecture.md` 和 `context/baseline.md`。

## 分层

- `app/routes/`：HTTP 路由，只做参数接收、调用和响应组装。新路由挂到对应子包的 router，再由 `app/routes/__init__.py` 统一加 `/api` 前缀。
- `app/modules/<业务域>/`：业务逻辑（如 `data_entry`、`point_library`、`resume_snapshot`）。可以依赖 `models`、`database`、`services`、`utils`，不依赖 `routes`。
- `app/services/`：LLM 网关、模型配置、用量记录、积分账本（`credits.py`）、账号与限流等基础服务，不依赖 `routes` 和 `modules`。
- `app/models/`：Pydantic 数据模型，是前后端数据结构的后端侧定义。
- `app/db/`：PostgreSQL 存储层。`connection.py` 是唯一允许导入 `psycopg`/`psycopg_pool`/`Jsonb` 的模块（连接池、事务上下文、`jsonb()`、`close_database()`、唯一约束名解析；导入本模块不连库）；`ids.py`、`documents.py`、`migrations.py`、`migrate.py`、`seed.py` 不依赖 `app.database`/`app.services`/`app.modules`/`app.routes`。
- 依赖方向保持 `routes → modules → services / models / database`（`database.py` 作为兼容门面委托 `app/db/*`），不新增反向导入。

## 数据与配置

- 运行数据持久化在 PostgreSQL（`settings.FLUXCV_DATABASE_URL` 解析后的连接串）；业务代码经 `app/database.py` 或 `app/db/*` 访问，不在业务模块里直接拼 SQL 路径或自行导入 psycopg。表结构与 JSONB 文档字段以 `app/db/migrations.py` 与 `.viberigor/specs/` 为准；JSONB 不保留键序，需要顺序的读取由服务层按 `created_at` 恢复。
- `FLUXCV_DATABASE_URL` 必填（去空白后非空）；缺失、空白或数据库不可达时启动、迁移与存储路由快速失败；错误响应、日志和运维脚本输出不得包含连接串或密码（固定脱敏文案，`migrate`/`seed` 失败只打印固定原因）。连接池由 `get_connection()` 惰性创建并在应用关闭/测试会话结束时 `close_database()`。
- 表结构变更通过 `app/db/migrations.py` 追加版本化迁移并同步新增测试，不改已发布迁移；启动 lifespan 执行 `ensure_schema()`，可用 `python -m app.db.migrate` 单独执行并打印 `schema version: N`。`FLUXCV_SEED_DEMO_DATA` 默认 false；为 true 时启动迁移后从 `DATA_DIR` 白名单幂等 seed，`python -m app.db.seed` 可单独执行并打印 `profiles inserted=N skipped=M chat_sessions inserted=K`。
- `DATA_DIR`（默认 `backend/data/`）只保存文件产物（上传 Logo）与演示 seed 来源，不存账号、档案、点库、快照或用量。`backend/data/` 只放仓库跟踪的演示 JSON（seed 白名单 `user_demo_*.json`、`user_fullstack_001.json`、`user_foauujth.json` 与 `chat_sessions.json`），不放真实用户信息。
- 配置经 `app/config.py` 的 `settings` 读取，新环境变量同时补进 `backend/.env.example`（生产相关同步补 `deploy/config.env.example`）。LLM、数据库、seed 与积分（`FLUXCV_SIGNUP_CREDITS`，默认 100、整数 0..1,000,000，启动非法拒绝、热更新非法忽略保留旧值）相关变量用 `FLUXCV_` 前缀；不再有 Supabase 配置。
- 不提交 `.env`、真实密钥或真实数据库连接串/密码。
- LLM 客户端经 `app/services/llm_service.py` 获取，不在业务代码里自行创建 `OpenAI` 客户端。

## 接口

- 改动 `/api` 下已有接口的路径、参数或响应结构，属于公共契约变更，同步核对 `frontend/src/types/`、api-client 和调用方。`backend/API.md` 对应后端接口文档，改到的接口顺带更新该文件；与代码冲突时以代码为准。
- 鉴权（两层门）：`/api` 默认拒绝，只有 `app/security.py` 的 `PUBLIC_REQUESTS` 列出的 (方法, 路径) 可以不带令牌；其余路径按运维面（`OPS_REQUESTS` 中精确登记的 14 条管理令牌路由，含 6 条账号治理与 3 条积分运维路由）与会话面（登录会话 JWT）分流，管理令牌不能访问业务路由、会话令牌不能访问运维面。鉴权必须在请求体解析之前完成：`AuthGate` 是 ASGI 外层网关，默认拒绝，路由上的 `require_admin_token` 依赖只作为声明。不要只靠路由依赖做访问控制（依赖在请求体解析之后执行，畸形 JSON 会先得到 422）。新增开放接口时，同时更新 `PUBLIC_REQUESTS`、开放路由器和 `backend/API.md`；新增运维面接口时，同时更新 `OPS_REQUESTS`、路由声明、前端 `api-client` 与 `backend/API.md`；新增路由时，测试应覆盖无令牌、畸形请求体和不存在的路径三种情况。

## 测试

- 测试放在 `backend/tests/`，用 pytest + FastAPI `TestClient`，共用 `tests/conftest.py`：它在导入 app 前只读取 `FLUXCV_TEST_DATABASE_URL`（未设置默认 `postgresql://postgres@127.0.0.1:5432/fluxcv_test`；库名必须以 `_test` 结尾否则拒绝运行；绝不读取 `FLUXCV_DATABASE_URL`），把 `FLUXCV_DATABASE_URL` 指向该测试库、`FLUXCV_SEED_DEMO_DATA=false`，把 `DATA_DIR` 指向临时目录并清空 LLM Key；会话开始应用迁移，每个测试前 `TRUNCATE` 10 张业务表（含 `account_events`、`credit_wallets`、`credit_transactions`，保留 `schema_migrations`），会话结束关闭连接池。
- 新测试不得读写 `backend/data/`（seed 测试只读复制演示文件到临时目录），不得调用真实 LLM，LLM 一律打桩（参考 `test_experience_structure.py`）。需要 PG 18 `pg_dump`/`pg_restore`/`psql` 的测试在工具缺失时显式 `pytest.skip` 并说明原因，不得伪装通过；测试不得清空或依赖 `_test` 之外的库。
- `tests/test_characterization.py` 固定的是现有行为。它失败时先判断行为变化是否有意：有意的在变更的 `proposal.md` 里写明后再改测试，无意的是回归。

## 验证

| 改了 | 跑 |
|---|---|
| `backend/` 下的代码 | 先准备真实测试库（默认 `postgresql://postgres@127.0.0.1:5432/fluxcv_test`，或设置 `FLUXCV_TEST_DATABASE_URL` 指向以 `_test` 结尾的库），再 `cd backend && ./venv/Scripts/python -m pytest -q tests`（PowerShell：`$env:FLUXCV_TEST_DATABASE_URL='...'; backend\venv\Scripts\python -m pytest -q tests`）。全部通过才算通过；条件跳过项如实记录 |
| `backend/app/db/`、`tools/backup-db.sh`、`tools/restore-db.sh` | 跑 `tests/test_postgres_storage.py`、`tests/test_db_migrations.py`、`tests/test_db_isolation.py`、`tests/test_demo_seed.py`、`tests/test_backup_db_scripts.py`，并跑全量测试；脚本真实工具用例需 Git Bash（`sha256sum`/`awk`/`date`）与 PostgreSQL 18 客户端在 PATH 或 `PG_DUMP`/`PG_RESTORE`/`PSQL` |
| 依赖 | 先 `cd backend && ./venv/Scripts/python -m pip install -r requirements.txt pytest`，再跑上面的测试；`pip-audit -r requirements.txt` 退出 0 |

`backend/venv` 是本地虚拟环境，每个克隆自己创建：`cd backend && python -m venv venv`，然后按上表安装依赖。
