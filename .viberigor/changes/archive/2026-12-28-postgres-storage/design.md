# Design

## Context

- 提案 `.viberigor/changes/postgres-storage/proposal.md` 已确认变更 B 的范围：把后端持久化从本地 JSON/内存存储迁移到 PostgreSQL，保持全部 API 与认证/鉴权契约，重新导入仓库演示数据（不迁移本地运行 JSON），改造测试隔离、Compose、备份恢复、CI 与文档规格。
- 当前事实（已核对代码与测试）：
  - `backend/app/database.py` 在模块导入时 `DATA_DIR.mkdir(exist_ok=True)` 并 `_load_all_data()` 扫描 `DATA_DIR/user_*.json` 与 `chat_sessions.json` 进 `_memory_storage`；档案写回 `_save_user_data` 为 `user_*.json`（只在 `user_id` 以 `user_` 开头时省略前缀）；点库/快照为每用户一个 JSON 文件（`_point_library_path`/`_resumes_path`，大写字母编码为 `%XX` 防大小写不敏感文件系统碰撞）；点库备份是 `point_library/backups/<stem>-<UTC微秒>.json` 文件拷贝；`Database` 方法里点库/简历/备份是同步静态方法，档案、用户列表、删除、聊天会话是 async。
  - 实际写 `_memory_storage["profiles"]` 的只有 `create_or_update_profile` 与 `_load_all_data`；`get_profile` 返回扁平文档（`user_id`、`name`、`phone`、`email`、`education`、`skills`、`honors` 及 `PROFILE_EXTRA_KEYS` 中存在者）；`delete_user` 先 `validate_user_id`（非法 id 记 warning 返回 True），再分别删除档案、点库、快照（各自 try/except 隔离），不删账号、不删点库备份。
  - `backend/app/services/accounts.py` 每次操作读写整个 `accounts.json`（键为 `username_lower`），记录字段 `username`/`username_lower`/`user_id`/`password_hash`/`password_version`/`active_sessions`/`is_demo`/`created_at`；`create_account` 先读全表判重再写；`ensure_demo_account` 幂等同步 `is_demo` 与密码哈希。
  - `backend/app/services/llm_usage.py` 把字段固定的 16 键字典写到 `DATA_DIR/llm_usage.jsonl`，`record` 捕获任何写失败仅 warning；`summarize(purpose)` 逐行累加 `calls`/`prompt_tokens`/`completion_tokens`；pricing 表仍从本地 JSON 读取（与数据存储无关）。
  - `backend/app/modules/point_library/service.py` 的 `confirm_tag_migration` 先 `Database.backup_point_library(user_id)`，捕获 `OSError` 转 `BACKUP_FAILED`（500），备份失败不调用 `_save`；成功返回 `backup` 名称。点库服务与 `resume_snapshot` 的 `_load`/`_save` 是同步函数，依赖单进程事件循环下方法内无 await 的原子性。
  - `backend/app/modules/logo_upload/service.py` 把 Logo 图片保存到 `DATA_DIR/uploads/logos/<uuid>.<ext>`（文件产物，保持磁盘）。
  - `backend/data/` 跟踪 7 个演示 JSON：`chat_sessions.json`（键 `user_4b59c446`、`user_demo_001`、`user_demo_002`、`user_demo_003`）与 6 个 `user_*.json`（`user_demo_001`/`user_demo_002`/`user_demo_003`/`user_demo_showcase`/`user_foauujth`/`user_fullstack_001`，**全部**带合法顶层 `user_id` 且与文件名一致；`user_demo_showcase.json` 含顶层 `user_id: "user_demo_showcase"`，旧 `_load_all_data` 实测加载全部 6 个档案，不跳过任何一个）。本地未跟踪的 `llm_usage.jsonl` 与 `accounts.json` 等运行数据已被 `.gitignore` 忽略。
  - 后端测试基线 `1549 passed, 1 skipped`，约 25 个测试文件直接依赖 JSON 文件布局；`tests/conftest.py` 在导入 app 前把 `DATA_DIR` 指向临时目录并断言 `database.DATA_DIR == _tmp/data`，共享同一临时目录整个会话。
  - 本机 PostgreSQL 18.6 服务 `postgresql-x64-18` 在 5432（`scram-sha-256`，无已知凭据、当前用户非管理员）；已用 `initdb --auth=trust` 在 `%TEMP%\opencode\fluxcv-pgdata` 启动临时实例（127.0.0.1:55600）并建 `fluxcv_test` 库；`backend/venv` 可安装 `psycopg[binary,pool]` 3.3.11 / `psycopg_pool` 3.3.4。本机无 Docker，真实 `docker compose up` 无法执行。
- 归档经验（`changes/archive/2026-12-28-prod-foundation/knowledge.md` 与 `verification.md`）：
  - 运行产物与仓库隔离：`.gitignore` 只跟踪演示 JSON（`user_demo_*.json`、`user_fullstack_001.json`、`user_foauujth.json`）与 `chat_sessions.json`，运行数据、`.env`、日志、`frontend/dist` 不入库；本变更不修改/删除演示 JSON，不触碰本地运行数据。
  - 备份/恢复脚本：`backup-data.sh` 成对原子发布归档与 `.sha256`、排除 `.env*`/`*.tmp`/`.git*`；`restore-data.sh` 校验 `.sha256`、拒绝非空目标/绝对路径/`..`/链接与特殊条目、`--no-same-owner --no-same-permissions`；新数据库脚本沿用同一安全原则。
  - CI 固定 Action commit SHA；本机 npm 默认 registry 不能 audit；`pip-audit` 需对 `requirements.txt` 无已知漏洞。
  - QA 注意 Windows 路径与端口、隔离 `DATA_DIR`/临时 ENV，不伪造 Docker/Caddy 验证。
- 依赖与官方文档（`vr-official-docs`）：使用 psycopg 3.3.x（https://www.psycopg.org/psycopg3/docs/ ，连接池 `psycopg_pool.ConnectionPool`、JSON 适配 `psycopg.types.json.Jsonb`、行工厂 `psycopg.rows.dict_row`、`with pool.connection()` 事务提交/回滚），PostgreSQL 18（https://www.postgresql.org/docs/18/ ，`INSERT ... ON CONFLICT`、JSONB、`pg_advisory_xact_lock`、`timestamptz`、`TRUNCATE ... RESTART IDENTITY`），以及 PostgreSQL 官方镜像 18 的卷布局（https://hub.docker.com/_/postgres ：18 起 `PGDATA=/var/lib/postgresql/18/docker`，`VOLUME /var/lib/postgresql`，对应 docker-library/postgres#1370）。实现时以安装版本 API 与目标主机实测为准。

## Goals / Non-Goals

**Goals:**

- PostgreSQL 成为唯一运行时持久化存储：账号、档案、点库及备份、简历快照、聊天会话、LLM 用量全部入库；业务写操作不再写 JSON 数据文件。
- 保留全部现有 HTTP 契约、认证/鉴权与业务容错语义；保留同步/异步方法签名与单进程读-改-写一致性。
- 启动自动应用幂等迁移；运维可独立执行迁移与演示数据 seed。
- 测试与生产都跑真实 PostgreSQL（不 mock 数据库），测试隔离可靠且不能误清业务库。
- Compose 提供 postgres 服务；备份恢复包含事务一致的数据库 dump 与既有文件产物；CI 提供 PostgreSQL service。
- 明确 L4 迁移顺序、检查点、兼容窗口、停止条件与回退路径，并如实记录本机无法验证的 Docker/远程 CI 项。

**Non-Goals:**

- 不做旧本地运行 JSON（`accounts.json`、运行用户档案、点库、简历快照、`llm_usage.jsonl`）到 PostgreSQL 的数据迁移工具；生产从空库 + 演示 seed 开始，旧 JSON 不再被读取。
- 不改任何前端、API 路径/请求/响应结构、认证/鉴权/限流逻辑；不做账号删除治理、积分计费、Demo 模式、投递管理。
- 不做多实例/多 worker 共享限流、读写分离、连接池调优、ORM/Alembic 框架、SQL 注入防护之外的审计表。
- 不改变 LLM pricing 表（`llm-pricing.json`）的本地文件读取方式；不改 `uploads/logos` 的磁盘存储。
- 不安装或伪造 Docker/Caddy 验证；容器启动与远程 CI 首次运行按实际环境记录未验证项。

## Impact Analysis

- **Direct changes**:
  - 后端存储核心：`backend/app/database.py`（重写为 PostgreSQL 数据访问：档案、点库及备份、简历快照、聊天会话、`delete_user`、`insert_llm_usage`/`summarize_llm_usage`；保留并重导出 `validate_user_id`/`USER_ID_MAX_CHARS`/`_encoded_user_id`/`PROFILE_EXTRA_KEYS`/`DATA_DIR`）。
  - 新增 `backend/app/db/` 包：
    - `__init__.py`（保持为空，不导入任何模块）；
    - `ids.py`（`validate_user_id`、`_encoded_user_id`、`USER_ID_MAX_CHARS`、正则常量）；
    - `documents.py`（`PROFILE_EXTRA_KEYS`、纯函数 `legacy_profile_document(user_id, payload)`）；
    - `connection.py`（唯一 import `psycopg`/`psycopg_pool`/`Jsonb` 的模块：连接池、`get_connection()`、`close_database()`、`unique_violation_constraint(exc)`、`jsonb(value)` 包装函数）；
    - `migrations.py`（迁移 SQL 列表与 `apply_migrations()`/`ensure_schema()`）；`migrate.py`（`python -m app.db.migrate` CLI 入口，调用 `apply_migrations()` 并按 Decision 10 输出/退出）；
    - `seed.py`（白名单演示数据 `seed_demo_data()`、`python -m app.db.seed` 入口）。
  - 服务：`backend/app/services/accounts.py`（SQL 实现同签名函数，经 `app.db.connection`；不直接 import psycopg）、`backend/app/services/llm_usage.py`（`record`/`summarize` 走数据库）、`backend/app/config.py`（新增 `FLUXCV_DATABASE_URL`、`FLUXCV_SEED_DEMO_DATA`；移除 `SUPABASE_URL`/`SUPABASE_KEY`/`has_supabase`）、`backend/app/main.py`（lifespan 启动时 `ensure_schema()`、按开关 `seed_demo_data()`、`ensure_demo_account()`；关闭时 `close_database()`；移除 Supabase 日志行）、`backend/requirements.txt`（移除 `supabase`，新增 `psycopg[binary,pool]>=3.2,<4.0`）。
  - 测试：`backend/tests/conftest.py`（测试库解析/安全后缀断言/迁移/逐测试 TRUNCATE/连接池关闭）、新增 `tests/db_helpers.py`；改造 `test_accounts.py`、`test_ai_status.py`、`test_auth_api.py`、`test_demo_account.py`、`test_session_gate.py`、`test_token_service.py`、`test_characterization.py`、`test_known_issue_fixes.py`、`test_fixes_batch.py`、`test_database_startup.py`、`test_resume_profile.py`、`test_point_library.py`、`test_point_api.py`、`test_tag_migration.py`、`test_gap_fill.py`、`test_gap_fill_store.py`、`test_resume_snapshot.py`、`test_resume_source_api.py`、`test_resume_selection.py`、`test_resume_structure.py`、`test_resume_export.py`、`test_resume_import_extract.py`、`test_resume_import_extraction.py`、`test_resume_import_flow.py`、`test_resume_import_source.py`、`test_resume_import_suggestion_tasks.py`、`test_llm_usage.py`、`test_llm_call_sites.py`、`test_llm_config_routes.py`、`test_llm_gateway.py`、`test_llm_service_provider.py`、`test_legacy_cleanup.py`（具体以全量测试失败清单为准，文件不存在时按实际清单调整）；新增 `test_db_migrations.py`、`test_postgres_storage.py`、`test_demo_seed.py`、`test_backup_db_scripts.py`、`test_db_isolation.py`。
  - 部署与脚本：`docker-compose.yml`、`deploy/config.env.example`、`backend/.env.example`、`tools/backup-db.sh`、`tools/restore-db.sh`；`tools/backup-data.sh`/`tools/restore-data.sh` 保持行为（可能只更新头部注释/文档说明）。
  - CI/文档：`.github/workflows/ci.yml`、`README.md`、`backend/API.md`、`.viberigor/artifacts/project/architecture/architecture.md`、`.viberigor/rules/scopes/backend.md`、`.viberigor/rules/project.md`（存储事实描述、测试库环境变量）、`.viberigor/artifacts/project/context/baseline.md`（阶段 7）。
  - 规格：新增 `.viberigor/specs/data-storage/spec.md`；修改 15 个正式规格能力（见下表），阶段 3 为每个受影响能力写规格增量，阶段 6 同步到正式规格。
- **受影响正式规格同步清单（提案 Modified Capabilities 与本表一致）**：

| 能力 | 与 PostgreSQL 冲突/需同步的既有表述 | 同步方向 |
|---|---|---|
| `user-auth` | 账号存储与凭据安全：`accounts.json`、原子写文件、“删除 `accounts.json` 回到无账号状态”及其场景 | 改述为 `accounts` 表、数据库约束与事务原子性；“删除账号”场景改为清空 `accounts` 行后回到无账号状态 |
| `llm-management` | 用量记录：追加 `llm_usage.jsonl`、用量文件多一行/不可写场景 | 改述为写入 `llm_usage_events` 行；写入失败场景为数据库写入失败；明确旧本地 JSONL 不读取；`summarize` 结构与读取已入库行不变 |
| `user-profile` | 删除用户及其数据、读取档案、保存档案：用户数据文件、文件名编码加载、旧文件名并存、数据文件结构异常、文件系统错误 | 改述为 `user_profiles` 行删除与隔离、数据库/存储异常隔离、JSONB 文档容错、重启读取一致；删除“文件名编码/旧文件名并存”场景 |
| `experience-point-library` | 持久化：数据目录、原子点库文件、不修改档案数据文件 | 改述为 `point_libraries` 行事务原子写入、重启后存在、不修改 `user_profiles` 行 |
| `tag-vocabulary` | 现有点的标签迁移：备份目录、备份文件存在、预览/失败时点库文件不变 | 改述为 `point_library_backups` 行备份、数据库备份失败中止迁移、点库数据不变 |
| `resume-snapshot` | 保存简历/列表与读取/修改草稿/写入安全与不触及其他数据：简历文件、整文件原子替换、文件分开存放、文件不变场景 | 改述为 `resume_snapshots` 行按 `user_id` 分键、单事务原子写入、失败不改行、不触及其他表 |
| `resume-editor` | 源码读取、草稿保存源码：不写文件、数据文件/快照文件不变、文件哈希、点库和档案文件不变 | 改述为只读不改存储行、失败不改行、不触及其他表；场景改为行摘要不变 |
| `resume-selection` | 选择只读：不写任何文件、数据目录所有文件哈希不变 | 改述为不写任何数据库业务表、业务表行摘要不变 |
| `resume-structure` | 简历结构只读：不写入/创建/删除文件、点库文件不存在、点库目录无新增文件 | 改述为只读、不写数据库业务表、点库无行/无变化 |
| `gap-fill` | 追问接口/回答接口/写入点库：不写任何文件、点库文件不变、一次读一次写点库文件、不碰档案和简历快照文件 | 改述为不写业务存储、草稿写入单事务、不触及其他表 |
| `resume-import` | 输入方式与文本提取/去重标注与逐项选择/确认保存与写入点库/现有点建议后台任务：`DATA_DIR` 无新增文件、不写任何文件、不读写任何文件、`llm_usage.jsonl` 追加、档案文件不变 | 改述为无数据库业务表写入、仅追加 `llm_usage_events` 一行、其他表不变 |
| `resume-export` | 只读与冻结：不写任何文件、导出前后数据目录所有文件哈希一致 | 改述为不写数据库业务表、导出前后业务表行摘要不变 |
| `core-workspace` | 录入写入点库场景：“旧的档案文件不变” | 改为“旧的档案数据不变” |
| `workspace-ai` | 缺口追问补点场景：“点库文件保持不变” | 改为“点库数据保持不变” |
| `production-deployment` | 单机同源 HTTPS 容器部署、备份恢复、CI 门禁：无 postgres 服务、备份只描述 `DATA_DIR` 归档、CI 无数据库 service | 容器部署增加 postgres 服务/卷/不发布端口与 backend 依赖/env；备份恢复增加数据库 dump + 文件产物归档与恢复演练；CI 增加 postgres service；仓库运行产物隔离保留（本地运行路径仍被忽略） |

- **Upstream / downstream and interfaces**:
  - 无 HTTP API 契约变化；无前端改动；无 Pydantic 模型变化。
  - 新增运维配置契约：`FLUXCV_DATABASE_URL`（必填、连接串、日志不输出）、`FLUXCV_SEED_DEMO_DATA`（bool，默认 false）、测试专用 `FLUXCV_TEST_DATABASE_URL`（conftest 读取，默认 `postgresql://postgres@127.0.0.1:5432/fluxcv_test`，强制库名 `_test` 结尾，永不读取 `FLUXCV_DATABASE_URL`）。
  - 新增运维命令：`python -m app.db.migrate`、`python -m app.db.seed`、`tools/backup-db.sh`、`tools/restore-db.sh`；语法、输出、错误与退出码契约见 Decision 10 的命令契约表。
  - 模块边界与依赖规则：`app/db/__init__.py` 为空；`psycopg`/`psycopg_pool` 只允许在 `app/db/` 内 import（集中在 `app/db/connection.py`）；依赖方向固定为 `routes → modules → services / database → app.db.*`，`app.db.*` 不得 import `app.database`/`app.services`/`app.modules`/`app.routes`。
- **Existing data and state**:
  - `backend/data/` 7 个跟踪演示 JSON 原样保留，作为 seed 来源；运行数据（若本地存在）保持不迁移、不修改、不删除、不提交；`DATA_DIR` 继续用于 `uploads/logos` 等文件产物与 seed 来源目录。
  - 迁移只在数据库内建表（新增式），不修改/删除既有对象（目前为空库）；`schema_migrations` 记录版本。
  - 一旦切到 B 代码，同一部署实例的新写入只进 PostgreSQL，旧 A 镜像读取不到这些新写入（单向切换，兼容窗口见下文）。

## Decisions

1. **PostgreSQL 为唯一运行时存储，psycopg3 同步连接池，模块依赖单向，缺失/不可连快速失败**
   - 选中：`backend/app/db/connection.py` 管理进程级 `psycopg_pool.ConnectionPool`（`min_size=1`、`max_size=10`、`open=False` 惰性创建后 `open(wait=True, timeout=10)`、`kwargs={"row_factory": dict_row, "connect_timeout": 5}`）；`get_connection()` 为上下文管理器，进入从池取连接并用事务包裹（正常退出提交、异常回滚）；`close_database()` 关闭并清空全局池（lifespan 关闭时调用，测试 subprocess/context 退出后下次访问自动重建）。连接池创建用线程锁保护。
   - 连接串从 `settings.FLUXCV_DATABASE_URL` 去空白读取；缺失或空白在首次连接时抛 `RuntimeError("FLUXCV_DATABASE_URL is not set ...")`；连接失败包装为 `RuntimeError("PostgreSQL is not reachable; check FLUXCV_DATABASE_URL and database availability")`（不拼接 URL、不记密码、不把原始 psycopg 连接异常文本暴露给调用方；原始异常仅作为 `__cause__` 保留给调试器）。lifespan 在 `ensure_demo_account` 前调用 `ensure_schema()`，失败即阻止启动；应用模块导入阶段不建立连接（便于 CLI/测试/静态工具导入不依赖数据库）。
   - 模块拆分与依赖方向：`app/db/__init__.py` 留空；ID 校验与编码放 `app/db/ids.py`（`database.py` 重导出 `validate_user_id`/`USER_ID_MAX_CHARS`/`_encoded_user_id` 保持既有 import 路径）；纯文档转换与 `PROFILE_EXTRA_KEYS` 放 `app/db/documents.py`（`database.py` 重导出 `PROFILE_EXTRA_KEYS`，`seed.py` 只依赖 `app.db.connection`/`app.db.documents`/`app.db.ids`，不依赖 `app.database`，避免 `app.db ⇄ app.database` 循环）；`accounts.py`/`database.py`/`seed.py` 需要 JSONB 参数时统一调用 `app.db.connection.jsonb(value)`（内部使用 `psycopg.types.json.Jsonb(value)`），需要唯一冲突判定时调用 `unique_violation_constraint(exc)`；它们都不直接 import psycopg；静态测试断言 `app/db/__init__.py` 无导入、`psycopg`/`psycopg_pool` 导入只出现在 `app/db/connection.py`、`app/db/*` 不 import `app.database`/`app.services`/`app.modules`/`app.routes`。
   - 所有存储方法直接使用同步 psycopg 调用（即使是被 `async def` 路由调用的 `Database.get_profile` 等也是同步查询后返回）。理由：单机小规模、本机/内网低于毫秒级查询；保持点库/快照同步服务“读-改-写之间无 await”的原子性不被线程切换破坏；不引入 async SQLAlchemy 等新抽象；两套连接模型只保留一套。若未来需要多 worker/高并发再单独评估。
   - 放弃：保留 JSON 回退模式（双写/隐式回退会让生产静默丢数据、测试无法验证真实路径）；asyncpg + async 全套（现有同步点库/快照服务要大改，且同一用户 RMW 原子性需重新设计）；SQLAlchemy/Alembic（引入 ORM/迁移框架成本大于单文件 SQL 迁移）；把 `legacy_profile_document` 留在 `database.py` 让 `seed.py` 反向依赖（形成循环导入风险）。
   - 安全：连接串只从配置读取；日志只记“schema migrated to version N”“PostgreSQL pool closed”等；异常信息不回显 URL；`FLUXCV_DATABASE_URL` 不写入日志/API 响应；`.env.example`/`deploy/config.env.example` 仅占位值。

2. **表结构：账号与用量结构化，用户文档用 JSONB，备份单独成表**
   - 迁移 001（`schema_migrations` 由 runner 建）：
     - `accounts`: `username_lower text PRIMARY KEY`、`username text NOT NULL`、`user_id text NOT NULL UNIQUE`、`password_hash text NOT NULL`、`password_version integer NOT NULL DEFAULT 1`、`active_sessions jsonb NOT NULL DEFAULT '[]'::jsonb`、`is_demo boolean NOT NULL DEFAULT false`、`created_at timestamptz NOT NULL`。数据库约束保证大小写折叠用户名唯一与业务数据键唯一（约束名为 PostgreSQL 默认的 `accounts_pkey` 与 `accounts_user_id_key`）。
     - `user_profiles`: `user_id text PRIMARY KEY`、`profile jsonb NOT NULL`、`updated_at timestamptz NOT NULL DEFAULT now()`。`profile` 精确保存旧 `_memory_storage["profiles"][user_id]` 的扁平文档形状（`user_id`、`name`、`phone`、`email`、`education`、`skills`、`honors`、可选附加字段，含测试构造的非字符串 `created_at`/`updated_at` 等原值），保留 `ProfileService` 对缺失/非法字段的既有容错（I-011/I-013/I-014 等）。
     - `point_libraries`: `user_id text PRIMARY KEY`、`data jsonb NOT NULL`、`updated_at timestamptz NOT NULL DEFAULT now()`。`data` 为点库服务原文档（`schema_version`、`user_id`、`projects`、`points`、`history`、`pending_tags`、`custom_tags` 等，按原样）。
     - `point_library_backups`: `id bigserial PRIMARY KEY`、`user_id text NOT NULL`、`name text NOT NULL UNIQUE`、`data jsonb NOT NULL`、`created_at timestamptz NOT NULL DEFAULT now()`，`CREATE INDEX ... (user_id)`。替代 `point_library/backups/*.json` 文件拷贝，纳入数据库事务备份。
     - `resume_snapshots`: `user_id text PRIMARY KEY`、`data jsonb NOT NULL`、`updated_at timestamptz NOT NULL DEFAULT now()`。
     - `chat_sessions`: `session_id text PRIMARY KEY`、`data jsonb NOT NULL`、`updated_at timestamptz NOT NULL DEFAULT now()`。
     - `llm_usage_events`: `id bigserial PRIMARY KEY`、`"time" timestamptz NOT NULL`、`purpose text NOT NULL`、`model text NOT NULL`、`attempts integer NOT NULL`、`outcome text NOT NULL`、`prompt_tokens integer NOT NULL`、`completion_tokens integer NOT NULL`、`tokens_estimated boolean NOT NULL`、`total_tokens integer`、`reasoning_tokens integer`、`cached_tokens integer`、`latency_ms integer`、`provider text`、`outcome_reason text`、`cost double precision`、`currency text`，`CREATE INDEX ... (purpose)`（为后续按时间统计加 `("time")` 索引留待 D，避免过度设计）。
   - JSONB 参数统一经 `app.db.connection.jsonb(value)` 包装（内部为 `psycopg.types.json.Jsonb(value)`，调用方模块不直接 import psycopg），读取由 psycopg 默认 loader 还原为 Python dict/list；所有 SQL 参数化 `%s`/命名参数，不拼字符串。
   - 放弃：把点库/简历/档案拆成细粒度关系表（项目、经历点、历史、简历快照内部结构变化频繁，当前业务按整文档读写并已有 Pydantic 校验；拆表要重写全部 service 与排序/版本逻辑，风险远超收益；账号与用量天然需要约束/聚合/计费查询所以结构化）；保留 `point_library/backups` 为文件（与“运行数据入库”不一致，恢复数据库时备份不一致）。
   - 说明：`DATA_DIR` 仍是 `settings.DATA_DIR`，`database.DATA_DIR` 常量保留供上传服务/测试断言；不再在导入时创建 `point_library`/`resumes` 目录或扫描 `user_*.json`。

3. **迁移 runner：事务 + advisory lock + 版本表，启动自动执行并可用 CLI 手动执行**
   - `backend/app/db/migrations.py`：`MIGRATION_LOCK_KEY`（固定 bigint 常量，例如 `0x6678_6376` 写十进制），`MIGRATIONS = [(1, "create_storage_tables", [stmt_1, stmt_2, ...])]`（每条 DDL 语句为列表中的独立字符串，逐条 `conn.execute(stmt)`，不依赖 psycopg 多语句执行行为）。
   - `apply_migrations()`：在单个 `get_connection()` 事务内先 `SELECT pg_advisory_xact_lock(%s)`，`CREATE TABLE IF NOT EXISTS schema_migrations (version integer PRIMARY KEY, name text NOT NULL, applied_at timestamptz NOT NULL DEFAULT now())`，读取已应用版本集合；对每个未应用版本依次执行其每条 SQL 并 `INSERT INTO schema_migrations (version, name) VALUES (...)`；任一语句失败则整个事务回滚（DDL 在 PostgreSQL 可事务化）。返回最新已应用版本号。重复调用只读版本、不执行 DDL。数据库异常包装为固定 `RuntimeError("PostgreSQL migration failed; see server logs for details")`（`from exc`），日志只记版本号与异常类型，不含连接串/参数。
   - `ensure_schema()`（lifespan 调用）= `apply_migrations()`；`python -m app.db.migrate` 调用同一函数并按 Decision 10 的命令契约输出/退出。
   - 放弃：每次启动直接 `CREATE TABLE IF NOT EXISTS`（无法演进后续变更的列变更/数据迁移，无版本记录）；Alembic（新增依赖与目录约定，单机 SQL 文件 runner 足够且更透明）；不自动迁移仅要求手动步骤（Compose 首次启动会因缺表失败，增加部署失败面；自动迁移幂等且单实例无并发风险；advisory lock 仍防手工与启动并发）。
   - 后续变更（C/D/E/F）通过追加新版本迁移进行，禁止修改已发布迁移 SQL；需要破坏性变更时另写新迁移与回退方案。

4. **账号存储：原子 SQL、按约束区分唯一冲突、保持演示账号幂等语义**
   - `app/services/accounts.py` 保留常量、校验函数、bcrypt 与全部函数签名，移除 `_load_accounts`/`_save_accounts`/`_accounts_path`/`ACCOUNTS_FILENAME` 文件逻辑；经 `app.db.connection.get_connection()` 执行 SQL；`_row_to_account(row)` 把行还原为旧记录字典（`created_at` 为 ISO 字符串，`active_sessions` 为 list）。
   - `create_account`：校验用户名/密码 → bcrypt → `INSERT ... RETURNING`；捕获异常后用 `unique_violation_constraint(exc)` 判断约束名：`accounts_pkey`（`username_lower`）→ 抛 `UsernameTaken(details={"username": username})`（HTTP 409 `USERNAME_TAKEN`）；`accounts_user_id_key` → 若 `user_id` 为自动生成则用新生成 id 重试一次，若调用方显式传入 `user_id` 或重试仍冲突则抛内部 `RuntimeError`（不映射为 409，不产生第二行）；其他异常继续向上抛。
   - `find_account_by_username`：`WHERE username_lower=%s`；非字符串返回 None；`find_account_by_user_id`：`WHERE user_id=%s`。
   - `record_session`：单条 `UPDATE accounts SET active_sessions = active_sessions || jsonb_build_array(%s::text) WHERE username_lower=%s AND NOT (active_sessions @> jsonb_build_array(%s::text))`（不存在则 0 行 no-op；不重复追加）。`remove_session`：`UPDATE accounts SET active_sessions = active_sessions - %s WHERE username_lower=%s AND active_sessions @> jsonb_build_array(%s::text)`（不存在/不在列表 no-op）。
   - `set_password`：校验新密码 → bcrypt → `UPDATE accounts SET password_hash=%s, password_version=password_version+1, active_sessions='[]'::jsonb WHERE username_lower=%s RETURNING *`；无行返回 None；返回更新后记录。
   - `ensure_demo_account`：保留开关/空白密码警告逻辑；事务内 `SELECT ... FOR UPDATE` 锁定 `demo` 行（或插入 `ON CONFLICT DO NOTHING` 后重建（同时覆盖 `username_lower` 与 `user_id` 唯一约束冲突））；不存在则创建固定 `DEMO_USER_ID`、`is_demo=True`；存在则只更新 `is_demo=true` 与（密码不再匹配时）`password_hash`，不动 `user_id`、`password_version`、`active_sessions`。
   - 测试：保留密码不落明文、大小写折叠唯一（含数据库唯一约束与并发等价场景）、`user_id` 冲突不返回 409、会话追加/移除、改密版本递增与会话清空、演示账号幂等同步等断言，改为查询数据库/服务 API 断言。

5. **用户文档与级联：单行 JSONB upsert，保留全部容错与隔离语义**
   - `database.py` 保留/重导出：`validate_user_id`、`USER_ID_MAX_CHARS`、`_encoded_user_id`（自 `app.db.ids`）、`PROFILE_EXTRA_KEYS`（自 `app.db.documents`）、`DATA_DIR`。移除文件读写辅助（`_load_from_file`/`_save_to_file`/`_save_user_data`/`_atomic_write_json`/`_point_library_path`/`_resumes_path`/`_legacy_user_path`/`_load_all_data`/`_memory_storage`/Supabase 初始化）。
   - 内部通用函数：`_upsert_json_document(table, key_column, key, data)` 与 `_load_json_document(table, key_column, key)`/`_delete_json_document`（表名仅内部常量映射，不接收外部输入；JSONB 参数经 `app.db.connection.jsonb(value)` 包装），每个操作为一个单语句事务（失败自动回滚保留旧行）。
   - 档案：`get_profile` `SELECT profile ...` 返回 dict 或 None；`get_all_profiles` `SELECT user_id ... ORDER BY user_id` 返回 `[{"user_id": ...}]`；`create_or_update_profile` 先 `validate_user_id`（非法 id 抛 `PointLibraryException INVALID_USER_ID` 且不写行）再 upsert `{"user_id": user_id, **profile_data}` 返回 True；`store_profile_document(user_id, doc)` 先 `validate_user_id`（非法 id 同样抛 `INVALID_USER_ID` 且不写行），再原样 upsert 传入的 JSON 可序列化 `doc`（不筛选/不补字段，供 seed 与测试构造精确文档，例如保留非字符串 `created_at`/`updated_at` 以覆盖读取容错）；`legacy_profile_document(user_id, payload)` 为 `app/db/documents.py` 纯函数，复刻旧 `_load_all_data` 转换（`user_profile` 非 dict 视 `{}`、`basic_info` 非 dict 视 `{}`、`name/phone/email` 取 basic_info、`education`/`skills`/`honors` 缺省 `[]`、`PROFILE_EXTRA_KEYS` 存在才复制、不复制 `created_at`/`updated_at`），供 seed 与既有容错测试使用。
   - 点库/快照：`load_*` 先 `validate_user_id` 再查行返回 `data` 或 None；`save_*` 校验后 `INSERT ... ON CONFLICT (user_id) DO UPDATE SET data=EXCLUDED.data, updated_at=now()`；`delete_*` 校验后 `DELETE ... RETURNING user_id` rowcount→bool；保持同步静态方法签名。聊天会话 `get_chat_session`/`save_chat_session` 保留 async 签名，按 `session_id` upsert（不校验 user_id，session id 可含任意字符串）。
   - 点库备份：`backup_point_library(user_id)`（同步）先 `_encoded_user_id(user_id)`（非法 id 抛 `INVALID_USER_ID`，不转 `OSError`）；在单个事务内读取当前点库文档，无则返回 None；`name` 候选为 `f"{_encoded_user_id(user_id)}-{UTC时间戳(微秒)}.json"`，用 `INSERT ... ON CONFLICT (name) DO NOTHING RETURNING name`，若名称冲突（返回空）则在同一事务内依次尝试 `f"{_encoded_user_id(user_id)}-{UTC时间戳(微秒)}-{n}.json"`（`n` 从 2 到 5，后缀加在 `.json` 之前），全部耗尽仍冲突则转 `OSError`；插入成功返回 `name`；除 `PointLibraryException` 外的任何数据库/存储异常（含重试耗尽）统一转 `raise OSError(str(exc)) from exc`（保持 service 的 `except OSError` → `BACKUP_FAILED` 与“备份失败不写入”契约；捕获宽泛异常是因为 psycopg 错误不是 OSError 子类）。**不新增** `list_point_library_backups` 生产 API；测试通过 `tests/db_helpers.py` 直接查 `point_library_backups` 表。
   - `delete_user`：保留非法 id 记 warning 返回 True 且不执行任何 SQL；合法 id 时 `logger.info`，依次独立 `try/except Exception`：删除档案行、删除点库行、删除简历快照行（每项各自事务；一项失败只记 error 不影响其余，返回 True）；不删除 `point_library_backups`、不删除账号（保持现有语义，账号治理在 C）。
   - 放弃：把 `_memory_storage` 保留为写穿缓存（多进程/重启/一致性风险）；删除用户时顺带删 backups/账号（改变现有契约且跨入 C 范围）；为测试新增列举备份的生产方法（无调用方、形状未定，未来恢复功能到来时再设计）。

6. **LLM 用量：结构化事件表，record 永不抛错，summarize 聚合形状不变**
   - `database.py` 提供 `insert_llm_usage(row: dict)` 与 `summarize_llm_usage(purpose: Optional[str]) -> dict`；`llm_usage.record` 保留原字段计算/估算/成本逻辑与 16 键 `row`（`time` 为 UTC ISO 字符串），调用 `insert_llm_usage`，`except Exception` 只 `logger.warning("LLM usage record not written: %s", type(exc).__name__)`（不输出连接串/凭据）；`summarize` 调 `summarize_llm_usage` 返回 `{"calls": int, "prompt_tokens": int, "completion_tokens": int}`，`purpose` 为空统计全部，否则 `WHERE purpose=%s`，`COALESCE(SUM(...),0)`。
   - 时间列 `"time" timestamptz` 由 PostgreSQL 解析 ISO 字符串；`cost` 用 double precision 保存原 `round(...,6)` 值；不存 prompt/answer 文本（与旧约束一致）。
   - 测试：改写 `test_llm_usage.py` 与各调用点测试用 `usage_rows()` 查询数据库行断言字段与统计；数据库失败不抛错用 monkeypatch `database.insert_llm_usage` 抛异常验证。

7. **演示数据 seed：白名单、幂等、显式开关，不迁移本地运行数据**
   - `backend/app/db/seed.py`（只依赖 `app.db.connection`/`app.db.documents`/`app.db.ids`）：`DEMO_PROFILE_FILES` 规则——文件名匹配 `user_demo_*.json` 或精确等于 `user_fullstack_001.json`、`user_foauujth.json`；`chat_sessions.json` 始终作为会话种子。`seed_demo_data(source_dir: Optional[Path] = None) -> dict` 同步函数：
     - 读取 `source_dir`（默认 `settings.DATA_DIR`）中白名单文件；单文件 JSON 解析失败或结构非法记 warning 跳过，不中断其他文件；`source_dir` 不存在时抛 `RuntimeError("data directory not found")`（由 CLI 转固定错误与退出码 1）。
     - `user_id` 解析顺序：顶层 `payload.get("user_id")` → `payload["user_profile"].get("user_id")`（若 dict 且非空）→ 文件名主干（仅当文件名以 `user_` 开头）；这是对既有行为的健壮实现（现有 6 个演示文件顶层 `user_id` 均合法且与文件名一致，不声称修复旧加载器跳过 `user_demo_showcase.json`）；`validate_user_id` 失败跳过；用 `legacy_profile_document` 生成文档后 `INSERT INTO user_profiles ... ON CONFLICT (user_id) DO NOTHING`；返回 inserted/skipped 计数；
     - `chat_sessions.json` 读到 dict 时逐 `session_id -> data` `INSERT INTO chat_sessions ... ON CONFLICT (session_id) DO NOTHING`（文件不存在/非 dict 跳过）；
     - 不读取 `accounts.json`、`point_library/`、`resumes/`、`llm_usage.jsonl`、随机 `user_*.json`；不修改源文件。
   - `python -m app.db.seed`（`__main__` 入口，按 Decision 10 契约输出/退出）执行并打印 `profiles inserted=N skipped=M chat_sessions inserted=K`（不打印档案内容）。
   - `FLUXCV_SEED_DEMO_DATA`（`Settings` bool 字段，默认 False）；lifespan 顺序：`ensure_schema()` → `seed_demo_data()`（开关 true 时）→ `ensure_demo_account()`；`docker-compose.yml` 为 backend 设置 `FLUXCV_SEED_DEMO_DATA: "true"`。测试默认 `FLUXCV_SEED_DEMO_DATA=False`（conftest 不自动 seed，保持既有测试用户数据空白）；seed 专项测试构造临时目录或复制源文件并断言；全部真实演示文件验证只在测试中把文件只读复制到 `tmp_path`（不得写 `backend/data`），阶段 5 QA 只读 `backend/data` seed 到测试库。
   - Compose seed 来源说明：backend 镜像 `COPY backend/data ./data`，`backend-data:/app/data` 命名卷首次创建时由 Docker 从镜像目录初始化，因此全新卷含 7 个演示 JSON，seed 可导入（6 档案 + 4 会话）；若已有旧卷缺少演示文件，seed 返回 0 并记录 warning，不中断启动（README 说明运维补救方式：只读挂载/复制演示文件后重跑 `python -m app.db.seed`）。
   - 放弃：启动时默认自动 seed（测试与空库部署语义不可控，显式开关/CLI 更清楚）；把演示 JSON 转成数据库脚本硬编码进仓库（重复数据源难维护）；把旧 `_load_all_data` 的整体扫描保留为 runtime 兼容（会导入本地随机用户数据，违背“运行数据不迁移到生产”）。

8. **测试隔离：强制 `_test` 库、逐测试 TRUNCATE、文件断言改数据库断言**
   - `tests/conftest.py`（导入顺序固定）：
     - 导入 app 前解析 `FLUXCV_TEST_DATABASE_URL`；未设置时默认 `postgresql://postgres@127.0.0.1:5432/fluxcv_test`；**不读取** `FLUXCV_DATABASE_URL`；用 `urllib.parse.urlsplit(...).path.lstrip("/")` 校验库名以 `_test` 结尾，否则 `RuntimeError` 拒绝运行（错误不含完整 URL/密码，防误清业务库）。设置 `os.environ["FLUXCV_DATABASE_URL"] = test_url` 后再导入 `app.config`/`app.database`/`app.main`，并把 `FLUXCV_DATABASE_URL`、`FLUXCV_SEED_DEMO_DATA` 加入 `_CONFIG_FIELDS`/`_ENV_VARS` 恢复列表；默认 `settings.FLUXCV_SEED_DEMO_DATA = False`。
     - 保持临时 `DATA_DIR`（仅文件产物如上传 Logo 与 seed 源测试用）与空 `FLUXCV_ENV_FILE`、清空 `FLUXCV_API_KEY`、断言 `database.DATA_DIR == _TMP_ROOT / "data"`（仍确保不会碰 `backend/data`）。
     - 会话级 autouse fixture `_prepare_database`（依赖 app 导入）调用 `apply_migrations()`；失败时用固定提示（提示检查 `FLUXCV_TEST_DATABASE_URL` 或默认本机测试实例，不打印 URL/密码）让测试会话报错；`pytest_sessionfinish` 调用 `close_database()`。
     - autouse 函数级 fixture `_clean_database(_restore_config)`（声明依赖 `_restore_config`，保证先恢复配置再清库）：每个测试开始前执行单条 `TRUNCATE TABLE accounts, user_profiles, point_libraries, point_library_backups, resume_snapshots, chat_sessions, llm_usage_events RESTART IDENTITY`（不动 `schema_migrations`）；**不在结束时重复清库**。现有显式删除 `accounts.json` 等文件清理夹具删除或改为无操作。
     - lifespan 行为固定：测试默认 `FLUXCV_SEED_DEMO_DATA=False`、演示账号开关默认关闭，因此 `with TestClient(app)` 触发的 lifespan 只做幂等 `ensure_schema()`、不 seed、不建演示账号，退出时 `close_database()`（下次访问自动重建池）；无 `with` 的 `client` fixture 不触发 lifespan，依赖 conftest 已迁移。两种用法在默认配置下看到相同的空库状态（测试显式 monkeypatch 开关时按开关行为）。
     - 提供 `tests/db_helpers.py`：`usage_rows()`、`account_rows()`、`profile_documents()`、`point_library_row(uid)`、`resume_row(uid)`、`backup_rows(uid)`、`table_counts()`、`business_digest()` 等直接走 `app.db.connection.get_connection()` 查询/摘要，避免各测试重复写 SQL，不暴露生产 API。
     - 新增元测试 `test_db_isolation.py`：同一文件内前一个测试插入数据，后一个测试断言全部业务表为空，证明逐测试 TRUNCATE 生效。
     - 本地测试库配置写入 README 与 `.viberigor/rules/scopes/backend.md`：默认连接地址连不上时的报错提示设置 `FLUXCV_TEST_DATABASE_URL`；示例 `FLUXCV_TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:55600/fluxcv_test`（本机临时实例）或自建同名 `_test` 库；`python -m app.db.migrate`/测试命令给出 Windows PowerShell 与 Git Bash 等价写法。
   - 文件布局测试改造策略（按类别；每个改写文件必须保留原断言意图，阶段 5 在 `verification.md` 列改写清单与等价性说明）：
     - 直接读写 `accounts.json` 的测试（`test_accounts`、`test_ai_status`、`test_auth_api`、`test_demo_account`、`test_session_gate`、`test_token_service`）：删除文件清理/写入夹具，改为用 `accounts` 服务或 SQL 直接建记录/查行断言（例如检查 `password_hash` 不以明文存、`active_sessions` 行内容、`is_demo`）；原断言“文件不存在/存在”改为“表行存在/不存在”。
     - 读写 `user_*.json` 并调 `_load_all_data` 的测试（`test_known_issue_fixes`、`test_resume_profile`、`test_characterization`、`test_fixes_batch`、`test_database_startup`）：用 `legacy_profile_document(uid, payload)` + `store_profile_document(uid, doc)` 构造等价档案文档；需要测试非字符串时间戳时用 `store_profile_document` 写入精确文档（含 `created_at: 123`、`updated_at: {"x": 1}`），不让 `legacy_profile_document` 丢弃这些值；`test_fixes_batch` 的 `_save_user_data(bad_id)` 改为断言 `store_profile_document` 与 `create_or_update_profile` 对非法 id 抛 `PointLibraryException`/`INVALID_USER_ID` 且不写行；`test_database_startup` 重写为“导入模块不连库（子进程无 URL 也能 import）、迁移建表与幂等、seed 从 DATA_DIR 读取”。原按文件名编码/旧文件名并存路径的断言（`_legacy_user_path`/`_point_library_path`/`_resumes_path`）改为数据库隔离断言（大小写不同 user_id 行互不影响、备份 name 保留编码前缀）。
     - 点库/快照存储与 API 测试（`test_point_library`、`test_point_api`、`test_tag_migration`、`test_gap_fill`、`test_resume_snapshot`、`test_resume_source_api`、`test_resume_selection`、`test_resume_structure`）：文件存在/字节对比改为数据库行/文档 JSON 对比；备份断言用 `db_helpers.backup_rows(uid)`（断言备份行数据与原始文档、`name` 前缀编码）；失败写入保留旧值改为数据库失败注入（不可 JSON 序列化对象或 monkeypatch upsert 抛异常）后读行仍为旧值；`delete_user` 级联测试改为断言 `user_profiles`/`point_libraries`/`resume_snapshots` 行删除、其他用户与诱饵表/行不受影响；只读操作测试的 `_digest` 改为 `business_digest()`（相关表排序 JSON 摘要）或按行断言不变。
     - `llm_usage` 相关测试（`test_llm_usage`、`test_llm_call_sites`、`test_llm_config_routes`、`test_llm_gateway`、`test_llm_service_provider`、`test_resume_import_suggestion_tasks`、`test_legacy_cleanup`）：文件行读取改为 `usage_rows()` 查询；`DATA_DIR` monkeypatch 不再需要（逐测试 TRUNCATE 隔离）；写失败测试用 monkeypatch `database.insert_llm_usage` 抛异常；断言行字段集合/值/顺序（按 id 升序）与 `summarize` 结果。
     - `resume_import_*` 测试用 `DATA_DIR` 文件树快照断言“无额外写入/只读”的，改为 `business_digest()`/相关表行未变断言；若把文件放入 `DATA_DIR` 作为导入输入（上传 PDF 等临时文件）需核对真实用途，保留文件产物相关部分。
     - `test_resume_export`/`test_logo_upload`/`test_config_loading` 等只有 `DATA_DIR` 说明或文件产物断言（upload Logo）的保持不变，确认不依赖已移除 JSON 数据路径。
   - 新增测试文件：`test_db_migrations.py`（空库/重复迁移/版本表/缺 URL 失败/不可连失败且错误不含密码/迁移失败回滚与 CLI 契约）、`test_postgres_storage.py`（各表 CRUD/约束/JSONB 往返/失败保留旧值/不写数据文件/delete_user/备份/备份失败 OSError/不新增生产备份查询 API）、`test_demo_seed.py`（白名单/幂等/嵌套 user_id 解析/不导入随机用户/不覆盖已有/源目录缺失、CLI 契约）、`test_db_isolation.py`、`test_backup_db_scripts.py`（若 `pg_dump`/`pg_restore`/`psql` 不在 PATH 且无可用 `PG_DUMP`/`PG_RESTORE`/`PSQL` 覆盖则显式 `pytest.skip` 并写明原因；否则用真实临时 PostgreSQL 执行备份/恢复/篡改/缺失校验和/非空目标/损坏 dump 不留半恢复）。环境依赖跳过项在 `baseline.md` 与 `verification.md` 登记。

9. **部署：Compose 增加 PostgreSQL 服务，连接串与环境变量**
   - `docker-compose.yml` 新增：
     ```yaml
     postgres:
       image: postgres:18-alpine
       restart: unless-stopped
       environment:
         POSTGRES_USER: fluxcv
         POSTGRES_DB: fluxcv
         POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:?set POSTGRES_PASSWORD in .env beside docker-compose.yml}
       volumes:
         - postgres-data:/var/lib/postgresql
       healthcheck:
         test: ["CMD-SHELL", "pg_isready -U fluxcv -d fluxcv"]
         interval: 10s
         timeout: 5s
         retries: 5
       logging: json-file 10m/3
     ```
     说明：`postgres:18-alpine` 官方镜像 18 起 `PGDATA=/var/lib/postgresql/18/docker`、`VOLUME /var/lib/postgresql`，命名卷必须挂到 `/var/lib/postgresql`（挂 `/var/lib/postgresql/data` 会让真实数据落入匿名卷，容器重建/回退丢数据）。不发布 `ports`（仅 Compose 网络内可达）；不挂载 `deploy/config`。backend `depends_on` 增加 `postgres: condition: service_healthy`，environment 增加 `FLUXCV_DATABASE_URL: postgresql://fluxcv:${POSTGRES_PASSWORD}@postgres:5432/fluxcv` 与 `FLUXCV_SEED_DEMO_DATA: "true"`；`volumes` 增加 `postgres-data` 命名卷；backend 仍依赖 `deploy/config`、`backend-data`（文件产物与 seed 源）。
   - 根目录 `.env`（已忽略）同时保存 `DOMAIN` 与强随机 `POSTGRES_PASSWORD`（README 生成命令）；`deploy/config/.env` 不需要写 `FLUXCV_DATABASE_URL`（由 Compose 注入）；非 Compose 部署在 `backend/.env` 或进程环境设 `FLUXCV_DATABASE_URL`。
   - `deploy/config.env.example`/`backend/.env.example` 增加数据库配置说明与占位连接串（`FLUXCV_DATABASE_URL=postgresql://fluxcv:replace_me@127.0.0.1:5432/fluxcv` 与 `# FLUXCV_SEED_DEMO_DATA=false`），移除 Supabase 段。
   - 本地开发 README 增加启动 PostgreSQL（Docker 或本机）与创建库/设置 `FLUXCV_DATABASE_URL`、`python -m app.db.migrate`、`python -m app.db.seed`、测试库 `FLUXCV_TEST_DATABASE_URL` 步骤。
   - 放弃：把 postgres 数据卷并入 `backend-data`（数据库文件与上传文件混放，备份/权限/升级不独立）；给 postgres 映射 5432 到宿主（扩大公网攻击面，备份用 `docker compose exec`）；用 SQLite 替代（提案已定 PostgreSQL，且并发/JSONB/运维能力不符）。

10. **备份恢复：数据库 dump 脚本 + 既有文件产物归档脚本，运维命令契约定稿**
    - 命令契约表（所有命令的错误输出均不得包含连接串/密码；脚本错误前缀固定，退出码 0 成功、1 运行失败、2 用法错误）：

| 命令 | 语法与模式 | 必需环境/工具 | 成功输出与退出码 | 失败输出与退出码 |
|---|---|---|---|---|
| `python -m app.db.migrate` | 无参数 | `FLUXCV_DATABASE_URL` 非空、psycopg 可连库 | stdout `schema version: N`，退出 0 | 缺失 URL/不可连/迁移失败：stderr `migrate failed: <固定原因>`（不含 URL、密码、SQL 参数），退出 1 |
| `python -m app.db.seed` | 无参数，源目录为 `settings.DATA_DIR` | `FLUXCV_DATABASE_URL` 非空、psycopg 可连库、源目录存在 | stdout `profiles inserted=N skipped=M chat_sessions inserted=K`，退出 0（单个白名单文件缺失/非法只 warning 跳过） | 缺失 URL/不可连/数据库错误/源目录不存在：stderr `seed failed: <固定原因>`，退出 1 |
| `tools/backup-db.sh` | `backup-db.sh [BACKUP_DIR]`（默认 `<repo>/backups`）；`FLUXCV_DATABASE_URL` 非空走本地 `pg_dump` 模式，否则在仓库根走 `docker compose exec -T postgres` 模式；拒绝覆盖已有同名 dump 或 `.sha256` | 本地模式：`${PG_DUMP:-pg_dump}`（需与服务端版本兼容）与 sha256 工具（`sha256sum`/`shasum -a 256`/`openssl dgst -sha256` 任一）；Compose 模式：可用的 `docker compose` 与运行中的 `postgres` 服务 | 成对原子生成 `fluxcv-db-<UTC时间戳>.dump`（`--format=custom --no-owner --no-privileges`）与 `.dump.sha256`（`<hex>  <文件名>` 格式，`sha256sum -c` 兼容）；stdout 打印归档与校验和路径；退出 0 | stdout 不输出；stderr `backup-db: <原因>`（如 `connection string not set and compose unavailable`、`archive already exists`、`pg_dump failed`、`sha256 tool not found`）；清理临时文件且不留下半成品；退出 1（多于 1 个参数退出 2） |
| `tools/restore-db.sh` | `restore-db.sh <DUMP> <TARGET_URL>`（仅本地 URL 模式，无 Compose 分支；不默认覆盖任何库） | `<DUMP>` 与 `<DUMP>.sha256` 同时存在且校验匹配；`${PSQL:-psql}` 与 `${PG_RESTORE:-pg_restore}`（版本兼容）在 PATH；目标库存在且 public schema 表数为 0 | 先校验校验和，再 `psql` 空库检查，再 `pg_restore --no-owner --no-privileges --exit-on-error --single-transaction -d <TARGET_URL> <DUMP>`；stdout 仅 `restored <DUMP 文件名>`；退出 0 | 校验和缺失/不匹配、`psql`/`pg_restore` 缺失、目标查询失败或非空、恢复失败：stderr `restore-db: <固定原因>`（不含 URL/密码），不改变目标库（`--single-transaction` 回滚）；退出 1（参数不为 2 个退出 2） |
| `tools/backup-data.sh` / `tools/restore-data.sh` | 保持既有契约与行为（`DATA_DIR` 文件产物归档/恢复） | 既有依赖 | 既有行为 | 既有行为 |

    - `tools/backup-db.sh` 细节：`STAMP=$(date -u +%Y%m%dT%H%M%SZ)`；`DUMP_NAME=fluxcv-db-$STAMP.dump`；写临时 `$DUMP_NAME.tmp.$$` 与 `.sha256.tmp.$$`；本地模式 `pg_dump --format=custom --no-owner --no-privileges --file "$TMP" "$FLUXCV_DATABASE_URL"`（不把 URL 打印到 stdout/stderr；pg_dump 自身错误可能回显连接参数，脚本捕获失败只输出固定 `backup-db: pg_dump failed`）；Compose 模式在仓库根 `docker compose exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom --no-owner --no-privileges'` 重定向写临时文件（容器内本地 socket 免密，不把密码放命令行）；成对 `mv` 发布，校验和移动失败删除归档；`trap` 清理临时文件。
    - `tools/restore-db.sh` 细节：`sha256` 校验用与备份脚本相同的三选一工具（缺失工具 → 退出 1）；空目标检查用 `"$PSQL" "$TARGET_URL" -X -v ON_ERROR_STOP=1 -Atc "SELECT count(*) FROM pg_tables WHERE schemaname = 'public'"`，输出必须严格为 `0`；恢复用 `--single-transaction --exit-on-error` 保证失败不留半恢复状态；不使用 `to_regclass('schema_migrations')` 等其他多选方案；不实现 `--compose` 分支。
    - Compose 恢复步骤写 README（本机无法验证，目标主机演练）：停 backend → 主机校验 `.sha256` → `docker compose cp <DUMP> postgres:/tmp/<DUMP>` → `docker compose exec -T postgres sh -c 'dropdb -U "$POSTGRES_USER" "$POSTGRES_DB" && createdb -U "$POSTGRES_USER" "$POSTGRES_DB"'`（仅演练/恢复确认后执行，或先恢复到新库验证）→ `docker compose exec -T postgres pg_restore --no-owner --no-privileges --exit-on-error --single-transaction -U fluxcv -d fluxcv /tmp/<DUMP>` → 删除容器内临时文件 → 启动 backend（迁移幂等）→ `/api/health` 与抽样验证。
    - `tools/backup-data.sh`/`restore-data.sh` 保持现有行为与安全规则（说明：现在 `DATA_DIR` 只承载上传文件等文件产物与演示 seed JSON，数据库数据用 `backup-db.sh`）。
    - README 备份章节更新：Compose 备份 = `backup-db.sh`（auto 模式走 `docker compose exec postgres`）+ 归档 `backend-data` 卷（现有 docker run 方式）；恢复 = 停 backend → 数据库恢复（按上条；schema 版本较新需先部署匹配代码）→ 恢复 uploads 卷 → 启动后 `/api/health` 与抽样验证；未加密归档权限提示保留。
    - 演练（阶段 5/QA）：针对测试 PostgreSQL 支持实例（127.0.0.1:55600，PATH 前置 `D:\Postgres\bin` 或 `PG_DUMP`/`PG_RESTORE`/`PSQL` 显式指向 PG 18.6 工具）执行：准备含数据源库 → `backup-db.sh <tmpdir>`（`FLUXCV_DATABASE_URL` 指向源库）→ `sha256sum -c` → `createdb fluxcv_test_restore` → `restore-db.sh <dump> postgresql://postgres@127.0.0.1:55600/fluxcv_test_restore` → 对比 8 张表行数与抽样 JSON（`accounts`/`user_profiles`/`point_libraries`/`point_library_backups`/`resume_snapshots`/`chat_sessions`/`llm_usage_events`/`schema_migrations`）；篡改 `.sha256` 拒绝且目标未变；删除 `.sha256` 拒绝；非空目标库拒绝；损坏 dump 恢复失败且目标仍为空；脚本输出不含连接串/密码、无临时文件残留。本机无 Docker 则 Compose 分支只做静态断言与记录未验证。

11. **CI 与依赖：后端 job 增加 PostgreSQL service，替换驱动依赖**
    - `.github/workflows/ci.yml` backend job 增加 `services.postgres`（`postgres:18-alpine`，env `POSTGRES_USER=fluxcv`、`POSTGRES_PASSWORD=fluxcv_ci_password`、`POSTGRES_DB=fluxcv_test`，ports `5432:5432`，options `--health-cmd "pg_isready -U fluxcv -d fluxcv_test" --health-interval 5s --health-timeout 5s --health-retries 10`）；job 级 `env: FLUXCV_TEST_DATABASE_URL: postgresql://fluxcv:fluxcv_ci_password@127.0.0.1:5432/fluxcv_test`（不设 `FLUXCV_DATABASE_URL`，conftest 自己设置测试 URL；库名 `_test` 满足安全断言）；步骤顺序保持 Install → `pip-audit` → pytest（pytest 自动迁移测试库）。Action SHA 不变。CI runner 通常无 PostgreSQL 18 客户端工具，`test_backup_db_scripts.py` 会显式跳过（登记在 `baseline.md`，本地/目标主机阶段 5 实跑），不伪造通过。
    - `backend/requirements.txt`：Database 段改为 `psycopg[binary,pool]>=3.2,<4.0`（移除 `supabase>=2.3.0,<3.0.0`）；本地执行 `backend\venv\Scripts\python -m pip install -r requirements.txt pytest` 后 `pip-audit -r requirements.txt` 必须无已知漏洞。
    - 隐藏风险：`backend/venv` 已安装 psycopg 3.3.11；CI runner 上 `pip install psycopg[binary,pool]` 会装 `psycopg-binary`（manylinux wheel），需确认 `pip-audit` 与 Python 3.12 兼容；`pip-audit` 若报 psycopg 传递依赖（tzdata 等）按实际情况记录/升级。

12. **L4 迁移顺序、兼容窗口、停止条件与回退路径**
    - 发布状态前提：变更 A 只是本地交付（最后提交 `a5a3cdb`），生产尚未公网发布（无公网用户数据）；本次是首次引入 PostgreSQL，不存在生产 JSON 存量数据迁移。若在已有试验部署上执行，旧 JSON 数据按“不迁移”处理并保留原 `backend-data` 卷不动。
    - 迁移顺序（Compose 生产）：
      1. **预检与备份**：记录切换前 A 版本引用（commit `a5a3cdb` 与由该提交构建的镜像 tag/digest；建议在切换前打部署 tag）；若部署已有 `backend-data` 卷，用 `backup-data.sh` 归档；记录目标 PostgreSQL 镜像 digest（`docker image inspect --format '{{.Id}}' postgres:18-alpine`）；在根 `.env` 写入强随机 `POSTGRES_PASSWORD`；检查 `deploy/config/.env` 必需密钥。
      2. **先起数据库**：`docker compose up -d postgres`（或全量 `up -d --build` 按依赖顺序）；等待 `postgres` healthy；确认未向宿主发布 5432 端口；确认 `postgres-data` 卷挂载点在 `/var/lib/postgresql` 且 `docker compose exec postgres sh -c 'echo "$PGDATA"'` 为 `/var/lib/postgresql/18/docker`。
      3. **应用迁移 + seed**：新 backend 镜像启动（lifespan `ensure_schema()` 版本 1）→ 按 `FLUXCV_SEED_DEMO_DATA=true` seed 6 个演示档案 + 4 个会话 → `ensure_demo_account()`（若配置开关/密码）；检查日志无连接串/密码、`/api/health` 200。
      4. **目标主机首次备份恢复演练（对外放量前硬门槛）**：在目标主机按 Decision 10 Compose 步骤执行一次备份 → 恢复到全新临时库（或重建空库）→ 校验 8 张表行数与抽样 JSON → 重启 backend 后数据仍在 → 再切回正式库；并按检查点查询 `schema_migrations` 有版本 1；`user_profiles`/`chat_sessions` 行数 = seed 预期（6/4，重复启动不增加）；`accounts` 含演示账号（若启用）；通过 HTTPS 冒烟注册/登录/写档案/创建点库与简历快照/重启 backend 后数据仍在；`/api/profiles`（管理令牌）列出预期用户；验证备份脚本能生成 dump。
      5. **对外放量**：本变更不引入功能开关；切换即全量（To C 小规模首发前无流量）。如需在已有域名环境切换，先停旧 backend 再起新版，缩短窗口并完成检查点 4。
    - 兼容窗口：schema 迁移 001 只新建表，向后兼容；代码层不保留 JSON 读写回退/双写，B 代码只认 PostgreSQL。旧 A 镜像与 B 镜像对同一部署不兼容（A 写的 JSON 数据 B 不读；B 写的数据 A 不读），因此切换是单向的、无重叠读写窗口；旧 `backend-data` 卷保留为文件产物与回退数据，不被 B 修改数据库文件（仅继续写 `uploads/logos` 与不写数据 JSON）。`FLUXCV_DATABASE_URL` 变更需重启 backend（连接池在首次连接时按配置建立）。
    - 停止条件（任一触发即停止推进并回退）：lifespan 连接/迁移报错或迁移版本不匹配；backend 健康检查连续失败；检查点 4 任一失败（seed 行数不符、API 冒烟失败、数据不持久、目标主机备份恢复演练失败）；`pip-audit` 有未处理漏洞；本机备份演练失败；出现数据丢失/跨用户读写（权限回归）。
    - 回退路径：
      - 代码回退：保留切换前记录的 A 版本镜像/commit（A 最后提交为 `a5a3cdb`，切换前打部署 tag 或记录实际镜像 digest）。回退时 `docker compose down` 停新栈（保留 `postgres-data` 卷不删），部署 A 镜像并用原 `backend-data` 卷启动；A 继续按 JSON 文件读写，回退后 B 期间写入 PostgreSQL 的新账号/数据不可见于 A（预发布无真实用户；若已有试验用户需人工说明/不自动回写，且需告知 B 期间新数据不会回到 A）。A 镜像回退演练列为本机未验证项（无 Docker），目标主机切换前按上述步骤确认镜像可启动。
      - 数据回退：数据库迁移 001 无破坏性 DDL，直接停用新服务即可；数据库保留供排查；如迁移中途中失败，事务已整体回滚，无半建表状态（advisory lock 事务自动释放）。`pg_restore` 回退到备份 dump 仅用于数据损坏场景（按 Decision 10 Compose 恢复步骤并在空库执行）。
      - 脚本改动回退：备份/恢复脚本为新增文件；`backup-data.sh`/`restore-data.sh` 行为保持不变，回退无需额外操作。
    - 风险与应对：

| 风险 | 应对 |
|---|---|
| 测试改造遗漏文件布局断言或错误放宽 | 全量 `pytest -q tests`（真实 PostgreSQL）逐个修复；新增数据库断言；审查重点看每个改写测试是否仍验证原行为，阶段 5 在 `verification.md` 列改写清单与等价性核对 |
| conftest 误连业务库清空数据 | 强制 `FLUXCV_TEST_DATABASE_URL`（或默认本机 `_test` 库），不读取 `FLUXCV_DATABASE_URL`，库名必须 `_test` 结尾；代码审查核对 |
| 连接池在测试 lifespan/多线程下泄漏或关闭后不可用 | `close_database()` 把全局池置 None；`_get_pool` 加锁惰性重建；`pytest_sessionfinish` 关闭；QA 重启服务验证 |
| psycopg 多语句/JSONB/类型适配与锁行为不符预期 | 迁移 SQL 拆为语句列表逐条执行；先写迁移/往返测试在真实 PG 18 验证；必要时显式 Jsonb；遵循官方文档 |
| 账号唯一性/会话更新并发错乱 | 数据库唯一约束 + 原子 JSONB 更新 SQL/事务 + 按约束名区分冲突；测试覆盖重复创建与直接 SQL 插入冲突 |
| 点库备份失败语义变化（psycopg 异常不是 OSError） | `backup_point_library` 捕获数据库异常转 `OSError`；备份名称冲突不误报失败；保留 `BACKUP_FAILED` 且不写入测试 |
| 演示 seed 把本地随机用户数据带进生产 | 文件名白名单 + user_id 校验 + 测试验证随机 `user_*.json` 被忽略 |
| 备份 dump 不含数据/恢复被部分覆盖 | 实库演练 dump→新库 restore→行数/抽样比对；restore 强制校验和、目标空库检查、`--single-transaction`；失败非 0 退出 |
| 本机无 Docker/Caddy/远端 CI；目标主机未验证 PG18 镜像与卷布局 | 静态断言 Compose/CI 配置并如实记录 `docker compose up`、真实 postgres 容器、GitHub Actions 首跑、A 镜像回退演练未验证；目标主机放量前按迁移顺序检查点 4 强制演练并记录镜像 digest；不伪造通过 |
| 测试耗时增加（逐测试 TRUNCATE + bcrypt 等） | TRUNCATE 单语句约毫秒级；全量 pytest 记录实际耗时与基线对比；只测试开始前清一次 |
| 旧本地运行数据用户升级后看不到 | 提案已确认生产不保留；README 明确说明本地开发需重新注册/seed，旧 JSON 不再读取 |
| 日志泄露连接串 | 连接错误固定文案不含 URL；logger 只输出状态；CLI/脚本错误固定前缀；测试断言错误信息/脚本输出不含密码；代码审查核对 |

## Testing / Verification Strategy

- 单元/集成（pytest against PostgreSQL）：迁移幂等/版本表/缺配置失败/失败回滚；表约束与 JSONB 往返；账号认证/会话/改密/演示账号/`user_id` 冲突；档案更新与容错；点库 CRUD/标签迁移备份失败不写/备份名称冲突；快照/源码/导出/导入；用量字段与统计/写失败不抛；delete_user 隔离；seed 白名单/幂等/不覆盖；测试隔离元测试；并发/直接 SQL 约束等价场景。
- 文件产物回归：Logo 上传仍写 `DATA_DIR/uploads/logos`；`backup-data.sh`/`restore-data.sh` 回归演练（含 SHA-256/非空目标/链接拒绝）。
- 数据库备份恢复演练（真实 PG 18 支持实例）：按 Decision 10 步骤执行 `backup-db.sh`（URL 模式）→ 校验和 → 新库 `restore-db.sh` → 8 表行数与抽样比对 → 篡改/缺失校验和拒绝 → 非空目标拒绝 → 损坏 dump 不留半恢复；`test_backup_db_scripts.py` 在本机/具备客户端的实例运行，CI 无客户端时显式跳过并登记；Compose 恢复步骤只作静态断言与目标主机演练项记录。
- QA（真实服务）：单 worker uvicorn 指向临时测试 PostgreSQL 与隔离 `DATA_DIR`/临时 ENV；脚本走 API 注册/登录/改密、档案、点库（含标签迁移产生备份）、简历快照、用量、管理 `/api/profiles`、演示账号（env 开关）、seed（`FLUXCV_SEED_DEMO_DATA=true` 或 CLI），停止并重启服务验证数据持久化与迁移/seed 幂等；确认进程日志无连接串/密码。
- 静态/文档：解析 `docker-compose.yml` 断言 postgres 服务/健康检查/卷挂载 `/var/lib/postgresql`/无 ports/backend 依赖与 env/命名卷；解析 `ci.yml` 断言 postgres service 与 `FLUXCV_TEST_DATABASE_URL`；`pip-audit`；静态断言 psycopg 导入边界与模块无循环导入；README/API/env 示例/架构/规则与正式规格一致性自检。
- 阶段 4/5 可复制验证命令与预期（PowerShell 与 Git Bash 等价；本地实例 `FLUXCV_TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:55600/fluxcv_test`）：
  - 单文件/新增测试：`cd backend; $env:FLUXCV_TEST_DATABASE_URL='postgresql://postgres@127.0.0.1:55600/fluxcv_test'; .\venv\Scripts\python -m pytest -q tests/test_db_migrations.py tests/test_postgres_storage.py tests/test_demo_seed.py tests/test_db_isolation.py`，预期全部 passed；备份脚本测试追加 `$env:PATH="D:\Postgres\bin;$env:PATH"` 并运行 `tests/test_backup_db_scripts.py`，预期 passed（工具缺失时显式 skipped）。
  - 全量基线：`cd backend; $env:FLUXCV_TEST_DATABASE_URL=...; .\venv\Scripts\python -m pytest -q tests`，预期原基线 `1549 passed, 1 skipped` 不减少、加上新增用例全部 passed（条件跳过项与基线 1 个 skipped 分别记录具体数字与原因；实际数字写入 `verification.md`/`baseline.md`）。
  - 改写测试等价性：阶段 5 对 `git diff` 中每个改写测试文件逐项列出“原断言意图 → 新断言”，确认未放宽或删除行为覆盖，写入 `verification.md` 表格。
  - 依赖与脚本：`.\venv\Scripts\python -m pip-audit -r requirements.txt` 退出 0 无已知漏洞；`bash tools/backup-db.sh` 与 `restore-db.sh` 演练命令及结果写入 `verification.md`；命令契约测试覆盖退出码/stdout/stderr 不含连接串。
  - 部署/CI：解析 YAML 的静态断言命令与结果写入 `verification.md`；目标主机/真实 Docker 项在 `verification.md` 标记未验证并列入放量前检查点 4。
- 未覆盖项如实记录：真实 `docker compose up`、Docker 内 `postgres:18-alpine`（体积/卷/digest）、Compose 恢复步骤、A 镜像回退演练、远程 GitHub Actions 首跑（无 Docker/未推送）、CI 无 PG18 客户端时的条件跳过项。

## Internal Review Checkpoint

- 阶段 2 完成后由独立评审（子 agent 只读）按清单审查本设计：表结构/约束、事务与并发、JSONB/类型适配、迁移/回退/L4 检查点、测试隔离安全、备份恢复安全、与既有契约一致性、是否过度设计；问题按必须/建议/可选分级并据此修订设计或记录理由。
- 第 1 轮评审结论：3 条必须解决（受影响正式规格清单不全、`restore-db.sh` 契约未定稿、`postgres:18-alpine` 卷路径错误）、12 条建议解决（模块依赖/psycopg 边界、命令契约、账号唯一冲突区分、点库备份契约、回退 commit/镜像 digest、目标主机演练门槛、测试夹具顺序/lifespan、测试默认连接与说明、改写断言等价性、检查点与命令、restore 脚本最小化、移除仅供测试的生产 API）、4 条已查无异议。本修订版已逐条处理（见对应 Decisions 1/3/4/5/8/9/10/12 与上文规格清单）。同一评审者复审结论：通过，3 条必须项均关闭、12 条建议已落实、无新必须项；并采纳其 2 条残留建议——R-1 由 `app/db/connection.py` 提供 `jsonb(value)` 包装函数供 `database.py`/`seed.py` 使用，避免越界 import `Jsonb`；R-2 备份名称冲突重试后缀加在 `.json` 之前（`-2`..`-5`），耗尽统一转 `OSError`。

## Decisions Log / Open Questions

- 已确定：PostgreSQL 唯一存储；psycopg3 同步池；模块边界（`app/db` 单向依赖、仅 `app/db` import psycopg）；JSONB 文档 + 账号/用量结构化；advisory lock 版本迁移 + 启动自动迁移 + CLI（SQL 语句列表逐条执行）；演示 seed 白名单幂等且默认不自动开；不迁移本地运行数据；conftest 强制 `_test` 库 + 逐测试 TRUNCATE（单次清理） + 固定夹具顺序/lifespan 默认无 seed；Compose 增加 postgres 不暴露宿主端口、卷挂载 `/var/lib/postgresql`；`backup-db.sh` URL/Compose 两模式、`restore-db.sh` 仅单一 URL 模式且强制校验和/空目标/单事务；保留文件产物脚本；CI 增加 postgres service；15 个正式规格能力同步清单。
- 待实际环境确认（不阻塞本地开发）：目标主机首次 `docker compose up`、`postgres:18-alpine` 实际 digest 与 `PGDATA`/卷内容、Compose 备份恢复步骤与 A 镜像回退演练；远端 GitHub Actions 首跑；本机演练使用 `D:\Postgres\bin`（PG 18.6）客户端工具。
