# 验证记录：postgres-storage

任务起点提交：`bcd56aa`（阶段 3 规格增量与任务清单完成后）

## 任务验证

每项任务完成时追加一行。只有实际通过的检查写入；失败或未验证项在备注说明。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `.\venv\Scripts\python.exe -m pytest -q tests/test_postgres_storage.py tests/test_config_loading.py`；`git diff --check` | 通过 | 27 passed；覆盖 ID 校验/编码、旧档案转换全分支、配置默认/解析与导入边界；无空白问题 |
| 1.2 | `$env:FLUXCV_TEST_DATABASE_URL='postgresql://postgres@127.0.0.1:55600/fluxcv_test'; .\venv\Scripts\python.exe -m pytest -q tests/test_db_migrations.py` | 通过 | 9 passed；覆盖建 8 表/版本记录、重复幂等、advisory lock、失败回滚、缺 URL/不可达固定错误脱敏、导入不连库与 migrate CLI 契约 |
| 1.3 | `$env:FLUXCV_TEST_DATABASE_URL='postgresql://postgres@127.0.0.1:55600/fluxcv_test'; .\venv\Scripts\python.exe -m pytest -q tests/test_db_isolation.py tests/test_db_migrations.py tests/test_accounts.py` | 通过 | 34 passed；逐测试 TRUNCATE 业务表并保留 `schema_migrations`；解析测试拒绝非 `_test` 库且不读取生产 URL；迁移测试统一依赖夹具；旧账号测试仍通过 |
| 1.4 | `$env:FLUXCV_TEST_DATABASE_URL='postgresql://postgres@127.0.0.1:55600/fluxcv_test'; .\venv\Scripts\python.exe -m pytest -q tests/test_demo_seed.py` | 通过 | 9 passed；真实演示文件只读复制后导入 6 档案 4 会话；重复 seed 不覆盖已改档案；白名单忽略随机文件；id 解析顺序/非法跳过/坏文件 warning；缺失源目录与 CLI 契约/脱敏均通过 |
| 2.1 | `$env:FLUXCV_TEST_DATABASE_URL='postgresql://postgres@127.0.0.1:55600/fluxcv_test'; .\venv\Scripts\python.exe -m pytest -q tests/test_postgres_storage.py tests/test_characterization.py tests/test_known_issue_fixes.py tests/test_fixes_batch.py tests/test_database_startup.py tests/test_resume_profile.py`；`git diff --check` | 通过 | 112 passed；重写 `database.py` 为 PostgreSQL 数据访问并覆盖精确 JSONB 往返/非法 id/排序/CRUD/失败保留旧行/大小写隔离/备份命名与冲突重试/异常转 OSError/delete_user 隔离/会话 upsert/用量入表与汇总/不写旧文件/无备份列表 API；档案与启动测试改数据库断言；导入无 URL 或不可达地址不连库，迁移与 seed 显式执行；`git diff --check` 无空白问题（仅 CRLF 警告） |
| 2.2 | `$env:FLUXCV_TEST_DATABASE_URL='postgresql://postgres@127.0.0.1:55600/fluxcv_test'; .\venv\Scripts\python.exe -m pytest -q tests/test_accounts.py tests/test_ai_status.py tests/test_auth_api.py tests/test_demo_account.py tests/test_session_gate.py tests/test_token_service.py tests/test_auth_rate_limit.py tests/test_admin_auth.py tests/test_security_headers.py`；`git diff --check` | 通过 | 134 passed；`accounts.py` 改 PostgreSQL `accounts` 表（唯一约束 `accounts_pkey`/`username_lower` → `UsernameTaken` 409，`accounts_user_id_key` 自动 id 重试一次/显式冲突内部错误，bcrypt 哈希，会话追加/移除不重复、缺失 no-op，`set_password` 版本递增清会话，`ensure_demo_account` 只同步 `is_demo`/哈希）；移除文件存储辅助函数；测试改为数据库行断言并删除全部 `accounts.json` 清理/读写；保留认证、限流、资格审查与凭据不泄露覆盖；`git diff --check` 无空白问题 |
| 2.3 | `$env:FLUXCV_TEST_DATABASE_URL='postgresql://postgres@127.0.0.1:55600/fluxcv_test'; .\venv\Scripts\python.exe -m pytest -q tests/test_point_library.py tests/test_point_api.py tests/test_point_library_import.py tests/test_tag_migration.py tests/test_tag_vocabulary.py tests/test_tag_library_writes.py tests/test_tag_routes.py`；`git diff --check` | 通过 | 158 passed；点库/快照存储测试改为 `point_library_row`/`business_digest` 断言，失败写入保留旧行且不产生 `point_library/` 目录；点库 API 改为行断言并补 `delete_user` 仅删本用户点库/快照、保留其他用户、备份与账号；标签迁移改为 `point_library_row`/`backup_rows` 断言（预览/STALE/BACKUP_FAILED 不写，确认新增备份内容等于迁移前点库、名称含编码用户前缀）；点库写入不改 `user_profiles` 断言；`test_tag_vocabulary.py` 的临时文件仅用于词表夹具。等价说明：JSONB 规范化对象键顺序，`snapshot` 测试由“创建顺序”改为“与数据库保存文档顺序一致 + 全量状态集合”，快照仍不过滤、不排序；`git diff --check` 无空白问题（仅 CRLF 警告） |
| 2.4 | `$env:FLUXCV_TEST_DATABASE_URL='postgresql://postgres@127.0.0.1:55600/fluxcv_test'; .\venv\Scripts\python.exe -m pytest -q tests/test_resume_snapshot.py tests/test_resume_source_api.py tests/test_resume_selection.py tests/test_resume_structure.py tests/test_resume_export.py tests/test_resume_source.py`；重跑 2.3 七文件回归；`git diff --check` | 通过 | 368 passed（简历 6 文件）；重跑 2.3 命令 158 passed；`db_helpers.business_digest(exclude=...)` 支持排除 `resume_snapshots`，各文件 `_digest`/`_tree_digest` 改为业务表行摘要；`test_resume_snapshot.py` 存储测试改 `resume_row`/`business_digest`，覆盖失败写保留旧行、不写 `resumes/`、不改档案/点库行、顶层非对象文档不被覆盖、`list/get` 与 HTTP 路由不改档案/点库；`test_resume_source_api.py` 改行断言并保留 401/403/404、只读、旧记录无 `markup` 不重写、保存源码更新时间但不改 modules/点库/档案、非草稿 409、422 不改行；选点与结构测试改业务摘要并保留成功/失败均不写；导出保留黄金文本/冻结语义。生产等价调整（JSONB 不保留对象键序）：`point_library.service._load` 按 `created_at` 恢复 `projects`/`points` 创建顺序（`snapshot`/结构/选点稳定且符合规格），`resume_snapshot.list_resumes` 按 `created_at` 倒序（保持“最新保存的在前”且更新不移位），两服务 `_now` 保证同进程严格递增避免同微秒歧义；2.3 中为 JSONB 键序放宽的 `snapshot` 断言已恢复为创建顺序且 2.3 命令回归通过；`git diff --check` 无空白问题（仅 CRLF 警告） |
| 2.5 | `$env:FLUXCV_TEST_DATABASE_URL='postgresql://postgres@127.0.0.1:55600/fluxcv_test'; .\venv\Scripts\python.exe -m pytest -q tests/test_llm_usage.py tests/test_llm_call_sites.py tests/test_llm_gateway.py tests/test_llm_config_routes.py tests/test_llm_service_provider.py tests/test_legacy_cleanup.py tests/test_llm_no_text_classification.py`；`git diff --check` | 通过 | 223 passed；`llm_usage.py` 移除 `FILE_NAME` 与 JSONL 读写，`record` 构造 16 键行调用 `database.insert_llm_usage`，`summarize` 委托 `database.summarize_llm_usage`，保留估算/价格表/显式 cost 逻辑，仅捕获 `Exception` 记 warning 且日志只含异常类型名不含连接串/密码/内容；`test_llm_usage.py` 改 `usage_rows()` 断言 16 列/时区/估算/成本/不存 prompt-answer/旧本地 JSONL 不被读取且字节不变、数据库写入失败注入不抛错不落行且日志脱敏、不创建 `DATA_DIR` 与 `llm_usage.jsonl`；`test_llm_call_sites.py`/`test_llm_gateway.py`/`test_llm_config_routes.py` 改数据库行断言（含并发双模型两行、临时密钥不落行、写入失败注入业务仍成功）；`test_llm_service_provider.py` 子进程显式传 `conftest.TEST_DATABASE_URL`（仅 `_test` 库）与 UTF-8 输出；`test_legacy_cleanup.py` 断言无用量行且不创建旧文件；`git diff --check` 无空白问题（仅 CRLF 警告） |
| 2.6 | `$env:FLUXCV_TEST_DATABASE_URL='postgresql://postgres@127.0.0.1:55600/fluxcv_test'; .\venv\Scripts\python.exe -m pytest -q tests/test_gap_fill.py tests/test_gap_fill_store.py tests/test_resume_import_extract.py tests/test_resume_import_extraction.py tests/test_resume_import_flow.py tests/test_resume_import_source.py tests/test_resume_import_suggestion_tasks.py tests/test_resume_import_commit.py tests/test_resume_import_updates.py tests/test_resume_import_cleaning.py tests/test_resume_import_matching.py`；`git diff --check` | 通过 | 317 passed；`test_gap_fill.py` 改 `point_library_row(uid)["data"]`、`business_digest()` 与排除 `llm_usage_events` 的摘要（真实网关失败可写用量行但业务表不变），保留追问/回答/成功写建议点/失败不写/项目删除期间 404 等覆盖；`test_gap_fill_store.py` 改 `point_library_row(uid)` 行摘要与数据断言；`test_resume_import_extract.py` 全部成功路径加 `business_digest()` 只读断言、不写点库/快照/用量；`test_resume_import_extraction.py` 无副作用改为 `business_digest()` 不变；`test_resume_import_flow.py` 改摘要断言并补快照行 `markup` 逐字、提交后点库行包含创建项目/点、重试提交业务摘要不变；`test_resume_import_source.py` 改摘要断言并补成功快照行 `markup` 逐字与失败不留行；`test_resume_import_suggestion_tasks.py` 移除旧文件快照/用量文件读取，改 `business_digest()` 与 `usage_rows()`（建议任务只追加一条 `resume_import_suggestions` 用量行，未调用模型不新增行）；`test_resume_import_commit.py`/`test_resume_import_updates.py` 补 `point_library_row` 落库与 confirm=false/冲突/不合格不写行断言；`test_resume_import_cleaning.py`/`matching.py` 纯单元回归通过；`git diff --check` 无空白问题（仅 CRLF 警告） |
| 3.1 | `$env:FLUXCV_TEST_DATABASE_URL='postgresql://postgres@127.0.0.1:55600/fluxcv_test'; .\venv\Scripts\python.exe -m pytest -q tests/test_config_loading.py tests/test_database_startup.py tests/test_demo_seed.py tests/test_db_migrations.py`；`.\venv\Scripts\python.exe -m pip install -r requirements.txt`；`.\venv\Scripts\pip-audit.exe -r requirements.txt`（等价 `python -m pip_audit`）；`git grep -n "SUPABASE\|has_supabase" -- backend/app`；`git diff --check` | 通过 | 35 passed；`config.py` 删除 `SUPABASE_URL`/`SUPABASE_KEY`/`has_supabase`，旧环境变量不再进入配置；`main.py` lifespan 移除 Supabase 日志并接入 `ensure_schema()` → `FLUXCV_SEED_DEMO_DATA` 为 true 时 `seed_demo_data()` → `ensure_demo_account()`，退出/失败 `finally` 调 `close_database()`；测试覆盖默认不 seed、开启时从临时 `DATA_DIR` 按白名单 seed 且重复启动幂等、退出池关闭后下一次 `/api/profiles` 请求自动重建、缺 URL/不可达快速失败且输出不含连接串/密码、导入仍不连库；`requirements.txt` 移除 supabase 改 `psycopg[binary,pool]>=3.2,<4.0`，venv 依赖满足，`pip-audit` 输出 `No known vulnerabilities found` 退出 0；`git grep` 无匹配（退出 1）；`test_config_loading.py` 同步修复 Windows NTFS 同大小重写 mtime 粒度导致的既有刷新用例偶发失败（重写后显式推进 mtime，不改变生产行为）；`git diff --check` 无空白问题（仅 CRLF 警告） |
| 4.1 | `$env:FLUXCV_TEST_DATABASE_URL='postgresql://postgres@127.0.0.1:55600/fluxcv_test'; .\venv\Scripts\python.exe -m pytest -q tests/test_deployment_config.py`；`git diff --check` | 通过 | 4 passed；新增 `test_deployment_config.py` 静态断言；`docker-compose.yml` 增加 `postgres:18-alpine` 服务（`POSTGRES_USER/POSTGRES_DB/POSTGRES_PASSWORD` 必填变量、`pg_isready -U fluxcv -d fluxcv` 健康检查、命名卷 `postgres-data:/var/lib/postgresql`、无 `ports`、无 `deploy/config` 挂载、json-file 10m/3 轮转）；backend 通过 `depends_on.postgres.condition=service_healthy` 等待，注入 `FLUXCV_DATABASE_URL=postgresql://fluxcv:${POSTGRES_PASSWORD}@postgres:5432/fluxcv` 与 `FLUXCV_SEED_DEMO_DATA: "true"`，保留 `backend-data:/app/data` 与 `./deploy/config:/app/config`；顶层 volumes 增加 `postgres-data`；`backend/.env.example` 与 `deploy/config.env.example` 移除 Supabase 段并加入 PostgreSQL 占位 URL 与 `# FLUXCV_SEED_DEMO_DATA=false`（Compose 示例注释说明由 Compose 注入）；`.gitignore` 静态断言忽略 `backups/`、`.env` 且保留 7 个演示 JSON；`git diff --check` 无空白问题 |
| 4.2 | `$env:PATH="D:\Postgres\bin;$env:PATH"; $env:FLUXCV_TEST_DATABASE_URL='postgresql://postgres@127.0.0.1:55600/fluxcv_test'; .\venv\Scripts\python.exe -m pytest -q tests/test_backup_db_scripts.py`（本任务仅含备份用例子集） | 通过 | 8 passed；`tools/backup-db.sh` 实现 `[BACKUP_DIR]` 单参数/默认 `<repo>/backups`/多于 1 参数退出 2，URL 非空本地 `${PG_DUMP:-pg_dump}` 模式、空 URL 走仓库根 `docker compose exec -T postgres` 模式、无 URL 且无 docker 固定报错退出 1；假 `date`/`pg_dump`/`docker` 覆盖拒绝覆盖既有 `.dump` 或 `.dump.sha256`、`pg_dump` 失败清理临时文件并固定脱敏报错、Compose 模式参数经 `docker compose exec -T postgres sh -c` 且命令行无密码/连接串、stdout 输出归档与校验和路径；真实 PG 18.6 URL 模式生成 `fluxcv-db-<UTC戳>.dump`（PGDMP custom 头）与匹配 `.sha256`、无临时残留、输出不含连接串/密码；本机 8 passed（无跳过） |
| 4.3 | `$env:PATH="D:\Postgres\bin;$env:PATH"; $env:FLUXCV_TEST_DATABASE_URL='postgresql://postgres@127.0.0.1:55600/fluxcv_test'; .\venv\Scripts\python.exe -m pytest -q tests/test_backup_db_scripts.py`（含 4.2 备份用例与 4.3 恢复用例） | 通过 | 19 passed；`tools/restore-db.sh` 仅本地单 URL 模式：参数不为 2 退出 2；校验和缺失/篡改先拒绝且以假 psql 标记证明未尝试连接；`PSQL`/`PG_RESTORE` 缺失、psql 目标检查失败与 `pg_restore` 失败均退出 1、stderr 固定 `restore-db:` 且不含 URL/密码；真实 PG 18.6 下目标 public schema 已有表时拒绝并保留原表/行、匹配校验和但损坏的 dump 恢复失败且目标仍为 0 张 public 表（`--single-transaction` 回滚）；真实备份→新建空临时库→恢复成功 stdout 仅 `restored <DUMP 文件名>`、退出 0、8 张表行数均为 1 且完整行快照（含中文 JSONB/账号/用量）与源库一致、源库未被改动；临时库与临时目录清理，无条件跳过（本机 PG 18.6 工具可用） |
| 4.4 | `$env:FLUXCV_TEST_DATABASE_URL='postgresql://postgres@127.0.0.1:55600/fluxcv_test'; .\venv\Scripts\python.exe -m pytest -q tests/test_deployment_config.py`；`git diff --check` | 通过 | 6 passed；`test_deployment_config.py` 新增 CI 静态断言；`.github/workflows/ci.yml` backend job 增加 `services.postgres`（`postgres:18-alpine`、`POSTGRES_USER=fluxcv`/`POSTGRES_PASSWORD=fluxcv_ci_password`/`POSTGRES_DB=fluxcv_test`、`5432:5432`、健康检查 `pg_isready -U fluxcv -d fluxcv_test` 间隔 5s 超时 5s 重试 10）与 job env `FLUXCV_TEST_DATABASE_URL=postgresql://fluxcv:fluxcv_ci_password@127.0.0.1:5432/fluxcv_test`（库名 `_test` 结尾、未设置 `FLUXCV_DATABASE_URL`）；既有安装步骤、`pip-audit`、pytest、前端 `tsc`/lint/build/`npm audit`、提交信息检查步骤顺序与 40 位固定 Action SHA 均保持；`git diff --check` 无空白问题 |
| 4.5 | 文档更新后运行 `git diff --check`；`git grep -n "SUPABASE\|has_supabase\|旧有 JSON 文件\|llm_usage.jsonl.*追加" -- README.md backend/API.md .viberigor/artifacts/project/architecture/architecture.md .viberigor/rules`；`$env:FLUXCV_TEST_DATABASE_URL='postgresql://postgres@127.0.0.1:55600/fluxcv_test'; .\venv\Scripts\python.exe -m pytest -q tests/test_deployment_config.py` | 通过 | 6 passed；`README.md` 增加本地/Compose PostgreSQL 启动与 `.env` 配置、`FLUXCV_DATABASE_URL`/`FLUXCV_SEED_DEMO_DATA`、`migrate`/`seed`（Git Bash 与 PowerShell 等价）、测试库默认/示例/skip 说明、备份恢复脚本与 Compose 备份/恢复步骤（`docker compose cp`、重建空库、`pg_restore`、清理临时文件、重启 backend/迁移兜底、`/api/health`）、阶段 5 恢复演练占位、目标主机放量检查点与未验证项，明确 `backup-data.sh`/`restore-data.sh` 仅覆盖 `DATA_DIR` 文件产物/seed；`backend/API.md` 存储改为 PostgreSQL（8 张表、`llm_usage_events`、点库备份表与顺序恢复说明），移除 Supabase 配置与旧 JSON 文件路径描述；`architecture.md` 更新存储选型、`app/db` 分层与 psycopg 边界、8 张表/JSONB 顺序修复、启动迁移/seed、Compose postgres、备份恢复脚本、测试库隔离与 CI service；`backend.md`/`project.md` 更新存储规则、异常脱敏、验收矩阵中的 PostgreSQL 测试库与 PG 18 客户端条件；`git diff --check` 无空白问题（仅 CRLF 警告）；`git grep` 无匹配（退出 1，已确认文档只保留“已移除/仅忽略”或历史说明，无有效 Supabase/旧 JSON 存储描述） |

## 审查

独立只读代码审查由子 agent（会话 `ses_d43d45030ffezG5YGqQhqPRDw3`）执行，审查范围 `bcd56aa..HEAD`（审查时 HEAD `b946037`，含 `a98f100` 之前的实现与测试改写），并另行做测试改写等价性核对。审查结论：**代码与脚本 0 CRITICAL**，另有 1 项流程阻断、2 WARNING、4 SUGGESTION。

| 级别 | 发现 | 处理结果 |
|---|---|---|
| 阻断（流程） | 正式规格 `.viberigor/specs/` 未包含本变更：需新建 `data-storage` 并同步 15 个受影响能力规格 | 属阶段 6 `vr-spec-sync` 必办，阶段 5 不越流程改正式规格；阶段 5 结束前该项未关闭，阶段 6 完成后在“交付”记录关闭结果 |
| WARNING | `tools/backup-db.sh`、`tools/restore-db.sh` 在 Git 索引中为 `100644`，直接执行缺可执行位 | 已在 `a98f100` 改为 `100755`；`git ls-files -s` 实测两个脚本均为 `100755` |
| WARNING | `README.md` 第 222/265 行“阶段 5 填入”占位与 `verification.md` 阶段 5 章节占位未填 | 本阶段把恢复演练与回归/QA 实测结果填入 README 与本文；阶段 7 再填“交付” |
| SUGGESTION | `ensure_demo_account` 缺行并发启动竞态：两个启动同时 `SELECT ... FOR UPDATE` 未锁定到任何行后都执行 `INSERT`，后到者唯一冲突报错而非同步已有行 | 已在 `a98f100` 改为 `INSERT ... ON CONFLICT DO NOTHING RETURNING username_lower`（同时覆盖 `username_lower` 与 `user_id` 唯一约束），返回空时重新 `SELECT ... FOR UPDATE` 再走同步分支；新增 barrier 强制并发测试 `test_accounts.py::test_ensure_demo_account_concurrent_startups_insert_once`；`design.md` Decision 4 已同步措辞 |
| SUGGESTION | `tools/backup-db.sh` 存在“检查文件不存在 → `mv` 发布”的 TOCTOU 窗口（同一秒两次并发备份可能互相覆盖） | 保留现状作为已知取舍：脚本按 design Decision 10 先拒绝已存在的归档/校验文件并在校验和发布失败时删除归档；时间戳精确到秒且为单机运维脚本，同一目录同一秒并发备份不在当前部署形态内。未改脚本，本条记录备查 |
| SUGGESTION | 旧“文件”措辞注释残留于 `point_library/service.py`、`resume_snapshot/service.py`、`tag_vocabulary/pending.py` 等 | 已在 `a98f100` 改为“行/数据/数据库”表述，行为不变 |
| SUGGESTION | `design.md` Decision 5 写成直接 `Jsonb(data)`，与 Decision 1 的 `app.db.connection.jsonb(value)` 包装不一致 | 已在 `a98f100` 修正为经 `app.db.connection.jsonb(value)` 包装 |

### 测试改写等价性缺口修复（审查子 agent 核对）

审查子 agent 对改写后的测试逐文件核对“原断言意图 → 新断言”，发现 5 个缺口，已在 `a98f100` 全部补齐并随全量回归验证：

1. 缺少覆盖 **API 写入路径** 不生成旧 JSON 数据文件的测试 → 新增 `test_postgres_storage.py::test_api_writes_store_only_in_database_not_legacy_files`（注册/登录/档案/点库/标签迁移备份/快照/会话/用量等 API 写入后 `DATA_DIR` 文件树不变且无旧文件/目录）。
2. `test_gap_fill.py::test_route_answer_project_deleted_during_the_llm_call_is_404` 原断言“删除确实发生且只改变点库”退化 → 恢复断言：删除返回 200、操作前后业务摘要不同、排除 `point_libraries` 后其余业务表摘要不变、删除后点库 `projects`/`points` 为空。
3. `test_known_issue_fixes.py` 丢失“根文档为非对象时读取不报错”的独立覆盖 → 保留 `store_profile_document(uid, ["not", "an", "object"])` 构造，新增 `test_profile_non_object_root_reads_empty` 断言 `GET /api/profile/{uid}` 返回 200 与空档案；`profile_service.py` 同步加 `isinstance(..., dict)` 防御（`legacy` 文件路径时代由 `_load_all_data` 承担等效容错）。
4. `test_resume_import_suggestion_tasks.py` 的业务摘要未排除 `llm_usage_events`，无法区分“仅追加用量行”与其他写入 → 摘要排除该表并保留 `usage_rows()` 只追加一条 `resume_import_suggestions` 用量行（未调用模型不新增）断言。
5. `test_resume_profile.py::_read_twice` 只连接池内重复读取，不能证明跨连接池重启持久化 → 两次读取之间调用 `close_database()` 模拟重启后重新建池；另清理 `test_tag_migration.py` 的 UTF-8 BOM。

## 规格一致性

对照 `.viberigor/changes/postgres-storage/specs/` 的 16 份规格增量，逐能力核对实现、测试与文档：

- **变更规格增量与实现一致**：16 个能力的 Requirement/Scenario 均有对应实现或测试证据（下表）；未发现实现偏离变更规格、或为避免测试失败而放宽既有正式规格语义的条目。2.4 记录的 JSONB 键序等价修复（`point_library.service._load` 按 `created_at` 恢复创建顺序、`resume_snapshot.service.list_resumes` 按 `created_at` 倒序、两服务 `_now()` 同进程严格递增）保证 `resume-snapshot`、`resume-structure`、`resume-selection` 既有“创建顺序/最新在前/点库顺序”规格语义不回退。
- **正式规格尚未同步（阶段 6 必办，当前唯一未关闭的阻断项）**：`.viberigor/specs/` 仍保留旧 JSON 文件存储表述（如 `user-auth` 第 69/76 行、`llm-management` 第 144 行、`production-deployment` 第 10/13 行、`resume-editor` 第 33/52 行、`resume-import` 第 280/505 行、`resume-snapshot` 第 94/223/231 行），且尚无 `data-storage`。阶段 6 必须按本变更 `specs/` 增量新建 `data-storage` 并同步其余 15 个能力，不得只改上述行号。

| 能力（增量文件） | 主要交付点 | 实现/测试/QA 证据 |
|---|---|---|
| `data-storage`（ADDED） | PostgreSQL 唯一运行时存储、连接配置与快速失败、8 表与原子写、迁移/版本表/CLI、seed 白名单/CLI、测试隔离、备份/恢复脚本 | `test_db_migrations.py`、`test_postgres_storage.py`、`test_demo_seed.py`、`test_db_isolation.py`、`test_backup_db_scripts.py`、`test_database_startup.py`；阶段 5 QA 与备份恢复演练 |
| `user-auth`（MODIFIED） | `accounts` 表、约束冲突 409/内部错误区分、bcrypt、会话 JSONB 原子增删、改密清会话、演示账号幂等与并发安全 | `test_accounts.py`、`test_auth_api.py`、`test_session_gate.py`、`test_token_service.py`、`test_demo_account.py`、`test_ai_status.py`；QA 注册/登录/登出/改密/旧令牌失效/演示账号 |
| `llm-management`（MODIFIED） | `llm_usage_events` 逐条成行、字段/估算/费用保留、`summarize` 形状不变、写失败不抛且日志脱敏、不读旧 JSONL | `test_llm_usage.py`、`test_llm_call_sites.py`、`test_llm_config_routes.py`、`test_llm_gateway.py`、`test_llm_service_provider.py`、`test_legacy_cleanup.py`；QA `llm_usage.record` 落行 |
| `user-profile`（MODIFIED） | 档案 JSONB 原样往返、字段局部更新、旧档案容错（非对象根/异常字段/非字符串时间戳）、大小写隔离、`delete_user` 独立删行不阻塞 | `test_postgres_storage.py`、`test_known_issue_fixes.py`、`test_characterization.py`、`test_fixes_batch.py`、`test_resume_profile.py`、`test_point_api.py`；QA 档案写入/重启后读取 |
| `experience-point-library`（MODIFIED） | 用户 id 校验、点库行读写与大小写隔离、写入失败保留旧行、`delete_user` 仅删本用户点库/快照并保留备份与账号 | `test_point_library.py`、`test_point_api.py`、`test_point_library_import.py`、`test_postgres_storage.py`、`test_gap_fill.py`；QA 点库写入与重启后读取 |
| `tag-vocabulary`（MODIFIED） | 标签迁移预览不写、计划过期、确认生成 `point_library_backups` 行且名称为编码前缀、`BACKUP_FAILED` 不写备份不改点库 | `test_tag_migration.py`（含清理 BOM）、既有 `test_tag_vocabulary.py`/`test_tag_library_writes.py`/`test_tag_routes.py` 全量通过；QA 预览/确认/备份行与标签规范化 |
| `resume-snapshot`（MODIFIED） | 快照 JSONB 持久化、失败保留旧行、列表按 `created_at` 倒序、创建顺序恢复、不碰档案/点库、大小写隔离、级联删除 | `test_resume_snapshot.py`、`test_resume_source_api.py`；QA 快照创建/列表/重启后读取 |
| `resume-editor`（MODIFIED） | 源码读取/保存走快照行持久化，只读与状态冲突/失败不写语义不变 | `test_resume_source_api.py`、`test_resume_snapshot.py`；全量回归通过 |
| `resume-selection`（MODIFIED） | 选点调用只读，不改任何业务表 | `test_resume_selection.py`（`business_digest()`）全量回归通过 |
| `resume-structure`（MODIFIED） | 点库为空提示与结构只读，调用前后档案/点库行不变 | `test_resume_structure.py`（`business_digest()`）全量回归通过 |
| `gap-fill`（MODIFIED） | 追问/回答成功写建议点、失败/不写入不改业务表、删除项目期间 404；只允许追加用量行 | `test_gap_fill.py`（含等价性缺口修复）、`test_gap_fill_store.py` 全量回归通过 |
| `resume-import`（MODIFIED） | 原文保存逐字、提取/抽取只读、commit/updates 写入点库与快照、建议任务仅追加用量行 | `test_resume_import_extract.py`、`test_resume_import_extraction.py`、`test_resume_import_flow.py`、`test_resume_import_source.py`、`test_resume_import_suggestion_tasks.py`、`test_resume_import_commit.py`、`test_resume_import_updates.py`、`test_resume_import_cleaning.py`、`test_resume_import_matching.py` 全量回归通过 |
| `resume-export`（MODIFIED） | 导出只读与冻结语义、黄金文本不变、不写数据库 | `test_resume_export.py`、`test_resume_source.py` 全量回归通过 |
| `core-workspace`（MODIFIED） | 录入写入点库（项目不存在 404）仍落 PostgreSQL 且语义不变 | `test_point_library.py`、`test_point_api.py`、`test_postgres_storage.py`；全量回归通过 |
| `workspace-ai`（MODIFIED） | 缺口追问补点展示/失败保留状态/不写库（无前端改动，后端接口与存储语义不变） | `test_gap_fill.py` 及既有前端测试无回归；本变更 `git diff --name-only bcd56aa..HEAD -- frontend` 为空 |
| `production-deployment`（MODIFIED） | Compose PostgreSQL 服务与依赖、备份/恢复脚本、CI postgres service、仓库数据隔离与演示 JSON 保留 | `test_deployment_config.py`、`test_backup_db_scripts.py`、既有 backup-data 测试与全量回归；阶段 5 备份恢复演练 |

## 回归验证

- **修复前全量基线（HEAD `b946037`）**：`$env:FLUXCV_TEST_DATABASE_URL='postgresql://postgres@127.0.0.1:55600/fluxcv_test'; .\venv\Scripts\python -m pytest -q tests` → `1662 passed, 1 skipped in 700.85s (0:11:40)`，输出保存于 `C:\Users\ThinkPad\AppData\Local\Temp\opencode\fluxcv-full-pytest-2.txt`。
- **最终全量回归（HEAD `a98f100`，含审查与等价性修复；本阶段最终结果）**：同一命令（PATH 前置 `D:\Postgres\bin;D:\Git\usr\bin`）→ **`1665 passed, 1 skipped in 558.90s (0:09:18)`，退出码 0**，输出保存于 `C:\Users\ThinkPad\AppData\Local\Temp\opencode\fluxcv-full-pytest-3.txt`。相较原基线 `1549 passed, 1 skipped` 新增 116 项（数据库层/迁移/seed/隔离/备份恢复/部署 CI 静态断言与改写补充测试）。
- **唯一 skipped（原有基线项，非新增）**：`tests/test_model_config_service.py::test_atomic_write_uses_restricted_temp_permissions`（Python 在 Windows 上 `sys.platform` 条件 `os.name == "nt"`，原因 `POSIX mode bits`）。本机 PG 18.6 客户端工具齐全，`test_backup_db_scripts.py` 的 14 个用例（含真实 URL 模式备份/恢复/负例与真实 8 表往返）全部 passed，无新增条件跳过。
- **定向回归（修复期间）**：`test_accounts.py tests/test_known_issue_fixes.py tests/test_gap_fill.py tests/test_resume_import_suggestion_tasks.py tests/test_postgres_storage.py tests/test_resume_profile.py tests/test_tag_migration.py tests/test_database_startup.py tests/test_point_library.py tests/test_resume_snapshot.py` 曾 493 passed 仅并发用例失败；并发修复后 `test_accounts.py -k ensure_demo_account` → `2 passed`；新增 `test_api_writes_store_only_in_database_not_legacy_files` 修正 legacy 标签构造后通过；最终全部被全量 #3 覆盖通过。
- **依赖审计**：`.\venv\Scripts\python -m pip-audit -r requirements.txt` → `No known vulnerabilities found`，退出码 0（修复提交 `a98f100` 未新增依赖，`requirements.txt` 未变）。
- **前端与演示数据**：`git diff --name-only bcd56aa..HEAD -- frontend` 为空；`git status --short backend/data` 为空；`git ls-files backend/data` 为 7 个演示 JSON（`chat_sessions.json`、`user_demo_001.json`、`user_demo_002.json`、`user_demo_003.json`、`user_demo_showcase.json`、`user_foauujth.json`、`user_fullstack_001.json`），内容未修改。
- **静态/导入边界**：全量测试包含 `test_postgres_storage.py` 静态断言（`app/db/__init__.py` 无导入、`psycopg`/`psycopg_pool` 仅 `connection.py` 导入、`app/db/*` 不反向 import）与 `test_deployment_config.py` 6 项（Compose postgres 服务/卷/健康检查/环境变量、`.env` 示例、`.gitignore`、CI service 与门禁/SHA 顺序）全部通过。

### 测试改写等价性核对

对 `git diff bcd56aa..HEAD -- backend/tests` 中所有改写的既有测试文件逐文件核对原断言意图与新断言（新增测试文件 `test_postgres_storage.py`、`test_demo_seed.py`、`test_db_migrations.py`、`test_db_isolation.py`、`test_backup_db_scripts.py`、`test_deployment_config.py` 与基础设施 `conftest.py`/`db_helpers.py` 不属于改写，补充覆盖见任务验证行）。审查子 agent 发现的 5 个缺口已见上节并修复。

| 改写文件 | 原断言意图 | 新断言与保留覆盖 |
|---|---|---|
| `test_ai_status.py`、`test_session_gate.py`、`test_token_service.py` | 每个用例前删除 `accounts.json` | 仅删除旧文件清理夹具（`-8` 行，无断言改动）；隔离改由 conftest 逐测试 `TRUNCATE` 承担，原认证/会话断言原样保留 |
| `test_demo_account.py` | 清文件 + 账号服务/登录行为断言 | 保留全部服务/登录断言，补 `account_rows()` 行断言（`username_lower`、`user_id`、`is_demo`、改密后 `password_version`/`active_sessions` 不变） |
| `test_auth_api.py` | 清文件 + 注册/登录/登出/改密/限流断言 | 删除文件清理夹具；补 `account_rows()` 持久化断言与 `test_login_after_account_row_deleted_is_401`；原 API 契约与凭据不泄露断言保留 |
| `test_accounts.py` | `accounts.json` 读写与“缺文件=无账号” | 改名 `test_missing_accounts_file_means_no_accounts` → `test_empty_accounts_table_means_no_accounts`；文件状态断言换 `account_rows()`/SQL；保留校验/bcrypt/大小写唯一/会话/改密；新增无文件辅助断言、显式/自动 `user_id` 冲突、`set_password` 无行返回 None、演示账号只同步标记与哈希、并发启动只插一次 |
| `test_characterization.py` | `test_profile_is_written_to_data_dir` 读 `DATA_DIR/{uid}.json` 断言 name | 改名 `test_profile_is_written_to_database`，用 `profile_documents()[uid]` 断言 `user_id`/`name`/`skills`；原往返与路由特征化不变 |
| `test_fixes_batch.py` | `_save_user_data(bad_id)` 抛 `INVALID_USER_ID` | 改名 `test_profile_writes_reject_invalid_user_id_and_write_no_row`，同时断言 `store_profile_document` 与 `create_or_update_profile` 抛 `INVALID_USER_ID` 且 `profile_documents() == {}`；自定义标签清理用例不变 |
| `test_known_issue_fixes.py` | 经 `DATA_DIR` 文件/旧加载器断言旧档案容错、大小写文件隔离与回退路径 | `_write_payload` 改用 `legacy_profile_document` + `store_profile_document`；保留部分更新/坏档案恢复/非字符串时间戳/大小写 API 隔离；旧路径函数断言换 `_encoded_user_id` + 数据库行隔离；新增 `test_profile_non_object_root_reads_empty` 补回非对象根读取容错；改名测试一一对应行语义 |
| `test_resume_profile.py` | 文件读写与重复读取 | 改数据库行断言；`_read_twice` 两次读取间 `close_database()` 模拟重启（等价性缺口 5）；原字段更新/时间戳/默认值断言保留 |
| `test_database_startup.py` | 导入模块扫描 `user_*.json` 加载旧用户、写入后重启可见 | 删除 `test_import_loads_legacy_profiles`（该行为已被本变更有意移除），改为导入不连库/不扫描、迁移与 seed 显式执行、lifespan 默认只迁移不 seed/开启时 seed/退出关池、缺 URL/不可达快速失败且输出不含连接串/密码等 7 项 |
| `test_gap_fill.py` | 前后对比点库文件字节与 `DATA_DIR` 文件列表证明只读/仅改点库 | `_lib_json` 读 `point_library_row(uid)["data"]`；只读用 `business_digest()`（网关失败可写用量行的用例用排除 `llm_usage_events` 的摘要）；保留追问/回答/成功写建议点/失败不写/422 不调 LLM/502 脱敏；恢复项目删除用例“删除 200、点库变化、其余表不变”断言（等价性缺口 2） |
| `test_gap_fill_store.py` | `_raw`/`_json` 读点库文件，3 个“leaves the file alone”用例 | `_row(uid)` 读 `point_library_row(uid)`；3 个用例改名为 “leaves the row alone”，断言行摘要不变；批量去重/写入内容断言保留 |
| `test_llm_usage.py` | JSONL 行追加/目录创建/旧行可读/写失败落文件阻断 | `usage_rows()` 断言行 16 字段、`time` 带时区、估算/费用逻辑不变；断言不创建 `llm_usage.jsonl`/无 `FILE_NAME`/旧本地文件不读；写失败改为 monkeypatch `database.insert_llm_usage` 抛含密码异常，断言不落行且日志脱敏；`summarize` 形状断言保留 |
| `test_llm_call_sites.py`、`test_llm_config_routes.py` | 从 `llm_usage.jsonl` 读调用记录/阻断文件写入 | 改 `usage_rows()` 行断言（含并发双模型两行、临时密钥不落行）；写失败注入 `database.insert_llm_usage` 抛错，业务仍成功；原调用点/路由断言保留 |
| `test_llm_gateway.py` | 网关用量写文件与写失败阻断场景 | 改数据库行断言；`test_gateway_usage_write_failure_does_not_break_the_call` 改名后仍断言失败不破坏调用且不落行；网关 payload/状态断言不变 |
| `test_llm_service_provider.py` | 子进程继承默认环境调用服务 | 子进程显式传 `conftest.TEST_DATABASE_URL`（仅 `_test` 库）与 UTF-8 输出；provider 行为断言不变 |
| `test_legacy_cleanup.py` | 断言无旧用量/不生成旧文件 | 增补无用量行且不创建 `llm_usage.jsonl`；其余不变 |
| `test_point_library.py` | 点库文件加载/保存/覆盖/删除/失败保留/快照内容 | 改 `point_library_row`/`backup_rows`/`business_digest` 行断言，失败写注入后旧行不变、无 `point_library/` 目录；`test_snapshot_returns_all_projects_and_points` 恢复严格创建顺序断言（配合服务按 `created_at` 恢复顺序） |
| `test_point_api.py` | 点库文件/备份目录存在性与删除用户级联 | 改表行断言：`delete_user` 删除本用户点库+快照、保留其他用户/诱饵行/`point_library_backups`/账号，非法 id 与异常隔离断言保留，未知用户空列表且无行 |
| `test_point_library_import.py` | 导入/重建只影响点库 | 改点库行/摘要断言并新增 `test_point_library_writes_leave_user_profiles_untouched`，确认不修改 `user_profiles` 行 |
| `test_tag_migration.py` | 迁移前后点库文件字节、备份文件内容与命名、失败不写 | 改 `point_library_row`/`backup_rows` 行断言：预览不写、STALE、确认新增备份行内容等于迁移前点库且名称含编码前缀、`BACKUP_FAILED` 无备份行且点库行不变；清理 BOM |
| `test_resume_snapshot.py` | 快照文件原子写、失败保留旧文件、不碰 `user_*.json`/点库文件 | `_digest` 改 `business_digest()`；3 个用例改名后仍断言失败保留旧行、不碰档案/点库行、创建只改 `resume_snapshots`；保留创建顺序/最新在前/所有状态与字段断言 |
| `test_resume_source_api.py` | 源码读写前后文件树摘要与文件字节不变 | 改业务表行摘要；保留 401/403/404、只读不改行、旧记录无 `markup` 不重写、保存源码更新 `updated_at` 不改 `modules`/点库/档案、非草稿 409、422 不改行 |
| `test_resume_selection.py`、`test_resume_structure.py`、`test_resume_export.py` | 以文件摘要证明选点/结构/导出只读与冻结 | `_digest`/`_tree_digest` 改业务表摘要；导出黄金文本、点库空提示、选点不改行断言保留 |
| `test_resume_import_extract.py`、`test_resume_import_extraction.py` | 提取/抽取不创建文件、不改文件树 | 改 `business_digest()` 只读断言；`test_extract_does_not_create_files` 改名 `test_extract_does_not_write_business_tables`；输出契约断言保留 |
| `test_resume_import_flow.py`、`test_resume_import_source.py` | 流程/保存原文前后文件摘要、快照文件 markup 逐字 | 改业务表摘要并直接断言行 `markup` 逐字；保留提交后点库行含新项目/点、重试提交摘要不变、失败不留行/不改业务表 |
| `test_resume_import_suggestion_tasks.py` | 读快照文件与 `llm_usage.jsonl` 断言只追加一条用量行、业务文件不变 | 移除文件读取；业务摘要排除 `llm_usage_events` + `usage_rows()` 断言仅追加 `resume_import_suggestions` 用量行、未调模型不新增；原任务轮询/失败重试断言不变 |
| `test_resume_import_commit.py`、`test_resume_import_updates.py` | 提交/更新结果与冲突 | 保留逐项结果/重试对账/版本冲突覆盖，补 `point_library_row` 落库与 confirm=false/冲突/不合格不写行断言 |
| `test_config_loading.py` | `.env` 优先级、运行时覆盖、配置刷新 | 保留既有断言；新增数据库配置默认/解析与 Supabase 字段/旧环境变量移除断言；修复 Windows NTFS 同大小重写的 mtime 粒度导致的既有刷新用例偶发失败（重写后显式推进 mtime，不改生产行为） |

## QA

阶段 5 真实服务 QA 用临时脚本 `C:\Users\ThinkPad\AppData\Local\Temp\opencode\qa_postgres_flow.py` 驱动真实单 worker `uvicorn app.main:app --host 127.0.0.1 --port 8765 --workers 1`，环境完全隔离：

- 数据库：在临时 PostgreSQL 18.6 实例 127.0.0.1:55600 上新建 `fluxcv_qa_test`；`FLUXCV_DATABASE_URL` 仅指向该库。
- `DATA_DIR`：`%TEMP%\opencode\fluxcv-qa\data`，只放入从 `git ls-files backend/data` 只读复制的 7 个演示 JSON（校验哈希，运行全程不变）。`FLUXCV_ENV_FILE` 指向空临时文件；临时 `FLUXCV_JWT_SECRET`/`FLUXCV_ADMIN_TOKEN`/`FLUXCV_DEMO_ACCOUNT_PASSWORD`；`FLUXCV_DEMO_ACCOUNT_ENABLED=true`、`FLUXCV_SEED_DEMO_DATA=true`。未读取或写入仓库 `backend/data`、生产连接串或真实 `.env`。
- 结果：**64 项检查全部通过，进程退出码 0**；完整输出 `C:\Users\ThinkPad\AppData\Local\Temp\opencode\fluxcv-qa-flow.out`，服务日志 `fluxcv-qa\server-run1.log`、`server-run2.log`。

覆盖与实测结果：

1. **CLI 迁移/seed 幂等**：`python -m app.db.migrate` 连续两次均退出 0、stdout `schema version: 1`，`schema_migrations` 仅版本 1 一行；`python -m app.db.seed` 第一次 `profiles inserted=6 skipped=0 chat_sessions inserted=4`，第二次 `profiles inserted=0 skipped=6 chat_sessions inserted=0`，空库有 6 个档案、4 条会话。
2. **启动与健康检查**：首次启动 `/api/health` 与 `/health` 均 200 `healthy`；`FLUXCV_SEED_DEMO_DATA=true` 启动不重复 seed（6/4），启动创建演示账号（`accounts` 1 行）。
3. **认证全流程**：注册 201 返回 token 与 `user_id`；登录 200；登出 200；登出后旧 token 访问档案 401；改密 200 后旧 token 401、旧密码登录 401、新密码登录 200。
4. **业务 API 落库**：档案 POST/GET（姓名与技能回读）；项目/点创建；通过直接 SQL 写入旧别名标签后标签迁移预览返回映射 `["数据分析"]` 与指纹，确认迁移 200 并在 `point_library_backups` 生成 1 行 `.json` 备份，点库读取标签已规范化为 `["数据分析"]`；简历快照 POST 201 草稿、列表返回该快照、`GET /api/resume-structure/{uid}?scenario=campus_recruit` 200 且含档案/项目点/技能模块；`llm_usage.record` 写 1 行（5+7=12 tokens）；管理面 `GET /api/profiles` 带 `X-Admin-Token` 列出 7 个用户（6 演示 + QA 用户），无令牌被拒（401/403/503）。
5. **演示账号**：`demo` 使用配置密码登录 200 且 `user_id=user_demo_showcase`，可读取已 seed 档案（含姓名）。
6. **无旧文件**：运行前后 `DATA_DIR` 文件树 SHA-256 完全一致；不存在 `accounts.json`、`llm_usage.jsonl`、`{uid}.json`、`point_library/`、`resumes/`；库行数 `accounts=2, user_profiles=7, point_libraries=1, point_library_backups=1, resume_snapshots=1, chat_sessions=4, llm_usage_events=1, schema_migrations=1`。
7. **停止并重启服务**：健康 200；全部 8 表行数不变（迁移/seed/演示账号启动幂等）；演示账号行（`user_id`/`password_version`/`password_hash`）与重启前一致；QA 用户新密码可登录、旧密码仍 401；档案、点库（含迁移后标签）、简历快照、演示账号登录、管理面 7 用户、用量行、备份行均持久化；`DATA_DIR` 仍与初始一致。
8. **日志脱敏**：两份服务日志均含正常启动记录，重启日志含 `Demo data seeded: profiles inserted=0 skipped=6 chat_sessions inserted=0`；扫描确认日志不含数据库连接串、用户名/host/端口/库名、两版 QA 密码、演示账号密码、JWT secret、admin token。

未做阶段 5 浏览器 QA：本变更无前端改动（`frontend/` 零 diff），API 级真实服务流已覆盖存储相关端到端路径；浏览器 QA 留待后续含前端变更的交付。

## 备份恢复演练

在临时 PostgreSQL 18.6 实例（127.0.0.1:55600）上以真实 `pg_dump`/`pg_restore`/`psql`（`D:\Postgres\bin`，脚本通过 Git Bash `D:\Git\usr\bin\bash.exe` 执行）完成，源库 `fluxcv_test_drill` 预置 8 表数据（`accounts=2, user_profiles=7, point_libraries=1, point_library_backups=1, resume_snapshots=1, chat_sessions=5, llm_usage_events=1, schema_migrations=1`，含中文 JSONB）：

- **正向演练**：`FLUXCV_DATABASE_URL=.../fluxcv_test_drill tools/backup-db.sh <tmp>\drill-backups` → 退出 0，生成 `fluxcv-db-20261228T133149Z.dump` 与成对 `.sha256`，stdout 仅两份路径；`createdb fluxcv_test_restore` → `tools/restore-db.sh <dump> postgresql://postgres@127.0.0.1:55600/fluxcv_test_restore` → 退出 0，stdout `restored <DUMP 文件名>`；`drill_compare.py fluxcv_test_drill fluxcv_test_restore` 输出 `ALL_TABLES_IDENTICAL`（8 表行数与全部行内容完全一致），源库未被改动。
- **干净复演**：`...drill-backups-clean\fluxcv-db-20261228T133747Z.dump` → `sha256sum -c` 输出 `fluxcv-db-20261228T133747Z.dump: OK` → 恢复 `fluxcv_test_restore3` 退出 0，stdout 仅 `restored fluxcv-db-20261228T133747Z.dump`；对比 `fluxcv_test_drill` vs `fluxcv_test_restore3` 再次 `ALL_TABLES_IDENTICAL`；备份目录无 `.tmp.*` 残留。
- **负例（全部退出 1，目标库保持空或原样）**：
  - 篡改 `.sha256` → stderr `restore-db: checksum mismatch`，目标库 0 张 public 表；
  - 删除 `.sha256` → stderr `restore-db: checksum file not found`，未连接/修改目标库；
  - 目标库 `fluxcv_test_nonempty` 预置表与 sentinel 行 → stderr `restore-db: target database is not empty`，原表与 sentinel 行保留；
  - 损坏 dump 配合重算的匹配校验和 → stderr `restore-db: pg_restore failed`（`--single-transaction` 回滚），目标 `fluxcv_test_corrupt` public 表数为 0；
  - `test_backup_db_scripts.py` 的脚本契约测试覆盖参数错误退出 2、缺工具/psql 失败/pg_dump 失败固定脱敏文案、拒绝覆盖、临时文件清理与 Compose 模式命令行无密码（假工具），本机全量 14 passed。
- 输出扫描确认备份/恢复脚本 stdout/stderr 均不含连接串、密码或数据库用户名；本机无 Docker，Compose 模式仅由假 `docker` 契约测试与静态断言覆盖（未验证项见下节）。

## 未覆盖范围与未验证项

本阶段按真实条件记录，均未伪造通过，并列入发布前检查（目标主机放量前硬门禁见 `design.md` Decision 12 检查点 4）：

1. **真实 Docker / Compose 未验证**：本机无 Docker，`docker compose up` 启动 `postgres:18-alpine` 与 backend、容器健康检查、命名卷 `postgres-data` 挂载 `/var/lib/postgresql` 与容器内 `PGDATA=/var/lib/postgresql/18/docker`、真实镜像 digest、backend 容器内启动迁移/seed、Compose 模式 `backup-db.sh`（`docker compose exec -T postgres`，仅假 docker 契约测试与 YAML 静态断言覆盖）、Compose 恢复步骤、`backend-data` 卷首次初始化提供演示 JSON 均未在本地实测。
2. **Caddy/HTTPS/ACME 与 A 镜像回退演练未验证**（沿用变更 A 既有环境限制）：需目标主机 Docker/Caddy 环境验证；切换前须按 `design.md` 记录 A 版本镜像 digest/commit `a5a3cdb` 并完成回退演练。
3. **远端 GitHub Actions 首跑未验证**：未推送（需用户当次明确同意），`ci.yml` 的 `services.postgres` 与 `FLUXCV_TEST_DATABASE_URL` 仅由 `test_deployment_config.py` 静态断言验证；CI runner 无 PostgreSQL 18 客户端工具时 `test_backup_db_scripts.py` 的 3 处显式 `pytest.skip` 路径未在远端实跑（本机工具齐全无跳过，需在 `baseline.md` 登记该条件跳过）。
4. **目标主机生产备份恢复演练未验证**：本机演练为单机临时 PG 18.6 URL 模式；生产 Compose 环境的备份 → 恢复新库 → 行数/抽样核对 → 重启持久化 → 切回正式库硬门禁须在放量前执行。
5. **备份脚本 TOCTOU 已知取舍**：`backup-db.sh` 先检查同名归档/校验文件不存在再 `mv` 发布，同一目录同一秒并发执行不在当前单机运维形态内，未改为 `mv -n`/硬链接原子发布（GNU/BSD 行为差异）；见“审查”表。
6. **正式规格同步（阶段 6 已关闭）**：阶段 5 结束时 `.viberigor/specs/` 仍为旧 JSON 存储语义，是独立审查唯一未关闭的阻断项；阶段 6 `vr-spec-sync` 已新建 `data-storage` 并同步 15 个能力（见“规格同步报告”），该阻断项已解除。
7. **既有 Windows 跳过项**：`test_atomic_write_uses_restricted_temp_permissions` 因 POSIX 文件权限位在 Windows 跳过（原基线即有，非本次引入）。
8. **未调用真实外部 LLM 上游**：QA 以 `llm_usage.record` 与测试桩验证用量落库/调用点行为，真实上游调用不在本存储变更验证范围；LLM 网关/调用点逻辑由全量测试覆盖。

## 规格同步报告

阶段 6 按 `vr-spec-sync` 完成；只修改 `.viberigor/specs/` 正式规格，未改动需求目录 `.viberigor/changes/postgres-storage/`（本记录与状态文件除外）；改动留在工作区由阶段 6 本地提交，未归档。

### 一、门禁前要用户处理的

无。16 个能力均无阻塞：15 个修改能力的规格增量需求标题与正式规格一一匹配、无同名重复、无标题仅差大小写/标点；新建的 `data-storage` Purpose 取自规格变更原文（非 `TBD`），无退役能力、无删除正式规格，也无 `change.yaml` 与规格变更矛盾。同步后 16 个能力逐条与增量比较均判定“已同步”。

自检中有一项**既有格式偏差（非本次同步引入，未改动）**须如实记录：`.viberigor/specs/resume-editor/spec.md` 的既有需求 `编辑模式优化（P0+P1）`（本次规格变更未点名，同步前即存在）正文不含 `SHALL`/`MUST` 且子场景使用 `##### Scenario:` 层级；按“规格变更没提到的内容和同步前一致”保留原样，本次新增/修改的需求（源码读取、草稿保存源码）均通过格式自检。建议后续单独以文档修正或变更提案处理。

### 二、本次同步的明细

全部 16 个能力的合并后自检均通过：无 `## ADDED/MODIFIED/REMOVED/RENAMED Requirements` 变更标题、每份规格唯一 `## Requirements`、无重复需求标题、无空 `## Requirements`；修改/新增的每条需求均含 `SHALL`/`MUST`、至少一个 `#### Scenario:` 且每个场景有 `WHEN`/`GIVEN` 与 `THEN`；规格变更未点名的需求块与顺序逐字未变；改动后的每条增量需求块与正式规格逐字节一致。对全部 21 份正式规格重新扫描旧 JSON 存储表述（`accounts.json`、`user_*.json`、`point_library/`、`resumes/`、`llm_usage.jsonl`、数据文件/数据目录/磁盘/落盘/原子写/整文件等），残留仅限合法语境：导出 `.md`/`.txt` 文件内容、上传文件与日志等文件产物、`DATA_DIR` 作为上传产物与演示 seed 源、仓库不跟踪旧路径、`data-storage` 中“不创建旧文件/旧文件不被读取”的禁止性描述与 `resume-import` 中“`DATA_DIR` 无新增或变更”的只读断言。

- `core-workspace` → `.viberigor/specs/core-workspace/spec.md`：**合并**（6 需求/19 场景）。修改（1 条）：录入写入点库。无新增/删除/改名。
- `data-storage` → `.viberigor/specs/data-storage/spec.md`：**新建**（8 需求/27 场景）。新增（8 条）：PostgreSQL 唯一运行时存储、数据库连接配置与快速失败、数据库表与写入原子性、数据库迁移与版本记录、演示数据 seed 白名单与幂等、测试数据库隔离、数据库备份脚本、数据库恢复脚本。Purpose 沿用 delta 原文：“定义后端 PostgreSQL 持久化基线：唯一运行时存储、连接与迁移、演示数据 seed、测试数据库隔离以及数据库备份恢复脚本，确保账号与业务数据可持久、可升级、可安全测试和恢复。本能力面向系统运维与测试验证者，不改变既有 HTTP API 语义。”无删除/改名。
- `experience-point-library` → `.viberigor/specs/experience-point-library/spec.md`：**合并**（10 需求/36 场景）。修改（2 条）：用户标识校验、持久化（新增场景“写入失败保留旧点库”）。无新增/删除/改名。
- `gap-fill` → `.viberigor/specs/gap-fill/spec.md`：**合并**（8 需求/35 场景）。修改（4 条）：追问接口、回答接口、写入点库、LLM 失败。无新增/删除/改名。
- `llm-management` → `.viberigor/specs/llm-management/spec.md`：**合并**（11 需求/57 场景）。修改（1 条）：用量记录（新增场景“不读取本地旧用量文件”）。无新增/删除/改名。
- `production-deployment` → `.viberigor/specs/production-deployment/spec.md`：**合并**（7 需求/20 场景）。修改（4 条）：仓库运行产物隔离、单机同源 HTTPS 容器部署（新增场景“PostgreSQL 数据持久化与装配”）、数据备份与恢复（改写并新增场景“数据库备份生成成对归档和校验”“数据库恢复到空库并拒绝不安全输入”）、持续集成门禁（新增场景“后端 job 连接 PostgreSQL service”）。无新增/删除/改名。
- `resume-editor` → `.viberigor/specs/resume-editor/spec.md`：**合并**（16 需求/67 场景）。修改（2 条）：源码读取、草稿保存源码。无新增/删除/改名。既有未点名需求 `编辑模式优化（P0+P1）` 未改动（见第一部分说明）。
- `resume-export` → `.viberigor/specs/resume-export/spec.md`：**合并**（8 需求/29 场景）。修改（1 条）：只读与冻结。场景“不写文件”有意改名为“不写数据库”（语义同为只读不写存储）。无新增/删除。
- `resume-import` → `.viberigor/specs/resume-import/spec.md`：**合并**（22 需求/114 场景）。修改（6 条）：输入方式与文本提取、原文逐字保存为草稿快照、建议更新、确认保存与写入点库、现有点建议后台任务、鉴权与错误口径。无新增/删除/改名。
- `resume-selection` → `.viberigor/specs/resume-selection/spec.md`：**合并**（9 需求/46 场景）。修改（1 条）：选择只读。场景“调用不改文件”有意改名为“调用不改业务数据”。无新增/删除。
- `resume-snapshot` → `.viberigor/specs/resume-snapshot/spec.md`：**合并**（12 需求/48 场景）。修改（4 条）：保存简历、列表与读取、修改草稿、写入安全与不触及其他数据。无新增/删除/改名。
- `resume-structure` → `.viberigor/specs/resume-structure/spec.md`：**合并**（8 需求/22 场景）。修改（2 条）：点库为空时提示、简历结构只读。场景“调用前后文件不变”有意改名为“调用前后数据不变”。无新增/删除。
- `tag-vocabulary` → `.viberigor/specs/tag-vocabulary/spec.md`：**合并**（7 需求/21 场景）。修改（1 条）：现有点的标签迁移。无新增/删除/改名。
- `user-auth` → `.viberigor/specs/user-auth/spec.md`：**合并**（10 需求/30 场景）。修改（1 条）：账号存储与凭据安全。场景“删除账号文件回到无账号状态”有意改名为“清空账号表回到无账号状态”。无新增/删除。
- `user-profile` → `.viberigor/specs/user-profile/spec.md`：**合并**（4 需求/22 场景）。修改（3 条）：删除用户及其数据、读取档案、保存档案只更新发来的字段。场景有意改写/删除：读取档案——`旧文件缺少新字段`→`旧档案缺少新字段`、`数据文件里的值不合法`→`档案里的值不合法`，删除数据库化后无意义的场景“旧文件名与新编码文件并存”；保存档案只更新发来的字段——`结构异常的旧文件之后保存档案`→`结构异常的旧档案之后保存档案`。无新增需求。
- `workspace-ai` → `.viberigor/specs/workspace-ai/spec.md`：**合并**（12 需求/61 场景）。修改（1 条）：缺口追问补点。无新增/删除/改名。

## 交付

- 已交付范围与证据：后端持久化迁移到 PostgreSQL 18（唯一运行时存储、同步连接池、幂等 SQL 迁移 runner、演示数据 seed 白名单、账号/档案/点库及备份/简历快照/聊天会话/LLM 用量入库），保留全部 HTTP API、认证/鉴权/限流与业务容错语义，移除 Supabase 与旧 JSON 读写；测试改为真实 PostgreSQL 隔离（`_test` 库保护 + 逐测试 TRUNCATE）、文件断言改数据库行/摘要断言并补齐等价性缺口；Compose 增加 `postgres:18-alpine` 服务，新增 `tools/backup-db.sh`/`restore-db.sh` 并完成真实 PG 18.6 备份恢复演练与负例，CI 增加 PostgreSQL service；README/API/架构/规则与 16 个正式规格能力已同步。
- 验证结论：最终全量 pytest `1665 passed, 1 skipped in 558.90s`（唯一 skip 为既有 Windows POSIX 权限位用例）；`pip-audit` 无已知漏洞；`frontend/` 与 7 个演示 JSON 零改动；独立审查代码/脚本 0 CRITICAL，唯一流程阻断项（正式规格未同步）已由阶段 6 关闭，WARNING/SUGGESTION 与 5 个等价性缺口全部处理；真实服务 QA 64 项全部通过；备份恢复 8 表行与内容完全一致、负例全部拒绝。
- 未执行操作及原因：未推送、未创建 PR、未合并、未发布（按规则需用户当次明确同意）；真实 Docker/Compose/`postgres:18-alpine`、Caddy/ACME、远端 GitHub Actions 首跑、目标主机生产备份恢复演练与 A 镜像回退演练未验证（见“未覆盖范围与未验证项”，列入发布前检查）。
- 归档：阶段 7 已归档至 `.viberigor/changes/archive/2026-12-28-postgres-storage/`（含 `proposal.md`、`design.md`、`specs/`、`tasks.md`、`verification.md`、`knowledge.md`、`change.yaml`）。
