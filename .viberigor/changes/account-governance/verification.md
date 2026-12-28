# 验证记录：account-governance

任务起点提交：7434f6e

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `cd backend && ./venv/Scripts/python -m pytest -q tests/test_db_migrations.py tests/test_db_isolation.py tests/test_database_startup.py tests/test_backup_db_scripts.py`（`FLUXCV_TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:55600/fluxcv_test`，PATH 含 `D:\Postgres\bin`；先改测试确认红：`apply_migrations() == 2` 失败） | 42 passed in 75.20s | 迁移版本 2（accounts 状态/停用列 + account_events 表/索引）、v1→v2 存量升级保原值、v2 失败整体回滚、broken v3 回滚、测试清库/隔离/启动断言同步、PG18 真实备份恢复往返含新列/新表通过 |

## 规格一致性

## 回归验证

## 审查

## QA

## 验收条件

## 未覆盖的范围

## 交付
