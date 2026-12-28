# 验证记录：account-governance

任务起点提交：7434f6e

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `cd backend && ./venv/Scripts/python -m pytest -q tests/test_db_migrations.py tests/test_db_isolation.py tests/test_database_startup.py tests/test_backup_db_scripts.py`（`FLUXCV_TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:55600/fluxcv_test`，PATH 含 `D:\Postgres\bin`；先改测试确认红：`apply_migrations() == 2` 失败） | 42 passed in 75.20s | 迁移版本 2（accounts 状态/停用列 + account_events 表/索引）、v1→v2 存量升级保原值、v2 失败整体回滚、broken v3 回滚、测试清库/隔离/启动断言同步、PG18 真实备份恢复往返含新列/新表通过 |
| 1.2 | `cd backend && ./venv/Scripts/python -m pytest -q tests/test_account_governance.py tests/test_accounts.py tests/test_demo_account.py`（真实 PostgreSQL 测试库；先写 `test_account_governance.py` 并确认红：`AccountNotFound` 导入失败） | 51 passed in 36.53s | 账号状态/视图白名单、列表排序与字段白名单、事件倒序/默认 50/上限/422、四动作单事务与幂等（停用/解封/无会话撤销 `changed=false` 不写事件不递增版本）、动作响应与列表一致、删除清 5 张表并保留事件、业务表删除/事件写入失败整体回滚、演示账号 409 禁删、`ensure_demo_account` 保持停用状态、非法 user_id/reason 422 |
| 1.3 | CP1 小结写入 `workflow-state.md`；确认 1.1/1.2 测试记录，`git status --short` 提交前仅含本次检查点记录 | 通过 | 恢复点提交见 `git log`（`7fbf5b7` 后本次 CP1 提交）；未改业务代码 |
| 2.1 | `cd backend && ./venv/Scripts/python -m pytest -q tests/test_token_service.py tests/test_auth_api.py tests/test_session_gate.py tests/test_demo_account.py`（真实 PostgreSQL 测试库；先写测试确认红：仅改 status=disabled 时 `verify_token` 未拒绝） | 67 passed in 42.64s | 停用账号状态即使版本/sid 匹配也 401、治理停用/解封后旧 JWT 仍 401 且新登录有效、删除账号旧 JWT 401；停用账号正确密码登录统一 401 `INVALID_CREDENTIALS` 不签发不改变会话、同用户名注册 409、失败计入限流并触发 429、解封成功后重置计数；网关业务接口拒绝停用/删除旧会话；演示账号重启保留停用、停用登录 401、解封后可登录 |
| 2.2 | `cd backend && ./venv/Scripts/python -m pytest -q tests/test_account_governance.py tests/test_admin_auth.py tests/test_session_gate.py`（真实 PostgreSQL 测试库；先写 API 测试确认红：仅会话访问新路由得到 404 而非 401） | 72 passed in 24.80s | 6 个运维面路由：缺失/错误/仅登录会话 401 且畸形 JSON 先 401、未配置管理令牌 503、`OPS_REQUESTS` 既有 5 条+新 6 条精确集合；账号列表排序与白名单（不含哈希/版本/会话标识/管理令牌）、事件倒序与 limit 0/201/-1/abc 422；停用/解封/撤销响应与列表一致且重复/无会话撤销 `changed=false` 不写事件；404/409 演示账号禁删/422 两种形状；删除清业务表、事件保留、旧 JWT 401、用户名释放可重注册；既有 `GET /api/profiles` 不变 |
| 2.3 | `cd backend && ./venv/Scripts/python -m pytest -q tests`（真实 PostgreSQL 测试库 `fluxcv_test`，PATH 含 `D:\Postgres\bin` 与 Git usr bin） | 1706 passed, 1 skipped in 562.45s | 后端全量通过；1 skipped 为既有 Windows/POSIX 条件跳过 `test_model_config_service.py:191`（POSIX mode bits），非本变更回归；备份/恢复脚本真实 PG18 往返用例本次通过 |
| 3.1 | `cd frontend && npm run lint`、`cd frontend && npx tsc --noEmit` | 通过（0 错误 0 警告） | `types/index.ts` 新增 `AdminAccountStatus`/`AdminAccount`/`AdminAccountEvent`/列表与动作响应类型；`api-client.ts` 新增 6 个 `face="admin"` 方法（动作体只含非空裁剪 `reason`，401/503 复用 `AdminTokenGate` 事件）；`model-config-modal.tsx` 增加 `Link` 指向 `/admin/accounts` |
| 3.2 | `cd frontend && npm run lint`、`cd frontend && npx tsc --noEmit`、`cd frontend && npm run build`（先修正 `ADMIN_TOKEN_CHANGED_EVENT` 从 `admin-token` 导入） | 通过；静态导出生成 `/admin/accounts` 路由 | `app/admin/accounts/page.tsx`（不包 `SessionGate`）+ `components/admin-accounts-view.tsx`：加载中/加载失败+重试/空列表/账号数、状态与演示徽标、时间/停用原因/活跃会话、停用原因对话框/解封/撤销确认/删除二次确认（演示账号删除禁用+说明、提交中禁用、`changed=false` 固定提示、错误内联）；最近 50 条事件标签/用户名/user_id/时间/原因；监听同标签令牌变更与 `storage` 跨标签重载；390px 可换行布局与 `break-all` |
| 3.3 | CP3 小结写入 `workflow-state.md`；确认 3.1/3.2 lint/tsc/build 通过；`git status --short` 提交前仅含本次前端改动与检查点记录 | 通过 | 恢复点提交见 `git log`；`frontend/dist` 为忽略构建产物，未提交 |
| 4.1 | `cd backend && ./venv/Scripts/python -m pytest -q tests/test_account_governance.py tests/test_db_migrations.py tests/test_db_isolation.py tests/test_database_startup.py tests/test_backup_db_scripts.py tests/test_auth_api.py tests/test_token_service.py tests/test_session_gate.py tests/test_admin_auth.py tests/test_demo_account.py tests/test_accounts.py`；`cd frontend && npm run lint && npx tsc --noEmit && npm run build`；失败证据：临时把 `backend/app/services/accounts.py` 换回任务起点 `7434f6e` 版本跑治理测试得到收集失败 `AttributeError: module 'app.services.accounts' has no attribute 'EVENT_DEFAULT_LIMIT'`，临时移走 `admin-accounts-view.tsx` 跑 `tsc --noEmit` 得到 `TS2307 Cannot find module '@/components/admin-accounts-view'`，随后均已恢复且工作区干净 | 后端 190 passed in 155.98s；前端 lint/tsc/build 通过（静态导出含 `/admin/accounts`） | 按 `specs/account-governance/spec.md` 8 需求/29 场景核对：列表/事件/四动作/演示账号约束/登录限流/旧 JWT 拒绝/事务回滚/API 白名单与 401/503/422 均有对应测试；前端场景由构建与阶段 5 真实浏览器 QA 验证；核心实现回退/移除后对应检查确实失败 |

## 规格一致性

## 回归验证

## 审查

## QA

## 验收条件

## 未覆盖的范围

## 交付
