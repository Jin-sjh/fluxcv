# 验证记录：credits-billing

阶段 4 起点提交：`b0d9793`（阶段 3 规格与任务提交之后、任务 1.1 之前）。

## 阶段验证

每个任务完成时追加一行。只有命令通过后才记录，并据以把 `tasks.md` 对应项打勾。

| 任务 | 执行的命令与结果 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `cd backend && FLUXCV_TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:55600/fluxcv_test PATH=D:\Postgres\bin;D:\Git\usr\bin;$env:PATH ./venv/Scripts/python -m pytest -q tests/test_db_migrations.py tests/test_db_isolation.py tests/test_database_startup.py tests/test_backup_db_scripts.py`；先改测试确认红：`TRUNCATE ... credit_wallets` 报 `UndefinedTable` | 45 passed in 77.79s | 迁移版本 3（`credit_wallets`/`credit_transactions` 及约束/索引）纯增量；空库到 3、v1→v3、v2→v3 存量保留、重复幂等、v3 失败整次回滚、broken v4 回滚、约束拒绝零 delta/非法动作/重复 usage_event_id；`conftest`/`db_helpers`/隔离/启动/备份快照同步（11 表、版本 `[1,2,3]`、启动输出 `3 1 1`、备份恢复含钱包与三类流水及演示无钱包、`schema_migrations=3`）；本机 PG18 真实备份恢复往返通过 |
| 1.2 | `cd backend && FLUXCV_TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:55600/fluxcv_test PATH=D:\Postgres\bin;D:\Git\usr\bin;$env:PATH ./venv/Scripts/python -m pytest -q tests/test_config_loading.py tests/test_credits_service.py` | 30 passed in 13.07s | 配置 `FLUXCV_SIGNUP_CREDITS` 默认 100、范围 0..1,000,000、启动非法值拒绝且不泄露密钥、过程环境优先、热更新合法生效/非法警告保留旧值/删除恢复默认；`InsufficientCredits`(402 固定消息 `details.balance/required:1`)、`DemoAccountProtected` 自定义消息且默认不变、`AdminCreditAdjustRequest` 严格整数/禁多余字段；积分服务用户 id 正则校验、首次开立发放恰一条 `signup`、重复/并发不重复、配置 0 只建 0 余额钱包不写流水、已有钱包不受配置变更影响、演示账号各路径豁免且不读写钱包、未知账号 404、`ensure_can_call` 余额<1 抛 402、余额 1 放行、视图白名单与时间戳 UTC 转换 |
