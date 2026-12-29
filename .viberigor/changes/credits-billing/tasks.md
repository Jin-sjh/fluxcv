# Tasks

## 1. 迁移 v3、积分服务与存储基线（CP1）

- [ ] 1.1 追加迁移版本 3（积分钱包与流水表、约束、索引）并同步测试清库/迁移/隔离/启动/备份硬编码
  - Files: `backend/app/db/migrations.py`、`backend/tests/conftest.py`、`backend/tests/db_helpers.py`、`backend/tests/test_db_migrations.py`、`backend/tests/test_db_isolation.py`、`backend/tests/test_database_startup.py`、`backend/tests/test_backup_db_scripts.py`
  - Steps: 先改 `test_db_migrations.py` 写会失败的断言与场景（空库到版本 3 共 11 张表、`credit_wallets` 主键/默认值/时间戳、`credit_transactions` 列与三动作检查约束/`delta <> 0`/时间与用户+时间索引/`usage_event_id` 非空部分唯一索引、无外键、版本 1 与版本 2 库原地升级保留存量账号/治理事件/JSONB 文档/用量行且新表为空、重复迁移幂等、版本 3 语句失败整次回滚且不残留新表/版本、缺失连接串 CLI 失败脱敏），把该文件硬编码版本断言由 2 改 3、`_ALL_TABLES`/`_EXPECTED_TABLES` 加两表、失败注入 broken 迁移版本由 3 改 4；同步 `conftest._BUSINESS_TABLES` 与 `db_helpers.BUSINESS_TABLES` 加两表，`db_helpers.py` 增加钱包/流水查询辅助与预开钱包辅助；更新 `test_db_isolation.py` 种子插入 `credit_wallets` 与 `credit_transactions` 各一行（满足 `delta <> 0` 与动作白名单）并断言 10 张业务表各 1 行、版本 `[1, 2, 3]`；更新 `test_database_startup.py` 启动输出 `"3 1 1"` 与版本列表 `[1, 2, 3]`；`test_backup_db_scripts.py` 的 `SNAPSHOT_TABLES` 加入两表（共 11 张含 `schema_migrations`）、种子写入钱包/流水、`expected_counts["schema_migrations"]=3`、恢复后逐表比对一致；在 `migrations.py` 追加 `(3, "credits_billing", [...])` 纯增量 DDL；运行迁移、隔离、启动、备份相关测试
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_db_migrations.py tests/test_db_isolation.py tests/test_database_startup.py tests/test_backup_db_scripts.py`（真实 PostgreSQL 测试库；具备 PG18 客户端工具时运行真实备份恢复往返，缺失工具的条件 skip 如实记录）

- [ ] 1.2 新增异常、积分请求模型、`FLUXCV_SIGNUP_CREDITS` 配置与积分服务钱包/准入/视图基础
  - Files: `backend/app/config.py`、`backend/app/exceptions.py`、`backend/app/models/credits.py`、`backend/app/services/credits.py`、`backend/tests/conftest.py`、`backend/tests/test_config_loading.py`、`backend/tests/test_credits_service.py`
  - Steps: 先写失败测试：`FLUXCV_SIGNUP_CREDITS` 默认 100、整数范围 0..1,000,000、过程环境优先、启动子进程拒绝负数/非整数/超上限/非法文本且不输出密钥、热更新合法值生效、非法值（负数/非整数/超上限/非法文本）警告并保留旧值、删除后恢复默认 100；`InsufficientCredits` 为 402 `INSUFFICIENT_CREDITS`、固定消息、`details={"balance", "required": 1}`；`DemoAccountProtected` 支持自定义消息且默认删除消息/错误码不变；积分服务用户 id 正则校验、普通账号首次开立钱包按配置发放初始积分并写一条 `signup`、重复读取不重复发放、配置 0 只建余额 0 钱包不写 `signup`、存量普通账号首次需要时发放、并发首次访问只开一行钱包与一条 `signup`、演示账号任何路径不开钱包且返回 `exempt=true`/`balance=null`、`ensure_can_call` 普通账号余额<1 抛 402 且演示账号放行、列表/流水视图字段白名单。实现配置字段与 `_apply_env_change` 显式整数范围校验分支、异常类、`AdminCreditAdjustRequest`（`extra="forbid"`、`StrictInt`）、`services/credits.py` 的钱包开立/余额/准入/视图白名单；在 `conftest.py` 的配置清理/恢复列表加入 `FLUXCV_SIGNUP_CREDITS` 默认 100；运行配置与积分服务测试
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_config_loading.py tests/test_credits_service.py`
  - Depends on: 1.1

- [ ] 1.3 实现成功扣费合并事务（用量行+余额+`usage` 流水）及失败注入/并发/唯一约束测试
  - Files: `backend/app/database.py`、`backend/app/services/credits.py`、`backend/tests/test_credits_service.py`
  - Steps: 在 `database.py` 保留 `insert_llm_usage(row)` 既有签名与自开事务行为，新增在给定连接内插入用量行并返回 id 的辅助函数；在 `services/credits.py` 实现 `record_usage_and_charge(...)`（锁账号行 `FOR UPDATE`、演示账号只插用量行、普通账号确保/锁钱包、事务内插用量行、相对更新余额 `RETURNING`、插入 `action=usage` 且 `delta=-cost` 的流水含 `balance_after`/`purpose`/`model`/`total_tokens`/`usage_event_id`；`cost = max(1, (total_tokens + 999) // 1000)`）。先写失败测试覆盖：成功调用按 `total_tokens` 扣费并恰写一条 `usage` 流水且 `usage_event_id` 指向该用量行；0 token 至少扣 1 分；余额允许扣成负数；分别注入用量插入失败、余额更新失败、流水插入失败时余额、流水与该事务用量行整体回滚；同一 `usage_event_id` 第二次写流水被部分唯一索引拒绝；并发多线程成功扣费后最终余额 = 初始 - 各次扣费之和、流水条数与扣费总额一致、`balance_after` 链与最终余额一致；演示账号只写用量不扣费不开钱包；账号不存在抛 `AccountNotFound`。运行积分服务测试
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_credits_service.py`
  - Depends on: 1.2

- [ ] 1.4 实现运维面积分服务操作（列表/流水查询/调整）与账号删除清理积分两表
  - Files: `backend/app/services/credits.py`、`backend/app/services/accounts.py`、`backend/tests/test_credits_service.py`、`backend/tests/test_account_governance.py`、`backend/tests/test_accounts.py`
  - Steps: 先写失败测试：运维列表按账号 `created_at` 倒序、`user_id` 升序排序、字段白名单 `{user_id, username, status, is_demo, exempt, balance, created_at}`、普通账号整数余额与 `exempt=false`、演示账号 `balance=null`/`exempt=true`/`is_demo=true`、首次列表查询为普通账号幂等开立钱包并写 `signup`、列表失败整次回滚、不泄露密码哈希/密码版本/活跃会话/令牌；流水查询按 `created_at` 倒序与 `id` 倒序、`limit` 默认 50 且 1..200 越界/非整数 422、`user_id` 过滤合法/不存在返回空/非法格式 422 `details.field=user_id`、字段白名单、不含提示词/回答/密钥/连接串/管理令牌；调整正负积分并写 `admin_adjust` 流水（`reason` 去首尾空白）、首次开立与调整同事务、`delta=0`/`|delta|>1_000_000`/严格整数与布尔/空白或超 200 字 `reason`/多余字段 422、未知账号 404 `ACCOUNT_NOT_FOUND`、演示账号 409 `DEMO_ACCOUNT_PROTECTED` 消息「演示账号不可调整积分」且不建钱包不写流水、调减致负 422 `details.field=delta` 且余额/流水/首次开立与 `signup` 全部回滚、正调整允许负余额继续为负；`delete_account` 事务内先删 `credit_transactions`/`credit_wallets` 再删账号并写事件、任一步失败整体回滚、`account_events` 保留、旧 `DELETE /api/profile/{user_id}` 不动积分。实现 `services/credits.py` 运维函数与 `accounts.py` 的 `_DELETABLE_USER_TABLES` 清理两积分表；运行积分服务、账号治理与账号测试
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_credits_service.py tests/test_account_governance.py tests/test_accounts.py`
  - Depends on: 1.3

- [ ] 1.5 检查点 CP1 小结与恢复点
  - Files: `.viberigor/state/workflow-state.md`
  - Steps: 确认 1.1–1.4 测试通过，记录 CP1 小结（迁移 v3、钱包/扣费事务/运维服务/删除清理已验证），本地提交作为恢复点
  - Verify: `git status --short` 检查工作区干净；提交信息检查命令通过
  - No test needed: 仅记录检查点小结并提交恢复点
  - Depends on: 1.4

## 2. 网关计费、业务调用点与接口（CP2）

- [ ] 2.1 网关准入/扣费与 `user_id` 上下文、`llm_usage` 行构建复用与同步路径对称
  - Files: `backend/app/services/llm_usage.py`、`backend/app/services/llm_gateway.py`、`backend/tests/test_llm_gateway.py`、`backend/tests/test_llm_usage.py`、`backend/tests/test_credits_billing.py`
  - Steps: 先把 `llm_usage.py` 拆出纯行构建函数 `build_row(...)`（归一化 `total_tokens`、无 usage 估算并标 `tokens_estimated`、费用/币种/时间戳），`record(...)` 复用并保持自开事务、永不抛错、无返回值契约；网关 `_Call` 保存 `user_id`，`_run_async`/`structured`/`text`/`text_sync` 增加仅关键字可选 `user_id`，定义 `BILLABLE_PURPOSES` 5 个活动用途，在构造调用与发起上游前对可计费用途且带用户做准入，成功结束时走 `credits.record_usage_and_charge`，失败/取消/非计费用途/无用户走 `llm_usage.record`，`check_connection`/`connection_test` 不变。先写失败测试覆盖：带用户成功调用扣费并写关联流水且 `purpose`/`model`/`total_tokens` 与用量行一致；余额<1 时上游桩客户端调用次数 0 且抛 402；`not_configured`/`timeout`/`upstream_error`/`invalid_output`/取消不扣费不写 `usage` 流水（首次准入可能开立钱包写 `signup`，后续失败不再新增积分流水）；无 usage 估算计费与 `total_tokens` 优先；内部重试成功后只扣一次只写一条 `usage` 流水；`connection_test`/`point_tagging`/未传 `user_id` 仅写用量不扣费；`text_sync` 带用户同规则；演示账号免扣不建钱包；计费/用量写入异常只记不含密钥/提示词的异常类型日志且业务结果仍正常返回。运行网关、用量与计费测试
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_llm_gateway.py tests/test_llm_usage.py tests/test_credits_billing.py`
  - Depends on: 1.4

- [ ] 2.2 选点、缺口追问/回答与经历整理按当前登录用户计费并原样透传 402
  - Files: `backend/app/modules/resume_selection/llm.py`、`backend/app/modules/resume_selection/service.py`、`backend/app/modules/gap_fill/service.py`、`backend/app/modules/data_entry/experience_service.py`、`backend/app/routes/data_entry/experience.py`、`backend/tests/test_llm_call_sites.py`、`backend/tests/test_experience_structure.py`、`backend/tests/test_gap_fill.py`、`backend/tests/test_resume_selection.py`
  - Steps: 先写失败测试：`call_llm` 接收并透传 `user_id` 且 `except FluxCVException: raise` 位于兜底异常前；`resume_selection.service.select` 三次内部调用均传当前用户、每次成功各扣一次并各写一条 `usage` 流水、中途余额不足返回 402 且不返回部分结果不退款；`gap_fill.service.ask/answer` 传 `user_id`；`structure_experience(raw_input, *, user_id)` 传 `user_id` 并透传 `FluxCVException`，`POST /api/experience/structure` 取 `identity["user_id"]` 按会话用户计费、拒绝请求体多余 `user_id`；选点、缺口追问/回答、经历整理余额不足时返回 402 `INSUFFICIENT_CREDITS`（`details.balance`/`required: 1`）而非 502/503，不发起上游、不写用量/流水；更新 `test_experience_structure.py:166` 服务直调用签名并断言透传；按 design D8 适配 `test_gap_fill.py` 真实网关失败/成功用例的 `business_digest`（失败类预开钱包再断言摘要不变、成功类预开钱包排除用量与积分表并单独断言扣费/流水）；实现调用点与路由身份传递；运行调用点、经历整理与缺口测试
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_llm_call_sites.py tests/test_experience_structure.py tests/test_gap_fill.py tests/test_resume_selection.py`
  - Depends on: 2.1

- [ ] 2.3 导入抽取与后台建议任务接入计费、创建前 402 与 `insufficient_credits` 失败原因
  - Files: `backend/app/modules/resume_import/service.py`、`backend/app/modules/resume_import/suggestion_tasks.py`、`backend/app/models/resume_import.py`、`backend/tests/test_llm_call_sites.py`、`backend/tests/test_resume_import_extract.py`、`backend/tests/test_resume_import_flow.py`、`backend/tests/test_resume_import_suggestion_tasks.py`
  - Steps: 先写失败测试：`extract_experience` 传 `user_id` 给网关并原样透传 `FluxCVException`（402 不吞成 502）；`analyze_suggested_updates` 传 `user_id`、无建议点提前返回不扣费；`SuggestionTaskManager.__init__` 增加可选 `ensure_can_call` 注入依赖（缺省 `credits.ensure_can_call`），`create` 在写记录与创建后台任务前调用准入、余额不足抛 402 且不写 `_records`/`_handles`/不调用 runner 与 LLM；`_run` 捕获 `InsufficientCredits` 映射 `failed`+`reason=insufficient_credits`、`_VALID_REASONS` 与 `SuggestionFailureReason` 增加该值；现有 9 处纯内存 manager 单测统一注入 no-op 保留；HTTP 真实数据库测试创建时余额不足 402 不建任务无上游调用、执行中不足终态 `failed`/`reason=insufficient_credits`、成功任务扣费并写 `usage` 流水与对应 `resume_import_suggestions` 用量行；适配 `test_resume_import_suggestion_tasks.py` 真实网关 `business_digest` 用例（失败类预开钱包、成功类排除积分与用量表单独断言）；实现服务、任务管理与模型改动；运行导入与建议任务相关测试
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_llm_call_sites.py tests/test_resume_import_extract.py tests/test_resume_import_flow.py tests/test_resume_import_suggestion_tasks.py`
  - Depends on: 2.1

- [ ] 2.4 新增会话余额接口与三个运维积分接口并登记 `OPS_REQUESTS`
  - Files: `backend/app/routes/credits.py`、`backend/app/routes/admin_credits.py`、`backend/app/routes/__init__.py`、`backend/app/security.py`、`backend/tests/test_credits_api.py`、`backend/tests/test_admin_auth.py`、`backend/tests/test_session_gate.py`
  - Steps: 先写失败 HTTP 测试：`GET /api/credits/balance` 需有效业务登录会话，普通账号首次返回 200 `{"balance": 100, "exempt": false}` 并开立钱包写 `signup`、演示账号返回 `{"balance": null, "exempt": true}` 不建钱包、携带其他 `user_id` 仍只返回本人、停用/删除账号旧会话 401、仅管理令牌 401；`GET /api/admin/credits` 字段白名单/排序/普通与演示展示/首次开立/不泄露凭据；`GET /api/admin/credit-transactions` 倒序/limit 边界与默认 50/user_id 过滤与非法 422/字段白名单；`POST /api/admin/credits/adjust` 正负调整/首次开立同事务/422 各类非法输入/调减致负回滚/404 未知/409 演示；三个运维路径在未配置令牌时 503 `ADMIN_TOKEN_NOT_CONFIGURED`、缺失或错误令牌 401 `UNAUTHORIZED`、仅业务会话 401、无令牌畸形 JSON 先 401 而非 422、路由鉴权先于请求体解析；`OPS_REQUESTS` 精确登记 3 条且既有会话余额路径按默认会话面拒绝管理令牌；实现路由模块（会话面 `_session`、运维面 `_admin` 并挂 `require_admin_token`）、在 `routes/__init__.py` 注册、更新 `security.py`；运行积分接口、管理令牌与会话门测试
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_credits_api.py tests/test_admin_auth.py tests/test_session_gate.py`
  - Depends on: 1.4

- [ ] 2.5 既有后端测试适配、全量回归与 CP2 小结恢复点
  - Files: 受影响的既有测试文件（含 `backend/tests/test_demo_account.py`、`backend/tests/test_characterization.py`、`backend/tests/test_llm_call_sites.py` 等按实际失败补齐）、`.viberigor/state/workflow-state.md`
  - Steps: 使用真实 PostgreSQL 测试库运行全量后端测试，逐个对照失败原因区分新增改动影响与历史 skip；适配仍依赖旧签名/旧摘要断言的既有测试（不改变规格行为），确保演示账号免扣不改治理、门禁/管理令牌/账号治理/迁移隔离/备份脚本全部通过；记录 CP2 小结（网关计费、5 个业务调用点、4 个接口与全量通过证据），本地提交作为恢复点
  - Verify: `cd backend && FLUXCV_TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:55600/fluxcv_test PATH=D:\Postgres\bin;D:\Git\usr\bin;$env:PATH ./venv/Scripts/python -m pytest -q tests`（条件 skip 如实记录）；`git status --short`
  - Depends on: 2.2, 2.3, 2.4

## 3. 前端工作区与管理页（CP3）

- [ ] 3.1 前端积分类型、业务/运维面 API 方法与 402 错误映射
  - Files: `frontend/src/types/index.ts`、`frontend/src/lib/api-client.ts`、`frontend/src/lib/credits-events.ts`、`frontend/src/app/workspace/ai-errors.ts`、`frontend/src/app/workspace/ai-errors.test.ts`
  - Steps: 新增 `CreditBalanceResponse`、`AdminCreditAccount`、`AdminCreditListResponse`、`CreditTransactionAction`、`AdminCreditTransaction`、`AdminCreditTransactionListResponse`、`AdminCreditAdjustRequest`、`AdminCreditAdjustResponse` 与 `SuggestionFailureReason` 加 `insufficient_credits`；`api-client.ts` 新增 `getCreditBalance()`（业务面）与 `listAdminCredits()`、`listAdminCreditTransactions(userId?, limit?)`、`adjustAdminCredits(userId, delta, reason)`（运维面），在可计费 AI 方法成功返回与收到 402 `INSUFFICIENT_CREDITS` 时调用 `notifyCreditsChanged()`，确保 402 不触发登录失效或管理令牌事件；`credits-events.ts` 提供 `CREDITS_CHANGED_EVENT` 与 `notifyCreditsChanged()`；`ai-errors.ts` 新增 `INSUFFICIENT_CREDITS_MESSAGE`、`LLM_FAILURE_MESSAGES.insufficient_credits`、`fixedLlmError` 在 422/503/502 前处理 402 `INSUFFICIENT_CREDITS`、`suggestionTaskErrorMessage` 处理 402 固定提示并保留 404 等既有文案；补 `ai-errors.test.ts` 单元测试覆盖 402 固定提示、`insufficient_credits`、既有 422/502/503/404 文案不变；运行前端单元测试、lint 与类型检查
  - Verify: `node --experimental-strip-types frontend/src/app/workspace/ai-errors.test.ts`；`cd frontend && npm run lint`、`cd frontend && npx tsc --noEmit`
  - Depends on: 2.4

- [ ] 3.2 工作区余额展示组件、刷新与错误态、建议任务错误提示与余额通知
  - Files: `frontend/src/components/credits-balance.tsx`、`frontend/src/app/workspace/page.tsx`、`frontend/src/app/workspace/use-resume-import.ts`、AI 面板错误展示路径（`jd-match-panel.tsx`、`gap-fill-panel.tsx`、`import-panel.tsx`、`resume-import-panel.tsx`、`draft-review-panel.tsx` 等按实际检查）
  - Steps: 实现余额组件：挂载/窗口 `focus`/标签页可见/监听 `CREDITS_CHANGED_EVENT`/手动刷新按钮（`aria-label="刷新积分"`）触发读取，加载中占位并禁用刷新按钮，普通账号显示 `N 积分`（负值显示真实负数）、演示账号显示「免扣」徽标无数字，读取失败保留上次成功值并显示轻量内联「积分读取失败」与「重试」不阻断编辑不弹窗/不跳转，递增序号丢弃过期响应，390px 不横向溢出；挂到 `ResumeEditor` 的 `headerActions` 会话操作附近；`use-resume-import.ts` 的任务创建失败改用 `suggestionTaskErrorMessage(err)`，轮询到终态（`succeeded`/`failed`）后调用 `notifyCreditsChanged()`，`insufficient_credits` 显示统一积分不足提示并保留原文与主结果；检查所有 AI 面板 402 均走统一固定提示、保留输入且不触发门事件；运行 lint、类型检查及既有前端单元测试
  - Verify: `cd frontend && npm run lint`、`cd frontend && npx tsc --noEmit`
  - Depends on: 3.1

- [ ] 3.3 管理页积分展示、调整对话框、流水对话框与令牌变更清理
  - Files: `frontend/src/components/admin-accounts-view.tsx`
  - Steps: 在 `/admin/accounts` 加载 `listAdminAccounts()`、`listAdminAccountEvents(50)` 与 `listAdminCredits()`（统一 loading/error/递增序号，任一失败清空列表与事件及积分数据并显示错误重试，401/503 沿用管理令牌事件并清理全部对话框含调整/流水）；每行按 `user_id` 合并账号与积分列表，普通账号显示 `N 积分`、演示账号显示免扣徽标无数字（缺失项显示未知占位）；非演示账号提供「调整积分」对话框：严格整数文本校验（`^[+-]?\d+$`、非零、绝对值≤1,000,000）、必填原因（去空白非空≤200 字）、提交中禁用输入与确认按钮、内联显示客户端/服务端错误（422/409 等保留输入）、成功后关闭并刷新积分列表与流水；演示账号不渲染调整按钮并显示「演示账号免扣，不可调整积分」说明；每行提供「流水」按钮打开对话框展示 loading/错误重试/空态/流水列表（时间、动作、带正负号变动、变动后余额、原因、用途、模型、token 数、关联用量事件 id）；令牌同标签保存/清除或跨标签 `storage` 变化导致重载时清理调整与流水对话框及其输入；既有停用/解封/撤销/删除确认、`changed=false` 提示、提交中禁用、键盘可达与窄屏布局保持不变；运行 lint 与类型检查
  - Verify: `cd frontend && npm run lint`、`cd frontend && npx tsc --noEmit`
  - Depends on: 3.1, 3.2

- [ ] 3.4 前端静态构建验证与 CP3 检查点小结
  - Files: `.viberigor/state/workflow-state.md`、前端相关改动
  - Steps: 确保没有同时运行 `next dev`，运行 `npm run lint`、`npx tsc --noEmit`、`npm run build`，确认静态导出仍为 7 个路由且 `frontend/dist` 被忽略不进提交；记录 CP3 小结并本地提交作为恢复点
  - Verify: `cd frontend && npm run lint && npx tsc --noEmit && npm run build`；`git status --short`（不提交 `frontend/dist`）
  - No test needed: 仅运行前端构建验证并记录检查点小结
  - Depends on: 3.3

## 4. 端到端集成检查

- [ ] 4.1 后端规格场景逐条核对与全量回归
  - Files: `backend/tests/`、`.viberigor/changes/credits-billing/verification.md`
  - Steps: 按 `specs/` 逐能力列出场景与测试覆盖映射，补齐遗漏的断言（积分钱包/初始额度/402/原子/并发/运维接口/删除/导入/建议任务/配置），运行全量后端 pytest；按本需求端到端自检要求临时将核心实现文件（如 `services/credits.py` 的扣费或 `llm_gateway.py` 的准入）换回任务起点版本确认相关测试失败后换回（记录失败证据），确保工作区仅含本次改动
  - Verify: `cd backend && FLUXCV_TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:55600/fluxcv_test PATH=D:\Postgres\bin;D:\Git\usr\bin;$env:PATH ./venv/Scripts/python -m pytest -q tests`（条件 skip 如实记录）；场景覆盖映射写入 `verification.md`
  - Depends on: 1.5, 2.5, 3.4

- [ ] 4.2 真实 PostgreSQL 18 v2→v3 单 worker API QA
  - Files: 临时 QA 脚本（记录路径与输出）、`.viberigor/changes/credits-billing/verification.md`
  - Steps: 在本地 PostgreSQL 18.6 实例创建版本 2 数据库并写入存量账号（普通/演示/停用）、治理事件、业务数据与用量行；启动单 worker 后端执行迁移到版本 3，验证存量保留、11 张表与版本 `[1,2,3]`；通过真实 HTTP 覆盖注册/登录（不自动发积分）、首次余额 100 与单条 `signup`、配置 0 场景、普通账号 AI 成功扣费与 `usage` 流水关联、上游失败不扣费、余额不足 402 上游不调用、调增后恢复、后台建议任务创建 402/执行 `failed`+`insufficient_credits`/成功扣费、运维列表/流水/正负调整/非法输入/404/409、演示账号免扣不开钱包、删除账号清理钱包流水并保留事件、旧 `DELETE /api/profile` 不动积分；保存脚本输出与关键断言证据，未经执行项如实标注
  - Verify: QA 脚本全部断言通过且输出保存到 `verification.md`；对 QA 库查询确认无部分状态/敏感信息泄露
  - Depends on: 4.1

- [ ] 4.3 真实浏览器 QA（工作区与管理页）
  - Files: 临时 QA 脚本与截图、`.viberigor/changes/credits-billing/verification.md`
  - Steps: 用本地构建后的前端与单 worker 后端、独立 QA 数据库启动真实服务；用真实 Chromium 覆盖：工作区普通账号余额显示与成功后刷新/手动刷新/聚焦刷新/加载失败保留旧值与重试/负值显示、演示账号免扣徽标、选点/缺口/经历整理/导入抽取/建议任务 402 统一固定提示且保留输入不跳登录不弹令牌、建议任务 `insufficient_credits` 提示、`/admin/accounts` 余额与演示免扣展示、调整积分校验/提交中禁用/成功刷新/422 与 409 内联错误/演示无调整入口、流水查看 loading/空态/错误重试/数据展示、既有停用/解封/撤销/删除与令牌 401/503/跨标签清理、390px 无横向溢出；如实记录未执行项，不伪造浏览器结果
  - Verify: 浏览器 QA 脚本输出全部断言通过、截图与关键观察写入 `verification.md`；`cd frontend && npm run build` 产物静态路由数仍为 7
  - Depends on: 4.2

- [ ] 4.4 规格一致性、独立只读代码审查与敏感信息扫描
  - Files: `.viberigor/changes/credits-billing/verification.md`
  - Steps: 运行规格一致性检查对照 `tasks.md`、全部 `specs/` 变更与代码；发起独立只读代码审查（任务起点到当前 `HEAD` 全部提交），按 CRITICAL/WARNING/SUGGESTION 分级记录问题并逐条核实修复，新增或改变行为的修复先更新规格/任务再执行；扫描 diff、响应、流水、日志、测试输出与前端构建产物确认不含密钥/连接串/提示词/回答/管理令牌；运行提交信息检查与 `git diff --check`；按需在 `verification.md` 写明未覆盖范围，未经执行的验证不伪造
  - Verify: 规格场景覆盖与残留问题记录在 `verification.md`；`bash tools/check-commit-msg.sh --range <任务起点>..HEAD` 退出 0；`git diff --check` 通过；独立审查记录含范围、结论与修复提交
  - Depends on: 4.3
