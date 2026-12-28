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

检查时间：2026-12-29　轮次：第 2 轮（审查修复后复查）
改动范围：`7434f6e..8602243`，共 30 个文件
检查方式：按规格一致性检查逐条对照 `tasks.md`、4 份规格增量、`design.md` D1–D6 与改动范围代码/测试；只阅读与搜索，未运行测试

### 对照汇总

| 承诺来源 | 行数 | 符合 | 有问题 | 不适用 | 未核实 |
|---|---|---|---|---|---|
| 任务 | 10 | 10 | 0 | 0 | 0 |
| 需求（新增、修改） | 24 | 24 | 0 | 0 | 0 |
| 需求（删除） | 0 | — | — | 无删除需求 | — |
| 需求（改名） | 0 | — | — | 无改名需求 | — |
| 场景 | 98 | 98 | 0 | 0 | 0 |
| 设计决定 | 6 | 6 | 0 | 0 | 0 |
| 规格外行为 | — | — | 0 | — | — |

- **任务 10/10 符合**：`tasks.md` 1.1–4.1 全部勾选，且“任务验证”均有通过记录（1.1 42 passed、1.2 51 passed、2.1 67 passed、2.2 72 passed、2.3 后端全量 1706 passed/1 skipped、3.1–3.2 lint/tsc/build 通过、4.1 后端 190 passed + 前端 lint/tsc/build 通过）。1.3、2.3、3.3 检查点也各有恢复点提交与小节记录。
- **需求 24 条符合（新增 8 + 修改 16）**：
  - `account-governance` 新增 8 条 / 29 个场景：`backend/app/db/migrations.py:16-143`（v2 DDL）、`backend/app/services/accounts.py:97,300-557`（视图、列表、事件、四动作、事务与校验）、`backend/app/routes/admin_accounts.py:19-59`（6 路由）、`backend/app/security.py:119-131`（`OPS_REQUESTS` 精确 11 条）、`backend/app/exceptions.py:170-194`（404/409）、`frontend/src/app/admin/accounts/page.tsx`、`frontend/src/components/admin-accounts-view.tsx`、`frontend/src/lib/api-client.ts:204-270`、`frontend/src/types/index.ts`、`frontend/src/components/model-config-modal.tsx`（入口链接）；测试见 `backend/tests/test_account_governance.py`（全部 26 个用例）及阶段 5 真实 PG/浏览器 QA。
  - `user-auth` 修改 6 条 / 26 个场景：`backend/app/services/accounts.py`（状态列、注册唯一性、删除释放用户名、演示账号保持停用）、`backend/app/services/tokens.py:65-78`（`status != active` 拒绝）、`backend/app/routes/auth.py:66-107`（停用/未启用演示账号统一 401 并计限流）；测试见 `test_accounts.py`、`test_auth_api.py`、`test_token_service.py`、`test_session_gate.py`、`test_demo_account.py`。
  - `api-access-control` 修改 5 条 / 23 个场景：`security.py` 两层门与新 6 条 `OPS_REQUESTS`、`routes/admin_accounts.py` 路由依赖、`api-client.ts` `face="admin"` 的 6 个方法与凭据分流、`AdminTokenGate` 401/503 事件、`admin-accounts-view.tsx` 不跳转业务登录页；测试见 `test_admin_auth.py`、`test_session_gate.py`、`test_account_governance.py` 与浏览器 QA 401/503 场景。
  - `data-storage` 修改 5 条 / 20 个场景：`migrations.py` v2、`accounts.py` 单事务五动作与事件、`test_db_migrations.py`（v1→v2 升级/幂等/失败回滚）、`test_db_isolation.py`、`test_database_startup.py`、`test_backup_db_scripts.py`（含真实 PG18 备份恢复往返新表/新列）及阶段 5 API QA v1 fixture 升级。
- **设计决定 6/6 符合**：D1 迁移 v2 纯增量（`migrations.py:16-143`）；D2 账号读写模型、白名单视图、`FOR UPDATE` 单事务与响应取更新后行（`accounts.py:50-98,300-557`）；D3 登录/会话拒绝与限流统一分支（`tokens.py:65-78`、`auth.py:66-107`）；D4 6 个运维面接口契约、422 两种形状与精确路径登记（`admin_accounts.py`、`account_admin.py:8`、`security.py:119-131`）；D5 `/admin/accounts` 数据层、加载/空/错误/提交中/无变化/内联错误、令牌变更重载与 390px 布局（`admin-accounts-view.tsx`、`page.tsx`、`model-config-modal.tsx`）；D6 测试与验证设计（迁移/服务/API/隔离/备份/前端/真实 QA 均有对应实现与记录）。
- **规格外行为**：检查改动范围全部新增/修改的对外行为（HTTP 路由、响应字段/错误码、前端页面与文案、CLI/脚本）均能在 4 份规格增量中找到对应需求或场景；未见未登记的公开端点、响应字段或环境变量。W1/S1/S2 仅修正前端加载失败残留、提交中禁用与令牌变更状态清理，不新增对外契约。

### CRITICAL

无

### WARNING

无（代码审查提出的 W1 已在 `8602243` 修复，本轮复核 `admin-accounts-view.tsx` 加载失败时清空 `accounts/events`、渲染条件补 `!loading && !loadError`、401/503 同步清理对话框状态，判定符合）

### SUGGESTION

无（代码审查提出的 S1、S2 已在 `8602243` 修复，本轮复核提交中禁用统一依赖 `pending !== null`、所有行按钮禁用、移除未用 `rowBusy`、令牌变更重载前清空对话框/原因/错误，判定符合）

### 未核实

无

### 结论

没有 CRITICAL。WARNING 0 个，SUGGESTION 0 个。本检查未运行测试，验收证据见本文件后续各节。

## 回归验证

- **六类验证（静态/单元/集成/兼容性回归/端到端/性能与安全）**：

| 类别 | 命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 静态检查 | `cd frontend && npm run lint`；`cd frontend && npx tsc --noEmit`；`cd frontend && npm run build`（`NEXT_PUBLIC_API_URL=http://127.0.0.1:8770`） | 通过（0 error 0 warning；tsc 0 错误；构建生成静态导出含 `/admin/accounts`） | 在审查修复后重跑；`frontend/dist` 被忽略不入库 |
| 单元与集成 | `FLUXCV_TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:55600/fluxcv_test PATH=D:\Postgres\bin;D:\Git\usr\bin;$env:PATH ./venv/Scripts/python -m pytest -q tests` | 通过 `1706 passed, 1 skipped in 604.58s (0:10:04)` | 阶段 5 全量；唯一 skip 为既有 Windows/POSIX 条件跳过 `test_model_config_service.py:191`；修复提交 `8602243` 仅改前端，后端未变；4.1 集成检查 `190 passed in 155.98s` |
| 兼容性回归 | 全量 pytest 中既有认证/会话/演示账号/管理令牌/两层门/迁移/备份恢复/`GET /api/profiles`/`DELETE /api/profile/{user_id}` 用例；真实 PG18 v1 fixture 升级后 legacy 账号登录与业务数据保留 | 通过（全部既有用例保持通过；API QA 逐项断言 legacy 账号/数据保留） | 无新增失败，无历史遗留失败（唯一 skip 与基线一致） |
| 端到端 | 真实 PG18.6 + 单 worker uvicorn API QA（85 项）；真实 Chromium 1260 + 静态导出浏览器 QA（44 项） | 通过（`ALL API QA CHECKS PASSED: 85`；`ALL BROWSER QA CHECKS PASSED: 44`） | 见 `## QA` |
| 性能与安全 | `cd backend && ./venv/Scripts/python -m pip_audit -r requirements.txt`；`cd frontend && npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org`；`git diff 7434f6e..HEAD -- backend/app frontend/src` 敏感串扫描；API/浏览器 QA 日志与响应无敏感串断言 | 通过（`No known vulnerabilities found`；`found 0 vulnerabilities`；diff 仅预期字段/常量名，无新增凭据或连接串；QA 日志无密码/哈希/JWT/管理令牌/连接串） | 未新增依赖、环境变量或外部服务；单 worker 前提不变 |
| 迁移与备份恢复 | `test_db_migrations.py`/`test_db_isolation.py`/`test_database_startup.py`/`test_backup_db_scripts.py`（真实 PG18 工具） | 通过（42 passed；含 v1→v2、幂等、失败回滚、9 表备份恢复往返） | 生产主机演练仍未做，见未覆盖范围 |

- **提交信息检查**：`PATH=D:\Git\usr\bin;$env:PATH bash tools/check-commit-msg.sh --range 7434f6e..HEAD` 退出码 0，`7434f6e..8602243` 11 个提交全部符合 `<type>[(scope)][!]: <description>`，类型仅为 `feat/fix/docs`（合法集合内）；每个提交时本地 `commit-msg` hook 也实际执行并通过。
- **本地 Hook 与 CI 等价命令**：项目 `core.hooksPath=tools/git-hooks`，`commit-msg` hook 调用 `tools/check-commit-msg.sh`；`.github/workflows/ci.yml` 包含 `backend`（`pip_audit` + `pytest -q tests`，PostgreSQL service）、`frontend`（`npm ci` → `tsc --noEmit` → `npm run lint` → `npm run build` → `npm audit --omit=dev --audit-level=high`）与 `commit-messages`（`check-commit-msg.sh --range`）三个 job。本地已运行对应后端 pytest/pip-audit、前端 tsc/lint/build/npm audit、提交信息检查与 hook 等价命令；`npm ci` 未重跑（本变更未改 `package-lock.json`，沿用已有 `node_modules`）。远端 GitHub Actions 首跑结果待推送后读取，未在本地伪造。
- **测试改写核对**：既有测试仅按 v2 表/列/版本/种子同步与新增治理用例，未删除既有断言覆盖：`test_db_migrations.py`（版本 2/9 表/失败注入改 v3/新增 v1→v2）、`test_db_isolation.py`（种子含 `account_events`）、`test_database_startup.py`（启动输出版本 2）、`test_backup_db_scripts.py`（快照表含 `account_events`、schema_migrations 2 行、停用列值）、`test_accounts.py`（状态字段）、`test_admin_auth.py`（`OPS_REQUESTS` 精确含 11 条）、`test_auth_api.py`/`test_token_service.py`/`test_session_gate.py`/`test_demo_account.py`（停用拒绝、限流、启动不解封）；`conftest.py`/`db_helpers.py` 清库表加入 `account_events`；新增 `test_account_governance.py`。

## 审查

- 审查范围：`7434f6e..487e094` 全部 10 个提交、30 个文件；独立只读子 agent `ses_d42440710ffeFlNiXgzwu6xfAb`，未创建 worktree、未修改代码。
- 审查结论：**0 CRITICAL / 1 WARNING / 2 SUGGESTION**。

| 编号 | 级别 | 位置 | 意见 | 核实与处置 | 修复提交 |
|---|---|---|---|---|---|
| W1 | WARNING | `frontend/src/components/admin-accounts-view.tsx` 加载失败分支 | 加载失败时可能残留上一次成功加载的账号/事件列表 | 已核实：改为 `catch` 清空 `accounts/events`，列表/事件渲染条件补 `!loading && !loadError`，401/503 同时清空对话框/原因/对话框错误 | `8602243` |
| S1 | SUGGESTION | `admin-accounts-view.tsx` | `dialogSubmitting` 在对话框关闭后仍可能保留 pending 状态；行级 `rowBusy` 未使用 | 已核实：`dialogSubmitting` 改为 `dialog !== null && pending !== null`，所有行操作按钮统一 `disabled={pending !== null}`（删除另加 `isDemo`），移除 `rowBusy` | `8602243` |
| S2 | SUGGESTION | `admin-accounts-view.tsx` 令牌变更监听 | 同标签/跨标签令牌变更触发重载前未清理对话框/原因/错误 | 已核实：重载前统一清空 `dialog/reason/dialogError` | `8602243` |

- 修复后复查：主执行者重读最终 `admin-accounts-view.tsx` 并重跑 `npm run lint`、`npx tsc --noEmit`、`npm run build` 与浏览器 QA（44 项含 401 清令牌隐藏旧行、pending 禁用、内联失败、跨标签令牌变更）；修复不改变规格层面行为，未追加 `tasks.md` 任务，记入本表与上述验证记录。修复未再由独立子 agent 二次只读审查（范围仅前端 1 个文件、25 增 11 删，已由主执行者逐行复核与真实浏览器 QA 覆盖）。
- 审查过程 `design.md` 无需改正的事实判断；未发现范围外问题条目新增。

## QA

- **真实 PostgreSQL 18.6 v1→v2 单 worker API QA**：
  - 脚本：`C:\Users\ThinkPad\AppData\Local\Temp\opencode\s68_pg_api_qa.py`；原始输出：`C:\Users\ThinkPad\AppData\Local\Temp\opencode\s68-api-qa.out`；服务日志：`C:\Users\ThinkPad\AppData\Local\Temp\opencode\s68-qa\server-run1.log`、`server-run2.log`。
  - 环境：本机临时 PostgreSQL 18.6 `127.0.0.1:55600`，库 `fluxcv_qa_c`，单 worker uvicorn `127.0.0.1:8770`。
  - 结果：**`ALL API QA CHECKS PASSED: 85`**。覆盖 v1 fixture 迁移到 v2 与幂等、legacy 账号/业务数据保留、启动建演示账号不自动解封、列表/事件白名单与排序、停用/解封/撤销全部会话/删除事务、`changed=false` 不写事件、旧 JWT 401、停用登录 401 与计限流、注册唯一性/删除释放用户名、演示账号 409 禁删、重启保留停用、422 两种形状、404、日志无敏感串。
- **真实浏览器 QA（`/admin/accounts`）**：
  - 脚本：`C:\Users\ThinkPad\AppData\Local\Temp\opencode\s68_browser_qa.py`；原始输出：`C:\Users\ThinkPad\AppData\Local\Temp\opencode\s68-browser-qa.out`；截图：`C:\Users\ThinkPad\AppData\Local\Temp\opencode\s68-browser\shots\01-loaded.png`、`02-after-actions.png`、`03-390px.png`、`04-final-1280.png`、`05-503-unconfigured.png`。
  - 环境：Playwright 1.40 + 真实 Chromium 1260（`chrome.exe`）headless；`frontend/dist` 静态服务 `127.0.0.1:3101`（`/admin/accounts` 映射到 `admin/accounts.html`），真实后端 `127.0.0.1:8770`，库 `fluxcv_qa_browser`。
  - 结果：**`ALL BROWSER QA CHECKS PASSED: 44`**。覆盖无令牌打开令牌输入框且不跳业务登录页、错误令牌再次 401、有效令牌加载列表、停用填原因、解封、撤销会话、删除二次确认与演示账号禁删、`changed=false` 提示、加载失败/401 清令牌后旧账号行与操作按钮不显示、同标签与跨标签令牌保存/清除重载、首页模型配置弹窗链接、390px 无横向溢出、Enter 打开对话框/Escape 关闭、提交中禁用对话框与行按钮、操作失败内联错误、503 未配置提示不弹令牌框、日志无敏感串；无预期外 console/page error（仅过滤预期 401/500 与首页静态服务未映射 `.txt` 的 RSC 预取 404，非页面缺陷）。
- **无障碍**：未单独做完整 WCAG 2.2 AA 专项走查；浏览器 QA 已实测纯键盘 Enter/Escape 操作、表单标签关联、`role="status"`/`role="alert"`、对话框焦点管理及 390px 无横向溢出。完整无障碍专项未验证项记入“未覆盖的范围”。

## 验收条件

| 验收条件 | 证据 | 结果 |
|---|---|---|
| AC1 迁移与存量兼容 | `test_db_migrations.py` 空库到 v2/9 表/v1 原地升级保留字段/重复幂等/失败回滚；`test_db_isolation.py`、`test_database_startup.py`、`test_backup_db_scripts.py` 真实 PG18 往返；API QA v1 fixture 迁移与幂等、legacy 行保留 | 通过 |
| AC2 账号列表与运维面隔离 | `test_account_governance.py` 列表排序/字段白名单/事件与 6 路由 401/503/422；`test_admin_auth.py` `OPS_REQUESTS` 精确集合与畸形 JSON 先 401；`test_session_gate.py` 仅会话 401；API QA 与浏览器 QA 401/503；`GET /api/profiles` 既有测试与 `test_existing_profiles_ops_endpoint_unchanged` | 通过 |
| AC3 停用与解封 | `test_account_governance.py` 停用/解封/幂等/响应一致；`test_auth_api.py` 停用登录 401 与限流/注册 409/解封重置；`test_token_service.py`、`test_session_gate.py` 旧 JWT 拒绝；API QA 全链路；浏览器 QA 停用/解封 | 通过 |
| AC4 撤销全部会话 | `test_account_governance.py` 多会话/停用账号残留会话/无会话 `changed=false`/保留密码；`test_token_service.py` 多会话失效；API QA 与浏览器 QA 撤销动作 | 通过 |
| AC5 删除账号与数据 | `test_account_governance.py` 清 5 表/保留事件/事务回滚（删业务表失败与写事件失败）/演示账号 409/重复注册释放用户名；`test_token_service.py`/`test_session_gate.py` 旧 JWT 401；API QA 删除与回滚；浏览器 QA 删除二次确认 | 通过 |
| AC6 演示账号治理 | `test_demo_account.py` 停用后重启不解封、停用登录 401、解封后可登录；`test_account_governance.py` 演示账号可停用/禁删；API QA 启动与重启；浏览器 QA 演示账号禁删说明与按钮禁用 | 通过 |
| AC7 治理事件 | `test_account_governance.py` 四动作各写一条、重复无变化不写、倒序与 limit 0/201/abc 422、白名单；API QA 事件列表与响应不含敏感值；浏览器 QA 事件区刷新 | 通过 |
| AC8 前端管理页 | `npm run lint`/`npx tsc --noEmit`/`npm run build` 通过；浏览器 QA 44 项覆盖加载/空/错误/重试/提交中/刷新/内联错误/401/503/演示禁删/键盘/390px；截图 5 张 | 通过（完整 WCAG 专项未做，见未覆盖范围） |
| AC9 后端回归与安全 | 全量 pytest `1706 passed, 1 skipped`（既有条件 skip）；`pip-audit` 无已知漏洞、未新增依赖；响应/日志敏感串断言与 diff 扫描；QA 日志检查 | 通过 |
| AC10 真实服务 QA 与文档 | 真实 PG18 v1→v2 + 单 worker API QA 85 项；真实浏览器 QA 44 项；阶段 6 已同步正式规格（新建 `account-governance`、合并 `user-auth`/`api-access-control`/`data-storage`）与 `backend/API.md`/`README.md`/架构/术语/环境变量示例/规则 | 通过（阶段 6 完成，见交付状态与规格同步报告） |

## 未覆盖的范围

- **变更 B 遗留发布前检查（沿用，未在本次伪造）**：真实 Docker/Compose/`postgres:18-alpine` 容器与卷布局、Caddy/ACME 与 A 镜像回退演练、远端 GitHub Actions 首跑结果、目标生产主机备份恢复演练、CI 无 PG 客户端时 `test_backup_db_scripts.py` 3 处条件 skip 的远端实跑。
- **本变更**：未单独进行完整 WCAG 2.2 AA 无障碍专项走查；真实浏览器只在 headless Chromium 1260 桌面与 390px 模拟视口验证，未覆盖其他浏览器引擎或真实移动设备；生产主机上的迁移前备份与恢复演练留给发布前检查（本机 PG18 真实往返与 API QA 已完成）；跨标签令牌同步仅在双页面同浏览器上下文模拟验证。
- **事项范围外（非遗漏）**：普通用户自助注销、找回密码、多管理员角色/管理员账号体系、在线支付、治理列表搜索/分页、最后登录时间、未按 `user_id` 关联的 `chat_sessions` 与上传 Logo 文件清理均按提案 Non-Goals 不做。

## 交付

### 变更说明（给使用者与运维）

- 新增运维面账号治理：`GET /api/admin/accounts`、`GET /api/admin/account-events`、`POST /api/admin/accounts/{disable,enable,revoke-sessions,delete}`（仍需 `X-Admin-Token` 或 Bearer 管理令牌）；账号列表与事件不返回密码哈希、会话标识或令牌。
- 停用账号后其旧 JWT 立即 401，正确密码登录也返回统一 401 `INVALID_CREDENTIALS` 并计入限流；解封不恢复旧会话，用户需重新登录；撤销全部会话保留密码；删除账号在单事务中清理账号与 4 张业务表并保留治理事件，演示账号禁止删除。
- 数据库启动自动从版本 1 迁移到版本 2（纯增量列/表，旧账号全部 `active`、原有字段不变）；升级前建议先运行 `tools/backup-db.sh`。回退到不识别 `status` 的旧应用会重新放行已停用账号（保留原密码哈希），需先确认是否存在停用账号并按 `design.md` Rollback 处置。
- 新增前端 `/admin/accounts` 页面，从首页模型配置弹窗进入；使用管理令牌，401/503 沿用既有提示，不影响普通用户登录流程。无新增环境变量、依赖或第三方服务。
- 规格同步（阶段 6 已完成）：新增正式规格 `.viberigor/specs/account-governance/spec.md`（8 需求 / 29 场景），同步 `user-auth`（6 修改，10 需求 / 38 场景）、`api-access-control`（5 修改，14 需求 / 48 场景）、`data-storage`（5 修改，8 需求 / 31 场景）；文档同步 `backend/API.md`（运维面 11 条路径、新增第 11 节账号治理、环境变量注释、9 张表与账号新列）、`README.md`、`.viberigor/artifacts/project/architecture/architecture.md`、`domain-model.md`（账号与治理术语）、`backend/.env.example`、`deploy/config.env.example`、`.viberigor/rules/project.md` 与 `rules/scopes/backend.md`。详见下文“阶段 6 规格同步报告”。

### PR 描述草稿（按 `.viberigor/workflow/templates/pr-template.md`）

- **1. 需求文档与关联任务**：`.viberigor/changes/account-governance/proposal.md`；关联 Issue：无。
- **2. 功能描述**：在保留用户名 + 密码认证与 JWT 契约的前提下，增加账号状态（启用/停用）、迁移版本 2 与治理事件表、6 个管理令牌运维面接口、停用/解封/撤销全部会话/删除账号事务动作，停止停用/删除账号的旧会话与登录，以及 `/admin/accounts` 账号管理页与首页入口。
- **3. 修改范围**：`backend/app/db/migrations.py`（v2 DDL）；`backend/app/services/accounts.py`（列表/事件/四动作/演示保护/启动不解封）；`backend/app/services/tokens.py`、`backend/app/routes/auth.py`（状态拒绝、停用登录 401 与限流）；`backend/app/models/account_admin.py`、`backend/app/routes/admin_accounts.py`、`backend/app/routes/__init__.py`、`backend/app/security.py`、`backend/app/exceptions.py`（治理路由与 `OPS_REQUESTS`）；后端测试与 `conftest.py`/`db_helpers.py`；前端 `types/index.ts`、`lib/api-client.ts`、`components/model-config-modal.tsx`、`components/admin-accounts-view.tsx`、`app/admin/accounts/page.tsx`。有意未改动：`DELETE /api/profile/{user_id}`/`Database.delete_user` 既有行为、`GET /api/profiles`、既有 4 个认证接口与 JWT payload、演示 JSON、`chat_sessions`/上传 Logo 清理（范围外）；无新增依赖或环境变量。
- **4. 实现方案**：迁移 v2 纯增量、`account_events` 无外键保留追溯；四动作单事务 `SELECT ... FOR UPDATE` + 更新/删除 + 事件插入，无变化返回 `changed=false` 不写事件；视图函数白名单字段；登录停用与未启用演示账号并入统一 401 拒绝分支并计限流；`AuthGate` 精确路径登记 6 条新运维面路由；前端 admin 面方法复用锁定令牌 401/503 事件、页面自行监听 `storage` 覆盖跨标签变化、不包 `SessionGate`。放弃方案见 `design.md` D1–D5（独立状态表、复用 `Database.delete_user`、动态路径、专用错误码、`SessionGate`/`window.prompt/confirm` 等）。
- **5. 测试与验证**：见本文件“回归验证”“QA”“任务验证”；全量 pytest `1706 passed, 1 skipped in 604.58s`、`pip-audit` 无已知漏洞、`npm audit` 0 vulnerabilities、前端 lint/tsc/build 通过、真实 PG18 v1→v2 单 worker API QA 85 项通过、真实浏览器 QA 44 项通过；对照基线无新增失败（1 个 skip 为既有 Windows/POSIX 条件跳过）；CI 远端尚未运行（未推送），本地等价命令与 hook 已通过。
- **6. 影响与风险**：`accounts` 增 3 列、新增 `account_events`（共 9 表），旧账号升级后全部 `active` 且原字段不变；既有认证/门禁/接口契约不变；停用/删除后旧 JWT 立即失效；回退旧版代码会重新放行停用账号，需先评估停用账号并按 Rollback 处置；生产迁移前建议备份；单 worker 限流前提不变。
- **7. 效果展示**：截图路径见 `## QA`（`01-loaded.png`、`02-after-actions.png`、`03-390px.png`、`04-final-1280.png`、`05-503-unconfigured.png`）。
- **8. 其他说明**：未覆盖的真实 Docker/Caddy/远端 CI/生产主机演练与 WCAG 专项见“未覆盖的范围”；审查 W1/S1/S2 已修复并复盘；阶段 6 规格与文档同步已完成；阶段 7 归档完成后更新交付状态。
- **9. 提交前自检**：只勾已实际做到项——PR 仅含本任务改动（待推送前复核）；Lint/类型/测试已在最终提交运行；AC 逐条有证据（AC10 已随阶段 6 关闭）；文档已随阶段 6 更新；第 6 节已写明影响与回退；diff 无密钥/凭证/个人数据/本机路径（Stage 5 与阶段 6 扫描通过）。

### 阶段 6 规格同步报告

#### 一、门禁前要用户处理的

无（全部能力合并/新建成功，无阻塞、无 `TBD` Purpose、无退役能力）。

#### 二、本次同步明细

- `.viberigor/specs/account-governance/spec.md`：**新建**（8 需求 / 29 场景，Purpose 取自规格变更原文）。
  - 新增（8 条）：账号列表、治理事件查询、停用账号、解封账号、撤销全部会话、删除账号与数据、演示账号治理约束、前端账号管理页。
- `.viberigor/specs/user-auth/spec.md`：**合并**（10 需求 / 38 场景）。
  - 修改（6 条）：账号注册（3→5 场景）、登录（3→4 场景）、登录会话的构成与校验（2→5 场景）、账号存储与凭据安全（2→2 场景）、预置演示账号（3→4 场景）、登录失败限流与临时锁定（5→6 场景）。无新增/删除/改名。
- `.viberigor/specs/api-access-control/spec.md`：**合并**（14 需求 / 48 场景）。
  - 修改（5 条）：受保护接口需要管理令牌（8→9 场景）、前端保存并附带凭据（3→4 场景）、前端在 401 时请求输入令牌（2→3 场景）、前端在 503 时显示配置提示（2→3 场景）、业务接口 401 回到登录页（3→4 场景）。无新增/删除/改名。
- `.viberigor/specs/data-storage/spec.md`：**合并**（8 需求 / 31 场景）。
  - 修改（5 条）：PostgreSQL 唯一运行时存储（3→4 场景）、数据库表与写入原子性（3→5 场景）、数据库迁移与版本记录（3→4 场景，场景“空库自动迁移到版本 1”有意改写为“空库自动迁移到版本 2”）、测试数据库隔离（3→3 场景）、数据库恢复脚本（4→4 场景）。无新增/删除/改名。

自检：4 份正式规格均无 `## ADDED/MODIFIED/REMOVED/RENAMED Requirements` 标题，所有需求位于唯一 `## Requirements` 下且含 SHALL/MUST、至少一个符合 WHEN/GIVEN+THEN 的场景；修改块与规格增量逐字节一致，未提及的需求块与改前逐字节一致且顺序不变；无同名需求；四份均判定为已同步。同步脚本：`C:\Users\ThinkPad\AppData\Local\Temp\opencode\sync_account_governance_specs.py`，自检脚本：`C:\Users\ThinkPad\AppData\Local\Temp\opencode\check_synced_specs.py`。

### 交付状态

- **本地提交**：已完成（阶段 1–5 提交见 `git log`；审查修复 `8602243`；阶段 6 规格与文档同步本地提交）。
- **推送**：未做（未获用户当次明确同意）。
- **创建 PR**：未做（未获用户当次明确同意；PR 描述草稿见上）。
- **合并**：未做（未获用户当次明确同意）。
- **发布**：未做（未获用户当次明确同意）。
- **阶段 6（规格与文档同步）**：已完成——正式规格 4 份已更新（见上报告）；`backend/API.md`、`README.md`、架构/领域模型、环境变量示例、`.viberigor/rules/project.md` 与 `rules/scopes/backend.md` 已同步并本地提交；未改动需求目录内的规格增量原文。
- **范围外问题**：`.viberigor/issues.md` 既有条目未变，本变更未新增范围外问题条目。
