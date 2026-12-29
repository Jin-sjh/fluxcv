# 验证记录：credits-billing

阶段 4 起点提交：`b0d9793`（阶段 3 规格与任务提交之后、任务 1.1 之前）。

## 阶段验证

每个任务完成时追加一行。只有命令通过后才记录，并据以把 `tasks.md` 对应项打勾。

| 任务 | 执行的命令与结果 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `cd backend && FLUXCV_TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:55600/fluxcv_test PATH=D:\Postgres\bin;D:\Git\usr\bin;$env:PATH ./venv/Scripts/python -m pytest -q tests/test_db_migrations.py tests/test_db_isolation.py tests/test_database_startup.py tests/test_backup_db_scripts.py`；先改测试确认红：`TRUNCATE ... credit_wallets` 报 `UndefinedTable` | 45 passed in 77.79s | 迁移版本 3（`credit_wallets`/`credit_transactions` 及约束/索引）纯增量；空库到 3、v1→v3、v2→v3 存量保留、重复幂等、v3 失败整次回滚、broken v4 回滚、约束拒绝零 delta/非法动作/重复 usage_event_id；`conftest`/`db_helpers`/隔离/启动/备份快照同步（11 表、版本 `[1,2,3]`、启动输出 `3 1 1`、备份恢复含钱包与三类流水及演示无钱包、`schema_migrations=3`）；本机 PG18 真实备份恢复往返通过 |
