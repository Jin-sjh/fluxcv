# Tasks

## 1. 数据库迁移与账号服务（CP1）

- [ ] 1.1 追加迁移版本 2（账号治理列、`account_events` 表与索引），并同步测试清库/迁移/备份表列表
  - Files: `backend/app/db/migrations.py`、`backend/tests/conftest.py`、`backend/tests/db_helpers.py`、`backend/tests/test_db_migrations.py`、`backend/tests/test_db_isolation.py`、`backend/tests/test_database_startup.py`、`backend/tests/test_backup_db_scripts.py`
  - Steps: 先改 `test_db_migrations.py` 写会失败的断言与场景（空库到版本 2、9 张表、`accounts` 新列与约束、`account_events` 列与索引、版本 1 数据库原地升级保留存量账号字段、重复迁移幂等、失败整次回滚且不留下新增列/表），把该文件硬编码版本断言更新为版本 2/`[1,2]`/计数 2 并把失败回滚注入的 broken 迁移版本从 2 改为 3；同步 `_ALL_TABLES`/`_EXPECTED_TABLES`、`conftest._BUSINESS_TABLES`、`db_helpers.BUSINESS_TABLES`；更新 `test_db_isolation.py` 种子插入 `account_events` 一行并改版本断言，更新 `test_database_startup.py` 启动输出与版本列表断言；`test_backup_db_scripts.py` 的 `SNAPSHOT_TABLES` 加入 `account_events`、`schema_migrations` 期望 2 行、种子写入 `account_events` 与停用状态账号的新列值并断言恢复一致；在 `migrations.py` 追加 `(2, "account_governance", ...)`；运行迁移、隔离、启动、备份脚本相关测试（具备 PG18 工具时真实备份恢复往返）
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_db_migrations.py tests/test_db_isolation.py tests/test_database_startup.py tests/test_backup_db_scripts.py`（真实 PostgreSQL 测试库；本机无 PG 客户端时备份脚本真实工具用例按基线条件 skip 并记录）
- [ ] 1.2 扩展账号服务：状态字段、账号列表、治理事件查询、停用/解封/撤销会话/删除事务动作、错误类与输入校验
  - Files: `backend/app/services/accounts.py`、`backend/app/exceptions.py`、`backend/tests/test_account_governance.py`、`backend/tests/test_accounts.py`、`backend/tests/test_demo_account.py`
  - Steps: 先写会失败的服务层测试覆盖 `_COLUMNS`/`_row_to_account` 新字段与 `accounts` 建表默认状态、`list_accounts` 排序与字段白名单、`list_account_events` 倒序与 limit、`disable_account`（状态/停用信息/版本递增/会话清空/事件/重复幂等/响应取更新后行）、`enable_account`（恢复状态/清空停用信息/不动密码版本/重复幂等/响应取更新后行）、`revoke_account_sessions`（多会话失效/保留密码/仍残留会话的停用账号可撤销/无会话含已停用账号无操作不写事件不递增版本/响应取更新后行）、`delete_account`（清理 5 张表+账号+事件保留/重复不存在 404/演示账号 409 不变/事务任一步失败整体回滚）、非法 `user_id` 与超长原因 422；实现 `AccountNotFound`/`DemoAccountProtected` 与 `accounts.py` 函数，调整 `ensure_demo_account` 不改停用状态并补启动保留状态测试；运行服务层与账号既有测试
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_account_governance.py tests/test_accounts.py tests/test_demo_account.py`
  - Depends on: 1.1
- [ ] 1.3 检查点 CP1 小结与恢复点
  - Files: `.viberigor/state/workflow-state.md`、`backend/` 相关改动
  - Steps: 确认 1.1/1.2 测试通过，记录 CP1 小结（迁移与服务事务已验证），本地提交作为恢复点
  - Verify: `git status --short` 检查工作区干净；提交信息检查通过
  - Depends on: 1.2

## 2. 鉴权、认证与运维面接口（CP2）

- [ ] 2.1 会话校验状态拒绝、停用账号登录拒绝与限流、演示账号启动不自动解封
  - Files: `backend/app/services/tokens.py`、`backend/app/routes/auth.py`、`backend/tests/test_token_service.py`、`backend/tests/test_auth_api.py`、`backend/tests/test_session_gate.py`、`backend/tests/test_demo_account.py`
  - Steps: 先写失败测试：停用/删除账号既有 JWT 访问业务接口 401 `UNAUTHORIZED`、解封后旧 JWT 仍 401 而重新登录有效；停用账号正确密码登录 401 `INVALID_CREDENTIALS` 统一提示、不签发令牌、计入登录失败阈值后 429、解封后成功登录重置计数；停用账号注册仍 409 `USERNAME_TAKEN`；人工停用演示账号后 `TestClient(app)` 启动不自动解封；实现 `verify_token` 状态检查与 `routes/auth.py` 停用拒绝分支（并入 `record_failure`）；运行该组测试
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_token_service.py tests/test_auth_api.py tests/test_session_gate.py tests/test_demo_account.py`
  - Depends on: 1.2
- [ ] 2.2 新增运维面账号治理路由并登记网关 `OPS_REQUESTS`
  - Files: `backend/app/models/account_admin.py`、`backend/app/routes/admin_accounts.py`、`backend/app/routes/__init__.py`、`backend/app/security.py`、`backend/tests/test_account_governance.py`、`backend/tests/test_admin_auth.py`、`backend/tests/test_session_gate.py`
  - Steps: 先写失败 API 测试：6 个路由无令牌/错误令牌/仅登录会话 401、未配置管理令牌 503、畸形 JSON 先 401、`GET /api/admin/accounts` 返回排序与字段白名单、`GET /api/admin/account-events?limit=` 排序与 0/201/abc 422、4 个动作路由的 200/404/409/422 与响应字段（动作响应状态/停用信息/活跃会话数与随后列表一致，重复/无会话撤销 `changed=false` 无事件）、既有 `GET /api/profiles` 不变；实现 `AdminAccountActionRequest`、路由模块（`/api/admin` 前缀、`_admin` 依赖）、在 `routes/__init__.py` 挂载、在 `OPS_REQUESTS` 精确登记 6 条；运行账号治理/管理令牌/会话门测试
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_account_governance.py tests/test_admin_auth.py tests/test_session_gate.py`
  - Depends on: 2.1
- [ ] 2.3 检查点 CP2 小结与恢复点
  - Files: `.viberigor/state/workflow-state.md`、`backend/` 相关改动
  - Steps: 确认 2.1/2.2 测试及后端全量 pytest 通过（条件 skip 如实记录），记录 CP2 小结并本地提交作为恢复点
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests`；`git status --short`
  - Depends on: 2.2

## 3. 前端账号管理页（CP3）

- [ ] 3.1 前端治理类型、运维面 API 方法与首页入口链接
  - Files: `frontend/src/types/index.ts`、`frontend/src/lib/api-client.ts`、`frontend/src/components/model-config-modal.tsx`
  - Steps: 新增 `AdminAccountStatus`、`AdminAccount`、`AdminAccountEvent`、列表/动作响应类型；在 `apiClient` 增加 `listAdminAccounts`、`listAdminAccountEvents(limit)`、`disableAdminAccount`、`enableAdminAccount`、`revokeAdminAccountSessions`、`deleteAdminAccount`（全部 `face="admin"`，动作体携带 `user_id` 与可选非空 `reason`）；在模型配置弹窗增加「账号管理」`Link` 指向 `/admin/accounts`；运行 lint 与类型检查
  - Verify: `cd frontend && npm run lint`、`cd frontend && npx tsc --noEmit`
  - Depends on: 2.2
- [ ] 3.2 新增 `/admin/accounts` 页面与账号治理视图组件
  - Files: `frontend/src/app/admin/accounts/page.tsx`、`frontend/src/components/admin-accounts-view.tsx`
  - Steps: 实现静态导出客户端页面（不包 `SessionGate`）与视图组件：加载账号与最近事件、加载中/空列表/错误重试状态、账号状态/演示徽标/时间/停用原因/活跃会话数展示、停用原因对话框、解封、撤销会话、删除二次确认、演示账号禁删说明、提交中禁用与成功后刷新（`changed=false` 显示无变化提示）、内联错误、监听 `ADMIN_TOKEN_CHANGED_EVENT` 与 `window.storage`（`fluxcv_admin_token`）重载、`admin` 面 401/503 复用 `AdminTokenGate` 且不跳业务登录页、键盘可操作与 390px 无横向溢出；运行 lint、类型检查与构建（确保无 `next dev` 同时运行）
  - Verify: `cd frontend && npm run lint`、`cd frontend && npx tsc --noEmit`、`cd frontend && npm run build`
  - Depends on: 3.1
- [ ] 3.3 检查点 CP3 小结与恢复点
  - Files: `.viberigor/state/workflow-state.md`、`frontend/` 相关改动
  - Steps: 确认 3.1/3.2 的 lint/tsc/build 通过，记录 CP3 小结并本地提交作为恢复点
  - Verify: `git status --short`（`frontend/dist` 被忽略，不提交构建产物）
  - Depends on: 3.2

## 4. 集成检查

- [ ] 4.1 账号治理端到端自检（后端治理/认证/门禁测试 + 前端构建）
  - Files: `backend/tests/test_account_governance.py`、`backend/tests/test_db_migrations.py`、`backend/tests/test_db_isolation.py`、`backend/tests/test_database_startup.py`、`backend/tests/test_backup_db_scripts.py`、`backend/tests/test_auth_api.py`、`backend/tests/test_session_gate.py`、`backend/tests/test_admin_auth.py`、`frontend/src/app/admin/accounts/page.tsx`、`frontend/src/components/admin-accounts-view.tsx`
  - Steps: 按本需求 `specs/account-governance/spec.md` 场景逐条核对测试覆盖；运行后端账号治理/迁移/认证/门禁相关测试全集与前端 lint/tsc/build；临时将核心实现文件（如 `accounts.py` 治理函数与 `admin-accounts-view.tsx`）换回任务起点版本确认相关检查失败后换回（或说明任务起点尚无该文件无法回退时的等价失败证据）；确保工作区只含本次改动与构建忽略产物
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_account_governance.py tests/test_db_migrations.py tests/test_db_isolation.py tests/test_database_startup.py tests/test_backup_db_scripts.py tests/test_auth_api.py tests/test_token_service.py tests/test_session_gate.py tests/test_admin_auth.py tests/test_demo_account.py tests/test_accounts.py`；`cd frontend && npm run lint && npx tsc --noEmit && npm run build`
  - Depends on: 1.3, 2.3, 3.3
