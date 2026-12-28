---
modules: [backend/storage, backend/db, backend/tests, deploy/docker-compose, ci/github-actions, tools/backup-restore, workflow/spec-sync]
tags: [PostgreSQL, psycopg3, ConnectionPool, JSONB 键序, created_at, 单调时间戳, advisory lock, schema_migrations, 演示数据 seed, ON CONFLICT DO NOTHING, SELECT FOR UPDATE, 并发竞态, TRUNCATE RESTART IDENTITY, FLUXCV_TEST_DATABASE_URL, _test 库保护, OSError 语义, unique_violation_constraint, pg_dump, pg_restore, single-transaction, sha256sum, 测试改写等价性, 正式规格同步, Windows PostgreSQL, 未验证项]
problem_type: 架构
---

# 经验记录：postgres-storage

## 现象

- 存储从本地 JSON/内存迁移到 PostgreSQL 后，原先按文件/列表顺序断言的测试（点库创建顺序、`snapshot` 顺序、简历列表“最新保存的在前”、结构/选点顺序）在 JSONB 读写后顺序不稳定；同一进程内连续创建的多条记录还可能出现相同微秒时间戳，排序出现并列。
- 点库备份失败路径原先依赖文件系统异常 `OSError`（`point_library.service` 捕获 `OSError` 转 `BACKUP_FAILED`）；换成 psycopg 后数据库异常不是 `OSError` 子类，若直接上抛会绕过既有错误映射。
- 两个服务进程同时启动时，`ensure_demo_account` 原先 `SELECT ... FOR UPDATE` 在演示账号行不存在时锁不到任何行，两个进程都走 `INSERT`，后到者因 `username_lower` 或 `user_id` 唯一约束失败，启动报错而非幂等同步已有行。
- 测试夹具在迁移到真实 PostgreSQL 时出现多处隐性耦合：`conftest.py` 若在导入 `app.config` 后才设置 `FLUXCV_DATABASE_URL` 会读错配置；子进程测试（`test_llm_service_provider.py`）未显式传测试库连接串会回落到默认库；`test_config_loading.py` 在 Windows NTFS 上重写同大小文件时 mtime 粒度导致既有刷新用例偶发失败；`test_tag_migration.py` 带 UTF-8 BOM 影响文件解析。
- 独立代码审查在测试全绿后仍发现 5 个测试改写等价性缺口：API 写入路径不生成旧 JSON 文件的覆盖缺失、项目删除用例退化、档案非对象根读取容错丢失、建议任务业务摘要未排除用量表、`_read_twice` 未跨连接池重启验证持久化。
- 备份/恢复脚本：`pg_dump`/`pg_restore` 失败时工具自身可能回显连接参数；恢复必须先校验 `.sha256` 再连接目标库，空库检查必须严格返回 `0`，损坏 dump 的恢复必须依赖单事务回滚；`tools/backup-db.sh`/`restore-db.sh` 在 Git 索引里最初是 `100644` 缺可执行位。
- 本机 5432 端口的 PostgreSQL 18 服务为 `scram-sha-256` 且无已知凭据；无法直接连库跑测试。本机没有 Docker/Caddy，真实 Compose、`postgres:18-alpine` 容器、Caddy/ACME 与远程 GitHub Actions 均无法本地验证。
- 规格同步涉及 16 个能力（新建 `data-storage` + 15 个修改），合并前旧正式规格中散布大量文件存储表述；既有 `.viberigor/specs/resume-editor/spec.md` 的未点名需求 `编辑模式优化（P0+P1）` 本身无 `SHALL`/`MUST` 且使用 `##### Scenario:`（同步前遗留）。

## 根因

- PostgreSQL `jsonb` 会规范化对象键顺序（不保留 Python 写入时的插入顺序），把项目/点/快照等整文档存入 JSONB 后，再次读出的 dict 键序不再可靠，依赖字典键序或时间戳并列来恢复业务顺序就会退化。业务规格要求创建顺序/最新在前，因此必须把顺序依据落到可排序字段上。
- `point_library.service` 与 `resume_snapshot.service` 的 `_now()` 直接取当前时间，连续写操作可能落在同一微秒；用 `created_at` 排序时并列导致顺序不确定，用 `created_at` 恢复创建顺序时也无法区分先后。
- psycopg 的数据库异常继承自 psycopg 自己的异常体系，不继承 `OSError`；既有“备份失败不写入并返回 `BACKUP_FAILED`”契约是通过捕获 `OSError` 实现，存储替换后异常类型边界未同步。
- `SELECT ... FOR UPDATE` 只能锁定已存在的行，缺失行不会产生锁；两个并发事务都读到空结果后都执行 `INSERT` 是经典的“先查后插”竞态，必须用唯一约束配合 `ON CONFLICT` 或可重试的锁定顺序处理。
- 测试改造的等价性不能由“新测试全绿”证明：旧测试对“文件不存在/文件不变/失败保留旧文件”的断言在改为数据库摘要或行断言时，容易弱化为更大范围的摘要或遗漏某些入口（如只在存储层测试无文件，却未覆盖 API 写入路径）；只读断言若摘要未排除允许追加的 `llm_usage_events`，则会把合法写入误判为失败或让断言退化。
- `pg_dump`、`pg_restore`、`psql` 的错误文本包含服务端/连接诊断信息，直接透传到 stderr 可能泄露连接串、用户名或密码；`pg_restore` 若不加 `--single-transaction --exit-on-error`，中途失败会留下部分表/半恢复状态；校验和若在连接之后才检查，会先对目标库建立连接甚至误操作。
- 临时测试 PostgreSQL 需要可信本地连接：`initdb --auth=trust` 建立独立数据目录并指定非默认端口，可在不改动宿主 5432 服务和凭据的前提下运行真实 PG 18 测试；Windows 下 Git Bash 脚本还需要把 `D:\Postgres\bin` 与 `D:\Git\usr\bin` 放在 `PATH` 前面，否则找不到 PG 工具或 `grep`/`sed`。
- 正式规格同步前正式规格与代码不同步是流程门禁阻断项；规格增量与正式规格的合并必须以“需求标题匹配 + 逐字节比对修改需求块 + 未点名需求及顺序不变”验证，不能只靠人工目测。

## 失败的尝试

- 试图依赖 JSONB 保留对象键顺序，或用扩大摘要/放宽顺序断言让改写后的测试通过：与 `resume-snapshot`/`resume-structure`/`resume-selection` 的既有正式规格语义冲突；最终恢复严格顺序断言，并在读取服务按 `created_at` 排序 + `_now()` 严格递增解决。
- 认为“全量 pytest 通过 + 独立审查代码无 CRITICAL”就等价于测试改造无遗漏：审查仍找出 5 个行为覆盖缺口；改为逐文件列出“原断言意图 → 新断言”的等价性表，并针对缺口补独立用例（API 写入路径、非对象根档案、跨连接池重启等）。
- 恢复脚本先连接目标库再校验校验和，或只靠文件扩展名判断校验文件：会先触碰目标库或在缺校验和时产生副作用；改为先校验 `.sha256` 存在且匹配、再 `psql` 空库检查、最后 `pg_restore --single-transaction`。
- 依赖 5432 端口本机 PostgreSQL 服务跑测试：scram 无凭据且当前用户非管理员；改用 `initdb --auth=trust` 在 `%TEMP%\opencode\fluxcv-pgdata` 启动 127.0.0.1:55600 临时实例（PostgreSQL 18.6）并创建 `fluxcv_test`。
- 直接调用不带 PATH 的 `bash` 运行脚本或提交信息检查脚本：Git Bash 下缺 `grep`/`sed`/PostgreSQL 工具，报 `command not found`；改为在调用前把 `D:\Postgres\bin;D:\Git\usr\bin` 前置到 `PATH`。
- 试图在同步阶段顺手改既有 `resume-editor` 未点名需求的格式问题：违反“规格变更没提到的内容与同步前一致”，且会让同步报告与增量无法逐项对齐；保留原样并如实写入同步报告。

## 有效的方案

- **分层与导入边界**：`backend/app/db/` 拆为 `ids.py`、`documents.py`、`connection.py`、`migrations.py`、`migrate.py`、`seed.py`，`__init__.py` 保持为空；`psycopg`/`psycopg_pool`/`Jsonb` 只在 `app/db/connection.py` 导入，其他模块经 `jsonb(value)`、`get_connection()`、`close_database()`、`unique_violation_constraint(exc)` 访问；`app/db/*` 不反向 import `app.database`/`app.services`/`app.modules`/`app.routes`；`database.py` 重导出既有校验/常量保持调用方 import 路径不变；静态测试锁定边界。
- **连接与快速失败**：进程级同步 `psycopg_pool.ConnectionPool`（`min_size=1`、`max_size=10`、`row_factory=dict_row`、`connect_timeout=5`、惰性打开超时 10s、线程锁保护）；`FLUXCV_DATABASE_URL` 从配置去空白读取，缺失/空白与连接失败都抛固定 `RuntimeError`（不拼接 URL、不记录密码/原始连接错误文本，原始异常保留 `__cause__`）；模块导入不连库；lifespan 退出调用 `close_database()` 关闭并清空池，下次访问自动重建。
- **迁移**：`migrations.py` 用单事务 + `pg_advisory_xact_lock(MIGRATION_LOCK_KEY)`，`schema_migrations` 记录版本，`MIGRATIONS` 每条 DDL 独立语句逐条 `conn.execute`，失败整体回滚；启动时 `ensure_schema()` 幂等执行，`python -m app.db.migrate` 共用入口并按契约输出 `schema version: N`（失败 `migrate failed: ...` 退出 1）；不修改已发布迁移，后续能力追加新版本。
- **表与写入**：`accounts` 结构化主键 `username_lower`、唯一 `user_id`、JSONB `active_sessions`；`accounts` 唯一冲突按约束名区分——`accounts_pkey` 转 `USERNAME_TAKEN` 409，`accounts_user_id_key` 自动 id 重试一次/显式冲突内部错误；`user_profiles`/`point_libraries`/`resume_snapshots`/`chat_sessions` 单行 JSONB upsert；`point_library_backups` 独立表并 `name UNIQUE`（冲突后缀 `-2`..`-5` 加在 `.json` 前，耗尽转 `OSError`）；`llm_usage_events` 16 列结构化，`record` 仍永不抛错、日志只记异常类型名。所有 SQL 参数化，JSONB 经 `jsonb(value)` 包装。
- **JSONB 顺序修复**：`point_library.service._load` 按记录内 `created_at` 恢复 `projects`/`points` 键序（缺失/非法值安全兜底）；`resume_snapshot.service.list_resumes` 按 `created_at` 倒序（更新不改创建时间）；两服务 `_now()` 维护模块级 `_last_now`，若当前时间 `<= _last_now` 则加 1 微秒，保证同进程严格递增。测试恢复严格的创建顺序/最新在前/点库顺序断言，不用放宽断言掩盖。
- **点库备份异常语义**：`Database.backup_point_library` 在事务内读当前点库（无行返回 None），插入备份名称 `ON CONFLICT (name) DO NOTHING RETURNING name` 冲突重试；除 `PointLibraryException` 外捕获宽泛异常统一 `raise OSError(...) from exc`，保持 `confirm_tag_migration` 的 `except OSError` → `BACKUP_FAILED` 且不写入旧契约；不新增仅供测试的生产备份查询 API，测试经 `tests/db_helpers.py` 查表。
- **演示 seed**：白名单仅 `user_demo_*.json`、`user_fullstack_001.json`、`user_foauujth.json` 与 `chat_sessions.json`；`seed_demo_data()` 只读 `settings.DATA_DIR`（可传源目录），单文件坏 JSON/非法结构只 warning 跳过，不读 `accounts.json`/点库/快照/用量/随机 `user_*.json`；`user_id` 解析顺序为顶层 → `user_profile.user_id` → 文件名主干，校验失败跳过；`ON CONFLICT DO NOTHING` 幂等、不覆盖已改档案；`FLUXCV_SEED_DEMO_DATA` 默认 false，lifespan 顺序 `ensure_schema()` → 可选 `seed_demo_data()` → `ensure_demo_account()`；`python -m app.db.seed` stdout `profiles inserted=N skipped=M chat_sessions inserted=K`。
- **演示账号并发**：`ensure_demo_account` 在事务内先 `INSERT ... ON CONFLICT DO NOTHING RETURNING username_lower`（同时覆盖 `username_lower` 与 `user_id` 唯一约束），返回空（已存在或并发先插入）时重新 `SELECT ... FOR UPDATE` 锁定已有行再走同步分支（只同步 `is_demo` 与密码不一致时的 `password_hash`，不动 `user_id`/`password_version`/`active_sessions`）；新增 barrier 强制并发测试 `test_accounts.py::test_ensure_demo_account_concurrent_startups_insert_once` 验证只插一行。
- **测试隔离**：`conftest.py` 在导入 app 前解析 `FLUXCV_TEST_DATABASE_URL`（默认 `postgresql://postgres@127.0.0.1:5432/fluxcv_test`，强制库名以 `_test` 结尾，绝不读取 `FLUXCV_DATABASE_URL`；错误不含完整 URL/密码），再用它设置 `FLUXCV_DATABASE_URL` 后导入 app，并把两个新环境变量加入配置恢复列表；会话级迁移一次；函数级每条测试开始前 `TRUNCATE TABLE accounts, user_profiles, point_libraries, point_library_backups, resume_snapshots, chat_sessions, llm_usage_events RESTART IDENTITY`（保留 `schema_migrations`），不在测试结束时重复清库；默认 `FLUXCV_SEED_DEMO_DATA=False`；`pytest_sessionfinish` 调 `close_database()`；新增 `tests/db_helpers.py` 统一行查询/业务摘要；`test_db_isolation.py` 验证逐测试清库；子进程测试显式传测试库 URL 与 UTF-8。
- **测试改写等价性**：对 44 个改写测试逐文件列“原断言意图 → 新断言”，保留原失败/负例/只读语义；补齐 5 个缺口（`test_api_writes_store_only_in_database_not_legacy_files`；`test_gap_fill.py` 项目删除用例恢复前后差异与排除 `point_libraries` 的摘要；`test_profile_non_object_root_reads_empty` + `profile_service.py` `isinstance(..., dict)` 防御；建议任务摘要排除 `llm_usage_events` 并保留仅追加一条用量行断言；`_read_twice` 两次读取间 `close_database()` 模拟重启），并清理 `test_tag_migration.py` UTF-8 BOM。
- **备份恢复脚本**：`tools/backup-db.sh [BACKUP_DIR]` 默认 `<repo>/backups`，多于 1 参数退出 2；URL 非空走本地 `pg_dump --format=custom --no-owner --no-privileges`，为空在仓库根走 `docker compose exec -T postgres`（密码只在容器环境变量，不进命令行）；`date -u` 生成 `fluxcv-db-<UTC时间戳>.dump`，写临时文件后与 `.dump.sha256`（`<hex>  <文件名>`，`sha256sum -c` 兼容）成对 `mv` 发布，拒绝覆盖既有文件，失败清理临时文件并输出固定脱敏 `backup-db:` 报错（`pg_dump` 自身错误文本不直接透传）。`tools/restore-db.sh <DUMP> <TARGET_URL>` 参数不为 2 退出 2；先检查 `.sha256` 存在且匹配（此前不连接目标库），再用 `psql -X -v ON_ERROR_STOP=1 -Atc ...` 空库检查输出严格为 `0`，最后 `pg_restore --no-owner --no-privileges --exit-on-error --single-transaction`，成功 stdout 仅 `restored <DUMP 文件名>`，失败固定 `restore-db:` 退出 1、不泄露 URL/密码；两个脚本索引文件模式改为 `100755`。
- **部署与 CI**：`docker-compose.yml` 新增 `postgres:18-alpine`（健康检查 `pg_isready`、命名卷 `postgres-data:/var/lib/postgresql`、不发布 `ports`、不挂 `deploy/config`、json-file 日志轮转），backend `depends_on.postgres.condition=service_healthy` 并注入 `FLUXCV_DATABASE_URL` 与 `FLUXCV_SEED_DEMO_DATA: "true"`；`.github/workflows/ci.yml` backend job 加 `services.postgres`（`fluxcv_test`，健康检查）与 job env `FLUXCV_TEST_DATABASE_URL`；`requirements.txt` 移除 `supabase`、新增 `psycopg[binary,pool]>=3.2,<4.0`；`config.py` 移除 `SUPABASE_URL`/`SUPABASE_KEY`/`has_supabase`。
- **规格同步**：新建 `.viberigor/specs/data-storage/spec.md`（Purpose 沿用 delta 原文，8 需求/27 场景），合并 15 个能力（整块替换修改需求、未点名需求与顺序逐字不变）；自检确认 16 个能力无变更标题/唯一 `## Requirements`/无重复空需求/修改需求含 `SHALL`/`MUST` 与场景/增量需求块逐字节一致；旧 JSON 存储表述扫描残留仅限导出 `.md`/`.txt`、上传/日志、`DATA_DIR` 产物与 seed 源、禁止创建/读取旧文件等合法语境；同步报告写入 `verification.md`。

## 验证证据

- 最终全量后端回归（HEAD `a98f100`，真实临时 PostgreSQL 18.6，`FLUXCV_TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:55600/fluxcv_test`）：`pytest -q tests` → `1665 passed, 1 skipped in 558.90s (0:09:18)`，退出码 0（输出 `%TEMP%\opencode\fluxcv-full-pytest-3.txt`）；相较原基线 `1549 passed, 1 skipped` 新增 116 项；唯一 skip 为既有 Windows POSIX 权限位用例 `test_model_config_service.py::test_atomic_write_uses_restricted_temp_permissions`。`test_backup_db_scripts.py` 本机 14 passed（含真实 PG 18.6 备份/恢复/负例）。
- 依赖与边界：`pip-audit -r requirements.txt` → `No known vulnerabilities found` 退出 0；`git diff --name-only bcd56aa..HEAD -- frontend` 为空；`git ls-files backend/data` 7 个演示 JSON 内容未变。
- 独立只读代码审查：代码/脚本 0 CRITICAL；唯一流程阻断（正式规格未同步）由阶段 6 同步 16 个能力后关闭；2 WARNING（脚本可执行位已修 `100755`、README/verification 占位已填）与 4 SUGGESTION 全部处理或记录取舍；等价性 5 缺口全部在 `a98f100` 补齐。
- 备份恢复演练（真实 PG 18.6）：源库 `fluxcv_test_drill` → `backup-db.sh` 生成 dump + `.sha256` → `sha256sum -c` OK → 恢复到空库 `fluxcv_test_restore`/`fluxcv_test_restore3` 退出 0、stdout 仅 `restored <文件名>`，对比 8 表行数与全部行内容 `ALL_TABLES_IDENTICAL`、源库未改；负例（篡改校验和、缺失校验和、非空目标、校验和匹配的损坏 dump）全部退出 1 且目标库保持空或原样；stdout/stderr 扫描不含连接串/密码/用户名，无临时残留。
- 真实服务 QA（单 worker uvicorn 127.0.0.1:8765、隔离库 `fluxcv_qa_test`、临时 `DATA_DIR` 只读复制 7 个演示 JSON 且全程哈希不变、空 `FLUXCV_ENV_FILE`）：`qa_postgres_flow.py` 64 项检查全部通过、退出 0（输出 `%TEMP%\opencode\fluxcv-qa-flow.out`）；覆盖 migrate/seed CLI 幂等、启动/重启幂等与 8 表行数稳定、注册/登录/登出/改密/旧令牌失效、档案/点库/标签迁移备份行/简历快照/结构/管理面/演示账号/用量落库、无旧 JSON 文件、日志无连接串与密钥。
- 规格同步：16 个能力逐条比对增量与正式规格均判定“已同步”（新建 `data-storage` 8 需求/27 场景，合并 15 个能力），同步报告见归档 `verification.md`。
- 未验证（如实记录，未伪造通过）：真实 `docker compose up`/`postgres:18-alpine` 容器/卷布局、Caddy/ACME 与 A 镜像回退演练（本机无 Docker/Caddy）、远程 GitHub Actions 首跑（未推送）、目标主机生产备份恢复演练、CI runner 无 PG 18 客户端时 `test_backup_db_scripts.py` 3 处条件 skip 的远端实跑；见归档 `verification.md`「未覆盖范围与未验证项」。

## 预防

- 把依赖对象键序或列表顺序的业务数据存入 JSONB 前，先为顺序建立可排序字段（如 `created_at`）并在读取时显式排序；同一进程连续写入的时间戳生成必须单调（`_now()`），避免同微秒并列；测试保留严格顺序断言，不因存储变化放宽语义。
- 存储迁移导致底层异常类型变化时，逐项核对所有 `except` 的边界（如 `OSError`/`ValueError`）与服务层错误映射，必要时在存储层转换并保留 `__cause__`；唯一约束冲突按约束名/列精确区分，不把所有数据库异常都映射为 409。
- 任何“查询后插入”的幂等初始化（演示账号、默认配置、固定种子）都要考虑并发启动：用 `INSERT ... ON CONFLICT DO NOTHING RETURNING` 或等价原子语句 + 重查锁定，并写 barrier 强制并发测试；不要以为 `SELECT ... FOR UPDATE` 能锁住不存在的行。
- 存储/测试改造完成后，不要只看“全量测试通过”；列出每个改写测试的“原断言意图 → 新断言”，重点核对负例（失败保留旧值、只读不改、无旧文件）、入口路径覆盖（API 与存储层都要有）以及摘要是否把允许变更的表排除干净；让独立审查者单独做等价性核对。
- 测试夹具必须在导入应用配置前设定测试库连接串，且永不回退读取生产连接串；强制库名 `_test` 后缀并拒绝非 `_test` 库；子进程测试显式传递测试连接串与 UTF-8；每个测试开始前 `TRUNCATE ... RESTART IDENTITY` 但保留 `schema_migrations`，会话结束关闭连接池；`close_database()` 后的再次访问要能自动重建池并有跨池持久化测试。
- psycopg 等驱动只在 `app/db/connection.py` 导入，业务层通过包装函数使用 `Jsonb`/连接/唯一冲突判定；加静态导入边界测试防止循环依赖和越界 import。
- 运维脚本安全契约：错误输出固定前缀、不透传工具原始错误文本、不打印连接串/密码；恢复先校验 `.sha256`（校验和文件格式需兼容 `sha256sum -c`）再连接，空库检查严格匹配 `0`，恢复使用 `--single-transaction --exit-on-error`；演练除正向 8 表内容一致外必须覆盖篡改/缺失校验和、非空目标、损坏 dump 四类负例；脚本在 Git 中保留 `100755` 可执行位。
- 没有真实 Docker/Caddy/远端 CI 时，只写静态断言与等价本地验证，并把未验证项明确列入 `verification.md` 与发布前检查；不得用“已配置/已通过”替代实际运行记录。
- 规格同步按“标题匹配 → 整块替换修改需求 → 逐字节比对增量 → 未点名需求与顺序不变 → 旧存储表述残留语境审查”自检；发现同步前遗留的格式偏差时记录并保留原样，不借同步顺手改未点名需求。
- 新增或修改正式规格后归档前，重新用脚本比对每个增量需求块与正式规格并确认 `tasks.md` 全勾选、目录文件齐全、目标归档目录不存在，再 `git add` 新文件后 `git mv` 整个需求目录；归档不修改目录内内容。
