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
