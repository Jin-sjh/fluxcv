---
modules: [backend/db, backend/services, backend/routes, backend/auth, backend/security, frontend/admin, backend/tests, workflow/spec-sync]
tags: [账号治理, migration v2, account_events, OPS_REQUESTS, 两层门, AuthGate, JWT 状态校验, password_version, active_sessions, 停用, 解封, 撤销全部会话, 删除账号, 事务回滚, FOR UPDATE, 演示账号, ensure_demo_account, DEMO_ACCOUNT_PROTECTED, 422 双形状, AdminTokenGate, storage 事件, 浏览器 QA, 正式规格同步]
problem_type: 架构
---

# 经验记录：account-governance

## 现象

- 原有 `accounts` 表只有认证字段，没有账号状态、停用信息或治理审计表；`verify_token` 只校验签名、过期、`password_version` 与 `active_sessions`，不检查账号状态，因此停用/删除无法让已签发的 7 天 JWT 立即失效。
- 登录路由原先只对 `is_demo` 检查运行时开关，统一凭据错误处理路径对停用账号没有分支；管理员无法通过浏览器查看账号或执行停用/解封/撤销会话/删除。
- 删除需要清理 5 张表（`accounts` + 4 张业务表）并保留治理事件，既有 `Database.delete_user` 只删 3 张业务表且分别事务，不满足账号删除的原子性与完整性。
- 运维面由 `OPS_REQUESTS` 精确方法+路径集合驱动，新增治理接口若漏登记会被 `AuthGate` 按会话面拦截（或反过来放错面）。
- 独立审查在测试全绿后仍发现前端管理页 1 WARNING/2 SUGGESTION：加载失败后残留旧列表/错误、提交中未禁用且存在未使用变量、令牌变更后对话框状态未清理。
- 规格同步跨 4 个能力（新建 1 + 修改 3），既有 `data-storage` 有硬编码“版本 1/8 表/恢复计数”的测试断言，迁移后需要统一升级到版本 2/9 表。

## 根因

- 认证与会话校验只覆盖“凭据和会话自身是否有效”，缺少“账号此刻是否仍被允许登录”的状态维度；状态检查必须同时落到登录入口与令牌校验两处，并在 `login` 计入失败限流以保持防枚举文案一致。
- 账号删除的原子性要求跨表事务和 `FOR UPDATE` 锁定（含“先查后改”幂等判断），否则并发动作或中途失败会留下半删除或重复事件。
- 运维面路由白名单是精确集合而非前缀匹配，聚合路由必须静态注册路径，防止未登记路径落到错误门禁面或绕过运维面鉴权。
- 前端“运维面 401/503 不跳业务登录页”依赖 `AdminTokenGate` 与管理页的事件解耦；管理页若缓存上一次成功数据，在令牌清除/加载失败时会出现“旧数据 + 新错误”的残留状态。
- 迁移版本升级会牵动多个测试文件的硬编码版本号、表计数、`TRUNCATE` 清单与备份快照期望，只改生产代码而不成组更新会留下隐性不一致或失败假阴性。

## 失败的尝试

- 只改 `verify_token` 不做登录入口状态拒绝：停用账号用正确密码登录仍可能进入后续流程；必须登录与校验双处同时拒绝，并统一返回 401 `INVALID_CREDENTIALS` 计入限流。
- 删除账号沿用 `Database.delete_user` 逐表独立事务：中途失败会留下部分删除，且不删除账号行；改在账号服务单事务内按固定顺序删除 5 张表并写事件，注入异常测试能整体回滚。
- 对已停用或无活跃会话账号的“撤销全部会话”仍递增 `password_version`/写事件：与幂等语义冲突；明确无变化返回 `changed=false`、不改字段、不写重复事件。
- 在启动同步 `ensure_demo_account` 时把 `status` 一并重置为 `active`：会违背“人工停用演示账号重启后仍停用”的治理语义；启动只同步既有 `is_demo` 与密码哈希，不碰停用状态与停用信息。
- 用管理令牌输入框组件自行派发事件解决同标签令牌变更：`AdminTokenGate` 未监听自定义事件；改为管理页直接监听 `storage` 事件（覆盖跨标签与同标签写入）并在令牌变更时清空对话框/错误。
- 迁移测试只改新增断言不更新旧硬编码：旧版本断言（版本 1、8 表、失败注入版本 2）会与新迁移冲突；成组更新为版本 2/9 表/中断版本 3，并为 v1→v2 存量升级保留专门测试。

## 有效的方案

- **迁移 v2**：在 `migrations.py` 追加 `(2, "account_governance", ...)`——`ALTER TABLE accounts ADD COLUMN status ... DEFAULT 'active'`、`disabled_at`、`disabled_reason`，新增 `account_events` 表与 `(created_at, id)` 索引；v1 不改，重复迁移幂等，失败整体回滚；同步 `_ALL_TABLES`/`_EXPECTED_TABLES`、`conftest._BUSINESS_TABLES`、`db_helpers.BUSINESS_TABLES`、备份快照表列表与 `schema_migrations` 行数期望为 2。
- **账号服务事务**：`list_accounts`/`list_account_events` 只查白名单字段（不含 `password_hash`/`password_version`/`active_sessions`），列表按 `created_at DESC, user_id ASC`、事件按 `created_at DESC, id DESC`；四个动作在同一连接事务内 `SELECT ... FOR UPDATE` 锁定账号，按状态/会话判断幂等，更新后用 `RETURNING` 行构造响应，写事件并提交；删除按 `resume_snapshots`/`point_library_backups`/`point_libraries`/`user_profiles`/`accounts` 或约定顺序删 5 表再写 `delete` 事件，演示账号在服务层直接 `DEMO_ACCOUNT_PROTECTED` 409；输入 `user_id` 字符集/长度与 `reason` 去空白后 ≤200 校验返回 `VALIDATION_ERROR` 422。
- **认证与会话拒绝**：`verify_token` 在原有校验外要求 `row["status"] == "active"`；`routes/auth.py` 把停用/未启用演示账号的登录失败并入统一 401 `INVALID_CREDENTIALS` 失败计数；`ensure_demo_account` 只保留既有同步字段，不修改 `status`/停用信息。
- **运维面网关登记**：`security.OPS_REQUESTS` 保持精确 (方法, 路径) 集合，新增 6 条 `/api/admin/...` 路径；路由依赖 `require_admin_token` 仅作声明，`AuthGate` 在外层先鉴权再解析请求体；错误码新增 `ACCOUNT_NOT_FOUND` 404 与 `DEMO_ACCOUNT_PROTECTED` 409。
- **前端管理页**：`/admin/accounts` 不包 `SessionGate`；`api-client` 增加 6 个 `face="admin"` 方法与 `types` 新类型；`admin-accounts-view` 加载时先清空旧数据/错误，失败显示内联错误与重试，提交中禁用对应动作与确认按钮，401/503 交由既有 `AdminTokenGate` 事件处理且不触碰业务会话；直接监听 `storage`（`fluxcv_admin_token`）变化重载并清空对话框；首页模型配置弹窗增加「账号管理」链接。
- **测试与验证**：后端先红后绿补治理服务/API/令牌/登录限流/演示账号/迁移 v1→v2/备份恢复用例，注入删除表或写事件异常验证整体回滚；全量 pytest 真实 PG 18.6 `1706 passed, 1 skipped`；真实 PG18 v1→v2 单 worker API QA 85 项与真实 Chromium 浏览器 QA 44 项（含 390px、503、键盘、演示账号禁删、事件刷新）；独立只读审查 0 CRITICAL/1 WARNING/2 SUGGESTION 并在 `8602243` 修复。
- **规格同步**：用脚本按需求标题匹配整块替换修改需求、逐字节比对增量、验证未点名需求与顺序不变；新建 `account-governance` 正式规格（8 需求/29 场景），合并 `user-auth`（6 修改）、`api-access-control`（5 修改）、`data-storage`（5 修改，含迁移场景从版本 1 有意改写为版本 2）；同步 `backend/API.md` 第 11 节、`README.md`、`architecture.md`、`domain-model.md`、环境变量示例与规则。

## 验证证据

- 后端全量（真实临时 PG 18.6，`FLUXCV_TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:55600/fluxcv_test`）：`pytest -q tests` → `1706 passed, 1 skipped in 604.58s`（唯一 skip 为既有 Windows/POSIX 条件跳过 `test_model_config_service.py:191`）；集成自检 11 个相关测试文件 `190 passed`。
- 前端：`npm run lint`（0 错误 0 警告）、`npx tsc --noEmit`、`npm run build` 通过（静态导出含 `/admin/accounts`）。
- 真实服务 QA：PG 18.6 从 v1 升级 v2 的单 worker API QA 85 项全部通过；真实 Chromium 浏览器 QA 44 项全部通过（5 张截图覆盖加载、操作后、390px、最终桌面、503 未配置）。
- 安全与审查：`pip-audit` 无已知漏洞、`npm audit --omit=dev` 0 漏洞；响应/日志敏感串断言与 diff 扫描通过；独立只读审查范围 `7434f6e..487e094` 0 CRITICAL / 1 WARNING / 2 SUGGESTION 全部修复并重验；提交信息检查 `tools/check-commit-msg.sh --range 7434f6e..HEAD` 退出 0。
- 规格同步自检：4 份正式规格（`user-auth` 10/38、`api-access-control` 14/48、`data-storage` 8/31、`account-governance` 8/29）全部 OK，无变更标题、无 TBD Purpose、无退役；归档前复核 `tasks.md` 10/10 勾选、目录齐全、目标归档目录不存在。

## 预防

- 账号状态这类“会话之外的实时授权条件”必须同时落在登录入口与令牌校验函数，并在登录失败路径保持统一错误文案与限流计数；新增账号字段时列出全部读取/校验/写入点，避免只改一半。
- 跨表不可逆动作（删除账号、批量清理）一律单事务 + 行锁 + 幂等判断 + 注入失败回滚测试；无变化动作明确返回 `changed=false` 且不写审计事件，避免重复留痕与语义漂移。
- 新增运维面接口必须同步 `OPS_REQUESTS` 精确路径、路由声明、`api-client` 的 admin face 方法与文档/规格；测试覆盖无令牌、仅会话令牌、未配置管理令牌、畸形请求体与不存在路径。
- 启动幂等同步逻辑（演示账号等）不得覆盖人工治理状态；新增字段时明确“启动同步哪些字段、不碰哪些字段”，并写重启后状态保持测试。
- 前端运维面页面不要缓存跨令牌的成功状态：令牌清除/加载失败先清空旧数据与对话框；提交中禁用所有相关动作；同标签与跨标签令牌变化统一监听 `storage`；401/503 只走运维面提示，不触碰业务会话。
- 迁移版本升级时把测试里硬编码的版本号、表计数、清库清单、备份/恢复快照期望当作同一改动成组更新，并保留旧版本存量升级与失败回滚用例。
- 规格同步后归档前再跑一次自检脚本核对增量与正式规格一致、任务全勾选、目录文件齐全，再 `git add` 新文件后 `git mv` 整体归档；缺 `knowledge.md` 不得归档。
