# Tasks

## 1. 数据库基础设施与测试隔离

- [ ] 1.1 建立 `app/db` 纯函数模块并提供数据库配置字段
  - Files: `backend/app/db/__init__.py`, `backend/app/db/ids.py`, `backend/app/db/documents.py`, `backend/app/config.py`, `backend/tests/test_postgres_storage.py`, `backend/tests/test_config_loading.py`
  - Steps: 在 `test_postgres_storage.py` 先写 `validate_user_id`/`USER_ID_MAX_CHARS`/`_encoded_user_id` 与 `legacy_profile_document` 各转换分支（`user_profile`/`basic_info` 非对象、缺省列表、`PROFILE_EXTRA_KEYS` 仅存在时复制、不复制 `created_at`/`updated_at`）的失败测试；在 `test_config_loading.py` 写 `FLUXCV_DATABASE_URL` 去空白读取与 `FLUXCV_SEED_DEMO_DATA` 默认 false/解析测试；实现空的 `app/db/__init__.py`、`ids.py`、`documents.py`，在 `Settings` 增加两个字段及对应加载处理（尚不移除 Supabase 与新增连接）；写 `test_postgres_storage.py` 的导入边界初版（`__init__.py` 无导入、`app/db/*` 不 import `app.database`/`app.services`/`app.modules`/`app.routes`）。
  - Verify: 从 `backend` 运行 `.\venv\Scripts\python -m pytest -q tests/test_postgres_storage.py tests/test_config_loading.py`，全部 passed；`git diff --check` 无输出

- [ ] 1.2 实现 psycopg 连接池、幂等迁移 runner 与 `python -m app.db.migrate`
  - Files: `backend/app/db/connection.py`, `backend/app/db/migrations.py`, `backend/app/db/migrate.py`, `backend/tests/test_db_migrations.py`
  - Steps: 在 `test_db_migrations.py` 先写失败测试：空测试库迁移建 8 张表并记录版本 1；重复迁移不重复执行 DDL/不新增版本；`pg_advisory_xact_lock` 与事务回滚（注入失败语句后无半建表）；缺 `FLUXCV_DATABASE_URL`/不可达地址的固定错误且不含连接串或密码；`python -m app.db.migrate` stdout `schema version: N`/退出 0 及失败 stderr `migrate failed:`/退出 1；导入 `app.db.connection` 不建连接。测试显式读取 `FLUXCV_TEST_DATABASE_URL`（默认本机 `fluxcv_test`）并在测试内设置 `FLUXCV_DATABASE_URL`，每个测试前后自行清理所有表（不依赖后续 conftest 改造）。实现 `connection.py`（`min_size=1,max_size=10`、惰性带锁建池、`row_factory=dict_row`、`connect_timeout=5`、`get_connection()` 事务上下文、`close_database()`、`unique_violation_constraint()`、`jsonb()`，全部 psycopg 导入仅此文件）、`migrations.py`（`MIGRATIONS` 版本 1 的完整表结构/索引与 `apply_migrations()`/`ensure_schema()`）、`migrate.py`（CLI 契约与错误脱敏）。
  - Verify: `$env:FLUXCV_TEST_DATABASE_URL='postgresql://postgres@127.0.0.1:55600/fluxcv_test'; .\venv\Scripts\python -m pytest -q tests/test_db_migrations.py` 全部 passed（本机临时 PG 55600；工具路径按实际环境设置）

- [ ] 1.3 改造测试夹具为真实 PostgreSQL 测试库隔离并新增辅助查询
  - Files: `backend/tests/conftest.py`, `backend/tests/db_helpers.py`, `backend/tests/test_db_isolation.py`, `backend/tests/test_db_migrations.py`
  - Steps: 先写 `test_db_isolation.py` 失败测试：同一文件前一个测试写 `accounts`/`user_profiles`/`point_libraries`/`point_library_backups`/`resume_snapshots`/`chat_sessions`/`llm_usage_events`，后一个测试断言全部业务表为空且 `schema_migrations` 保留版本；另写 `_test` 后缀拒绝、不读取 `FLUXCV_DATABASE_URL`（只设生产 URL 时仍使用默认测试库）的单元测试。改造 `conftest.py`：导入 app 前解析 `FLUXCV_TEST_DATABASE_URL`（默认 `postgresql://postgres@127.0.0.1:5432/fluxcv_test`）、校验库名 `_test` 结尾、设置 `FLUXCV_DATABASE_URL` 为测试 URL 后再导入 app、默认 `FLUXCV_SEED_DEMO_DATA=False`、保留临时 `DATA_DIR`/空 `FLUXCV_ENV_FILE` 与配置恢复列表、会话级 `_prepare_database` 迁移、`pytest_sessionfinish` 关池、函数级 `_clean_database` 单次 `TRUNCATE ... RESTART IDENTITY`（不动 `schema_migrations`）、清理不再适用的旧文件清理夹具；新增 `db_helpers.py`（`usage_rows`/`account_rows`/`profile_documents`/`point_library_row`/`resume_row`/`backup_rows`/`table_counts`/`business_digest`）；如 `test_db_migrations.py` 的清理与 conftest 冲突则统一改为依赖夹具。
  - Verify: `$env:FLUXCV_TEST_DATABASE_URL='postgresql://postgres@127.0.0.1:55600/fluxcv_test'; .\venv\Scripts\python -m pytest -q tests/test_db_isolation.py tests/test_db_migrations.py tests/test_accounts.py` 全部 passed（`test_accounts.py` 此时仍可运行旧实现，证明夹具未破坏现有测试）

- [ ] 1.4 实现演示数据 seed 模块、`python -m app.db.seed` 与白名单测试
  - Files: `backend/app/db/seed.py`, `backend/tests/test_demo_seed.py`
  - Steps: 先写失败测试：只读复制仓库演示 JSON 到临时 `DATA_DIR` 后 `seed_demo_data()` 导入 6 个档案与 4 条会话且不改源文件；重复 seed 只增加 0 个并跳过已有且不覆盖已改档案；随机 `user_extra.json`、`accounts.json`、`point_library/`、`resumes/`、`llm_usage.jsonl` 被忽略；`user_id` 解析顺序（顶层 → `user_profile.user_id` → 文件名主干）与非法 id 跳过；单文件非法/缺失只 warning 跳过；源目录缺失抛出固定错误；CLI stdout `profiles inserted=6 skipped=0 chat_sessions inserted=4`/退出 0、缺 URL/源目录缺失 stderr `seed failed:`/退出 1 且不含凭据（子进程显式传入测试 URL 与临时 `DATA_DIR`，`FLUXCV_ENV_FILE=""`）。实现 `seed.py` 的 `DEMO_PROFILE_FILES` 白名单、`seed_demo_data(source_dir=None)` 与 `__main__` 入口（`ON CONFLICT DO NOTHING`、不依赖 `app.database`/`app.services`/`app.modules`/`app.routes`、仅通过 `app.db.connection.jsonb`/`app.db.documents`/`app.db.ids`）；在 `test_demo_seed.py` 加导入边界静态断言（`psycopg` 仅 connection.py 导入）。
  - Verify: `$env:FLUXCV_TEST_DATABASE_URL='postgresql://postgres@127.0.0.1:55600/fluxcv_test'; .\venv\Scripts\python -m pytest -q tests/test_demo_seed.py` 全部 passed
  - Depends on: 1.2, 1.3

## 2. 存储重写与测试等价改造

- [ ] 2.1 重写 `database.py` 为 PostgreSQL 数据访问并通过直接存储层与档案相关测试
  - Files: `backend/app/database.py`, `backend/tests/test_postgres_storage.py`, `backend/tests/test_characterization.py`, `backend/tests/test_known_issue_fixes.py`, `backend/tests/test_fixes_batch.py`, `backend/tests/test_database_startup.py`, `backend/tests/test_resume_profile.py`
  - Steps: 在 `test_postgres_storage.py` 先写失败测试覆盖：档案 `store_profile_document` 原样 JSONB 往返（含非字符串时间戳）、`create_or_update_profile` 非法 id 抛 `PointLibraryException/INVALID_USER_ID` 且不写行、`get_all_profiles` 排序；点库/快照 load/save/delete 与单语句原子性（失败/不可序列化对象后旧行不变）；大小写不同 user_id 隔离；`backup_point_library` 生成带编码前缀 `.json` 名称、同名冲突依次重试 `-2`..`-5`（插满 6 行后抛 `OSError`）、无点库返回 None、数据库异常转 `OSError` 且不写新行；`delete_user` 非法 id 记警告返回 True 不执行删除、合法 id 独立删除档案/点库/快照且一项异常不阻塞其余、不删 `point_library_backups` 与 `accounts`；聊天会话按 `session_id` upsert；`insert_llm_usage` 入行与 `summarize_llm_usage`（purpose 过滤/全部/空统计），旧本地 `llm_usage.jsonl` 不读；运行时写入不生成 `accounts.json`/`user_*.json`/`point_library/`/`resumes/`/`llm_usage.jsonl`；无 `list_point_library_backups` 生产方法；静态断言 `psycopg`/`psycopg_pool` 仅 `app/db/connection.py` 导入且 `app/db/*` 不反向 import。实现 `database.py`：移除文件存储、`_memory_storage`、Supabase 初始化与导入时扫描，保留并重导出 `validate_user_id`/`USER_ID_MAX_CHARS`/`_encoded_user_id`/`PROFILE_EXTRA_KEYS`/`DATA_DIR`，方法签名与同步/async 属性保持不变，经 `app.db.connection` 的 `get_connection`/`jsonb`/`unique_violation_constraint` 执行参数化 SQL。改写 `test_characterization.py`、`test_known_issue_fixes.py`（用 `legacy_profile_document` + `store_profile_document` 构造旧文档，含 I-011/I-013/I-014 容错与大小写隔离，移除 `_legacy_user_path`/`_point_library_path` 文件路径断言）、`test_fixes_batch.py`（`_save_user_data(bad_id)` 改为 `store_profile_document`/`create_or_update_profile` 抛 `INVALID_USER_ID` 且不写行）、`test_database_startup.py`（改测子进程无 URL 可导入 app 模块、不连库、迁移/seed 显式执行；lifespan 细项留给 3.1）、`test_resume_profile.py`（档案读写改数据库行断言）。
  - Verify: `$env:FLUXCV_TEST_DATABASE_URL='postgresql://postgres@127.0.0.1:55600/fluxcv_test'; .\venv\Scripts\python -m pytest -q tests/test_postgres_storage.py tests/test_characterization.py tests/test_known_issue_fixes.py tests/test_fixes_batch.py tests/test_database_startup.py tests/test_resume_profile.py` 全部 passed
  - Depends on: 1.1, 1.2, 1.3

- [ ] 2.2 重写账号存储为 SQL 并改造账号与认证测试
  - Files: `backend/app/services/accounts.py`, `backend/tests/test_accounts.py`, `backend/tests/test_ai_status.py`, `backend/tests/test_auth_api.py`, `backend/tests/test_demo_account.py`, `backend/tests/test_session_gate.py`, `backend/tests/test_token_service.py`
  - Steps: 先写/改失败测试：用 `account_rows()`/直接 SQL 断言记录字段（`username`/`username_lower`/`user_id`/`password_hash` 非明文/`password_version`/`active_sessions`/`is_demo`/`created_at`）、数据库唯一约束与 `accounts_pkey`/`accounts_user_id_key` 冲突行为（`UsernameTaken` 409；自动生成 `user_id` 重试一次、显式冲突或重试仍冲突抛内部错误非 409）、`find_account_by_username`/`find_account_by_user_id`、会话追加/移除（不重复、缺失 no-op）、`set_password` 版本递增清空会话、`ensure_demo_account` 幂等仅更新 `is_demo`/密码哈希不动 `user_id`/`version`/`sessions`、空或删除行后登录 401 `INVALID_CREDENTIALS`；删除所有 `accounts.json` 清理/读写断言。实现 `accounts.py` 保留常量/校验/bcrypt/函数签名，移除 `_load_accounts`/`_save_accounts`/`_accounts_path`/`ACCOUNTS_FILENAME`，SQL 全部经 `app.db.connection.get_connection()`/`unique_violation_constraint()`（不 import psycopg）；改写 `test_accounts.py`、`test_ai_status.py`、`test_auth_api.py`、`test_demo_account.py`、`test_session_gate.py`、`test_token_service.py` 的夹具与断言为数据库行/服务 API 断言，保留原认证、限流、资格审查与凭据不泄露覆盖。
  - Verify: `$env:FLUXCV_TEST_DATABASE_URL='postgresql://postgres@127.0.0.1:55600/fluxcv_test'; .\venv\Scripts\python -m pytest -q tests/test_accounts.py tests/test_ai_status.py tests/test_auth_api.py tests/test_demo_account.py tests/test_session_gate.py tests/test_token_service.py tests/test_auth_rate_limit.py tests/test_admin_auth.py tests/test_security_headers.py` 全部 passed
  - Depends on: 1.2, 1.3

- [ ] 2.3 改造点库、点库备份与标签迁移测试为数据库断言
  - Files: `backend/tests/test_point_library.py`, `backend/tests/test_point_api.py`, `backend/tests/test_point_library_import.py`, `backend/tests/test_tag_migration.py`, `backend/tests/test_tag_vocabulary.py`, `backend/tests/test_tag_library_writes.py`, `backend/tests/test_tag_routes.py`
  - Steps: 逐个把文件读写断言改为 `db_helpers.point_library_row(uid)`/`backup_rows(uid)`/`business_digest()`/`Database` API 断言：`test_point_library.py` 断言非法 id、保存/覆盖/删除、失败写保留旧行、数据库错误隔离；`test_point_api.py` 断言删除用户后 `point_libraries`/`resume_snapshots` 行删除且其他用户行保留、点库删除异常不阻塞简历删除、非法 id 不改行、删除不删 `point_library_backups` 与 `accounts`、诱饵行保留、未知用户返回空列表且无行；`test_tag_migration.py` 断言预览不改行、确认新增备份行（内容为迁移前点库且名称含编码用户前缀）、`BACKUP_FAILED` 时无备份行且点库行不变；`test_tag_vocabulary.py`/`test_tag_library_writes.py`/`test_tag_routes.py`/`test_point_library_import.py` 保持业务覆盖并改用数据库辅助断言（确认不修改 `user_profiles` 行）。生产服务如需仅做行为等价的小调整则记录在 `verification.md` 等价表。
  - Verify: `$env:FLUXCV_TEST_DATABASE_URL='postgresql://postgres@127.0.0.1:55600/fluxcv_test'; .\venv\Scripts\python -m pytest -q tests/test_point_library.py tests/test_point_api.py tests/test_point_library_import.py tests/test_tag_migration.py tests/test_tag_vocabulary.py tests/test_tag_library_writes.py tests/test_tag_routes.py` 全部 passed
  - Depends on: 2.1, 2.2

- [ ] 2.4 改造简历快照、源码、导出、选点与结构测试为数据库断言
  - Files: `backend/tests/test_resume_snapshot.py`, `backend/tests/test_resume_source_api.py`, `backend/tests/test_resume_selection.py`, `backend/tests/test_resume_structure.py`, `backend/tests/test_resume_export.py`
  - Steps: 把 `test_resume_snapshot.py` 的 `_digest`/文件存在断言改为 `db_helpers.business_digest()` 或 `resume_row(uid)` 摘要，更新 `_request`/`_user` 等共用助手以继续被其他文件导入；`test_resume_source_api.py` 改用业务表行摘要（删除按 `resumes/` 前缀过滤的旧逻辑），保留 403/404/401、只读不改行、旧快照无 `markup` 不改写、保存源码更新 `updated_at` 不改 `modules`/不碰 `point_libraries`/`user_profiles`、非草稿 409、422 失败不改行等断言；`test_resume_selection.py` 的 `_digest` 改为业务表摘要并保留成功/LLM 失败前后档案/点库/快照/备份均不变；`test_resume_structure.py` 的 `_tree_digest` 改为档案/点库行摘要并保留点库空提示与只读断言；`test_resume_export.py` 的导出前后摘要改为业务表摘要并保留黄金文本/冻结语义；`test_resume_source.py` 作为纯单元回归一并验证。
  - Verify: `$env:FLUXCV_TEST_DATABASE_URL='postgresql://postgres@127.0.0.1:55600/fluxcv_test'; .\venv\Scripts\python -m pytest -q tests/test_resume_snapshot.py tests/test_resume_source_api.py tests/test_resume_selection.py tests/test_resume_structure.py tests/test_resume_export.py tests/test_resume_source.py` 全部 passed
  - Depends on: 2.1, 2.2

- [ ] 2.5 将 LLM 用量存储改为结构化事件表并改造用量/调用点测试
  - Files: `backend/app/services/llm_usage.py`, `backend/tests/test_llm_usage.py`, `backend/tests/test_llm_call_sites.py`, `backend/tests/test_llm_gateway.py`, `backend/tests/test_llm_config_routes.py`, `backend/tests/test_llm_service_provider.py`, `backend/tests/test_legacy_cleanup.py`
  - Steps: 先写失败测试：`llm_usage.record` 写入 `llm_usage_events` 一行（16 键映射到列、`time` 可解析、估算标记、cost/currency、失败原因、不存 prompt/answer）、`summarize` 聚合 shape 不变且按 purpose 过滤、数据库写入异常（monkeypatch `database.insert_llm_usage` 抛错）不向调用方抛错且只 warning（日志不含 URL/密码）、旧 `DATA_DIR/llm_usage.jsonl` 不被读取/创建；改写 `llm_usage.py` 移除 JSONL 读写与 `FILE_NAME`，调用 `database.insert_llm_usage`/`summarize_llm_usage`（保留字段计算/估算/价格表逻辑与异常兜底，不 import psycopg）；改造 `test_llm_usage.py` 用 `usage_rows()` 与 `Database.summarize_llm_usage` 断言，改造 `test_llm_call_sites.py`/`test_llm_config_routes.py`/`test_llm_gateway.py` 中 `llm_usage.jsonl` 文件读取与 blocker 写入失败场景为数据库行与 `insert_llm_usage` 失败注入；`test_llm_service_provider.py` 的子进程环境提供测试数据库 URL（并显式不污染生产库）；`test_legacy_cleanup.py` 的旧用量文件断言改为数据库无旧用量且不创建 `llm_usage.jsonl`；`test_llm_no_text_classification.py` 作为静态回归一并验证。
  - Verify: `$env:FLUXCV_TEST_DATABASE_URL='postgresql://postgres@127.0.0.1:55600/fluxcv_test'; .\venv\Scripts\python -m pytest -q tests/test_llm_usage.py tests/test_llm_call_sites.py tests/test_llm_gateway.py tests/test_llm_config_routes.py tests/test_llm_service_provider.py tests/test_legacy_cleanup.py tests/test_llm_no_text_classification.py` 全部 passed
  - Depends on: 2.1

- [ ] 2.6 改造缺口追问、完整简历导入与建议任务测试为数据库断言
  - Files: `backend/tests/test_gap_fill.py`, `backend/tests/test_gap_fill_store.py`, `backend/tests/test_resume_import_extract.py`, `backend/tests/test_resume_import_extraction.py`, `backend/tests/test_resume_import_flow.py`, `backend/tests/test_resume_import_source.py`, `backend/tests/test_resume_import_suggestion_tasks.py`, `backend/tests/test_resume_import_commit.py`, `backend/tests/test_resume_import_updates.py`
  - Steps: 替换所有 `DATA_DIR` 文件树/点库文件字节/`llm_usage.jsonl` 快照断言为 `business_digest()`、`point_library_row(uid)`、`table_counts()`、`usage_rows()`（按 id 排序）或相关表行断言；保留文件上传输入/解析的临时文件测试；验证：追问/回答/写入点库成功与失败不改其他表、LLM 失败不写点库；提取不建立快照/不写点库/不调用 LLM/不动业务表；原文保存逐字且失败不留快照/业务表不变；建议任务除追加一条 `purpose=resume_import_suggestions` 的 `llm_usage_events` 行外不改快照/点库/档案，未调用模型时不新增用量行；commit/updates 保留逐项结果、重试对账与版本冲突覆盖并改用数据库断言；确认 `test_resume_import_cleaning.py`/`test_resume_import_matching.py` 纯单元文件无需改动仍 passed。
  - Verify: `$env:FLUXCV_TEST_DATABASE_URL='postgresql://postgres@127.0.0.1:55600/fluxcv_test'; .\venv\Scripts\python -m pytest -q tests/test_gap_fill.py tests/test_gap_fill_store.py tests/test_resume_import_extract.py tests/test_resume_import_extraction.py tests/test_resume_import_flow.py tests/test_resume_import_source.py tests/test_resume_import_suggestion_tasks.py tests/test_resume_import_commit.py tests/test_resume_import_updates.py tests/test_resume_import_cleaning.py tests/test_resume_import_matching.py` 全部 passed
  - Depends on: 2.1, 2.2, 2.5

## 3. 应用配置、启动与依赖收敛

- [ ] 3.1 移除 Supabase，接入启动迁移/seed/关池并更新依赖与配置测试
  - Files: `backend/app/config.py`, `backend/app/main.py`, `backend/requirements.txt`, `backend/tests/test_config_loading.py`, `backend/tests/test_database_startup.py`, `backend/tests/test_demo_seed.py`
  - Steps: 先写失败测试：`config.py` 不再有 `SUPABASE_URL`/`SUPABASE_KEY`/`has_supabase`、旧环境变量不再影响配置；`with TestClient(app)` 在 `FLUXCV_SEED_DEMO_DATA=False`（默认）时只幂等迁移/不 seed、`=true` 时从临时 `DATA_DIR` 白名单 seed、退出调用 `close_database()` 后下次请求自动重建连接池；启动时缺 URL/不可达快速失败且日志不含连接串；`database_startup` 仍验证导入不连库、迁移重复调用幂等；`test_config_loading.py` 保留 `.env` 优先级/运行时覆盖等既有断言并补新字段。实现：从 `config.py` 删除 Supabase 字段/property，删除 `database.py` 已无引用的 Supabase 遗留（如有），`main.py` 生命周期按 `ensure_schema()` → 开关 true 时 `seed_demo_data()` → `ensure_demo_account()`，`finally` 调 `close_database()`，移除 Supabase 日志与导入；`requirements.txt` 删除 `supabase` 行并加 `psycopg[binary,pool]>=3.2,<4.0`；运行 `pip install -r requirements.txt` 更新 venv 并以 `pip-audit -r requirements.txt` 确认无已知漏洞。
  - Verify: `$env:FLUXCV_TEST_DATABASE_URL='postgresql://postgres@127.0.0.1:55600/fluxcv_test'; .\venv\Scripts\python -m pytest -q tests/test_config_loading.py tests/test_database_startup.py tests/test_demo_seed.py tests/test_db_migrations.py` 全部 passed；`.\venv\Scripts\python -m pip-audit -r requirements.txt` 退出码 0；`git grep -n "SUPABASE\|has_supabase" -- backend/app` 无输出
  - Depends on: 1.2, 1.4, 2.1, 2.2, 2.5

## 4. 部署配置、运维脚本与文档

- [ ] 4.1 为 Compose 增加 PostgreSQL 服务并更新环境变量示例与静态断言
  - Files: `docker-compose.yml`, `backend/.env.example`, `deploy/config.env.example`, `backend/tests/test_deployment_config.py`
  - Steps: 在 `test_deployment_config.py` 先写失败静态断言：解析 `docker-compose.yml` 存在 `postgres` 服务（`postgres:18-alpine`、`POSTGRES_USER/POSTGRES_DB/POSTGRES_PASSWORD`、`pg_isready -U fluxcv -d fluxcv` 健康检查、命名卷 `postgres-data` 挂载 `/var/lib/postgresql`、无 `ports` 映射、无 `deploy/config` 挂载、日志轮转）、`backend` 的 `depends_on.postgres.condition == service_healthy`、环境变量含指向 `postgres:5432` 的 `FLUXCV_DATABASE_URL` 与 `FLUXCV_SEED_DEMO_DATA: "true"`、顶层卷含 `postgres-data` 与 `backend-data`；`backend/.env.example`/`deploy/config.env.example` 无 Supabase 段、含 `FLUXCV_DATABASE_URL` 占位与 `FLUXCV_SEED_DEMO_DATA` 注释；`.gitignore` 忽略 `backups/` 并保留演示 JSON 跟踪；修改三份配置/示例文件，保持 backend 仍挂载 `backend-data`、`deploy/config`。
  - Verify: `.\venv\Scripts\python -m pytest -q tests/test_deployment_config.py` 全部 passed；`git diff --check`

- [ ] 4.2 实现数据库备份脚本 `tools/backup-db.sh` 与 URL/Compose 模式测试
  - Files: `tools/backup-db.sh`, `backend/tests/test_backup_db_scripts.py`
  - Steps: 先写失败测试：脚本参数多于 1 个退出 2；URL 为空且 `docker` 不可用/Compose 失败时 stderr `backup-db:` 且不含密码/连接串、exit 1；用 PATH 中可控的假 `date`/`pg_dump`/`docker` 测拒绝覆盖既有 `.dump`/`.dump.sha256`（stderr 含 `archive already exists`、无残留临时文件）、pg_dump 失败清理临时文件并 exit 1、Compose 模式命令经 `docker compose exec -T postgres` 且命令行无密码；本机 PG 18 工具可用时走真实 URL 模式：对测试数据库选一个临时备份目录运行脚本，得到 `fluxcv-db-<UTC时间戳>.dump` 与匹配 `.sha256`（`sha256sum -c` 或等价校验通过）、stdout 两路径、exit 0、不含连接串/密码；工具缺失时该组显式 `pytest.skip` 并写明原因（不得伪造通过）。实现 `tools/backup-db.sh`（`STAMP=$(date -u ...)`、临时文件+成对原子 `mv`、URL 非空走 `${PG_DUMP:-pg_dump} --format=custom --no-owner --no-privileges --file ... "$FLUXCV_DATABASE_URL"`，否则仓库根 `docker compose exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom --no-owner --no-privileges'`、三选一 sha256 工具、错误固定前缀与退出码、`trap` 清理、不输出连接串/密码）。
  - Verify: `$env:PATH="D:\Postgres\bin;$env:PATH"; $env:FLUXCV_TEST_DATABASE_URL='postgresql://postgres@127.0.0.1:55600/fluxcv_test'; .\venv\Scripts\python -m pytest -q tests/test_backup_db_scripts.py` 全部 passed（若环境确缺客户端则显式 skipped 并记录原因，纯脚本用例必须 passed）

- [ ] 4.3 实现数据库恢复脚本 `tools/restore-db.sh` 与校验/空库/单事务测试
  - Files: `tools/restore-db.sh`, `backend/tests/test_backup_db_scripts.py`
  - Steps: 先写失败测试：参数不为 2 个退出 2；校验文件缺失或校验值被篡改时 stderr `restore-db:`、exit 1 且不连接/不修改目标库（用不可达目标 URL 验证未尝试连接）；目标库 public schema 有表时拒绝且目标行不变；`psql`/`pg_restore` 缺失或恢复失败时 exit 1 且不含 URL/密码；成功路径用 4.2 真实备份的 dump 恢复到新建空临时库，校验 stdout 只有 `restored <DUMP 文件名>`、exit 0、8 张表行数与抽样 JSON/记录与源库一致；校验和匹配但损坏的 dump 恢复失败后目标库仍无业务表（`--single-transaction` 回滚）；测试结束清理临时目录/临时库。实现 `tools/restore-db.sh`（校验和检查先于连接；`psql` 空库查询 `SELECT count(*) FROM pg_tables WHERE schemaname = 'public'` 严格等于 0；`pg_restore --no-owner --no-privileges --exit-on-error --single-transaction -d "$TARGET_URL" "$DUMP"`；错误前缀与退出码、不默认覆盖、资源清理）。
  - Verify: `$env:PATH="D:\Postgres\bin;$env:PATH"; $env:FLUXCV_TEST_DATABASE_URL='postgresql://postgres@127.0.0.1:55600/fluxcv_test'; .\venv\Scripts\python -m pytest -q tests/test_backup_db_scripts.py` 全部 passed（工具缺失条件跳过规则同上）
  - Depends on: 4.2

- [ ] 4.4 为 CI 后端 job 增加 PostgreSQL service 并补静态断言
  - Files: `.github/workflows/ci.yml`, `backend/tests/test_deployment_config.py`
  - Steps: 在 `test_deployment_config.py` 先写失败断言：解析 CI YAML 存在既有后端 job，`services.postgres` 使用 `postgres:18-alpine`，定义健康检查 options 与 `POSTGRES_USER/POSTGRES_PASSWORD/POSTGRES_DB`，job env 设置 `FLUXCV_TEST_DATABASE_URL` 指向 `127.0.0.1:5432` 且库名以 `_test` 结尾，未设置 `FLUXCV_DATABASE_URL`；CI 仍包含后端 pytest 与 `pip-audit`、前端 `tsc`/`npm run lint`/`npm run build`/`npm audit`、提交信息检查及固定 Action SHA；修改 `.github/workflows/ci.yml` 增加 service 与 env，不改变步骤顺序与 Action SHA。
  - Verify: `.\venv\Scripts\python -m pytest -q tests/test_deployment_config.py` 全部 passed；`git diff --check`

- [ ] 4.5 更新 README、API 文档、架构与项目规则中的 PostgreSQL 与运维说明
  - Files: `README.md`, `backend/API.md`, `.viberigor/artifacts/project/architecture/architecture.md`, `.viberigor/rules/scopes/backend.md`, `.viberigor/rules/project.md`
  - Steps: 在 README 增加本地与 Compose PostgreSQL 启动、`FLUXCV_DATABASE_URL`/`FLUXCV_SEED_DEMO_DATA` 配置、`python -m app.db.migrate`/`python -m app.db.seed`（含 Windows/Git Bash 等价命令）、测试库 `FLUXCV_TEST_DATABASE_URL` 默认/示例/缺客户端跳过说明、数据库备份恢复脚本步骤、Compose 备份恢复步骤、一次恢复演练结果占位写实际阶段 5 结果前保留“阶段 5 填入”标记不乱写未验证通过、目标主机放量前检查点与未验证项说明；`backend/API.md` 更新存储为 PostgreSQL、移除 Supabase 配置与本地 JSON 存储描述，保留 API 契约不变；`architecture.md` 更新存储架构/模块依赖/数据库表与启动迁移、测试库隔离约束；`backend.md` 更新后端规则（存储、psycopg 导入边界、DATABASE_URL 错误脱敏、测试库隔离）与 `project.md` 存储事实/验证命令；检查无旧“local JSON file storage”或 Supabase 有效配置说明残留。
  - Verify: `git diff --check` 无输出；`git grep -n "SUPABASE\|has_supabase\|本地 JSON 文件\|llm_usage.jsonl.*追加" -- README.md backend/API.md .viberigor/artifacts/project/architecture/architecture.md .viberigor/rules` 仅剩历史/测试禁用说明（逐条核对）；`.\venv\Scripts\python -m pytest -q tests/test_deployment_config.py` passed
  - No test needed: 文档与规则说明更新不改变运行时行为
  - Depends on: 4.1, 4.2, 4.3, 4.4

## 5. 集成检查

- [ ] 5.1 在真实 PostgreSQL 上跑全量后端回归、依赖审计与跨模块集成检查
  - Files: `backend/tests/`（仅修复集成失败所需测试）、实现文件（仅修复集成失败所需最小改动）
  - Steps: 用临时 PostgreSQL 测试库与 PG 18 客户端路径运行全量后端 pytest；逐项区分原基线 1 个 skipped（`test_backup_scripts` 相关既有原因）与新条件 skipped（无 PG 客户端等，按实际环境登记），修复所有新增失败直至全部 passed；运行 `pip-audit -r requirements.txt`；确认 `git diff --name-only` 中没有 `frontend/` 改动且演示 JSON 未被修改/删除；运行 `git ls-files backend/data` 与演示文件校验；按 `design.md` 验证策略核对导入边界、备份恢复脚本和 Compose/CI 静态断言均已覆盖（未验证的 Docker/远程 CI/真实 postgres 容器项留阶段 5 如实记录，不伪造通过）。
  - Verify: `$env:PATH="D:\Postgres\bin;$env:PATH"; $env:FLUXCV_TEST_DATABASE_URL='postgresql://postgres@127.0.0.1:55600/fluxcv_test'; .\venv\Scripts\python -m pytest -q tests` 全部 passed（条件跳过项逐条记录）；`.\venv\Scripts\python -m pip-audit -r requirements.txt` 退出 0；`git diff --name-only -- frontend` 为空
  - Depends on: 1.1, 1.2, 1.3, 1.4, 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 3.1, 4.1, 4.2, 4.3, 4.4, 4.5
