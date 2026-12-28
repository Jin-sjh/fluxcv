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

## 审查

待阶段 5 独立审查后填写。

## 规格一致性

待阶段 5 检查后填写。

## 回归验证

待阶段 5 填写。

## QA

待阶段 5 填写。

## 未覆盖范围与未验证项

待阶段 5 填写。

## 交付

待阶段 7 填写。
