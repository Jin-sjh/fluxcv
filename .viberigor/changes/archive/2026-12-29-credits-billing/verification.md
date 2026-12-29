# 验证记录：credits-billing

阶段 4 起点提交：`b0d9793`（阶段 3 规格与任务提交之后、任务 1.1 之前）。

## 阶段验证

每个任务完成时追加一行。只有命令通过后才记录，并据以把 `tasks.md` 对应项打勾。

| 任务 | 执行的命令与结果 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `cd backend && FLUXCV_TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:55600/fluxcv_test PATH=D:\Postgres\bin;D:\Git\usr\bin;$env:PATH ./venv/Scripts/python -m pytest -q tests/test_db_migrations.py tests/test_db_isolation.py tests/test_database_startup.py tests/test_backup_db_scripts.py`；先改测试确认红：`TRUNCATE ... credit_wallets` 报 `UndefinedTable` | 45 passed in 77.79s | 迁移版本 3（`credit_wallets`/`credit_transactions` 及约束/索引）纯增量；空库到 3、v1→v3、v2→v3 存量保留、重复幂等、v3 失败整次回滚、broken v4 回滚、约束拒绝零 delta/非法动作/重复 usage_event_id；`conftest`/`db_helpers`/隔离/启动/备份快照同步（11 表、版本 `[1,2,3]`、启动输出 `3 1 1`、备份恢复含钱包与三类流水及演示无钱包、`schema_migrations=3`）；本机 PG18 真实备份恢复往返通过 |
| 1.2 | `cd backend && FLUXCV_TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:55600/fluxcv_test PATH=D:\Postgres\bin;D:\Git\usr\bin;$env:PATH ./venv/Scripts/python -m pytest -q tests/test_config_loading.py tests/test_credits_service.py` | 30 passed in 13.07s | 配置 `FLUXCV_SIGNUP_CREDITS` 默认 100、范围 0..1,000,000、启动非法值拒绝且不泄露密钥、过程环境优先、热更新合法生效/非法警告保留旧值/删除恢复默认；`InsufficientCredits`(402 固定消息 `details.balance/required:1`)、`DemoAccountProtected` 自定义消息且默认不变、`AdminCreditAdjustRequest` 严格整数/禁多余字段；积分服务用户 id 正则校验、首次开立发放恰一条 `signup`、重复/并发不重复、配置 0 只建 0 余额钱包不写流水、已有钱包不受配置变更影响、演示账号各路径豁免且不读写钱包、未知账号 404、`ensure_can_call` 余额<1 抛 402、余额 1 放行、视图白名单与时间戳 UTC 转换 |
| 1.3 | `cd backend && FLUXCV_TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:55600/fluxcv_test PATH=D:\Postgres\bin;D:\Git\usr\bin;$env:PATH ./venv/Scripts/python -m pytest -q tests/test_credits_service.py` | 29 passed in 9.52s（1.4 追加后 40 passed in 14.69s） | `database.insert_llm_usage_row(connection, row)` 返回 id，原 `insert_llm_usage(row)` 保留自开事务返回 None；`credits.record_usage_and_charge` 单事务锁账号→演示仅写用量→普通确保钱包→插用量行→相对更新余额→插 `usage` 流水含 `balance_after`/`purpose`/`model`/`total_tokens`/`usage_event_id`，`cost=max(1,ceil(tokens/1000))`；覆盖 0/1/999/1000/1001/2500 token 扣分、余额可至负且之后准入 402、三类失败注入（用量/余额/流水）整事务回滚且 `business_digest` 不变、重复 `usage_event_id` 被部分唯一索引拒绝且整体回滚、10 线程并发扣费无丢失且 `balance_after` 链一致、演示账号仅写用量不开钱包、未知账号 404 且无写入 |
| 1.4 | `cd backend && FLUXCV_TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:55600/fluxcv_test PATH=D:\Postgres\bin;D:\Git\usr\bin;$env:PATH ./venv/Scripts/python -m pytest -q tests/test_credits_service.py tests/test_account_governance.py tests/test_accounts.py` | 95 passed in 48.18s | 运维列表按 `created_at DESC, user_id ASC`、字段白名单、普通账号开钱包写 `signup`、演示 `balance=null`/`exempt=true` 不建钱包、列表失败整体回滚；流水按 `created_at DESC, id DESC` 与默认/边界 limit、`user_id` 过滤/未知空/非法 422、字段白名单不含敏感信息；调整正负/去空白 reason/首次开立同事务/`admin_adjust` 流水、严格整数与布尔/零/越界/长度/多余字段校验、未知 404、演示 409 自定义消息且不写数据、调减致负 422 整体回滚含首次开立、正调整允许负余额继续；`accounts._DELETABLE_USER_TABLES` 先删 `credit_transactions`/`credit_wallets` 再删账号，失败整体回滚且 `account_events` 保留；旧 `DELETE /api/profile/{user_id}` 不动积分 |
| 1.5 | CP1 小结写入 `workflow-state.md`；确认 1.1–1.4 测试记录；`git status --short` 检查提交前仅含本次检查点记录 | 通过 | 恢复点本地提交（任务 1.3/1.4 提交 `95fcfc0` 之后本次 CP1 提交）；未改业务行为 |
| 2.1 | `cd backend && FLUXCV_TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:55600/fluxcv_test PATH=D:\Postgres\bin;D:\Git\usr\bin;$env:PATH ./venv/Scripts/python -m pytest -q tests/test_llm_gateway.py tests/test_llm_usage.py tests/test_credits_billing.py` | 97 passed in 18.64s | `llm_usage.build_row` 纯行构建（token 归一化/缺失估算标记/显式 total 与费用优先/时间戳）且不写库，`record` 复用并保持自开事务永不抛错无返回值；网关 `BILLABLE_PURPOSES` 恰为 5 个活动用途，`_Call` 保存 `user_id`，`_run_async`/`structured`/`text`/`text_sync` 均支持仅关键字 `user_id` 并在构造调用与上游前对可计费用途带用户做 `credits.ensure_can_call` 准入；覆盖成功扣费并写关联用量/流水（purpose/model/total_tokens 一致）、无 usage 估算计费、`total_tokens` 优先、余额<1 返回 402 且上游桩调用 0 次、`not_configured`/`timeout`/`upstream_error`/`invalid_output`/取消不扣费不写 `usage` 流水（首次准入仅 `signup`）、内部重试成功只扣一次只写一条用量与流水、`connection_test`/`point_tagging`/无 `user_id` 仅写用量、`text_sync` 同规则及准入拦截、演示账号免扣不建钱包、计费写入异常仅记录异常类型日志且业务结果正常返回 |
| 2.2 | `cd backend && FLUXCV_TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:55600/fluxcv_test PATH=D:\Postgres\bin;D:\Git\usr\bin;$env:PATH ./venv/Scripts/python -m pytest -q tests/test_llm_call_sites.py tests/test_experience_structure.py tests/test_gap_fill.py tests/test_resume_selection.py`；先改测试确认红（15 failed） | 350 passed in 121.42s | `call_llm` 接收并透传 `user_id`、`except FluxCVException: raise` 在兜底异常前，`select` 三次内部调用均传当前用户，选点 3 次成功各扣 1 分并写 3 条 `usage` 流水（余额 100→97、`usage_event_id` 对应 3 条用量）；中途余额不足（余额 2 两次扣至 0）第 3 次准入返回 402 `INSUFFICIENT_CREDITS`（details `balance=0`/`required=1`）、不返回部分结果、不退款、上游仅 2 次、仅 2 条用量与流水；`gap_fill` `ask`/`answer` 均传 `user_id`，真实网关各扣 1 分并写关联流水，追问/回答余额为 0 均 402 且上游 0 次、无用量/流水、点库不变；`structure_experience(raw_input, *, user_id)` 传 `user_id` 并透传 `FluxCVException`，`POST /api/experience/structure` 按会话 `identity["user_id"]` 计费、拒绝请求体多余 `user_id`（422 且不调用 LLM）、余额 0 返回 402 且无上游/用量/流水；`test_experience_structure.py` 直达调用签名/透传更新；`test_gap_fill.py` 真实网关失败用例预开钱包后摘要不变、成功用例预开钱包排除积分与用量表摘要不变并单独断言扣费/流水 |
| 2.3 | `cd backend && FLUXCV_TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:55600/fluxcv_test PATH=D:\Postgres\bin;D:\Git\usr\bin;$env:PATH ./venv/Scripts/python -m pytest -q tests/test_llm_call_sites.py tests/test_resume_import_extract.py tests/test_resume_import_flow.py tests/test_resume_import_suggestion_tasks.py`；先改测试确认红（23 failed） | 64 passed in 57.18s | `extract_experience` 向网关传 `user_id` 并原样透传 `FluxCVException`（402 不吞成 502/503，且 402 先于未配置密钥 503）；`analyze_suggested_updates` 传 `user_id`，无建议点提前返回不调用 LLM、不开钱包、不写积分/用量；`SuggestionTaskManager.__init__` 支持可选 `ensure_can_call`（缺省 `credits.ensure_can_call`），9 处纯内存单测注入 no-op 保留，`create` 在写 `_records`/`_handles` 与创建任务前准入，余额不足抛 402 且不调用 runner/LLM；`_run` 捕获 `InsufficientCredits` 映射 `failed`+`reason=insufficient_credits`（含不含原文日志），`_VALID_REASONS` 与 `SuggestionFailureReason` 增加该值；HTTP 真实数据库测试创建时余额 0 返回 402 且无任务/上游/流水，创建后余额被扣至 0 时执行期真实网关 402 终态 `failed`/`insufficient_credits` 无用量/扣费流水；真实网关导入抽取与建议任务成功各扣 1 分并写 `usage` 流水关联 `resume_import`/`resume_import_suggestions` 用量行；既有成功用例预开钱包并排除三表摘要，单独断言钱包/流水/用量 |
| 2.4 | `cd backend && FLUXCV_TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:55600/fluxcv_test PATH=D:\Postgres\bin;D:\Git\usr\bin;$env:PATH ./venv/Scripts/python -m pytest -q tests/test_credits_api.py tests/test_admin_auth.py tests/test_session_gate.py`；先改/加测试确认红（14 failed / 3 errors，后修正一处测试夹具与首开调减预期） | 60 passed in 19.77s | 新增 `routes/credits.py`（`GET /api/credits/balance` 仅用会话身份，普通账号首次返回 100 并开钱包写 `signup`、演示账号 `balance=null/exempt=true` 不建钱包、携带其他 `user_id` 查询参数或请求体仍只返回本人、停用/删除旧会话与仅管理令牌/无会话 401）；新增 `routes/admin_credits.py`（`GET /api/admin/credits` 排序/白名单/普通与演示展示/首次开立/不泄露凭据；`GET /api/admin/credit-transactions` 时间与 id 倒序/默认 50 与 1..200 边界/非法 `limit` 422/`user_id` 过滤与非法 422 与不存在空列表/字段白名单；`POST /api/admin/credits/adjust` 正负调整/首次开立与调整同事务/调减致负整体回滚含首次开立/未知 404/演示 409 固定消息/严格请求模型与字段校验 422）；`routes/__init__.py` 注册会话面与运维面 router；`security.py` `OPS_REQUESTS` 精确登记 3 条；测试覆盖未配置令牌 503、缺失/错误/仅会话令牌 401、无令牌畸形 JSON 先 401、管理令牌通过门与默认会话面拒绝管理令牌 |
| 2.5 | `cd backend && FLUXCV_TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:55600/fluxcv_test PATH=D:\Postgres\bin;D:\Git\usr\bin;$env:PATH ./venv/Scripts/python -m pytest -q -rs tests`（全量；首轮 1 个既有子进程导入超时用例偶发失败，单测与单文件复跑通过后整轮重跑） | 1806 passed, 1 skipped in 834.61s（0:13:54） | 跳过项为 `tests/test_model_config_service.py:191` 的 `POSIX mode bits` Windows 条件跳过（非本变更引入）；首轮唯一失败 `tests/test_db_isolation.py::test_conftest_subprocess_does_not_read_production_url` 为 20s subprocess 导入超时，单独/整文件/重跑整轮均通过，未改动该用例也未发现行为回归；既有测试无需适配旧签名/旧摘要（任务 1.1–2.4 已同步并补齐演示账号/账号治理/迁移隔离/备份脚本）；CP2 小结与恢复点见 `workflow-state.md` |
| 3.1 | `node --experimental-strip-types src/app/workspace/ai-errors.test.ts`；`npm run lint`；`npx tsc --noEmit`（红阶段先跑新测试：`INSUFFICIENT_CREDITS_MESSAGE` 为 `undefined` 断言失败） | 6 tests passed；lint 退出 0；tsc 退出 0 | 测试内置同步 `registerHooks` 解析 Next `@/` 别名与无扩展名相对导入（Node 22 strip-types 原生不支持）；新增 `CreditBalanceResponse`/`AdminCreditAccount`/`AdminCreditListResponse`/`CreditTransactionAction`/`AdminCreditTransaction`/`AdminCreditTransactionListResponse`/`AdminCreditAdjustRequest`/`AdminCreditAdjustResponse` 与 `SuggestionFailureReason.insufficient_credits`；新增 `credits-events.ts`（`CREDITS_CHANGED_EVENT`/`notifyCreditsChanged`）；`api-client.ts` 新增业务面 `getCreditBalance()` 与运维面 `listAdminCredits`/`listAdminCreditTransactions`/`adjustAdminCredits`，6 个可计费 AI 方法（经历整理、选点、缺口追问/回答、导入抽取、创建建议任务）成功返回与 402 `INSUFFICIENT_CREDITS` 时通知积分变化，402 不进入登录失效/管理令牌事件分支；`ai-errors.ts` 新增 `INSUFFICIENT_CREDITS_MESSAGE`/`LLM_FAILURE_MESSAGES.insufficient_credits`，`fixedLlmError` 在 422/503/502 前处理 402，`suggestionTaskErrorMessage` 处理 402 且保留 404/任务不存在与其他文案；测试覆盖 402 固定提示、`insufficient_credits`、既有 422/503/502/404 文案不变与非积分不足 402 保留 |
| 3.2 | `cd frontend && npm run lint`；`npx tsc --noEmit`；`node --experimental-strip-types` 逐个运行既有前端单元测试 | lint 退出 0；tsc 退出 0；既有 Node 测试 53 passed；`plain-text-to-source.test.ts` 第 5 个 CASE 因缺失本地 `backend/data/resumes/user_1798036151206_c5n1pm.json` 样本失败（既有环境夹具缺失，与本变更无关） | 新增 `components/credits-balance.tsx`：挂载/`focus`/`visibilitychange(visible)`/`CREDITS_CHANGED_EVENT`/手动刷新（`aria-label="刷新积分"`）读取余额，初始加载占位并禁用刷新，普通账号显示 `N 积分`（负值真实显示）、演示账号仅显示「免扣」徽标，读取失败保留上次值并显示内联「积分读取失败」+「重试」，递增序号丢弃过期/卸载后响应；挂载到工作区 `ResumeEditor` `headerActions` 会话操作旁；`use-resume-import.ts` 任务创建失败改用 `suggestionTaskErrorMessage(err)`，轮询终态 `succeeded`/`failed` 后 `notifyCreditsChanged()`，`failed` 的 `insufficient_credits` 经 `fixedLlmReasonMessage` 显示统一固定提示并保留输入/主结果；核对选点、缺口、经历整理、导入抽取、建议任务面板错误均经 `aiErrorMessage`/固定映射，402 不触发登录失效或管理令牌事件 |
| 3.3 | `cd frontend && npm run lint`；`npx tsc --noEmit` | lint 退出 0；tsc 退出 0 | 扩展 `components/admin-accounts-view.tsx`：`load` 并行加载账号、最近 50 条治理事件与 `listAdminCredits()`，任一失败清空三组数据并显示错误/重试，401/503 触发管理令牌事件并统一清理全部对话框与输入；每行按 `user_id` 合并积分列表，普通账号显示 `N 积分`（含负数）、演示账号显示「免扣」徽标无数字、缺失显示「积分未知」；非演示账号提供「调整积分」Dialog（文本 `inputMode="numeric"` 严格 `^[+-]?\d+$`、安全整数、非零、绝对值≤1,000,000，原因去空白非空≤200 字，提交中禁用输入/取消/确认并阻止关闭，客户端与服务端错误内联且保留输入，成功关闭并提示「已调整 username 积分，当前余额 N」后重载积分列表与已打开流水）；演示账号不渲染调整入口并显示「演示账号免扣，不可调整积分；演示账号不可删除」；每行「流水」Dialog 调用 `listAdminCreditTransactions(user_id, 100)`，展示加载/错误重试/空态/流水列表（时间、动作中文标签、带正负号变动、变动后余额、原因、用途、模型、token 数、关联用量事件 id、流水 id），演示账号展示真实空流水；令牌同标签保存/清除或跨标签 `storage` 变化时重载并清理调整/流水对话框及输入，丢弃过期流水响应；既有停用/解封/撤销/删除确认、`changed=false` 提示、提交中禁用与窄屏布局保持不变 |
| 3.4 | `cd frontend && npm run lint && npx tsc --noEmit && npm run build`；`git status --short`；`git check-ignore -v frontend/dist` | lint 退出 0；tsc 退出 0；构建成功，`/`、`/_not-found`、`/admin/accounts`、`/login`、`/register`、`/resumes`、`/workspace` 共 7 条静态路由；工作区干净；`.gitignore:39:frontend/dist/` 确认忽略 | 已确认无 `next dev` 进程；静态导出成功；`frontend/dist` 未进入工作区/提交；CP3 小结见 `workflow-state.md` |

| 4.1 | `cd backend && FLUXCV_TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:55600/fluxcv_test PATH=D:\Postgres\bin;D:\Git\usr\bin;$env:PATH ./venv/Scripts/python -m pytest -q -rs tests`；逐能力 219 场景映射写入下方章节；回退自检见下 | `1814 passed, 1 skipped in 963.96s`，唯一 skip 为既有 `test_model_config_service.py:191`（POSIX mode bits），退出 0；映射表覆盖 10 能力 43 需求 219 场景，无伪造覆盖 | 补齐 6 个测试文件（`test_db_migrations.py` 新增 v1 存量登录 200、v2 存量普通账号首次按配置发放 250/单条 `signup`/幂等、唯一约束重复键拒绝；`test_credits_service.py` 新增调整注入 `admin_adjust` 流水失败回滚钱包与 `signup` 参数化未初始化/已初始化；`test_demo_account.py` 补充演示会话读取预置档案/点库/简历展示数据断言；`test_postgres_storage.py` 三表 pool 重启持久化 + 旧文件/API 写入断言补积分；`test_demo_seed.py` 白名单外文件/旧表含积分 0 行/旧文件字节不变；`test_auth_api.py` 注册不自动开钱包、首次余额 100 单条 `signup`），6 个修改文件 `153 passed in 136.18s`；回退自检：临时 `git checkout b0d9793 -- backend/app/services/llm_gateway.py` 后 `test_credits_billing.py` 收集期 `ImportError: cannot import name 'BILLABLE_PURPOSES'`（exit=2），改跑 `test_llm_call_sites.py tests/test_experience_structure.py` 出现多项失败（含 `TypeError: structured() got an unexpected keyword argument 'user_id'`），已 `git checkout a7134b3 -- app/services/llm_gateway.py` 还原，工作区仅 6 个测试修改文件；前端交互场景由任务 4.3 真实浏览器 QA 验收，尚未执行处已如实标注 |
| 4.2 | 临时 QA 脚本 `C:\Users\ThinkPad\AppData\Local\Temp\opencode\credits_pg_api_qa.py`（本地 PG18.6 `127.0.0.1:55600` 库 `fluxcv_qa_d`，v2 存量夹具后单 worker uvicorn 触发迁移 v3，本地 OpenAI 兼容 mock 上游 `127.0.0.1:8771`，应用 `127.0.0.1:8772`；脚本输出 `credits_pg_api_qa.log`/`credits_pg_api_qa_checks.txt`，QA 库只读查询 `credits_pg_api_qa_dbquery.txt`） | 脚本退出 0，`ALL 110 CHECKS PASSED`；关键断言见下方「任务 4.2 真实 PostgreSQL 18 v2→v3 单 worker API QA」；QA 库复查无部分状态/敏感信息泄露 | 覆盖存量 v2 保留与 11 表/版本 `[1,2,3]`、注册与首次/重复余额/单条 `signup`、`FLUXCV_SIGNUP_CREDITS=0` 二次启动、普通账号 5 个活动用途成功扣费与 `usage` 流水关联、上游失败免扣、余额 0 与负值 402 且上游零调用、运维列表/流水/正负调整/非法输入/404/409、演示免扣不开钱包、删除清理钱包流水保留事件、旧 `DELETE /api/profile` 不动积分；建议任务执行 `insufficient_credits` 分支用临时 PostgreSQL AFTER INSERT 触发器模拟并发余额变化并已清理（详见下文） |
| 4.3 | 临时 QA 脚本 `C:\Users\ThinkPad\AppData\Local\Temp\opencode\credits_browser_qa.py`（本地构建 `frontend/dist` + 单 worker 后端 `127.0.0.1:8770` + 静态服务 `127.0.0.1:3101` + mock 上游 `127.0.0.1:8771` + 独立 QA 库 `fluxcv_qa_browser_d` + 真实 headless Chromium）；QA 后默认环境重跑 `cd frontend && npm run build` | 脚本退出 0，`ALL BROWSER QA CHECKS PASSED: 115`（111 条 `OK`）；默认环境 `npm run build` 成功，静态路由仍为 `/`、`/_not-found`、`/admin/accounts`、`/login`、`/register`、`/resumes`、`/workspace` 共 7 条 | 详见下方「任务 4.3 真实浏览器 QA（工作区与管理页）」；QA 构建曾使用 `NEXT_PUBLIC_API_URL=http://127.0.0.1:8770`，最终已按默认环境重建；219 场景映射中前端行已据本次运行更新，未纳入路径的交互如实标注「4.3 未覆盖/部分覆盖」 |
| 4.4 | 规格一致性检查（只读对照 `tasks.md`、10 份规格增量 43 需求 / 219 场景、`design.md` D1–D8 与 `b0d9793..396ed93` 代码/测试/QA 记录）；独立只读代码审查（全新上下文子 agent `ses_d3efb72edffetMjE3t5QDVTqwC`，审查基线 `b0d9793..e3d4df5` 16 个提交 / 59 个文件，最终范围 18 个提交 / 61 个文件）；敏感信息扫描（`s68_scan_44.sh` 输出 `s68_scan_out2.txt`、`s68_build_scan.sh`、`s68_next_scan.sh`）；`bash tools/check-commit-msg.sh --range b0d9793..HEAD`；`git diff --check` 与 `git diff --check b0d9793..HEAD` | 规格一致性：18/18 任务、43/43 需求、219/219 场景、8/8 设计决定符合，0 CRITICAL / 0 WARNING / 0 SUGGESTION；独立审查：0 CRITICAL / 0 WARNING / 4 SUGGESTION（S1、S2 已修复，S3、S4 核实后记录不处理）；敏感信息扫描未发现真实密钥、连接串、提示词、回答或管理令牌；提交信息检查 18 个提交全部合法退出 0；`git diff --check` 与范围 diff 检查退出 0 | 修复提交：`4224172`（`admin-accounts-view.tsx` 删除确认文案补充积分钱包与流水；lint/tsc/build 通过；`HEAD=396ed93` 重跑真实浏览器 QA `ALL BROWSER QA CHECKS PASSED: 115`，随后默认环境重建 7 条静态路由）、`396ed93`（两个环境变量示例补充 `FLUXCV_SIGNUP_CREDITS` 占位说明）；规格一致性报告与审查记录见下方；扫描命中的 diff 假值均为测试夹具/记录文本（`secret-pass@db.invalid`、`sk-LEAK123456`、`FLUXCV_API_KEY = None`），无真实凭据；S3 余额累计溢出、S4 未覆盖前端交互为残留风险/未覆盖项，未伪造证据 |

## 任务 4.1 规格场景与测试覆盖映射

映射依据：`.viberigor/changes/credits-billing/specs/` 下 10 份 delta 规格，共 10 个能力、43 条需求、219 个场景（`account-governance` 3/22、`api-access-control` 4/22、`credits-billing` 11/45、`data-storage` 6/30、`gap-fill` 3/14、`llm-management` 5/26、`resume-import` 3/18、`resume-selection` 2/10、`user-auth` 2/11、`workspace-ai` 4/21）。

说明：

- 后端用例写作 `文件::用例`（类内用例写作 `文件::类::用例`），文件位于 `backend/tests/`。
- 前端交互场景由任务 4.3 真实浏览器 QA 验收（2026-12-29 已执行，见下方「任务 4.3 真实浏览器 QA」）；下表已覆盖的场景标注「4.3 真实浏览器 QA」，未纳入本次路径清单的界面交互如实标注「4.3 未覆盖」或「部分覆盖」，不视为已有通过证据。前端纯函数/错误映射用例写作 `frontend/...test.ts`。
- 「部分覆盖/既有行为」如实注明实现或测试未直接断言该场景字面条件的情况。

### 1. account-governance（3 需求 / 22 场景）

| 需求 | 场景 | 测试或证据 |
|---|---|---|
| 删除账号与数据 | 删除清理账号与业务数据并保留事件 | `test_account_governance.py::test_admin_delete_api_cleans_business_rows_frees_username_and_rejects_old_jwt`、`test_delete_account_cleans_five_tables_and_keeps_events` |
| 删除账号与数据 | 删除后用户名可重新注册 | `test_account_governance.py::test_admin_delete_api_cleans_business_rows_frees_username_and_rejects_old_jwt`（重名释放、新 `user_id` 不同；旧钱包与流水已在删除中断言清空） |
| 删除账号与数据 | 删除事务失败整体回滚 | `test_account_governance.py::test_delete_rolls_back_when_business_table_delete_fails`、`test_delete_rolls_back_when_event_insert_fails`、`test_delete_rolls_back_when_credit_table_delete_fails` |
| 删除账号与数据 | 拒绝删除演示账号 | `test_account_governance.py::test_delete_demo_account_is_refused_without_changing_data` |
| 删除账号与数据 | 删除不存在的账号 | `test_account_governance.py::test_admin_account_action_errors_404_409_422` |
| 删除账号与数据 | 非法输入被拒绝 | `test_account_governance.py::test_delete_account_rejects_invalid_input_without_changes`、`test_admin_account_action_errors_404_409_422` |
| 删除账号与数据 | 旧档案删除接口不影响积分 | `test_accounts.py::test_legacy_profile_delete_route_does_not_touch_credits` |
| 演示账号治理约束 | 停用演示账号后启动不解封 | `test_demo_account.py::test_restart_keeps_manual_disabled_demo_and_blocks_login`、`test_rerun_preserves_manual_disabled_status_and_details` |
| 演示账号治理约束 | 解封演示账号后可登录 | `test_demo_account.py::test_admin_api_enables_disabled_demo_account_and_login_succeeds` |
| 演示账号治理约束 | 演示账号不可调整积分 | `test_credits_api.py::test_admin_adjust_validation_unknown_and_demo`、`test_credits_service.py::test_adjust_credits_rejects_unknown_and_demo_accounts` |
| 前端账号管理页 | 查看账号并停用 | 4.3 真实浏览器 QA（无令牌/错令牌 401 提示后保存有效令牌加载账号，停用含原因、重复停用无变化提示、解封后重新登录成功、撤销全部会话后旧令牌 401 与重复撤销无变化、删除）；既有停用接口行为见 `test_account_governance.py::test_admin_account_action_endpoints_match_list_and_are_idempotent` |
| 前端账号管理页 | 删除需二次确认且演示账号禁删 | 4.3 真实浏览器 QA（删除先取消保留账号，确认对话框含不可恢复/清理范围/治理事件保留/用户名释放说明，删除后行移除、事件保留、账号计数 3→2；演示行无「调整积分」按钮、删除按钮禁用且 title 为「演示账号不可删除」）；服务端拒绝演示删除见 `test_account_governance.py::test_delete_demo_account_is_refused_without_changing_data` |
| 前端账号管理页 | 加载与错误状态可见 | 4.3 真实浏览器 QA（无令牌与错令牌 401 提示、同标签与跨标签清除令牌后「加载失败：…」、服务端未配置令牌 503 配置横幅且无令牌弹窗、数据行清空；主列表加载中骨架未单独延迟断言）；401/503 后端语义见 `test_admin_auth.py::test_missing_token_returns_401`、`test_unset_token_returns_503_even_with_a_token` |
| 前端账号管理页 | 提交中禁用并内联展示失败 | 4.3 真实浏览器 QA（调整积分提交中确认/取消/输入与所有行按钮禁用并显示「提交中…」/「调整中…」，成功前 Dialog 不可关闭；真实 422 与模拟 409 内联错误且保留输入；停用/撤销提交中禁用与失败内联未单独延迟验证） |
| 前端账号管理页 | 动作无变化时提示并刷新 | 4.3 真实浏览器 QA（重复停用、重复撤销无活跃会话显示固定「账号已是目标状态或无活跃会话，未产生变化」提示并刷新行/事件）；无变化响应见 `test_account_governance.py::test_enable_active_account_is_noop_and_missing_returns_404`、`test_revoke_sessions_without_active_sessions_is_noop` |
| 前端账号管理页 | 从首页进入账号管理 | 4.3 未覆盖（直接打开 `/admin/accounts`，未点击首页入口） |
| 前端账号管理页 | 展示积分余额与免扣标识 | 4.3 真实浏览器 QA（普通账号显示 9/100 积分并在调整后刷新为 59 积分，演示账号显示「演示账号」「免扣」且无数字；缺失数据「积分未知」未通过浏览器夹具触发）；数据合并/白名单接口见 `test_credits_api.py::test_admin_credits_list_orders_whitelists_and_opens_wallets` |
| 前端账号管理页 | 调整积分成功与刷新 | 4.3 真实浏览器 QA（+50 成功后关闭 Dialog、显示「已调整 … 当前余额 59」、行刷新为 59 积分且余额接口返回 59）；服务端调增/调减见 `test_credits_api.py::test_admin_adjust_positive_negative_and_first_open` |
| 前端账号管理页 | 调整积分校验与失败内联 | 4.3 真实浏览器 QA（客户端校验非整数/超安全整数/0/超 1000000/空白与超 200 字原因且保留输入，真实 422 调减致负与模拟 409 演示保护内联展示并保留输入）；服务端 422/409 见 `test_credits_api.py::test_admin_adjust_validation_unknown_and_demo`、`test_admin_adjust_reduction_below_zero_rolls_back` |
| 前端账号管理页 | 演示账号无调整入口 | 4.3 真实浏览器 QA（演示行不渲染「调整积分」按钮，显示「演示账号免扣，不可调整积分；演示账号不可删除」，删除按钮禁用） |
| 前端账号管理页 | 查看积分流水 | 4.3 真实浏览器 QA（延迟加载显示「正在加载积分流水…」，12 条流水展示动作/带符号变动/变动后余额/时间/原因/用途/模型/token/关联用量事件 id/流水 id，模拟 500 错误显示「加载失败：…」与重试后恢复，演示账号真实空态「暂无积分流水记录。」）；流水查询见 `test_credits_api.py::test_admin_transactions_orders_limits_filters_and_validates` |
| 前端账号管理页 | 令牌变更清理对话框 | 4.3 真实浏览器 QA（同标签与跨标签程序化 DOM click 清除管理令牌后 401 提示、加载失败、账号/事件行清空、已打开的调整与流水 Dialog 及输入清空，保存有效令牌后双标签重载；清除按钮位于 Dialog 遮罩下，故用 DOM click 复现令牌在弹窗打开期间被清除） |

### 2. api-access-control（4 需求 / 22 场景）

| 需求 | 场景 | 测试或证据 |
|---|---|---|
| 前端积分接口凭据与 402 门禁语义 | 余额与积分运维请求各用各的凭据 | 4.3 真实浏览器 QA（工作区仅凭 localStorage 业务会话读取余额成功，管理页仅凭 localStorage 管理令牌加载积分/调整/流水成功；未逐请求抓包核对请求头）；后端凭据隔离见 `test_credits_api.py::test_session_balance_requires_session_and_rejects_admin_token`、`test_admin_credit_routes_accept_admin_token` |
| 前端积分接口凭据与 402 门禁语义 | 402 不触发登录失效或管理令牌事件 | 4.3 真实浏览器 QA（选点/缺口/经历整理/导入抽取/建议任务创建 402 与建议任务终态 insufficient_credits 后均停留 `/workspace`、无管理令牌提示、业务会话保留）；错误映射见 `frontend/src/app/workspace/ai-errors.test.ts`「402 INSUFFICIENT_CREDITS 显示统一积分不足提示」 |
| 受保护接口需要管理令牌 | 无令牌访问运维面接口 | `test_admin_auth.py::test_every_api_route_requires_token_except_open_list`、`test_missing_token_returns_401`、`test_route_table_is_discovered` |
| 受保护接口需要管理令牌 | 用户列表接口在运维面 | `test_admin_auth.py::test_every_api_route_requires_token_except_open_list`、`test_missing_token_returns_401`（`/api/profiles`） |
| 受保护接口需要管理令牌 | 账号治理接口在运维面 | `test_account_governance.py::test_admin_governance_routes_refuse_missing_wrong_and_session_credentials`、`test_session_gate.py::test_valid_session_does_not_open_admin_governance_routes` |
| 受保护接口需要管理令牌 | 积分运维接口在运维面 | `test_credits_api.py::test_admin_credit_routes_refuse_missing_wrong_and_session_credentials`、`test_session_gate.py::test_valid_session_does_not_open_ops_face` |
| 受保护接口需要管理令牌 | 用请求头 X-Admin-Token 通过 | `test_admin_auth.py::test_x_admin_token_header_accepted`、`test_credits_api.py::test_admin_credit_routes_accept_admin_token`、`test_session_gate.py::test_ops_face_with_admin_token_passes_gate` |
| 受保护接口需要管理令牌 | 用 Bearer 令牌通过 | `test_admin_auth.py::test_bearer_token_accepted`、`test_blank_x_admin_token_falls_back_to_bearer` |
| 受保护接口需要管理令牌 | 错误令牌被拒绝 | `test_admin_auth.py::test_wrong_token_returns_401`、`test_credits_api.py::test_admin_credit_routes_refuse_missing_wrong_and_session_credentials`、`test_account_governance.py::test_admin_governance_routes_refuse_missing_wrong_and_session_credentials` |
| 受保护接口需要管理令牌 | 管理令牌不能访问业务接口 | `test_session_gate.py::test_admin_token_alone_does_not_open_business`、`test_admin_token_alone_does_not_open_session_balance`、`test_credits_api.py::test_session_balance_requires_session_and_rejects_admin_token` |
| 受保护接口需要管理令牌 | 无请求体的写入请求先被拒绝 | `test_admin_auth.py::test_post_without_body_or_token_returns_401_not_422`；积分调整畸形/缺失凭据见 `test_credits_api.py::test_admin_credit_routes_refuse_missing_wrong_and_session_credentials`（空体 401 由通用网关用例覆盖） |
| 受保护接口需要管理令牌 | 畸形请求体在鉴权前被拒绝 | `test_admin_auth.py::test_malformed_json_without_token_returns_401_not_422`、`test_credits_api.py::test_admin_credit_routes_refuse_missing_wrong_and_session_credentials`（`POST /api/admin/credits/adjust` 畸形 JSON + 缺失/错误令牌均 401） |
| 业务接口需要登录会话 | 无会话访问业务接口 | `test_session_gate.py::test_business_route_without_session_is_401`、`test_admin_token_alone_does_not_open_business` |
| 业务接口需要登录会话 | 用有效会话访问业务接口 | `test_session_gate.py::test_valid_session_reaches_business_route` |
| 业务接口需要登录会话 | 无请求体的写入请求先被拒绝 | `test_session_gate.py::test_empty_body_post_without_session_is_401_not_422` |
| 业务接口需要登录会话 | 畸形请求体在鉴权前被拒绝 | `test_session_gate.py::test_malformed_json_without_session_is_401_not_422` |
| 业务接口需要登录会话 | 未知路径默认拒绝 | `test_session_gate.py::test_unknown_api_path_without_session_is_401_not_404` |
| 业务接口需要登录会话 | 余额接口需要业务会话 | `test_credits_api.py::test_session_balance_requires_session_and_rejects_admin_token`、`test_session_gate.py::test_admin_token_alone_does_not_open_session_balance` |
| 请求身份与会话一致 | 路径身份不一致 | `test_point_api.py::test_api_invalid_user_id`、`test_api_case_variant_user_id_is_isolated`；各业务套件同类 403 用例，如 `test_gap_fill.py::test_route_invalid_user_id_is_400_and_unknown_project_is_404`（用例名沿用历史，断言 403）、`test_resume_selection.py::test_route_invalid_user_id_is_400`、`test_resume_import_extract.py::TestExtractExperienceAuth::test_cross_user` |
| 请求身份与会话一致 | 请求体身份不一致 | **部分覆盖/既有行为**：档案 `POST /api/profile/{user_id}` 忽略请求体 `user_id` 并重写为路径会话身份（`test_characterization.py::test_profile_roundtrip` 请求体带 `ignored-by-route` 返回 200 且写回会话 uid）；经历整理禁止多余 `user_id` 字段返回 422（`test_experience_structure.py::TestStructureModels::test_request_rejects_extra_fields`）；余额接口忽略请求体/查询其他 `user_id`（`test_credits_api.py::test_session_balance_ignores_other_user_id_in_body`）。没有独立的「请求体身份不一致返回 403」用例，本变更未改动既有请求体身份策略，不伪造覆盖 |
| 请求身份与会话一致 | 会话身份与路径一致时正常处理 | `test_session_gate.py::test_valid_session_reaches_business_route`、`test_characterization.py::test_profile_roundtrip`、`test_resume_selection.py::test_route_success_response_has_every_field` |
| 请求身份与会话一致 | 会话身份只取自会话 | `test_credits_api.py::test_session_balance_first_read_opens_wallet_and_returns_only_own`、`test_session_balance_ignores_other_user_id_in_body`、`test_experience_structure.py::TestStructureRoute::test_route_charges_the_session_user`、`test_invalid_body_returns_422_without_calling_llm` |

### 3. credits-billing（11 需求 / 45 场景）

| 需求 | 场景 | 测试或证据 |
|---|---|---|
| 积分单位与初始积分配置 | 默认初始积分为 100 | `test_config_loading.py::test_signup_credits_defaults_range_and_process_env_priority`、`test_credits_service.py::test_first_balance_read_issues_default_signup_once`、`test_credits_api.py::test_session_balance_first_read_opens_wallet_and_returns_only_own` |
| 积分单位与初始积分配置 | 配置为 0 只建钱包 | `test_credits_service.py::test_zero_signup_credits_creates_zero_wallet_without_signup_row` |
| 积分单位与初始积分配置 | 非法配置被拒绝或忽略 | `test_config_loading.py::test_signup_credits_startup_rejects_invalid_values_without_leaking_secret`、`test_refresh_signup_credits_applies_valid_ignores_invalid_and_restores_default` |
| 积分单位与初始积分配置 | 配置变更不追发 | `test_credits_service.py::test_existing_wallet_keeps_balance_when_config_changes` |
| 钱包首次开立与幂等发放 | 首次读取余额发放初始积分 | `test_credits_service.py::test_first_balance_read_issues_default_signup_once`、`test_ensure_can_call_issues_initial_credits_then_checks_balance` |
| 钱包首次开立与幂等发放 | 并发首次访问只发放一次 | `test_credits_service.py::test_concurrent_first_access_issues_wallet_and_signup_once` |
| 钱包首次开立与幂等发放 | 存量普通账号升级后发放 | `test_db_migrations.py::test_v2_database_upgrades_to_v3_preserving_governance_business_and_usage`（存量普通账号升级后首次读取按配置发放 250、重复不发、钱包一行、仅一条 `signup`） |
| 钱包首次开立与幂等发放 | 演示账号不开钱包 | `test_credits_service.py::test_demo_account_never_gets_wallet_and_is_exempt`、`test_credits_api.py::test_session_balance_demo_returns_exempt_without_wallet`、`test_admin_credits_list_orders_whitelists_and_opens_wallets`、`test_demo_account.py::test_enabled_creates_loginable_demo` |
| 成功扣费规则与流水 | 按总 token 扣费并写流水 | `test_credits_service.py::test_successful_charge_updates_wallet_and_writes_related_usage_row`、`test_credits_billing.py::test_billable_success_with_user_charges_and_links_usage_row` |
| 成功扣费规则与流水 | 无 usage 按估算扣费与最少 1 分 | `test_credits_billing.py::test_missing_usage_is_estimated_and_billed`、`test_credits_service.py::test_charge_amount_uses_ceiling_and_at_least_one_credit`、`test_llm_usage.py::test_estimate_when_usage_missing` |
| 成功扣费规则与流水 | 内部重试只扣一次 | `test_credits_billing.py::test_internal_retry_success_charges_once_and_writes_one_usage_row` |
| 成功扣费规则与流水 | 五个活动用途均计费 | `test_credits_billing.py::test_billable_purposes_are_the_five_active_business_purposes`、`test_resume_selection.py::test_route_real_gateway_charges_each_of_three_calls`、`test_gap_fill.py::test_route_questions_with_real_gateway_charges_once`、`test_route_answer_with_real_gateway_charges_once`、`test_experience_structure.py::TestStructureRoute::test_route_charges_the_session_user`、`test_resume_import_extract.py::TestExtractExperienceSuccess::test_real_gateway_success_charges_once_and_records_usage`、`test_resume_import_suggestion_tasks.py::TestSuggestionTaskRoutes::test_real_gateway_call_writes_one_suggestion_usage_row` |
| 成功扣费规则与流水 | 连接测试与预留用途不计费 | `test_credits_billing.py::test_non_billable_purposes_and_missing_user_only_record_usage` |
| 成功扣费规则与流水 | 演示账号免扣 | `test_credits_billing.py::test_demo_account_success_is_exempt_and_never_creates_wallet`、`test_demo_account.py::test_enabled_creates_loginable_demo` |
| 成功扣费规则与流水 | 选点多次调用分别扣费 | `test_resume_selection.py::test_route_real_gateway_charges_each_of_three_calls` |
| 失败与取消不扣费 | 未配置或上游失败不扣费 | `test_credits_billing.py::test_not_configured_failure_keeps_signup_only`、`test_timeout_failure_keeps_signup_only`、`test_upstream_and_invalid_output_failures_never_add_usage_ledger` |
| 失败与取消不扣费 | 取消不扣费 | `test_credits_billing.py::test_cancelled_call_keeps_signup_only` |
| 失败与取消不扣费 | 首次失败只留初始发放 | `test_credits_billing.py::test_not_configured_failure_keeps_signup_only`、`test_timeout_failure_keeps_signup_only`、`test_upstream_and_invalid_output_failures_never_add_usage_ledger`（同一账号第二次失败后流水仍仅 `signup`） |
| 余额不足准入与 402 语义 | 余额 0 在调用上游前被拒绝 | `test_credits_billing.py::test_balance_below_one_returns_402_without_calling_upstream`、`test_text_sync_admission_blocks_before_client_call`、`test_credits_service.py::test_ensure_can_call_issues_initial_credits_then_checks_balance`、`test_gap_fill.py::test_route_insufficient_credits_is_402_without_upstream`、`test_experience_structure.py::TestStructureRoute::test_insufficient_credits_returns_402_without_upstream`、`test_resume_import_extract.py::TestExtractExperienceSuccess::test_insufficient_credits_returns_402_without_upstream_or_charge`、`test_resume_import_suggestion_tasks.py::TestSuggestionTaskRoutes::test_create_insufficient_credits_returns_402_without_task_or_llm` |
| 余额不足准入与 402 语义 | 业务入口原样透传 402 | `test_resume_selection.py::test_route_midway_insufficient_credits_is_402_without_partial_result`、`test_gap_fill.py::test_route_insufficient_credits_is_402_without_upstream`、`test_experience_structure.py::TestStructureRoute::test_insufficient_credits_returns_402_without_upstream`、`test_resume_import_extract.py::TestExtractExperienceSuccess::test_insufficient_credits_returns_402_without_upstream_or_charge`、`test_llm_call_sites.py::test_call_llm_forwards_user_id_and_reraises_insufficient_credits`、`test_resume_import_extract_reraises_insufficient_credits`、`test_experience_structure.py::TestCleanExperienceDraft::test_service_passes_through_insufficient_credits` |
| 余额不足准入与 402 语义 | 余额为负后阻断直到调增至至少 1 | `test_credits_service.py::test_charge_may_take_balance_negative_then_admission_blocks`、`test_adjust_credits_negative_and_positive_from_negative` |
| 余额不足准入与 402 语义 | 演示账号不受余额限制 | `test_credits_service.py::test_demo_account_never_gets_wallet_and_is_exempt`、`test_credits_billing.py::test_demo_account_success_is_exempt_and_never_creates_wallet`、`test_demo_account.py::test_enabled_creates_loginable_demo` |
| 余额不足准入与 402 语义 | 建议任务创建与执行的 402 语义 | `test_resume_import_suggestion_tasks.py::TestSuggestionTaskManager::test_create_insufficient_credits_raises_before_record_or_runner`、`test_runner_insufficient_credits_maps_to_fixed_reason`、`TestSuggestionTaskRoutes::test_create_insufficient_credits_returns_402_without_task_or_llm`、`test_task_fails_with_insufficient_credits_after_creation_balance_switch` |
| 用量与扣费原子事务 | 注入用量写入失败整体回滚 | `test_credits_service.py::test_injected_usage_insert_failure_rolls_back_balance_and_ledger`、`test_credits_billing.py::test_billing_failure_does_not_break_result_or_leak_secrets` |
| 用量与扣费原子事务 | 注入余额更新或流水写入失败整体回滚 | `test_credits_service.py::test_injected_balance_update_failure_rolls_back_usage_and_ledger`、`test_injected_ledger_insert_failure_rolls_back_usage_and_balance`、`test_credits_billing.py::test_billing_failure_does_not_break_result_or_leak_secrets` |
| 用量与扣费原子事务 | 用量事件唯一关联一条流水 | `test_credits_service.py::test_duplicate_usage_event_id_is_rejected_by_partial_unique_index`、`test_db_migrations.py::test_credit_transaction_constraints_reject_invalid_rows` |
| 并发扣费一致性 | 并发成功调用无丢失扣费 | `test_credits_service.py::test_concurrent_successful_charges_do_not_lose_updates`（含 `balance_after` 链与最终余额一致断言） |
| 会话面余额接口 | 普通账号首次读取余额 | `test_credits_api.py::test_session_balance_first_read_opens_wallet_and_returns_only_own` |
| 会话面余额接口 | 演示账号返回免扣标识 | `test_credits_api.py::test_session_balance_demo_returns_exempt_without_wallet` |
| 会话面余额接口 | 只返回本人余额 | `test_credits_api.py::test_session_balance_first_read_opens_wallet_and_returns_only_own`、`test_session_balance_ignores_other_user_id_in_body` |
| 会话面余额接口 | 停用、删除账号或仅管理令牌被拒绝 | `test_credits_api.py::test_session_balance_disabled_and_deleted_sessions_rejected`、`test_session_balance_requires_session_and_rejects_admin_token`、`test_session_gate.py::test_admin_token_alone_does_not_open_session_balance` |
| 运维积分列表 | 列出普通与演示账号积分 | `test_credits_api.py::test_admin_credits_list_orders_whitelists_and_opens_wallets`、`test_credits_service.py::test_admin_credit_list_orders_opens_wallets_and_whitelists_fields`、`test_account_view_whitelist_and_demo_projection` |
| 运维积分列表 | 首次列表查询开立钱包 | `test_credits_api.py::test_admin_credits_list_orders_whitelists_and_opens_wallets`、`test_credits_service.py::test_admin_credit_list_orders_opens_wallets_and_whitelists_fields`、`test_admin_credit_list_rolls_back_all_wallet_openings_on_failure` |
| 运维积分列表 | 列表不泄露凭据 | `test_credits_api.py::test_admin_credits_list_orders_whitelists_and_opens_wallets`、`test_credits_service.py::test_admin_credit_list_orders_opens_wallets_and_whitelists_fields`、`test_account_view_whitelist_and_demo_projection` |
| 运维积分流水查询 | 按时间与 id 倒序返回流水 | `test_credits_api.py::test_admin_transactions_orders_limits_filters_and_validates`、`test_credits_service.py::test_admin_transaction_list_orders_by_time_then_id_and_filters` |
| 运维积分流水查询 | 条数与时间相同都稳定排序 | `test_credits_service.py::test_admin_transaction_list_default_limit_bounds_and_tie_order`、`test_credits_api.py::test_admin_transactions_orders_limits_filters_and_validates` |
| 运维积分流水查询 | limit 边界与默认值 | `test_credits_service.py::test_admin_transaction_list_default_limit_bounds_and_tie_order`、`test_credits_api.py::test_admin_transactions_orders_limits_filters_and_validates` |
| 运维积分流水查询 | user_id 过滤与非法值 | `test_credits_service.py::test_admin_transaction_list_orders_by_time_then_id_and_filters`、`test_admin_transaction_list_default_limit_bounds_and_tie_order`、`test_credits_api.py::test_admin_transactions_orders_limits_filters_and_validates` |
| 运维积分流水查询 | 流水不泄露敏感内容 | `test_credits_service.py::test_transaction_view_whitelist_and_timestamp_conversion`、`test_credits_api.py::test_admin_transactions_orders_limits_filters_and_validates`、`test_llm_usage.py::test_usage_row_never_contains_prompts_answers_or_keys` |
| 运维积分调整 | 调增积分并写入流水 | `test_credits_api.py::test_admin_adjust_positive_negative_and_first_open`、`test_credits_service.py::test_adjust_credits_opens_wallet_and_writes_admin_adjust_atomically` |
| 运维积分调整 | 调减积分 | `test_credits_api.py::test_admin_adjust_positive_negative_and_first_open`、`test_credits_service.py::test_adjust_credits_negative_and_positive_from_negative` |
| 运维积分调整 | 首次开立与调整同事务 | `test_credits_api.py::test_admin_adjust_positive_negative_and_first_open`、`test_credits_service.py::test_adjust_credits_opens_wallet_and_writes_admin_adjust_atomically` |
| 运维积分调整 | 调减导致负余额被拒绝且不留痕迹 | `test_credits_api.py::test_admin_adjust_reduction_below_zero_rolls_back`、`test_credits_service.py::test_adjust_credits_rejects_reduction_below_zero_for_existing_wallet`、`test_adjust_credits_reduction_below_zero_rolls_back_first_time_wallet_open` |
| 运维积分调整 | 未知账号与演示账号 | `test_credits_api.py::test_admin_adjust_validation_unknown_and_demo`、`test_credits_service.py::test_adjust_credits_rejects_unknown_and_demo_accounts` |
| 运维积分调整 | 非法调整输入被拒绝 | `test_credits_api.py::test_admin_adjust_validation_unknown_and_demo`、`test_credits_service.py::test_admin_credit_adjust_request_is_strict_and_forbids_extra_fields`、`test_adjust_credits_rejects_invalid_inputs_without_touching_wallet`、`test_adjust_credits_allows_trimmed_200_char_reason_and_max_delta` |

### 4. data-storage（6 需求 / 30 场景）

| 需求 | 场景 | 测试或证据 |
|---|---|---|
| PostgreSQL 唯一运行时存储 | 数据在服务重启后仍存在 | `test_postgres_storage.py::test_api_data_persists_after_pool_restart` |
| PostgreSQL 唯一运行时存储 | 账号治理数据在服务重启后仍存在 | `test_postgres_storage.py::test_account_governance_persists_after_pool_restart` |
| PostgreSQL 唯一运行时存储 | 积分数据在服务重启后仍存在 | `test_postgres_storage.py::test_credit_data_persists_after_pool_restart` |
| PostgreSQL 唯一运行时存储 | 运行时写入不生成数据文件 | `test_postgres_storage.py::test_runtime_storage_writes_no_legacy_files`、`test_api_writes_store_only_in_database_not_legacy_files`（写入账号、档案、点库、标签迁移、简历快照、聊天会话、LLM 用量、积分余额/调整后 `DATA_DIR` 零变化）、`test_llm_usage.py::test_record_does_not_create_usage_file` |
| PostgreSQL 唯一运行时存储 | 旧本地运行数据不被导入 | `test_demo_seed.py::test_seed_ignores_non_whitelisted_files_and_directories`（预置 `accounts.json`/`user_extra.json`/点库/简历/`llm_usage.jsonl`，迁移+seed 后旧表（含积分两表）0 行且旧文件字节不变）、`test_llm_usage.py::test_old_local_usage_file_is_not_read_and_summarize_shape_unchanged` |
| 数据库表与写入原子性 | 唯一约束阻止重复账号键 | `test_db_migrations.py::test_account_unique_constraints_reject_duplicate_keys` |
| 数据库表与写入原子性 | 账号治理列与事件表存在 | `test_db_migrations.py::test_apply_migrations_creates_all_tables_and_records_version`、`test_v1_database_upgrades_to_v2_preserving_existing_accounts` |
| 数据库表与写入原子性 | 积分钱包与流水表存在及约束 | `test_db_migrations.py::test_apply_migrations_creates_all_tables_and_records_version`、`test_v2_database_upgrades_to_v3_preserving_governance_business_and_usage` |
| 数据库表与写入原子性 | 积分约束拒绝违规流水 | `test_db_migrations.py::test_credit_transaction_constraints_reject_invalid_rows` |
| 数据库表与写入原子性 | 写入失败保留旧文档 | `test_postgres_storage.py::test_point_library_crud_and_failed_write_keeps_old_row`、`test_resume_snapshot_crud_and_failed_write_keeps_old_row` |
| 数据库表与写入原子性 | 账号治理事务失败整体回滚 | `test_account_governance.py::test_delete_rolls_back_when_business_table_delete_fails`、`test_delete_rolls_back_when_event_insert_fails`、`test_delete_rolls_back_when_credit_table_delete_fails` |
| 数据库表与写入原子性 | 积分扣费事务失败整体回滚 | `test_credits_service.py::test_injected_usage_insert_failure_rolls_back_balance_and_ledger`、`test_injected_balance_update_failure_rolls_back_usage_and_ledger`、`test_injected_ledger_insert_failure_rolls_back_usage_and_balance` |
| 数据库表与写入原子性 | 积分调整失败整体回滚 | `test_credits_service.py::test_adjust_credits_rejects_reduction_below_zero_for_existing_wallet`、`test_adjust_credits_reduction_below_zero_rolls_back_first_time_wallet_open`、`test_adjust_credits_injected_ledger_failure_rolls_back_wallet_and_signup`（参数化未初始化/已初始化，`admin_adjust` 流水插入失败回滚钱包与 `signup`）、`test_credits_api.py::test_admin_adjust_reduction_below_zero_rolls_back` |
| 数据库表与写入原子性 | JSONB 文档往返 | `test_postgres_storage.py::test_profile_document_roundtrips_exact_values`（档案）；点库、简历快照 JSONB 往返见 `test_point_library_crud_and_failed_write_keeps_old_row`、`test_resume_snapshot_crud_and_failed_write_keeps_old_row` |
| 数据库迁移与版本记录 | 空库自动迁移到版本 3 | `test_db_migrations.py::test_apply_migrations_creates_all_tables_and_records_version`、`test_migrate_cli_reports_version_and_is_idempotent` |
| 数据库迁移与版本记录 | 版本 1 数据库原地升级到版本 3 | `test_db_migrations.py::test_v1_database_upgrades_to_v2_preserving_existing_accounts`（用例名沿用历史，实际断言升级到版本 `[1,2,3]`、存量登录 200、新表空、重复迁移幂等） |
| 数据库迁移与版本记录 | 版本 2 数据库原地升级到版本 3 | `test_db_migrations.py::test_v2_database_upgrades_to_v3_preserving_governance_business_and_usage` |
| 数据库迁移与版本记录 | 重复迁移幂等 | `test_db_migrations.py::test_apply_migrations_is_idempotent`、`test_v2_database_upgrades_to_v3_preserving_governance_business_and_usage`、`test_migrate_cli_reports_version_and_is_idempotent` |
| 数据库迁移与版本记录 | 迁移失败回滚且错误脱敏 | `test_db_migrations.py::test_failed_credits_billing_migration_rolls_back_cleanly`、`test_failed_migration_rolls_back_new_tables_and_versions`、`test_failed_account_governance_migration_rolls_back_cleanly`、`test_migrate_cli_missing_url_fails_with_fixed_error`、`test_unreachable_database_error_hides_credentials` |
| 测试数据库隔离 | 拒绝非测试库名 | `test_db_isolation.py::test_resolver_rejects_database_not_ending_in_test` |
| 测试数据库隔离 | 逐测试清库 | `test_db_isolation.py::test_previous_test_rows_are_truncated_and_migrations_remain`、`test_every_business_table_is_writable_with_one_row` |
| 测试数据库隔离 | 不读取生产连接串 | `test_db_isolation.py::test_resolver_ignores_production_database_url`、`test_conftest_subprocess_does_not_read_production_url` |
| 数据库备份脚本 | URL 模式生成 dump 与校验文件 | `test_backup_db_scripts.py::test_backup_db_real_pg_dump_produces_verified_archive`、`test_restore_db_backup_restore_round_trips_all_tables` |
| 数据库备份脚本 | 拒绝覆盖已有归档 | `test_backup_db_scripts.py::test_backup_db_refuses_to_overwrite_existing_archive` |
| 数据库备份脚本 | 无 URL 时走 Compose 模式且不泄露密码 | `test_backup_db_scripts.py::test_backup_db_compose_mode_pipes_docker_stdout_without_password`、`test_backup_db_reports_compose_unavailable_without_url_or_docker`、`test_backup_db_compose_failure_is_sanitized` |
| 数据库恢复脚本 | 恢复到空库 | `test_backup_db_scripts.py::test_restore_db_backup_restore_round_trips_all_tables` |
| 数据库恢复脚本 | 积分表随备份恢复一致 | `test_backup_db_scripts.py::test_restore_db_backup_restore_round_trips_all_tables`（含钱包余额、三类流水、关联 `usage_event_id` 与演示账号无钱包断言） |
| 数据库恢复脚本 | 校验和缺失或被篡改 | `test_backup_db_scripts.py::test_restore_db_rejects_bad_checksum_without_connecting` |
| 数据库恢复脚本 | 拒绝非空目标库 | `test_backup_db_scripts.py::test_restore_db_rejects_non_empty_target_and_keeps_existing_data` |
| 数据库恢复脚本 | 损坏 dump 不留下半恢复 | `test_backup_db_scripts.py::test_restore_db_corrupt_dump_fails_and_leaves_target_empty` |

### 5. gap-fill（3 需求 / 14 场景）

| 需求 | 场景 | 测试或证据 |
|---|---|---|
| 追问接口 | 正常追问 | `test_gap_fill.py::test_route_questions_returns_the_llm_questions_and_writes_nothing`、`test_route_questions_with_real_gateway_charges_once` |
| 追问接口 | 追问多于 3 个 | `test_gap_fill.py::test_route_questions_keep_the_first_three`、`test_questions_take_only_the_first_three` |
| 追问接口 | 追问里有空的、重复的、不是文字的 | `test_gap_fill.py::test_questions_drop_blank_duplicate_and_non_text_items`、`test_questions_fewer_than_two_valid_is_invalid_output`、`test_route_questions_with_unusable_output_is_502_invalid_output` |
| 追问接口 | 没有 JD 原文 | `test_gap_fill.py::test_route_questions_jd_is_optional_and_reaches_the_prompt`、`test_model_jd_text_absent_or_null_is_fine_but_blank_is_not`、`test_route_jd_text_null_is_fine` |
| 回答接口 | 信息够，存成建议点 | `test_gap_fill.py::test_route_answer_enough_stores_suggested_points`、`test_route_answer_with_real_gateway_charges_once` |
| 回答接口 | 信息不够 | `test_gap_fill.py::test_route_answer_not_enough_returns_the_follow_up_and_writes_nothing` |
| 回答接口 | 不够却没有追问 | `test_gap_fill.py::test_route_answer_not_enough_without_a_follow_up_is_502`、`test_follow_up_missing_blank_or_overlong_is_invalid_output` |
| 回答接口 | 草稿多于 3 条 | `test_gap_fill.py::test_route_answer_more_than_three_drafts_keeps_three`、`test_route_answer_warns_about_dropped_drafts_but_keeps_the_good_ones`、`test_drafts_more_than_three_keeps_the_first_three_and_warns` |
| 回答接口 | 草稿全部不合格 | `test_gap_fill.py::test_route_answer_all_drafts_dropped_falls_back_to_a_fixed_follow_up` |
| 回答接口 | 多轮 | `test_gap_fill.py::test_route_answer_history_answers_count_for_numbers_and_reach_the_prompt`、`test_prompt_answer_messages_add_history_and_the_new_answer` |
| LLM 失败 | 没配 Key | `test_gap_fill.py::test_route_without_an_api_key_is_503_and_writes_nothing` |
| LLM 失败 | 本地模型免密钥可调用 | `test_gap_fill.py::TestGapLLMFailureMapping::test_local_provider_without_key_question_route_succeeds` |
| LLM 失败 | 上游失败 | `test_gap_fill.py::test_route_upstream_failure_is_502_without_the_upstream_text`、`TestGapLLMFailureMapping::test_gateway_upstream_causes_are_502_upstream_error`、`test_route_llm_exception_from_the_wrapper_is_passed_through` |
| LLM 失败 | 余额不足返回 402 | `test_gap_fill.py::test_route_insufficient_credits_is_402_without_upstream`（参数化 `questions`/`answer`） |

### 6. llm-management（5 需求 / 26 场景）

| 需求 | 场景 | 测试或证据 |
|---|---|---|
| 积分计费与余额准入 | 携带用户的成功调用扣费 | `test_credits_billing.py::test_billable_success_with_user_charges_and_links_usage_row`、`test_credits_service.py::test_successful_charge_updates_wallet_and_writes_related_usage_row` |
| 积分计费与余额准入 | 余额不足在调用上游前拒绝 | `test_credits_billing.py::test_balance_below_one_returns_402_without_calling_upstream`、`test_text_sync_admission_blocks_before_client_call`、`test_gap_fill.py::test_route_insufficient_credits_is_402_without_upstream`、`test_experience_structure.py::TestStructureRoute::test_insufficient_credits_returns_402_without_upstream`、`test_resume_import_extract.py::TestExtractExperienceSuccess::test_insufficient_credits_returns_402_without_upstream_or_charge` |
| 积分计费与余额准入 | 非活动用途与无用户不扣费 | `test_credits_billing.py::test_non_billable_purposes_and_missing_user_only_record_usage`、`test_billable_purposes_are_the_five_active_business_purposes` |
| 积分计费与余额准入 | 失败取消不扣费 | `test_credits_billing.py::test_not_configured_failure_keeps_signup_only`、`test_timeout_failure_keeps_signup_only`、`test_upstream_and_invalid_output_failures_never_add_usage_ledger`、`test_cancelled_call_keeps_signup_only` |
| 积分计费与余额准入 | 内部重试只扣一次 | `test_credits_billing.py::test_internal_retry_success_charges_once_and_writes_one_usage_row` |
| 积分计费与余额准入 | 演示账号免扣 | `test_credits_billing.py::test_demo_account_success_is_exempt_and_never_creates_wallet` |
| 统一调用入口 | 业务模块不直接调用客户端 | `test_llm_gateway.py::test_no_business_module_builds_or_calls_a_client`、`test_llm_no_text_classification.py::test_business_modules_do_not_match_upstream_text_directly`、`test_llm_no_text_classification.py::test_only_adapter_probes_temperature_text_and_no_module_matches_upstream_text` |
| 统一调用入口 | 同步路径仍是同步的 | `test_llm_gateway.py::test_text_sync_uses_purpose_timeout_and_single_attempt`、`test_credits_billing.py::test_text_sync_billable_with_user_charges` |
| 统一调用入口 | 业务调用携带当前用户 | `test_llm_call_sites.py::test_call_llm_forwards_user_id_and_reraises_insufficient_credits`、`test_gap_fill_call_llm_with_account_user_charges`、`test_resume_import_extract_forwards_user_id_and_purpose`、`test_resume_import_suggestions_forward_user_id_and_purpose`、`test_gap_fill.py::test_route_questions_and_answer_pass_session_user_to_call_llm`、`test_experience_structure.py::TestStructureRoute::test_route_charges_the_session_user`、`test_resume_selection.py::test_route_real_gateway_charges_each_of_three_calls` |
| 输出校验与失败分类 | 未配置密钥 | `test_llm_gateway.py::test_not_configured_makes_no_request`、`test_credits_billing.py::test_not_configured_failure_keeps_signup_only` |
| 输出校验与失败分类 | 输出不合格 | `test_llm_gateway.py::test_bad_output_is_invalid_output`、`test_credits_billing.py::test_upstream_and_invalid_output_failures_never_add_usage_ledger` |
| 输出校验与失败分类 | 下游只看到公共失败类别 | `test_llm_gateway.py::test_failure_text_hides_upstream_wording`、`test_llm_errors.py::test_failure_text_hides_upstream_wording`、`test_resume_selection.py::test_route_llm_failure_is_502_with_category_only`、`test_gap_fill.py::test_route_upstream_failure_is_502_without_the_upstream_text`、`test_resume_import_extract.py::TestExtractExperienceErrors::test_gateway_error_returns_502_with_reason`、`test_experience_structure.py::TestStructureRoute::test_upstream_error_returns_502_and_hides_secret_and_text` |
| 输出校验与失败分类 | 内容拦截不重试 | `test_llm_gateway.py::test_content_filter_is_not_retried` |
| 输出校验与失败分类 | 余额不足不归为 LLM 失败 | `test_gap_fill.py::test_route_insufficient_credits_is_402_without_upstream`、`test_resume_selection.py::test_route_midway_insufficient_credits_is_402_without_partial_result`、`test_experience_structure.py::TestStructureRoute::test_insufficient_credits_returns_402_without_upstream`、`test_resume_import_extract.py::TestExtractExperienceSuccess::test_insufficient_credits_returns_402_without_upstream_or_charge`、`test_resume_import_suggestion_tasks.py::TestSuggestionTaskRoutes::test_create_insufficient_credits_returns_402_without_task_or_llm` |
| 用量记录 | 超时也记录 | `test_llm_gateway.py::test_gateway_usage_row_timeout_has_timeout_reason`、`test_gateway_usage_row_records_failure_cause_as_outcome_reason` |
| 用量记录 | 估算标记 | `test_llm_usage.py::test_estimate_when_usage_missing`、`test_llm_usage.py::test_build_row_is_pure_normalizes_tokens_and_cost`、`test_credits_billing.py::test_missing_usage_is_estimated_and_billed` |
| 用量记录 | 写入失败不影响结果 | `test_llm_gateway.py::test_gateway_usage_write_failure_does_not_break_the_call`、`test_llm_usage.py::test_write_failure_is_logged_not_raised`、`test_credits_billing.py::test_billing_failure_does_not_break_result_or_leak_secrets`、`test_credits_service.py::test_injected_usage_insert_failure_rolls_back_balance_and_ledger` |
| 用量记录 | 新增用量字段 | `test_llm_gateway.py::test_gateway_usage_row_records_full_usage_provider_latency_and_cost`、`test_llm_usage.py::test_build_row_prefers_explicit_total_tokens_and_explicit_cost`、`test_record_accepts_extended_fields_and_preserves_explicit_cost` |
| 用量记录 | 费用估算 | `test_llm_usage.py::test_pricing_file_from_env_setting_computes_cost_and_currency`、`test_pricing_defaults_to_env_path_parent`、`test_missing_invalid_or_unmatched_pricing_leaves_cost_null`、`test_zero_rates_produce_zero_cost_with_currency`、`test_pricing_table_is_cached_by_path_mtime_and_size` |
| 用量记录 | 失败记录细分原因 | `test_llm_gateway.py::test_gateway_usage_row_records_failure_cause_as_outcome_reason`、`test_gateway_usage_row_timeout_has_timeout_reason`、`test_llm_gateway.py::test_failure_writes_usage_row` |
| 用量记录 | 不读取本地旧用量文件 | `test_llm_usage.py::test_old_local_usage_file_is_not_read_and_summarize_shape_unchanged` |
| 用量记录 | 成功计费用的用量与流水原子关联 | `test_credits_billing.py::test_billable_success_with_user_charges_and_links_usage_row`、`test_credits_service.py::test_successful_charge_updates_wallet_and_writes_related_usage_row`、`test_credits_service.py::test_injected_usage_insert_failure_rolls_back_balance_and_ledger` |
| 现有行为不变 | 选点接口行为不变 | `test_resume_selection.py::test_route_without_api_key_is_503`、`test_route_validation_errors_are_422_and_call_nothing` |
| 现有行为不变 | 旧密钥继续有效 | `test_config_loading.py::test_env_file_only_keys_are_loaded_into_settings_and_environ`、`test_process_env_wins_over_env_file`、`test_llm_gateway.py::test_structured_success_returns_model`（既有 `FLUXCV_API_KEY` 配置与调用路径未改） |
| 现有行为不变 | 导入抽取接口按新契约 | `test_experience_structure.py::TestStructureRoute::test_json_request_returns_project_and_points_without_writing_old_experience`、`test_without_api_key_returns_503`、`test_insufficient_credits_returns_402_without_upstream`、`test_route_charges_the_session_user` |
| 现有行为不变 | 余额不足返回 402 | `test_gap_fill.py::test_route_insufficient_credits_is_402_without_upstream`、`test_experience_structure.py::TestStructureRoute::test_insufficient_credits_returns_402_without_upstream`、`test_resume_import_extract.py::TestExtractExperienceSuccess::test_insufficient_credits_returns_402_without_upstream_or_charge`、`test_resume_import_suggestion_tasks.py::TestSuggestionTaskRoutes::test_create_insufficient_credits_returns_402_without_task_or_llm`、`test_resume_selection.py::test_route_midway_insufficient_credits_is_402_without_partial_result`、`test_llm_call_sites.py::test_call_llm_forwards_user_id_and_reraises_insufficient_credits` |

### 7. resume-import（3 需求 / 18 场景）

| 需求 | 场景 | 测试或证据 |
|---|---|---|
| 抽取失败与错误分类 | 未配置返回 503 | `test_resume_import_extract.py::TestExtractExperienceErrors::test_not_configured_returns_503` |
| 抽取失败与错误分类 | 上游失败分类 | `test_resume_import_extract.py::TestExtractExperienceErrors::test_gateway_error_returns_502_with_reason`、`test_invalid_output_returns_502`、`test_unexpected_exception_returns_502_upstream_error` |
| 抽取失败与错误分类 | 失败保留快照并可重试 | 4.3 真实浏览器 QA（余额 0 时完整导入保存快照 200 后自动抽取 402，显示「抽取失败：积分不足，请联系管理员调整后再试（原文快照已保存）」，保留绿色快照卡、原文提示与「重新抽取」；余额 1 时点击「重新抽取」成功进入建议任务 402 分支）。后端抽取失败不写点库/档案见 `test_resume_import_extract.py::TestExtractExperienceErrors::test_*`，原文快照保存见 `test_resume_import_source.py::TestSourceSaveSuccess::test_explicit_scenario`；无独立后端「抽取失败后旧快照保留」断言 |
| 抽取失败与错误分类 | 余额不足返回 402 | `test_resume_import_extract.py::TestExtractExperienceSuccess::test_insufficient_credits_returns_402_without_upstream_or_charge` |
| 现有点建议后台任务 | 创建并轮询到成功 | `test_resume_import_suggestion_tasks.py::TestSuggestionTaskManager::test_lifecycle_succeeded_and_compact_response`、`TestSuggestionTaskRoutes::test_create_poll_succeeded_compact_and_readonly`、`test_real_gateway_call_writes_one_suggestion_usage_row` |
| 现有点建议后台任务 | 失败分类固定 | `test_resume_import_suggestion_tasks.py::TestSuggestionTaskManager::test_gateway_error_reason_mapping`、`test_unknown_gateway_kind_and_unexpected_error_map_to_upstream`、`TestSuggestionTaskRoutes::test_failure_reason_fixed_and_no_leak` |
| 现有点建议后台任务 | 建议提示词边界清洗与精简 payload | `test_resume_import_suggestion_tasks.py::TestAnalyzeSuggestedUpdatesService::test_payload_compact_eligibility_filtering_and_purpose` |
| 现有点建议后台任务 | 权限与不存在统一 404 | `test_resume_import_suggestion_tasks.py::TestSuggestionTaskRoutes::test_auth_403_404_and_isolation`、`test_expired_terminal_task_returns_404` |
| 现有点建议后台任务 | 过期与关闭清理 | `test_resume_import_suggestion_tasks.py::TestSuggestionTaskManager::test_terminal_record_expires_after_ttl_but_running_does_not`、`test_ttl_default_is_1800_seconds`、`test_shutdown_cancels_waits_and_clears`、`test_shutdown_rejects_new_tasks`、`test_external_cancel_removes_record_without_dangling_state`、`TestSuggestionTaskRoutes::test_expired_terminal_task_returns_404`、`test_lifespan_shutdown_cancels_running_tasks` |
| 现有点建议后台任务 | 只读与用量 | `test_resume_import_suggestion_tasks.py::TestSuggestionTaskRoutes::test_create_poll_succeeded_compact_and_readonly`、`test_no_eligible_points_succeeds_empty_without_llm_or_usage`、`test_real_gateway_call_writes_one_suggestion_usage_row`、`TestAnalyzeSuggestedUpdatesService::test_no_eligible_points_skips_llm` |
| 现有点建议后台任务 | 创建时余额不足不建任务 | `test_resume_import_suggestion_tasks.py::TestSuggestionTaskManager::test_create_insufficient_credits_raises_before_record_or_runner`、`TestSuggestionTaskRoutes::test_create_insufficient_credits_returns_402_without_task_or_llm` |
| 现有点建议后台任务 | 执行中余额不足任务失败 | `test_resume_import_suggestion_tasks.py::TestSuggestionTaskManager::test_runner_insufficient_credits_maps_to_fixed_reason`、`TestSuggestionTaskRoutes::test_task_fails_with_insufficient_credits_after_creation_balance_switch` |
| 界面建议分析状态与陈旧结果防护 | 主结果先展示并可保存 | 4.3 部分覆盖（抽取成功且无项目时显示「未识别到经历类段落」并与建议更新区并存，未在该夹具点击「确认保存」） |
| 界面建议分析状态与陈旧结果防护 | 建议成功追加默认不勾选 | 4.3 未覆盖（未执行建议成功更新渲染；3.2 代码审阅） |
| 界面建议分析状态与陈旧结果防护 | 建议失败独立提示并可重试 | 4.3 真实浏览器 QA（建议创建 402 与模拟轮询终态 failed/insufficient_credits 均在建议更新区独立提示并显示「重试分析建议」，主抽取结果保留；终态为模拟 route）；错误映射见 `frontend/src/app/workspace/ai-errors.test.ts`「建议任务 404 与 SUGGESTION_TASK_NOT_FOUND 中断文案不变」「建议任务 402 固定提示」 |
| 界面建议分析状态与陈旧结果防护 | 积分不足提示保留状态 | 4.3 真实浏览器 QA（建议创建 402 真实后端与轮询终态 insufficient_credits 模拟 route 均显示统一固定提示并保留主结果与重试入口）；错误映射见 `frontend/src/app/workspace/ai-errors.test.ts`「402 INSUFFICIENT_CREDITS 显示统一积分不足提示」「建议任务 insufficient_credits 原因映射固定提示」 |
| 界面建议分析状态与陈旧结果防护 | 重新抽取丢弃旧任务结果 | 4.3 未覆盖（未在浏览器验证旧任务迟到结果丢弃；3.2 实现） |
| 界面建议分析状态与陈旧结果防护 | 保存后迟到建议被忽略 | 4.3 未覆盖（未在浏览器验证保存后迟到建议被忽略；3.2 实现） |

### 8. resume-selection（2 需求 / 10 场景）

| 需求 | 场景 | 测试或证据 |
|---|---|---|
| LLM 失败的处理 | 没有配置 Key | `test_resume_selection.py::test_route_without_api_key_is_503`、`test_call_llm_without_key_is_503` |
| LLM 失败的处理 | 本地模型免密钥可调用 | `test_resume_selection.py::test_route_local_provider_without_key_is_not_503`、`test_call_llm_local_provider_without_key_succeeds` |
| LLM 失败的处理 | 调用失败 | `test_resume_selection.py::test_service_layer2_failure_raises_without_partial_result`、`test_route_llm_failure_is_502_with_category_only`、`test_call_llm_upstream_error_hides_the_original_text` |
| LLM 失败的处理 | 超时 | `test_resume_selection.py::test_call_llm_timeout`、`test_call_llm_invalid_output_and_timeout_mapping_unchanged`、`test_llm_call_sites.py::test_resume_selection_timeout_is_recorded_as_timeout` |
| LLM 失败的处理 | 不泄露上游错误 | `test_resume_selection.py::test_call_llm_upstream_error_hides_the_original_text`、`test_route_llm_failure_is_502_with_category_only`、`test_llm_gateway.py::test_failure_text_hides_upstream_wording` |
| LLM 失败的处理 | 结构不合规 | `test_resume_selection.py::test_call_llm_invalid_output`、`test_call_llm_invalid_output_and_timeout_mapping_unchanged` |
| LLM 失败的处理 | 单个坏项 | `test_resume_selection.py::test_layer1_malformed_item_is_dropped_with_warning`、`test_layer2_malformed_point_is_dropped`、`test_layer2_malformed_group_is_dropped` |
| LLM 失败的处理 | 余额不足返回 402 | `test_llm_call_sites.py::test_call_llm_forwards_user_id_and_reraises_insufficient_credits`（调用层原样透传 402）、`test_credits_billing.py::test_balance_below_one_returns_402_without_calling_upstream`（网关余额 0 前置拒绝上游）、`test_resume_selection.py::test_route_midway_insufficient_credits_is_402_without_partial_result`（路由 402 且不返回部分结果）；**注**：路由层初始余额 <1 的独立用例未单列，由网关准入 + 调用层透传 + 路由中途 402 三段组合覆盖 |
| LLM 失败的处理 | 多次内部调用中途余额不足 | `test_resume_selection.py::test_route_midway_insufficient_credits_is_402_without_partial_result`（余额 2 两次成功扣至 0 后第三次 402、上游仅 2 次、不退款、不返回部分结果） |
| 选择只读 | 调用不改业务数据 | `test_resume_selection.py::test_route_is_read_only_on_success_and_on_failure` |

### 9. user-auth（2 需求 / 11 场景）

| 需求 | 场景 | 测试或证据 |
|---|---|---|
| 账号注册 | 注册成功并获得会话 | `test_auth_api.py::test_register_returns_session_and_stores_account`、`test_login_after_register_with_case_variant` |
| 账号注册 | 大小写折叠的重名被拒绝 | `test_auth_api.py::test_register_duplicate_case_folded_conflict` |
| 账号注册 | 停用账号仍占用用户名 | `test_auth_api.py::test_register_same_username_while_disabled_is_409` |
| 账号注册 | 删除后用户名释放 | `test_account_governance.py::test_admin_delete_api_cleans_business_rows_frees_username_and_rejects_old_jwt` |
| 账号注册 | 用户名或密码不合法 | `test_auth_api.py::test_register_invalid_credentials_rejected_with_422`、`test_accounts.py::test_invalid_username_rejected_with_422`、`test_invalid_password_rejected_with_422`、`test_password_boundary_72_bytes_ok_and_75_bytes_rejected` |
| 账号注册 | 注册不自动发放积分 | `test_auth_api.py::test_register_does_not_open_wallet_until_first_credit_use` |
| 预置演示账号 | 启用时演示账号可登录并看到展示数据 | `test_demo_account.py::test_enabled_creates_loginable_demo`（预置档案/点库/简历并通过演示会话读取验证展示数据；无钱包/流水） |
| 预置演示账号 | 未启用时无法登录 | `test_demo_account.py::test_disabled_creates_no_account`、`test_demo_login_requires_runtime_switch`、`test_auth_api.py::test_login_disabled_demo_account_is_rejected` |
| 预置演示账号 | 启用但密码空白 | `test_demo_account.py::test_blank_password_warns_and_creates_nothing` |
| 预置演示账号 | 启动不自动解封人工停用的演示账号 | `test_demo_account.py::test_restart_keeps_manual_disabled_demo_and_blocks_login`、`test_rerun_preserves_manual_disabled_status_and_details` |
| 预置演示账号 | 演示账号不开钱包且免扣 | `test_demo_account.py::test_enabled_creates_loginable_demo`、`test_credits_api.py::test_session_balance_demo_returns_exempt_without_wallet`、`test_credits_billing.py::test_demo_account_success_is_exempt_and_never_creates_wallet` |

### 10. workspace-ai（4 需求 / 21 场景）

| 需求 | 场景 | 测试或证据 |
|---|---|---|
| 工作区积分余额展示与刷新 | 普通账号显示积分数量 | 4.3 真实浏览器 QA（初始加载占位「读取积分…」后 100 积分，成功调用扣 2 变 98 积分；真实成功调用使余额 1→-1 显示 `-1 积分`） |
| 工作区积分余额展示与刷新 | 演示账号显示免扣标识 | 4.3 真实浏览器 QA（演示账号工作区仅显示「免扣」徽标、无数字积分）；数据接口见 `test_credits_api.py::test_session_balance_demo_returns_exempt_without_wallet` |
| 工作区积分余额展示与刷新 | 已登录工作区的余额在调用后刷新 | 4.3 真实浏览器 QA（单条经历整理成功后自动刷新 100→98；建议任务创建 402 前成功抽取扣 2 后自动刷新为 `-1 积分`） |
| 工作区积分余额展示与刷新 | 手动刷新与聚焦刷新 | 4.3 真实浏览器 QA（关闭「工作区功能」弹窗后点击「刷新积分」由 60 更新，派发 window `focus` 后由 40 更新） |
| 工作区积分余额展示与刷新 | 读取失败保留旧值并可重试 | 4.3 真实浏览器 QA（模拟 `GET /api/credits/balance` 500 一次：保留旧值 40、显示「积分读取失败」与「重试」，重试后更新为 30 并清除错误） |
| 工作区积分余额展示与刷新 | 窄屏不横向溢出 | 4.3 真实浏览器 QA（390x844 演示工作区 `documentElement.scrollWidth/clientWidth/body.scrollWidth` 均为 390；普通账号工作区 390px 未单独执行） |
| 导入抽取接口契约 | JSON 请求返回项目与多条点草稿 | `test_experience_structure.py::TestStructureRoute::test_json_request_returns_project_and_points_without_writing_old_experience`、`test_route_charges_the_session_user` |
| 导入抽取接口契约 | 静态路由唯一命中 | `test_experience_structure.py::TestStructureRoute::test_json_request_returns_project_and_points_without_writing_old_experience`、`test_no_admin_token_returns_401` |
| 导入抽取接口契约 | 请求校验失败不调用模型 | `test_experience_structure.py::TestStructureRoute::test_invalid_body_returns_422_without_calling_llm`、`test_malformed_json_returns_422_without_calling_llm`、`TestStructureModels::test_request_strips_raw_input`、`test_request_rejects_blank_raw_input`、`test_request_length_limit_is_inclusive`、`test_request_rejects_extra_fields` |
| 导入抽取接口契约 | 输出清洗 | `test_experience_structure.py::TestCleanExperienceDraft::test_cleans_project_and_points`、`test_keeps_valid_project_type_and_up_to_ten_points`、`test_bad_project_is_invalid_output`、`test_no_valid_points_is_invalid_output`、`TestStructureRoute::test_empty_after_cleaning_returns_502_invalid_output` |
| 导入抽取接口契约 | 抽取接口错误分类与不泄露 | `test_experience_structure.py::TestStructureRoute::test_without_api_key_returns_503`、`test_upstream_error_returns_502_and_hides_secret_and_text`、`test_timeout_returns_502_timeout`、`test_invalid_llm_json_returns_502_invalid_output_without_echo`、`test_gateway_upstream_causes_are_502_upstream_error`、`test_local_provider_without_key_is_not_503` |
| 导入抽取接口契约 | 经历整理余额不足返回 402 | `test_experience_structure.py::TestStructureRoute::test_insufficient_credits_returns_402_without_upstream` |
| AI 错误提示不泄露输入与上游 | 本地校验先拦截 | 4.3 部分覆盖（缺口未选目标项目内联「请选择目标项目」且不调用接口；JD/经历/导入输入上限与空输入校验未在本次浏览器路径逐项触发）；输入上限纯函数见 `frontend/src/app/workspace/ai-composer.test.ts`、`gap-prefill.test.ts` |
| AI 错误提示不泄露输入与上游 | LLM 失败固定提示 | 4.3 未覆盖（本次浏览器只触发 402；422/503/502 固定提示由 `frontend/src/app/workspace/ai-errors.test.ts`「既有 AI 422/503/502 固定提示不变」覆盖，DOM 未泄露未单独验证） |
| AI 错误提示不泄露输入与上游 | 业务错误可读展示 | 4.3 未覆盖（浏览器仅覆盖 402 与缺口本地校验，未触发选点/缺口其他业务错误） |
| AI 错误提示不泄露输入与上游 | 积分不足统一提示且保留状态 | 4.3 真实浏览器 QA（JD 选点保留载入 JD 原文与匹配按钮、缺口保留当前需求与已选项目、单条经历保留已载入原文提示、完整导入保留快照卡与原文提示及「重新抽取」、建议任务创建与终态保留主结果并显示「重试分析建议」；均显示固定提示且不跳登录/不弹管理令牌）；错误映射见 `frontend/src/app/workspace/ai-errors.test.ts`「402 INSUFFICIENT_CREDITS 显示统一积分不足提示」 |
| 缺口追问补点 | 空 JD 不发送空字符串 | 4.3 未覆盖（未抓包空 JD 请求体）；后端空 JD 见 `test_gap_fill.py::test_route_jd_text_null_is_fine`、`test_model_jd_text_absent_or_null_is_fine_but_blank_is_not` |
| 缺口追问补点 | need_more 展示追问与警告且不写库 | 4.3 未覆盖（未执行追问 need_more 界面流程）；后端见 `test_gap_fill.py::test_route_answer_not_enough_returns_the_follow_up_and_writes_nothing` |
| 缺口追问补点 | 多轮回答带回历史 | 4.3 未覆盖（未执行多轮回答界面流程）；后端历史见 `test_gap_fill.py::test_route_answer_history_answers_count_for_numbers_and_reach_the_prompt`、`test_model_history_limits`、`test_model_history_items_are_stripped` |
| 缺口追问补点 | proposed 展示新点并刷新点库 | 4.3 未覆盖（未执行 proposed 新点界面流程）；后端见 `test_gap_fill.py::test_route_answer_enough_stores_suggested_points` |
| 缺口追问补点 | 本地校验与失败保留状态 | 4.3 真实浏览器 QA（缺口未选目标项目时内联「请选择目标项目」且不请求；余额 0 真实 402 显示固定提示并保留当前需求与已选项目；未覆盖「开始新追问」与其他业务失败）；错误映射见 `frontend/src/app/workspace/ai-errors.test.ts` |

## 任务 4.2 真实 PostgreSQL 18 v2→v3 单 worker API QA

执行环境：本地 PostgreSQL 18.6 临时实例 `127.0.0.1:55600`，独立 QA 库 `fluxcv_qa_d`（脚本每轮先 drop/create 重建）；单 worker 后端 `uvicorn app.main:app --host 127.0.0.1 --port 8772 --workers 1`；本地 OpenAI 兼容 mock 上游 `127.0.0.1:8771/v1`（成功时按请求返回 `choices[0].message.content` 与 `usage.prompt_tokens=1000/completion_tokens=500/total_tokens=1500`，失败模式返回 401 `invalid_api_key` 且错误文本含 `sk-qa-mock-secret-...` 用于验证脱敏）；`FLUXCV_ENV_FILE` 指向空临时 env 文件，`FLUXCV_PROVIDER=custom`，`DATA_DIR` 为临时目录，`FLUXCV_ADMIN_TOKEN`/`FLUXCV_JWT_SECRET`/演示账号开关与密码通过环境变量注入。

脚本与证据：
- 脚本：`C:\Users\ThinkPad\AppData\Local\Temp\opencode\credits_pg_api_qa.py`
- 完整输出日志：`C:\Users\ThinkPad\AppData\Local\Temp\opencode\credits_pg_api_qa.log`（110 条 `OK`，末尾 `ALL 110 CHECKS PASSED`，退出码 0）
- 断言名清单：`C:\Users\ThinkPad\AppData\Local\Temp\opencode\credits_pg_api_qa_checks.txt`（`s68-credit-qa/qa_output.txt` 拷贝，111 行）
- 服务日志：`s68-credit-qa/server-run1.log`、`s68-credit-qa/server-run2.log`（脚本断言不含密钥/提示词/回答标记）
- QA 库只读复查输出：`C:\Users\ThinkPad\AppData\Local\Temp\opencode\credits_pg_api_qa_dbquery.txt`

关键断言（均来自本次真实运行）：
1. v2 夹具与 v2→v3 迁移：v2 库 `schema_migrations` 最大版本 2，写入 3 个存量账号（`Legacy_Normal` 正常、`Legacy_Disabled` 停用且带 `disabled_at`/`disabled_reason`、`demo` 演示）、2 条治理事件、档案/点库/备份/简历快照/1 条 `llm_usage_events`（`resume_selection`/`legacy-model`/15 tokens），无积分两表；启动后日志含 `Database schema ready at version 3`；`schema_migrations` 为 `[(1,'create_storage_tables'),(2,'account_governance'),(3,'credits_billing')]`；`public` schema 恰为 11 张表（`account_events, accounts, chat_sessions, credit_transactions, credit_wallets, llm_usage_events, point_libraries, point_library_backups, resume_snapshots, schema_migrations, user_profiles`）；存量账号密码哈希/版本/活跃会话/状态/停用详情/演示标记原样保留，业务行、用量行与事件保留，迁移后积分两表 0 行。
2. 认证与首次余额：存量正常账号升级后可登录（200）；注册返回 201 且无钱包；`GET /api/credits/balance` 无令牌 401 `UNAUTHORIZED`、仅管理令牌 401；存量正常账号首次余额 `{"balance":100,"exempt":false}` 并恰好写 1 条 `action=signup, delta=100, balance_after=100`（其余字段为空），重复读取不再新增 `signup`；新注册账号首次余额同为 100 + 单条 `signup`；停用账号登录仍 401 `INVALID_CREDENTIALS`。
3. 演示账号：登录 200；余额 `{"balance":null,"exempt":true}` 且无钱包/无流水；调整返回 409 `DEMO_ACCOUNT_PROTECTED` 且不建钱包；演示账号调用 `POST /api/experience/structure` 成功返回草稿、mock 调用 1 次并写 `experience_structuring` 成功用量行，但无钱包/积分流水，余额仍 `exempt=true`。
4. 运维面门禁与列表/流水：三个运维接口无令牌、错令牌、业务会话令牌均 401（无令牌 401 `UNAUTHORIZED`）；`GET /api/admin/credits` 返回 `{accounts,total}`、`total` 与账号表一致、字段严格白名单 `{user_id,username,status,is_demo,exempt,balance,created_at}`（无 `password_hash`/`password_version`/`active_sessions`/`$2b$`/管理令牌），演示账号 `balance=null/exempt=true/is_demo=true`，新注册未开钱包账号由列表幂等开立 100 + 单条 `signup`；`GET /api/admin/credit-transactions` 返回 `{transactions,count}`、字段严格白名单 11 字段、按时间/id 倒序、`user_id` 过滤、`limit=2` 返回最新两条；`limit=0/201/-1/abc` 422，非法 `user_id` 422 `VALIDATION_ERROR`；默认全局列表按 `created_at DESC, id DESC` 且 `count<=50`；响应不含原始输入/回答/简历文本/管理令牌。
5. 普通账号 AI 成功扣费（1,500 tokens → 2 分）与流水关联：`POST /api/experience/structure` 200、余额 100→98、最新流水 `action=usage, delta=-2, balance_after=98, purpose=experience_structuring, model=qa-model, total_tokens=1500, usage_event_id=对应用量行 id`；`POST /api/gap-fill/{uid}/questions` 200、余额 96、`purpose=gap_fill`；`POST /api/import/{uid}/extract-experience` 200、余额 94、`purpose=resume_import`；`POST /api/resume-selection/{uid}` 内部两次 LLM 调用各扣 2 分（余额 92→90）、两条流水与两个 `resume_selection` 成功用量行一一关联；每次调用 mock 计数各增 1/2。
6. 上游失败免扣：mock 返回 401 后 `POST /api/experience/structure` 返回 502 `LLM_FAILED`、`details.reason=upstream_error`，mock 调用 1 次，钱包余额与流水条数不变，写一条 `outcome=upstream_error, outcome_reason=auth_failed` 用量行；响应与日志不含 `sk-qa-mock-secret` 与原始输入标记。
7. 余额 0 / 调增恢复 / 负值：运维调整 `-90` 到余额 0（写 `admin_adjust` 流水）；AI 调用与建议任务创建均返回 402 `INSUFFICIENT_CREDITS`、`details={"balance":0,"required":1}`，mock 调用计数不变、无用量/积分流水、建议任务无 `task_id`；调整 `+50` 后 AI 成功扣 2 至 48；第二段 `FLUXCV_SIGNUP_CREDITS=0` 启动中，注册后首次余额 `{"balance":0,"exempt":false}` 且钱包 0 无流水、重复读取仍 0 无流水、AI 调用 402 且 mock 0 调用；调整 `+1` 写 `admin_adjust`，准入通过后成功调用扣 2 使余额 -1，余额接口显示 `{"balance":-1,"exempt":false}`，下一次调用 402 且 `details.balance=-1`、mock 0 调用；已有钱包跨配置 0 重启保持原余额（`qa_bill_user` 保持 40）。
8. 后台建议任务：先为普通账号写入种子项目与 `actor=ai` 的 `suggested` 点；成功路径创建 202 `pending`，轮询到 `succeeded`，返回建议更新且仅在下发任务的业务响应内出现新建议文案（`QA-RESUME-TEXT-SECRET-789` 未出现），mock 调用 1 次，写 `resume_import_suggestions` 成功用量行，钱包 48→46，`usage` 流水 `delta=-2, balance_after=46, usage_event_id` 关联；上游失败路径创建 202 后终态 `failed/upstream_error`，mock 1 次、余额 46 不变、无积分流水、写失败用量行。
9. 建议任务执行期 `insufficient_credits`（确定性夹具，如实说明）：正常 HTTP/单 worker 下 `SuggestionTaskManager.create` 同步完成准入并立即启动后台任务，网关第二次准入前无 await/yield，无法用并发 HTTP 请求稳定在窗口内切换余额。脚本在专属账号 `qa_failed_task` 上安装临时 PostgreSQL `AFTER INSERT ON credit_transactions` 触发器（仅该账号 `action='signup'` 时把 `credit_wallets.balance` 置 0，模拟并发余额变化），`create` 因 `INSERT ... RETURNING` 仍看到 100 而返回 202，后台任务网关准入读到 0 抛 `InsufficientCredits`，轮询终态为 `{"status":"failed","reason":"insufficient_credits"}`，mock 调用计数未增加，钱包 0 且仅有 `signup` 流水；随后 `DROP TRIGGER/FUNCTION`，并通过 `POST /api/admin/accounts/delete` 删除该夹具账号断言钱包/流水清理、删除事件保留。此触发器不是产品代码路径，仅作为确定性模拟并发扣减的 QA 夹具；最终库复查确认自定义触发器清空。
10. 运维调整校验：`-6` 成功（`reason` 去首尾空白为 `QA negative`，余额 46→40）；10 类非法输入（`delta=0`、`1.5`、`True`、`"5"`、`1000001`、空白原因、201 字原因、多余字段、非法 `user_id`、调减致负 `-100`）全部 422 且余额/流水不变（调减致负返回 `details.field=delta`）；不存在账号 404 `ACCOUNT_NOT_FOUND`；空请求体 422。
11. 旧档案删除与治理删除：旧 `DELETE /api/profile/{uid}` 返回 `{"success":true,"user_id":...}`，档案与点库被删、账号仍在、钱包 100 且仅 `signup` 流水不变；带钱包 98（`signup`+`usage`）的账号经停用/解封/`POST /api/admin/accounts/delete` 后，账号/档案/点库/钱包/积分流水全部清空，`account_events` 保留 `delete/enable/disable` 及原因，删除后按 `user_id` 查流水为空。
12. 终态与敏感信息复查：脚本断言所有钱包都属于现存非演示账号（无演示/孤儿钱包）、无演示或不存在账号的积分流水、所有 `usage` 流水都有 `usage_event_id` 且关联用量行 `purpose/model/total_tokens` 一致、`outcome='ok'`、`delta == -max(1, ceil(total_tokens/1000))`、无孤立关联；每个账号流水 `balance_after` 链与钱包余额一致（无部分状态）；存量 v2 账号/业务/事件/用量行仍保留；所有捕获 HTTP 响应与流水 `reason` 不含密钥/密码哈希前缀/原始输入/回答/简历文本/管理令牌标记。QA 库只读复查：11 表、版本 `[(1,'create_storage_tables'),(2,'account_governance'),(3,'credits_billing')]`、行数 `{"account_events":7,"accounts":7,"chat_sessions":0,"credit_transactions":17,"credit_wallets":6,"llm_usage_events":13,"point_libraries":3,"point_library_backups":1,"resume_snapshots":1,"schema_migrations":3,"user_profiles":3}`、`custom_triggers []`、6 个钱包均属非演示账号（`qa_bill_user=40, qa_lazy_wallet=100, qa_profile_user=100, qa_zero_user=-1, Legacy_Disabled=100, Legacy_Normal=100`）、`demo_wallet_rows=0`、`orphan_wallet_rows=0`、`bad_usage_links=0`、`sensitive_markers_in_db []`。
13. 未覆盖/如实标注：本 QA 使用本地 mock 上游而非真实外部模型服务；`point_tagging` 与 `connection_test` 不纳入本次计费范围未作为 HTTP 扣费项；`GET /api/admin/credits` 对停用普通账号也按「普通账号首次需要开钱包」开立了 100 分钱包（与设计一致，脚本断言所有钱包非演示且存在）；`FLUXCV_SIGNUP_CREDITS` 非法值启动拒绝由任务 1.2 单测覆盖，本次 HTTP QA 只覆盖默认 100 与 0 两个合法配置。

## 任务 4.3 真实浏览器 QA（工作区与管理页）

执行环境与方式：
- 提交：`818cb9f`（任务 4.3 执行期间未修改业务文件，工作区干净）。QA 前用 `NEXT_PUBLIC_API_URL=http://127.0.0.1:8770` 重新构建 `frontend/dist` 并确认 JS 含该地址；QA 全部通过后取消该环境变量按正常方式重跑 `cd frontend && npm run build`，静态导出仍为 7 条路由（`/`、`/_not-found`、`/admin/accounts`、`/login`、`/register`、`/resumes`、`/workspace`）。
- 浏览器：Playwright 驱动的真实 headless Chromium `C:\Users\ThinkPad\AppData\Local\ms-playwright\chromium-1260\chrome-win64\chrome.exe`（不是 jsdom，也不是 DOM 模拟器）。
- 服务：单 worker 后端 `uvicorn app.main:app --host 127.0.0.1 --port 8770 --workers 1`；Python 静态服务 `127.0.0.1:3101` 提供 `frontend/dist` 静态导出；本地 OpenAI 兼容 mock 上游 `127.0.0.1:8771/v1`（成功响应带 `usage.prompt_tokens=1000, completion_tokens=500, total_tokens=1500`，即每次成功调用扣 2 分；失败模式返回 401 且错误文本含 `sk-qa-mock-secret-abcdef123456` 用于脱敏断言）；独立 QA 库 `fluxcv_qa_browser_d`（本地 PostgreSQL 18.6 临时实例 `127.0.0.1:55600`，脚本每轮先 drop/create 重建）。
- 后端环境：`FLUXCV_ENV_FILE` 指向空临时 env 文件；`FLUXCV_PROVIDER=custom`、`FLUXCV_BASE_URL=http://127.0.0.1:8771/v1`、`FLUXCV_SIGNUP_CREDITS=100`、`FLUXCV_DEMO_ACCOUNT_ENABLED=true`、`FLUXCV_SEED_DEMO_DATA=false`、`CORS_ORIGINS` 指向静态页地址；管理令牌、JWT 密钥与演示密码仅经进程环境变量注入，不写入仓库。
- 测试数据：普通账号 `browser_qa_credit_user`（首次余额 100）、删除候选账号 `browser_qa_del_user`、演示账号 `demo`（`user_demo_showcase`）；通过真实 API 为普通账号写入 `default_scenario=campus_recruit` 档案、项目 `QA Campus Project`、已确认点 `Built Python data pipeline` 与 AI 来源 `suggested` 点 `AI suggested point for browser QA`。工作区与部分管理页用例通过 `localStorage` 注入业务会话/管理令牌，其余均走真实 HTTP。
- 脚本、输出与截图：脚本 `C:\Users\ThinkPad\AppData\Local\Temp\opencode\credits_browser_qa.py`；完整输出 `C:\Users\ThinkPad\AppData\Local\Temp\opencode\s68-credit-browser\qa_output.txt`（289 行，111 条 `OK`，摘要行后 `ALL BROWSER QA CHECKS PASSED: 115`，退出码 0）；服务日志 `s68-credit-browser\server1.log`、`s68-credit-browser\server2-no-admin.log`；截图目录 `s68-credit-browser\shots\`（11 张，仅作辅助材料，不提交）。

路径清单与逐项结果：

1. `/workspace?tab=ai` 普通账号余额显示与刷新
   - 操作：注入业务会话打开页面；首屏观察余额加载占位、加载完成；进入导入面板切「单条经历导入」，输入单条原文点「抽取草稿」成功预览后「放弃预览」；点「收起」关闭「工作区功能」Dialog，点「刷新积分」；把后端余额调为 60 后刷新；调为 40 后派发 `window` `focus`；Playwright 拦截一次 `GET /api/credits/balance` 返回 500（模拟）观察保留旧值与错误；解除拦截后余额调 30 点「重试」；重开 Dialog，把余额调 1 后再次单条抽取成功。
   - 观察与网络：首屏先显示 `读取积分…`（用 fetch wrapper 延迟首次余额响应 1800ms 以稳定观察占位）后显示 `100 积分`；单条抽取成功 mock 上游调用计数恰 +1，余额自动刷新为 `98 积分`；放弃预览显示「已放弃预览，未写入点库。」且不清余额；手动刷新读到 60、focus 读到 40；模拟 500 保留旧值 `40 积分`，出现 `role=alert`「积分读取失败」与「重试」，重试后恢复 `30 积分` 并清除错误；真实成功调用扣 2 使余额 1→-1，界面显示 `-1 积分`。
   - 结论：通过。其中首屏延迟与 500 失败响应为注入模拟，其余扣费与刷新均为真实后端+真实数据库。
   - 截图：`01-workspace-balance.png`。

2. `/workspace?tab=ai` 五个计费入口与建议任务的 402 / `insufficient_credits`
   - 操作与观察（余额置 0，逐项触发真实 402）：
     - JD 选点：输入 JD 点「解析 JD」自动发 `POST /api/resume-selection/{uid}`。面板内 `role=alert` 显示统一固定提示「积分不足，请联系管理员调整后再试」；mock 上游调用计数未增加；保留「JD 已载入 N 字」「JD 匹配选点」与「匹配选点」按钮、可展开查看完整 JD 原文，未渲染「JD 诊断概览」。
     - 缺口补点：输入需求点「补充项目细节」，未选目标项目点「获取追问」先内联「请选择目标项目」且不请求；选择 `QA Campus Project` 后点「获取追问」返回 402，显示固定提示，mock 调用未增加，保留当前需求与已选项目。
     - 单条经历整理：输入单条原文点「导入简历」→「抽取草稿」返回 402，显示固定提示，mock 调用未增加，保留「已载入经历原文 N/10000 字」提示且不产生预览。
     - 完整导入抽取：切「完整简历导入」，输入原文并选场景「社招」点「保存原文并抽取经历」；快照保存成功（200）后自动抽取返回 402，显示「抽取失败：积分不足，请联系管理员调整后再试（原文快照已保存）」；mock 调用未增加；保留「原文已保存为草稿快照」、原文提示、`打开简历编辑器` 与「重新抽取」按钮。
     - 建议任务创建 402：在完整导入余额置 1 后点「重新抽取」，成功抽取（`projects: []`）扣 2 使余额变为 `-1 积分` 并自动刷新，随后创建建议任务 `POST /api/import/{uid}/suggestion-tasks` 返回 402；期间用 fetch wrapper 延迟该 POST 1500ms 观察到「正在分析现有点更新建议…」的 `role=status` 加载态；随后建议区 `role=alert` 显示固定提示，保留主抽取结果「未识别到经历类段落」与「重试分析建议」，余额保持 `-1 积分`。
     - 建议任务终态 `insufficient_credits`（模拟轮询）：余额置 9（界面仍显示旧的 -1），Playwright `page.route` 拦截 `GET /api/import/{uid}/suggestion-tasks/*` 返回 200 `{"task_id":"qa-suggestion-task","status":"failed","reason":"insufficient_credits"}`（带 CORS 头），并用 fetch wrapper 延迟该 GET 1500ms 观察加载态后点「重试分析建议」；建议区显示同一固定提示并保留主抽取结果与重试入口；终态 failed 触发余额重新读取，界面从旧值 `-1 积分` 更新为 `9 积分`。
   - 网络与控制台：以上真实 402 路径网络记录为 `POST /api/resume-selection/...`、`POST /api/gap-fill/.../questions`、`POST /api/experience/structure`、`POST /api/import/.../extract-experience`、`POST /api/import/.../suggestion-tasks` 各返回 402；每条路径后断言 URL 仍在 `/workspace?...`、无「请输入管理令牌」提示、`localStorage` 业务会话 token 未变化。未捕获未预期的控制台错误或 pageerror。
   - 结论：通过。建议任务终态轮询为 route 模拟；其余 402 均为后端真实返回（上游未被调用）。
   - 截图：`02-jd-402.png`、`03-import-402.png`、`04-suggestion-failed.png`。

3. `/workspace?tab=ai` 演示账号与 390px 窄屏
   - 操作：390×844 视口注入演示账号 `demo` 业务会话打开工作区。
   - 观察：余额区只显示「免扣」徽标，无数字积分；`documentElement.scrollWidth/clientWidth/body.scrollWidth` 均为 390，无横向溢出；AI 输入区可见。
   - 结论：通过。截图 `05-demo-workspace-390.png`。

4. `/admin/accounts` 管理令牌门禁、列表与演示账号保护
   - 操作：1280×900 直接打开 `/admin/accounts`；无令牌观察；输入错误令牌；输入正确令牌加载；检查普通/演示行与行操作；断言页面未写入业务会话。
   - 观察与网络：无令牌出现「请输入管理令牌」Dialog 且停留 `/admin/accounts`；错误令牌触发三个运维 GET 均 401 并重新显示令牌弹窗；正确令牌后账号列表加载，普通账号行显示 `N 积分`（`browser_qa_credit_user` 显示 9 积分），演示行显示「演示账号」「免扣」且无数字；演示行不渲染「调整积分」按钮，显示「演示账号免扣，不可调整积分；演示账号不可删除」，删除按钮禁用且 `title="演示账号不可删除"`；全程 `localStorage` 无 `fluxcv_session`（管理页不写业务会话/令牌到业务键）。
   - 结论：通过。截图 `06-admin-loaded.png`。

5. `/admin/accounts` 调整积分校验、提交中禁用、成功刷新、422 与 409
   - 操作：打开普通账号「调整积分」Dialog 检查标题/说明/当前积分/提示；依次提交空值、`abc`、`9007199254740992`、`0`、`1000001`、空白原因、`"   "`、201 字原因；输入 `-100` 与原因提交触发真实 422；Playwright `admin.route` 拦截 POST `/api/admin/credits/adjust` 返回一次 409 `{"code":"DEMO_ACCOUNT_PROTECTED",...}`（模拟）后提交 `10`；解除拦截，用 fetch wrapper 延迟 POST 1500ms 后提交 `+50` 成功。
   - 观察与网络：Dialog 精确显示「为 browser_qa_credit_user 人工调整积分，正数增加、负数扣减，调整会写入积分流水。」「当前积分：9 积分」「可填 -1000000 至 1000000，调减后余额不能为负。」「去除首尾空白后不超过 200 字。」；客户端依次提示「积分变动必须是整数（如 50 或 -30）」「积分变动不能为 0」「积分变动绝对值不能超过 1000000」「请填写调整原因」「调整原因不能超过 200 字」并保留输入；真实 422 内联显示含 `reduction must not make the balance negative` 且保留 `-100` 与原因；模拟 409 内联显示「演示账号不可调整积分」且保留 `10` 与原因；提交中「确认调整」变为禁用的「提交中…」，取消与两个输入禁用，行内按钮显示禁用的「调整中…」；成功后 Dialog 关闭，出现 `role=status`「已调整 browser_qa_credit_user 积分，当前余额 59」，行与 `GET /api/credits/balance` 均刷新为 59。
   - 结论：通过。409、错误提示与延迟为模拟，422 与成功调整为真实后端。
   - 截图：`07-admin-adjusted.png`。

6. `/admin/accounts` 积分流水加载、数据、错误重试与演示空态
   - 操作：fetch wrapper 延迟流水 GET 1500ms 后打开普通账号「流水」；检查描述、条目数量与三类动作；关闭后用 Playwright `admin.route` 拦截一次流水 GET 返回 500 再打开并点「重试」；关闭后打开演示账号「流水」。
   - 观察与网络：加载中显示 `role=status`「正在加载积分流水…」；描述为「browser_qa_credit_user（user_id：…）最近 100 条积分流水。」；加载出 12 条 `ul.space-y-2 > li`，同时含「初始发放」`+100`、「调用扣费」`-2`、「人工调整」`+50` 与带符号 delta；调用扣费卡展示 `变动后余额：`、`原因：`、`用途：resume_import`、`模型：qa-model`、`总 token 数：1500`、`关联用量事件 id：`、`流水 id：` 与 `<time>`；人工调整卡展示 `+50`、`变动后余额：59`、原因「浏览器 QA 调整」；每张卡均有 `<time>`；模拟 500 显示 `div[role=alert]`「加载失败：模拟流水失败」+「重试」，列表清空；重试后列表恢复、alert 消失；演示账号显示真实空态「暂无积分流水记录。」且无条目，描述含其真实 `user_id`。
   - 结论：通过。500 与延迟为模拟，流水数据与演示空态为真实后端查询。
   - 截图：`08-admin-transactions.png`。

7. `/admin/accounts` 既有治理动作（停用、重复停用、解封、撤销、重复撤销、删除）
   - 操作：停用 `browser_qa_credit_user` 填原因「浏览器 QA 停用」确认；检查行、治理事件与被停用账号登录；再次停用观察无变化提示；解封后重新登录；「撤销全部会话」检查旧 JWT；再次撤销观察无变化提示；删除 `browser_qa_del_user` 先取消确认再确认删除。
   - 观察与网络：停用后行显示「停用」、原因与「活跃会话：0」，停用事件出现在治理事件列表，旧 JWT 请求返回 401，登录返回 401 `INVALID_CREDENTIALS`；重复停用显示固定无变化提示；解封后行清除停用原因，重新登录返回 200；撤销后旧会话 JWT 立即 401，重复撤销显示固定无变化提示；删除取消保留账号；确认对话框说明不可恢复、清理档案/点库备份/简历快照并保留治理事件、用户名释放；确认后行移除、账号计数 3→2、治理列表保留 `删除` 事件。
   - 结论：通过。截图 `09-admin-after-actions.png`。

8. `/admin/accounts` 令牌 401/503 与同标签/跨标签清理
   - 操作：同标签打开调整 Dialog 并填入输入后，通过 DOM click 触发「清除管理令牌」（该按钮位于 Dialog 遮罩之后，普通点击不可达，故用 `element.click()` 复现令牌在弹窗打开期间被清除）；再次保存令牌重载；第二个标签页同时打开后，在一个标签清除令牌再保存令牌；随后启动无 `FLUXCV_ADMIN_TOKEN` 的第二个后端（同库，`server2-no-admin.log`）并在新页面加载 `/admin/accounts`。
   - 观察：同标签清除后出现 401 令牌弹窗与「加载失败：…」，已打开的调整 Dialog 与输入被清空，账号/事件行隐藏；保存令牌后数据重新加载。跨标签清除后两个标签都出现令牌弹窗、已打开 Dialog 关闭、旧行隐藏；跨标签保存后两个标签都重新加载数据。503 场景显示 `role=alert`「服务端未设置 FLUXCV_ADMIN_TOKEN，请在服务端 .env 中配置后重启」配置横幅，不显示令牌输入弹窗。
   - 结论：通过。503 为真实无令牌后端进程；401 为真实后端响应；令牌清除/保存为真实 `localStorage` 事件。
   - 截图：`11-admin-503.png`。

9. 窄屏管理页与日志/响应脱敏
   - 操作：390×844 视口打开 `/admin/accounts` 并加载数据；扫描服务日志、捕获的 HTTP 响应。
   - 观察：`documentElement.scrollWidth/clientWidth/body.scrollWidth` 均为 390；`server1.log` 与 `server2-no-admin.log` 不含 `sk-qa-mock-secret`、管理令牌、JWT 密钥、演示密码或原始输入标记；直连 HTTP 响应断言不含上述敏感标记。
   - 结论：通过。截图 `10-admin-390px.png`。

控制台与网络总结：允许的预期失败状态为故意触发的 401（管理令牌/被停用登录/撤销后会话）、402（五个计费入口与建议任务）、409（模拟）、422（真实非法调整）、500（模拟余额/流水失败）、503（无令牌后端）；另有两个 Next 静态导出对 `/resumes/__next.resumes.__PAGE__.txt?_rsc=...` 的预取 404（`ws`/`ws-demo` 各一，属静态导出既有行为，脚本断言除这些 RSC 预取外没有其他 404），无其他未预期控制台错误或 pageerror。

未执行/未覆盖的范围（如实标注）：
- 未从首页点击入口进入 `/admin/accounts`，而是直接打开该 URL。
- 管理页主列表的加载中骨架、「积分未知」缺失数据状态未用浏览器夹具单独断言；停用/撤销提交中禁用与失败内联未单独延迟验证。
- 工作区未执行非 402 的场景：need_more 追问/多轮回答/proposed 新点与「开始新追问」、输入上限与空输入逐项校验（仅验证缺口未选项目本地校验）、503/502/422 的 DOM 固定提示与是否泄露输入、建议成功更新渲染/默认不勾选、「重新抽取」丢弃旧任务迟到结果、保存后迟到建议忽略。
- 普通账号 390px 工作区未单独执行（仅演示账号在 390px 下验证）。
- 未调用真实外部模型服务，扣费与失败路径均通过本地 mock 上游；任务 4.2 已覆盖真实 PostgreSQL 层面的上游失败/并发夹具。
- 未覆盖在线支付（首发不在范围）。
- 未执行项均未伪造浏览器结果；未纳入上述路径清单的界面交互已在场景映射中标注「4.3 未覆盖/部分覆盖」。

审查修复后复跑（`HEAD=396ed93`，含 `4224172` 删除确认文案修复）：删除确认文案补充「积分钱包与积分流水」，QA 脚本加入该文案断言后重跑真实浏览器 QA，`ALL BROWSER QA CHECKS PASSED: 115` 通过；随后默认环境 `npm run build` 重建，静态路由仍为 7 条，`frontend/dist` 无 QA 地址或密钥标记。

## 规格一致性

检查时间：2026-12-29　轮次：第 1 轮（在独立审查建议修复完成后执行）
改动范围：`b0d9793..396ed93`，共 18 个提交、61 个文件
检查方式：按规格一致性检查逐条对照 `tasks.md`、10 份规格增量（43 需求 / 219 场景）、`design.md` D1–D8 与改动范围内的代码/测试/QA 记录；只阅读与搜索，未运行测试

### 对照汇总

| 承诺来源 | 行数 | 符合 | 有问题 | 不适用 | 未核实 |
|---|---|---|---|---|---|
| 任务 | 18 | 18 | 0 | 0 | 0 |
| 需求（新增、修改） | 43 | 43 | 0 | 0 | 0 |
| 需求（删除） | 0 | — | — | 无删除需求 | — |
| 需求（改名） | 0 | — | — | 无改名需求 | — |
| 场景 | 219 | 219 | 0 | 0 | 0 |
| 设计决定 | 8 | 8 | 0 | 0 | 0 |
| 规格外行为 | — | — | 0 | — | — |

- **任务 18/18 符合**：`tasks.md` 1.1–4.4 全部完成；1.1–4.3 的“任务验证”均有通过记录（1.1 45 passed、1.2 30 passed/1.4 追加后 40 passed、1.3/1.4 95 passed、2.1 97 passed、2.2 350 passed、2.3 64 passed、2.4 60 passed、2.5 全量 1806 passed/1 skipped、3.1–3.4 lint/tsc/build、4.1 全量 1814 passed/1 skipped、4.2 真实 PG18 v2→v3 单 worker 110 项、4.3 真实 Chromium 浏览器 115 项并审查修复后复跑 115 项），4.4 的规格一致性、独立审查、敏感信息扫描、提交信息与 diff 检查在本文件记录；CP1–CP3 检查点各有恢复点提交与 `workflow-state.md` 小结。
- **需求 43 条符合（新增 11 + 修改 32）**：10 份 delta 规格均有对应实现、测试或 QA 证据，具体分布如下：
  - `account-governance`（3 需求 / 22 场景，修改）：`backend/app/services/accounts.py:61-68,486` 的 `_DELETABLE_USER_TABLES` 与 `delete_account` 在单事务内删除四张业务表及 `credit_wallets`/`credit_transactions` 并保留治理事件；`frontend/src/components/admin-accounts-view.tsx:423` 删除二次确认文案已补充积分钱包与流水（`4224172`）；演示账号禁删/禁调、回滚、事件保留见 `backend/tests/test_account_governance.py`、`test_demo_account.py`、`test_credits_service.py` 与 4.2/4.3 QA。
  - `api-access-control`（4 需求 / 22 场景，修改）：`backend/app/security.py:119-134` 的 `OPS_REQUESTS` 精确 14 条（新增 `GET /api/admin/credits`、`GET /api/admin/credit-transactions`、`POST /api/admin/credits/adjust` 三条）；`backend/app/routes/admin_credits.py` 运维面受 `require_admin_token` 保护且未配置 503、缺失/错误/仅会话 401；`backend/app/routes/credits.py:19-24` 会话余额仅用 `require_current_user` 身份、不接受客户端 `user_id` 且拒绝仅管理令牌；前端 `face="business"`/`face="admin"` 凭据隔离与 401/503 事件分流见 `frontend/src/lib/api-client.ts:90-120,205,284-299`；测试见 `test_admin_auth.py`、`test_session_gate.py`、`test_credits_api.py`，QA 覆盖 401/503。
  - `credits-billing`（11 需求 / 45 场景，新增）：迁移 DDL/索引 `backend/app/db/migrations.py:131-168`；服务 `backend/app/services/credits.py`（`get_balance:109`、`ensure_can_call:120`、`calculate_cost:137`、`record_usage_and_charge:192`、`list_credit_accounts:229`、`list_credit_transactions:260`、`adjust_user_credits:310`、`account_view:356`、`transaction_view:372`）；路由 `backend/app/routes/credits.py`、`admin_credits.py`；请求模型 `backend/app/models/credits.py`；异常 `backend/app/exceptions.py`；前端 `frontend/src/components/credits-balance.tsx`（113 行）、`credits-events.ts:6`、`ai-errors.ts:8,15,34,47`、`api-client.ts:145-155,205,284-299,310,396,407,418,546,554`、`admin-accounts-view.tsx` 调整/流水对话框；测试见 `test_credits_service.py`、`test_credits_api.py`、`test_credits_billing.py`，QA 见 4.2/4.3 与下方审查复跑。
  - `data-storage`（6 需求 / 30 场景，修改）：`migrations.py:72-170` 版本 3 纯增量 DDL、约束与索引；测试硬编码同步与升级/幂等/失败回滚/约束/隔离/启动/备份恢复见 `test_db_migrations.py`（v1→v3、v2→v3 存量保留、v3 失败整次回滚、broken v4）、`test_db_isolation.py`（10 张业务表、版本 `[1,2,3]`）、`test_database_startup.py`（启动输出 `"3 1 1"`）、`test_backup_db_scripts.py`（11 张表含 `schema_migrations`、真实 PG18 往返）与 `test_postgres_storage.py`（钱包/流水持久化）；4.2 API QA 覆盖 v2→v3 真实升级。
  - `gap-fill`（3 需求 / 14 场景，修改）：`gap_fill/service.py` 的 `ask`/`answer` 透传当前 `user_id` 并保留 `FluxCVException` 原样抛出，余额不足 402 不调用上游；测试见 `tests/test_gap_fill.py` 与 `test_llm_call_sites.py`，4.2/4.3 QA 覆盖扣费与真实 402。
  - `llm-management`（5 需求 / 26 场景，修改）：`backend/app/services/llm_gateway.py:57,66,164,194-225,336-374` 定义 5 个 `BILLABLE_PURPOSES`、`_admit` 在构造调用/上游前准入、成功走 `credits.record_usage_and_charge`、失败/取消/无用户走 `llm_usage.record` 不扣费、`text_sync` 支持可选 `user_id`；`llm_usage.py:118,180` 新增 `build_row` 复用并保留 `record` 契约与 `total_tokens`/`reasoning_tokens`/`cached_tokens`/`outcome_reason` 字段（`migrations.py:85-90`）；`config.py:74,182,211-217` 的 `FLUXCV_SIGNUP_CREDITS` 默认 100、范围 0..1,000,000、启动拒绝与热更新非法值忽略；示例文件占位由 `396ed93` 补充；测试见 `test_llm_gateway.py`、`test_llm_usage.py`、`test_config_loading.py`。
  - `resume-import`（3 需求 / 18 场景，修改）：`resume_import/service.py` 抽取透传 `user_id` 并原样透传 402；`suggestion_tasks.py` 创建前 `ensure_can_call`、执行期捕获 `InsufficientCredits` 映射 `failed`/`reason=insufficient_credits` 且日志不含原文；前端 `use-resume-import.ts:265-327` 创建失败使用 `suggestionTaskErrorMessage`、轮询终态通知余额刷新、generation/taskId 丢弃陈旧结果、succeeded 写回建议并默认未勾选；测试见 `test_resume_import_extract.py`、`test_resume_import_suggestion_tasks.py`、`test_llm_call_sites.py` 与 4.2/4.3 QA（建议成功渲染与陈旧结果丢弃的浏览器断言未覆盖，已在 `verification.md:246,249-250,408` 如实标注）。
  - `resume-selection`（2 需求 / 10 场景，修改）：`resume_selection/llm.py` 的 `call_llm` 接收并透传 `user_id`，`FluxCVException` 在兜底异常前原样抛出；`resume_selection/service.py` 三次内部 LLM 调用均传当前用户，各扣一次费，中途不足 402 不返回部分结果不退款；测试见 `test_resume_selection.py`、`test_llm_call_sites.py` 与 4.2/4.3 QA。
  - `user-auth`（2 需求 / 11 场景，修改）：注册不自动开立钱包；普通账号首次需要时幂等开立并按配置写入恰一条 `signup`，配置 0 只建余额 0 钱包不写流水，旧普通账号首次同样适用；停用/删除账号旧会话与仅管理令牌访问余额均为 401；演示账号不开钱包、登录/治理保护不变；测试见 `test_auth_api.py`、`test_credits_service.py`、`test_credits_api.py`、`test_demo_account.py`、`test_db_migrations.py`、`test_account_governance.py`。
  - `workspace-ai`（4 需求 / 21 场景，修改）：`credits-balance.tsx` 实现普通账号 `N 积分`/负值、演示账号仅「免扣」、加载占位、挂载/手动/聚焦/可见性/积分变化事件刷新、读取失败保留旧值并重试、过期响应丢弃；工作区头部挂载与 402 统一固定提示见 `frontend/src/app/workspace/page.tsx`、`ai-errors.ts` 与各 AI 面板；4.3 真实浏览器 QA 覆盖余额展示/刷新/失败重试/5 个 402 入口/建议任务失败/390px；未纳入路径的界面交互在场景映射标注「4.3 未覆盖/部分覆盖」，不视为已有通过证据。
- **设计决定 8/8 符合**：D1 迁移版本 3 纯增量（`migrations.py:131-168`）；D2 钱包首次需要时幂等开立、`signup` 仅 `initial > 0` 写入、演示账号豁免不开钱包（`credits.py:79-135`）；D3 扣费 `max(1, ceil(total_tokens/1000))`、准入余额 `<1` 返回 402、成功合并事务与失败整体回滚、失败/取消不写 `usage` 流水（`credits.py:120-225`、`llm_gateway.py:194-225`）；D4 账户→钱包锁序、列表先锁账号再逐户开立、调整/删除单事务（`credits.py:192-353`、`accounts.py:476-500`）；D5 网关 `_admit` 与 5 个业务调用点传用户、`POST /api/experience/structure` 按会话身份计费、`point_tagging` 不入 `BILLABLE_PURPOSES`、`connection_test` 不扣（`llm_gateway.py:57-75,336-374`、`routes/data_entry/experience.py`）；D6 4 个新端点契约、严格整数/禁多余字段/422 细节、14 条运维门与 401/503（`admin_credits.py`、`routes/credits.py`、`security.py:119-134`、`models/credits.py`）；D7 前端余额组件、402 固定提示、管理页积分/调整/流水/令牌/390px（`credits-balance.tsx`、`ai-errors.ts`、`admin-accounts-view.tsx`、`api-client.ts`）；D8 测试夹具/迁移版本/表清单同步、配置与业务摘要适配、服务/网关/HTTP/前端/真实 PG18 与 Chromium 验证（测试文件与 4.1–4.3 验证记录、审查修复复跑）。
- **规格外行为**：检查改动范围全部新增/修改的对外行为（HTTP 路由与状态码/字段、环境变量 `FLUXCV_SIGNUP_CREDITS`、前端余额与 402 提示、管理页调整/流水/删除文案、示例环境文件占位）均能在规格增量或 proposal/design 已确认决定中找到对应；未发现未登记的公开端点、响应字段或行为。两个审查修复仅补充既定规格/验收条件要求的文案与示例占位，不新增对外契约。

### CRITICAL

无

### WARNING

无

### SUGGESTION

无（代码审查提出的 4 条 SUGGESTION 见下方「审查」；其中 S1、S2 已修复，S3、S4 经核实后按建议不处理并记录残留风险/未覆盖项）

### 未核实

无

### 结论

没有 CRITICAL。WARNING 0 个，SUGGESTION 0 个。本检查未运行测试，验收证据见本文件后续各节。

## 审查

- 审查范围：任务起点 `b0d9793` 到审查基线 `e3d4df5` 全部 16 个提交、59 个文件；独立只读子 agent `ses_d3efb72edffetMjE3t5QDVTqwC`（全新上下文，未创建 worktree、未修改文件、未运行测试）。建议修复后的最终范围为 `b0d9793..396ed93`，共 18 个提交、61 个文件。
- 审查结论：**0 CRITICAL / 0 WARNING / 4 SUGGESTION**。

| 编号 | 级别 | 位置 | 意见 | 核实与处置 | 修复提交 |
|---|---|---|---|---|---|
| S1 | SUGGESTION | `backend/.env.example`、`deploy/config.env.example` | 未写入新增配置 `FLUXCV_SIGNUP_CREDITS` 的占位/默认说明；依据 proposal 验收条件第 10 条（design CP4 原排阶段 6 同步） | 已核实成立：两份示例文件此前均无该配置。已修复：两文件补充注释占位 `# FLUXCV_SIGNUP_CREDITS=100` 及范围/默认/校验说明；仅示例文本变更，无运行行为改变，`git diff --check` 通过 | `396ed93` |
| S2 | SUGGESTION | `frontend/src/components/admin-accounts-view.tsx:423` | 删除二次确认文案仍只列「档案、经历点库、点库备份与简历快照」，而本变更删除账号时同时清理 `credit_wallets` 与 `credit_transactions`；依据 account-governance 规格「删除清理账号与业务数据并保留事件」 | 已核实成立：`backend/app/services/accounts.py:61-68,486` 已清理积分两表，确认文案未告知管理员。已修复：文案补充「积分钱包与积分流水」；`npm run lint`、`npx tsc --noEmit`、`npm run build` 通过；QA 脚本加入该文案断言后重跑真实浏览器 QA `ALL BROWSER QA CHECKS PASSED: 115` 通过（`HEAD=396ed93`），随后默认环境重建 7 条静态路由 | `4224172` |
| S3 | SUGGESTION | `backend/app/services/credits.py:310-353`；`backend/app/db/migrations.py:136,148` | 调整积分仅校验单次 `delta` 绝对值上限 1,000,000，未校验调整后的结果余额；`credit_wallets.balance` 与 `credit_transactions.balance_after` 为 PostgreSQL `integer`，同一账号累计大额调增可能触发整数溢出 | 经核实理论上成立：代码只校验单次 delta（`_validate_adjust_delta`），累计余额无上限；但当前规格只约束单次 `delta` 非零且绝对值 ≤1,000,000 且允许余额累计，修复需改 DDL 为 `bigint` 或新增余额上限校验（改变对外行为，须先改规格并征得同意），超出本轮“只纠正实现”范围。**不处理**（SUGGESTION 可不管）：记为残留风险——同一账号累计调增约 2,147 次最大 delta 后 `UPDATE` 将因 `integer` 溢出回滚并返回 500，首发小规模人工运维概率极低；后续可另立迁移改 `bigint` 或定义余额上限 | — |
| S4 | SUGGESTION | `frontend/src/app/workspace/use-resume-import.ts:265-327`；`verification.md:246,249-250,408` | 建议任务陈旧结果防护（重新抽取、保存后迟到响应按 generation/taskId 丢弃）与建议成功追加渲染目前只有代码审阅，没有自动化 DOM 测试或浏览器断言覆盖 | 经核实成立：`use-resume-import.ts` 已实现 generation/taskId 守卫、成功后写回 `suggested_updates`、`setUpdateConfirms({})` 与 `notifyCreditsChanged()`，但 4.3 浏览器 QA 未纳入这些路径，已在 `verification.md:246,249-250,408` 如实标注「4.3 未覆盖」；项目无前端 DOM 自动化测试框架（baseline 缺口）。**不处理**（SUGGESTION 可不管）：保留为未覆盖项，不伪造浏览器结果，后续前端测试专项再补自动化断言 | — |

门禁提示：CRITICAL 0 条、WARNING 0 条、SUGGESTION 4 条（2 条已修复、2 条不处理）。

- 修复后复查：主执行者重读 `admin-accounts-view.tsx:423` 与两份示例文件；`4224172` 后重跑 `npm run lint`、`npx tsc --noEmit`、`npm run build`，`HEAD=396ed93` 重跑真实浏览器 QA（115 项全过），QA 后默认环境重建 7 条静态路由并复扫 `frontend/dist`/`frontend/.next`（无 QA 地址/密钥）；`396ed93` 后 `git diff --check`、范围 diff 检查与提交信息检查均退出 0。修复只改文案与示例说明，不改变规格层面行为，未追加 `tasks.md` 任务或修改规格。
- 审查过程未发现 `design.md` 需要改正的事实判断；无新增范围外问题条目；未由独立子 agent 对修复提交做第二轮只读审查（修复仅 2 个前端/文档小改动，已由主执行者逐行复核、静态检查与浏览器 QA 重跑覆盖）。

## 回归验证

- **六类验证（静态/单元/集成/兼容性回归/端到端/性能与安全）**：

| 类别 | 命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 静态检查 | `cd frontend && npm run lint`；`cd frontend && npx tsc --noEmit`；`cd frontend && npm run build`（QA 构建使用 `NEXT_PUBLIC_API_URL=http://127.0.0.1:8770`，最终已按默认环境重建） | 通过（lint 退出 0、tsc 退出 0；构建成功，静态路由 7 条：`/`、`/_not-found`、`/admin/accounts`、`/login`、`/register`、`/resumes`、`/workspace`） | lint/tsc 在最终 `HEAD=cbb6ca8` 重跑；构建在审查修复 `HEAD=396ed93` 后按默认环境重跑；`frontend/dist` 被 `.gitignore:39` 忽略不入库；后端未配置 lint/类型检查命令 |
| 单元与集成 | `cd backend && FLUXCV_TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:55600/fluxcv_test PATH=D:\Postgres\bin;D:\Git\usr\bin;$env:PATH ./venv/Scripts/python -m pytest -q -rs tests`；任务分组测试见各任务行 | 通过 `1814 passed, 1 skipped in 963.96s`（4.1 全量）；唯一 skip 为既有 `tests/test_model_config_service.py:191`（Windows/POSIX 条件跳过） | 后端自 `724dfcc` 后无改动（`git diff 724dfcc..HEAD -- backend/app backend/tests` 为空），后续提交仅前端文案、示例环境变量与验证记录；任务级 1.1–3.4 与 4.1 分组结果见任务验证表；并发/失败注入/迁移/隔离/启动/备份/网关/调用点/HTTP/门禁/前端单测均有覆盖 |
| 兼容性回归 | 全量 pytest 中既有认证/会话/演示账号/管理令牌/两层门/迁移/备份恢复/LLM/点库/档案/导入/选点/缺口/经历整理用例；真实 PG18 v2 存量夹具升级后 legacy 账号登录与业务数据保留 | 通过（全部既有用例保持通过，1 个 skip 与基线一致；4.2 API QA 逐项断言 v2 存量账号/治理事件/业务/用量保留） | 无新增失败；既有测试适配点见下方“测试改写核对” |
| 端到端 | 真实 PG18.6 v2→v3 单 worker API QA（110 项）；真实 Chromium 1260 + 静态导出浏览器 QA（115 项，审查修复后复跑 115 项） | 通过（`ALL 110 CHECKS PASSED`；`ALL BROWSER QA CHECKS PASSED: 115`） | 详见本文件“任务 4.2…”“任务 4.3…”与下方 `## QA`；4.3 的 route/延迟模拟与未覆盖项已如实标注 |
| 性能与安全 | `cd backend && ./venv/Scripts/python -m pip_audit -r requirements.txt`；`cd frontend && npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org`；敏感信息扫描 `s68_scan_44.sh`/`s68_build_scan.sh`/`s68_next_scan.sh`；API/浏览器 QA 日志、响应、流水与 `llm_usage.jsonl` 敏感标记断言；两层门 401/503 与 402 测试 | 通过（`No known vulnerabilities found`；`found 0 vulnerabilities`；diff 仅命中测试夹具假值 `secret-pass@db.invalid`/`sk-LEAK123456`/`FLUXCV_API_KEY = None` 与记录文本，无真实密钥、连接串、提示词、回答或管理令牌；QA 日志与流水无敏感原文；`frontend/dist` 无本地 QA 地址或密钥，`frontend/.next` 精确扫描仅命中公开头名 `X-Admin-Token`） | 未新增依赖（`requirements.txt`/`package.json`/`package-lock.json` 无 diff）；单 worker 前提不变；无性能基准测试（并发扣费正确性由 10 线程测试与锁顺序覆盖，首发小规模定位不设吞吐指标） |
| 迁移与备份恢复 | `test_db_migrations.py`/`test_db_isolation.py`/`test_database_startup.py`/`test_backup_db_scripts.py`（真实 PG18 工具）；4.2 真实 v2→v3 升级 | 通过（1.1 45 passed；含空库→v3、v1/v2 原地升级保留存量、重复幂等、v3 失败整次回滚、broken v4 回滚、11 张表/版本 `[1,2,3]`、启动输出 `3 1 1`、真实备份恢复往返含两新表与三类流水） | 生产主机迁移前备份与恢复演练仍未做，见“未覆盖的范围” |

- **提交信息检查**：`PATH=D:\Git\usr\bin;$env:PATH bash tools/check-commit-msg.sh --range b0d9793..HEAD` 退出码 0；截至 `cbb6ca8` 共 19 个提交全部符合 `<type>[(scope)][!]: <description>`，类型仅为合法集合内的 `feat/fix/test/docs`（无 `ci:`）；项目 `core.hooksPath=tools/git-hooks`，本地 `commit-msg` hook 在每次提交实际执行并通过。
- **本地 Hook 与 CI 等价命令**：`.github/workflows/ci.yml` 含 `backend`（`pip_audit` + `pytest -q tests`，PostgreSQL 18-alpine service）、`frontend`（`npm ci` → `npx tsc --noEmit` → `npm run lint` → `npm run build` → `npm audit --omit=dev --audit-level=high`）与 `commit-messages`（`tools/check-commit-msg.sh --range`）三个 job。本地已运行对应后端 pytest/pip-audit、前端 tsc/lint/build/npm audit、提交信息检查与 hook 等价命令；`npm ci` 未重跑（本变更未改 `package-lock.json`，沿用已有 `node_modules`）。远端 GitHub Actions 首跑结果待推送后读取，未在本地伪造。
- **测试改写核对**：既有测试仅按设计 D8 适配 v3 表/版本/计数/种子、首次准入钱包与 `signup`、成功计费后摘要/余额断言、演示账号免扣及网关签名扩展，未删除既有断言覆盖：`conftest.py`/`db_helpers.py` 清库与业务表加入 `credit_wallets`/`credit_transactions`；`test_db_migrations.py`（版本 3/11 表/失败注入 broken 4/新增 v1→v3 与 v2→v3/积分约束）、`test_db_isolation.py`（10 张业务表种子与版本 `[1,2,3]`）、`test_database_startup.py`（启动输出 `3 1 1`）、`test_backup_db_scripts.py`（快照 11 表、`schema_migrations=3`、三类流水与钱包往返）、`test_postgres_storage.py`（积分三表持久化与旧文件断言补积分）、`test_demo_seed.py`（旧表含积分 0 行）、`test_auth_api.py`（注册不自动开钱包/首次 100）、`test_account_governance.py`/`test_accounts.py`（删除清理积分两表与旧档案删除不动积分）、`test_llm_gateway.py`/`test_llm_usage.py`/`test_llm_call_sites.py`/`test_experience_structure.py`/`test_gap_fill.py`/`test_resume_selection.py`/`test_resume_import_extract.py`/`test_resume_import_suggestion_tasks.py`（用户上下文、402 透传、失败免扣、成功扣费与关联流水、建议任务 `insufficient_credits`）、`test_admin_auth.py`/`test_session_gate.py`（`OPS_REQUESTS` 14 条与两层门）；新增 `test_credits_service.py`、`test_credits_api.py`、`test_credits_billing.py`。

## QA

- **真实 PostgreSQL 18.6 v2→v3 单 worker API QA**：见“任务 4.2 真实 PostgreSQL 18 v2→v3 单 worker API QA”。脚本 `credits_pg_api_qa.py` 退出 0，`ALL 110 CHECKS PASSED`；覆盖 v2 存量迁移与幂等、11 表/版本 `[1,2,3]`、注册与首次余额/单条 `signup`、配置 0、五活动用途成功扣费与 `usage` 流水关联、上游失败免扣、余额 0/负值 402 与上游零调用、运维三接口门禁/列表/流水/调整与 10 类非法输入、演示免扣不开钱包与 409、删除清理积分两表保留事件、旧档案删除不动积分；`insufficient_credits` 执行期分支用已清理的临时 PostgreSQL 触发器确定性夹具并如实记录；QA 库只读复查无部分状态/孤儿钱包/敏感信息。
- **真实浏览器 QA（工作区与管理页）**：见“任务 4.3 真实浏览器 QA（工作区与管理页）”。真实 headless Chromium 1260 + 本地静态导出 + 单 worker 后端 + 独立 QA 库 `fluxcv_qa_browser_d` + 本地 mock 上游，脚本 `credits_browser_qa.py` 退出 0，`ALL BROWSER QA CHECKS PASSED: 115`（111 条 `OK`）；审查修复后 `HEAD=396ed93` 重跑仍 115 项通过，随后默认环境重建 7 条静态路由。覆盖工作区普通账号余额加载/刷新/失败重试/负值、演示账号免扣、五个计费入口与建议任务 402/`insufficient_credits`、管理页令牌 401/503/跨标签清理、积分调整客户端/服务端校验与 409/422、流水加载/错误重试/空态/数据、既有停用/解封/撤销/删除与 390px 无溢出；模拟 route/延迟与未覆盖项已如实记录。
- **无障碍**：未单独做完整 WCAG 2.2 AA 无障碍专项走查；浏览器 QA 已观察到 `role="alert"`/`role="status"`、按钮可访问名称、对话框文本与打开/关闭、390px 无横向溢出。完整无障碍专项未验证项记入“未覆盖的范围”。

## 验收条件

| 验收条件 | 证据 | 结果 |
|---|---|---|
| AC1 迁移 v3 与存储基线 | `test_db_migrations.py`（空库→v3/11 表/版本 1-3、v1/v2 原地升级存量保留、重复幂等、v3 失败整次回滚、broken v4 回滚、约束/索引）；`test_db_isolation.py`（10 业务表、版本 `[1,2,3]`）；`test_database_startup.py`（`3 1 1`）；`test_backup_db_scripts.py`（11 表含 `schema_migrations`、真实 PG18 `pg_dump`/`pg_restore` 往返含两新表与三类流水）；4.2 API QA v2 夹具迁移与存量保留 | 通过 |
| AC2 初始积分与钱包 | `test_config_loading.py`（默认 100/范围 0..1,000,000/启动非法拒绝/热更新非法忽略）；`test_credits_service.py`（首次开立单条 `signup`、重复/并发不重复、配置 0 只建 0 钱包不写流水、已有钱包不受配置影响、演示豁免）；`test_auth_api.py`（注册不自动开钱包、首次 100）；`test_db_migrations.py`（v2 存量首次按配置发放 250 单条）；4.2 API QA 默认 100 与配置 0、重复幂等；4.3 浏览器 QA 首屏 100 分与演示免扣 | 通过 |
| AC3 成功扣费与失败免扣 | `test_credits_service.py`（`max(1, ceil(tokens/1000))`、0/1/999/1000/1001/2500 token、余额可负、单事务回滚与并发）；`test_llm_gateway.py`（5 个 `BILLABLE_PURPOSES`、成功扣费与 `usage` 流水关联、内部重试只扣一次、估算 token、失败/取消不扣费、`connection_test`/`point_tagging`/无 user 仅写用量、演示免扣、计费异常只记类型日志）；`test_llm_call_sites.py` 与各业务测试（选点/缺口/经历整理/导入抽取/建议任务）；4.2 API QA 五用途各扣 2 分与流水关联、上游失败免扣；4.3 浏览器 QA 经历整理成功 100→98/单条抽取 1→-1 | 通过 |
| AC4 余额不足语义 | `test_credits_service.py`/`test_credits_api.py`（准入余额 <1 返回 402 `INSUFFICIENT_CREDITS`、`details.balance/required=1`）；`test_llm_call_sites.py`（各业务 402 原样透传、不返回部分结果、不退款、上游零调用）；`test_resume_import_suggestion_tasks.py`（创建前 402 不建任务、执行期 `failed/insufficient_credits`）；4.2 API QA 余额 0/负值 402、mock 零调用、调增恢复、建议任务创建 402 与执行期 `insufficient_credits`；4.3 浏览器 QA 五入口与建议任务统一固定提示、保留输入、不跳登录/不弹管理令牌 | 通过 |
| AC5 余额一致性与并发 | `test_credits_service.py`（用量/余额/流水三步失败注入整事务回滚、`business_digest` 不变、重复 `usage_event_id` 拒绝且回滚、10 线程并发无丢失且 `balance_after` 链一致、单次透支为负并阻止后续）；`test_db_migrations.py`（三动作检查约束、`delta <> 0`、部分唯一索引）；4.2 API QA 流水 `balance_after` 链与钱包一致、无部分状态、无孤儿钱包 | 通过 |
| AC6 运维面积分接口 | `test_admin_auth.py`（`OPS_REQUESTS` 精确 14 条、503 未配置、401 缺失/错误/仅会话、畸形 JSON 先 401）；`test_session_gate.py`（管理令牌/会话隔离）；`test_credits_api.py`（列表白名单/排序/演示展示、流水倒序/limit 1..200 默认 50/`user_id` 过滤/非法 422、调整正负/原子写 `admin_adjust`/404/409/非法 delta-reason 422/调减致负 422 回滚）；4.2 API QA 三接口门禁与调整 10 类非法输入；4.3 浏览器 QA 调整与流水界面 | 通过 |
| AC7 账号删除与兼容 | `test_account_governance.py`（删除单事务清四业务表 + 两积分表、保留事件、失败回滚、演示 409、旧档案删除不动积分）；`test_credits_service.py`（删除表清单顺序与回滚）；`test_session_gate.py`（停用/删除旧会话余额 401）；4.2 API QA 删除清理与事件保留、旧 `DELETE /api/profile` 不动积分；4.3 浏览器 QA 删除确认文案含积分钱包与流水、取消/确认与事件保留 | 通过 |
| AC8 用户端界面 | `npm run lint`/`npx tsc --noEmit`/`npm run build` 通过；`ai-errors.test.ts` 6 tests（402 固定提示/`insufficient_credits`/既有错误不变）；4.3 浏览器 QA 115 项覆盖余额展示/刷新/失败重试/负值/演示免扣、402 五入口、建议任务失败与 390px；`verification.md` 场景映射如实标注未覆盖交互 | 通过（部分前端交互未在浏览器覆盖，见未覆盖范围） |
| AC9 管理页界面 | `npm run lint`/`npx tsc --noEmit`/`npm run build` 通过；4.3 浏览器 QA 115 项覆盖管理页令牌 401/503/跨标签、积分展示/演示禁调、调整校验/提交中禁用/422/409/成功刷新、流水加载/错误重试/空态/数据、既有治理动作、删除确认文案与 390px 无溢出 | 通过（部分状态未单独浏览器断言，见未覆盖范围） |
| AC10 new-api 与商业边界 | `test_config_loading.py`（`FLUXCV_SIGNUP_CREDITS` 默认 100、0..1,000,000、非法值启动拒绝不泄露密钥、热更新非法忽略）；`backend/.env.example`/`deploy/config.env.example` 占位由 `396ed93` 补充；代码搜索无支付/套餐/兑换码/订单/new-api 管理 API 调用（`point_tagging` 不入 `BILLABLE_PURPOSES`）；4.2 API QA 使用 `FLUXCV_PROVIDER=custom` 指向本地 OpenAI 兼容 mock 上游成立 | 通过 |
| AC11 回归与质量门禁 | 全量 pytest `1814 passed, 1 skipped`（既有条件 skip）；真实 PG18 单 worker API QA 110 项；真实浏览器 QA 115 项（修复后复跑 115 项）；独立审查 0 CRITICAL/0 WARNING/4 SUGGESTION 已逐条处置；提交信息检查 `b0d9793..HEAD` 退出 0；`git diff --check` 退出 0；敏感扫描与 QA 日志/响应/流水断言无敏感泄露 | 通过（S3 溢出与 S4 前端交互未覆盖为残留风险/未覆盖项，见下） |
| AC12 规格与文档同步（阶段 6） | 正式规格：新建 `.viberigor/specs/credits-billing/spec.md`（11 需求 / 45 场景），合并 `llm-management`（12/67）、`api-access-control`（15/53）、`data-storage`（8/38）、`user-auth`（10/40）、`account-governance`（8/37）、`workspace-ai`（13/69）、`resume-selection`（9/48）、`gap-fill`（8/36）、`resume-import`（22/118）；自检脚本 `s68_check_synced_specs.py` 输出 `SELF-CHECK OK: all 10 formal specs pass structural + delta + preservation checks`（无 delta 章节标题、唯一 `## Requirements`、每需求有 SHALL/MUST 与 ≥1 个 WHEN/GIVEN+THEN 场景、未提及块逐字节未变、无 `\ufffd`）。文档同步：`backend/API.md`（14 条运维面路径、会话余额接口、新增第 12 节积分计费与余额、402 语义、5 个计费用途与不计费用途、`FLUXCV_SIGNUP_CREDITS`、11 表与 v3）、`README.md`、`.viberigor/artifacts/project/architecture/architecture.md`、`domain-model.md`（新增“积分与计费”术语）、`.viberigor/rules/project.md`、`.viberigor/rules/scopes/backend.md`；环境变量示例占位已在 `396ed93` 补充。同步报告见下文“阶段 6 规格同步报告” | 通过 |

## 未覆盖的范围

- **变更 A/B/C 遗留发布前检查（沿用，未在本次伪造）**：真实 Docker/Compose/`postgres:18-alpine` 容器与卷布局、Caddy/ACME 与 A 镜像回退演练、远端 GitHub Actions 首跑结果、目标生产主机迁移前备份与恢复演练、CI 无 PG 客户端时 `test_backup_db_scripts.py` 3 处条件 skip 的远端实跑。
- **本变更**：
  - 未单独进行完整 WCAG 2.2 AA 无障碍专项走查；真实浏览器只在 headless Chromium 1260 桌面与 390px 模拟视口验证，未覆盖其他浏览器引擎或真实移动设备。
  - 生产主机上的 v3 迁移前备份与恢复演练留给发布前检查（本机 PG18 真实备份恢复往返与 4.2 v2→v3 API QA 已完成）。
  - 4.3 浏览器 QA 未覆盖项（已如实标注，未伪造）：首页入口进入 `/admin/accounts`；管理页主列表加载骨架与「积分未知」状态、停用/撤销提交中禁用与失败内联；工作区非 402 错误（503/502/422）DOM 与泄露、need_more 追问/多轮回答/proposed 新点与「开始新追问」、输入上限与空输入逐项校验；建议成功追加渲染与默认不勾选、重新抽取丢弃旧任务迟到结果、保存后迟到建议忽略；普通账号 390px 工作区。
  - 未调用真实外部模型服务，扣费与失败路径均通过本地 mock 上游；4.2 的 `insufficient_credits` 执行期分支用已清理的临时 PostgreSQL 触发器模拟并发余额变化（不是产品代码路径）。
  - 审查残留风险：S3 同一账号累计大额调增可能触发 `integer` 溢出返回 500（首发小规模人工运维概率极低，后续另立迁移改 `bigint` 或定义余额上限）；S4 建议任务陈旧结果防护与成功追加渲染目前只有代码审阅与规格映射，缺前端自动化 DOM 测试。
  - 无性能基准/压力测试；并发扣费正确性由 10 线程测试与行锁顺序覆盖。
- **事项范围外（非遗漏）**：在线支付、订阅、套餐商品表、兑换码、订单、自助充值、new-api 管理 API 调用/账号额度同步、多管理员角色体系、`point_tagging` 计费接入（当前无业务调用方）、`connection_test` 计费、普通用户自助注销与找回密码均按提案 Non-Goals 不做。

## 交付

### 变更说明（给使用者与运维）

- 新增自管积分账本：迁移版本 3 新建 `credit_wallets`（每个普通账号一行整数余额）与 `credit_transactions`（只追加流水，动作 `signup`/`usage`/`admin_adjust`，`usage_event_id` 非空时唯一），共 11 张表；不改 v1/v2 DDL 与存量数据。升级前建议先运行 `tools/backup-db.sh`；启动自动迁移到版本 3，存量普通账号在首次需要积分数据时按当时配置发放一次初始积分。
- 普通账号首次需要积分数据时（读余额、AI 调用准入、运维列表或调整）幂等开立钱包并按 `FLUXCV_SIGNUP_CREDITS`（默认 100，整数 0..1,000,000）发放一次初始积分，初始值 >0 写一条 `signup` 流水、为 0 只建余额 0 钱包不写流水；钱包开立后不受配置变更影响。启动时非法值拒绝启动，运行中 `.env` 热更新非法值记录警告并保留上一有效值，删除配置恢复默认。注册本身不开钱包；演示账号免扣、不创建钱包（`balance=null`、`exempt=true`）且不可调整积分。
- 5 个活动业务 LLM 用途（`resume_selection`、`gap_fill`、`experience_structuring`、`resume_import`、`resume_import_suggestions`）成功调用按 `max(1, ceil(total_tokens / 1000))` 扣积分（1 积分 = 1,000 总 token），用量行、余额更新与 `usage` 流水在同一 PostgreSQL 事务内写入；失败、超时、取消不扣费、不预扣、不写 `usage` 流水。`point_tagging`（当前无业务调用方）与 `connection_test` 不计费。单次成功扣费后余额可为负，余额小于 1 时在调用上游前返回 402 `INSUFFICIENT_CREDITS`（固定消息「积分不足，请联系管理员调整后再试」，`details` 含 `balance` 与 `required: 1`）；后台建议任务创建前余额不足返回 402 不建任务，执行期不足终态 `failed`、`reason=insufficient_credits`。
- 接口：会话面新增 `GET /api/credits/balance`（仅按登录会话身份）；运维面新增并登记 `OPS_REQUESTS`（管理令牌，未配置 503 `ADMIN_TOKEN_NOT_CONFIGURED`、缺失或错误 401 `UNAUTHORIZED`）`GET /api/admin/credits`、`GET /api/admin/credit-transactions?user_id=&limit=`（默认 50、1–200，倒序）、`POST /api/admin/credits/adjust`（`delta` 非零严格整数且绝对值 ≤1,000,000、`reason` 去空白后 1–200 字；未知账号 404 `ACCOUNT_NOT_FOUND`、演示账号 409 `DEMO_ACCOUNT_PROTECTED`、调减致负 422 `VALIDATION_ERROR` 且整体回滚；成功写 `admin_adjust` 流水）。运维面删除账号在同一事务中一并清理积分钱包与流水，旧 `DELETE /api/profile/{user_id}` 不动账号与积分。
- 前端：工作区顶部展示当前账号积分余额（演示账号显示免扣），在挂载、窗口聚焦、标签可见、AI 调用成功或 402 后自动刷新并支持手动刷新；读取失败显示轻量可重试提示且不妨碍编辑；各 AI 面板与后台建议任务遇到 402 或 `insufficient_credits` 统一显示「积分不足，请联系管理员调整后再试」并保留输入，不触发登录跳转或管理令牌事件。`/admin/accounts` 增加余额展示、调整积分对话框（整数校验、原因必填、提交中禁用、成功刷新、内联错误、演示账号无调整入口）与流水查看；不新增页面或路由（静态导出保持 7 条路由）。
- 新增环境变量 `FLUXCV_SIGNUP_CREDITS`（占位写入 `backend/.env.example` 与 `deploy/config.env.example`）；无新增依赖或第三方服务；不做在线支付、订阅、套餐商品表、兑换码、订单、自助充值或 new-api 管理 API 调用。
- 规格同步（阶段 6 已完成）：新建正式规格 `.viberigor/specs/credits-billing/spec.md`（11 需求 / 45 场景），合并 `llm-management`（12/67）、`api-access-control`（15/53）、`data-storage`（8/38）、`user-auth`（10/40）、`account-governance`（8/37）、`workspace-ai`（13/69）、`resume-selection`（9/48）、`gap-fill`（8/36）、`resume-import`（22/118）；文档同步 `backend/API.md`（14 条运维面路径、会话余额接口、新增第 12 节积分计费与余额、402 语义、5 个计费用途、`FLUXCV_SIGNUP_CREDITS`、11 表与 v3）、`README.md`、`.viberigor/artifacts/project/architecture/architecture.md`、`domain-model.md`（新增“积分与计费”术语）、`.viberigor/rules/project.md` 与 `rules/scopes/backend.md`。详见下文“阶段 6 规格同步报告”。

### PR 描述草稿（按 `.viberigor/workflow/templates/pr-template.md`）

- **1. 需求文档与关联任务**：`.viberigor/changes/credits-billing/proposal.md`；关联 Issue：无。
- **2. 功能描述**：在保留用户名 + 密码认证、两层门、LLM 统一网关与全部业务功能的前提下建立自管积分账本：迁移版本 3 新增 `credit_wallets`/`credit_transactions`（共 11 张表）；普通账号首次需要时按 `FLUXCV_SIGNUP_CREDITS`（默认 100，范围 0..1,000,000）幂等发放初始积分并写一条 `signup` 流水，演示账号免扣不建钱包且不可调整；5 个活动业务 LLM 用途成功调用按 `max(1, ceil(total_tokens/1000))` 扣费并原子写入用量行/余额/`usage` 流水，失败与取消不扣费；余额 <1 在调用上游前返回 402 `INSUFFICIENT_CREDITS`；新增会话面余额接口与 3 个运维面积分接口（列表/流水/调整）；运维删除账号一并清理积分两表；工作区展示并刷新余额、统一积分不足提示；`/admin/accounts` 展示余额、调整积分与查看流水。首发不做在线支付、套餐商品、兑换码、订阅或 new-api 管理 API。
- **3. 修改范围**：`backend/app/db/migrations.py`（v3 两表/索引/约束，不改 v1/v2）；`backend/app/services/credits.py`（新增账本/准入/扣费合并事务/运维查询调整）；`backend/app/models/credits.py`、`backend/app/routes/credits.py`、`backend/app/routes/admin_credits.py`、`backend/app/routes/__init__.py`、`backend/app/security.py`、`backend/app/exceptions.py`（余额/运维接口、`OPS_REQUESTS` 14 条、`InsufficientCredits` 402）；`backend/app/config.py`、`backend/.env.example`、`deploy/config.env.example`（`FLUXCV_SIGNUP_CREDITS`）；`backend/app/services/llm_gateway.py`、`llm_usage.py` 与业务调用点（`modules/resume_selection`、`modules/gap_fill`、`modules/data_entry/experience_service`、`modules/resume_import/service`、`suggestion_tasks`）及路由层身份传递（5 个用途计费、402 透传、`insufficient_credits`）；`backend/app/services/accounts.py`（删除清理积分两表）；后端测试与 `conftest.py`/`db_helpers.py`；前端 `types/index.ts`、`lib/api-client.ts`（6 个可计费方法 `runBillable` 与 402 映射）、`lib/credits-events.ts`、`components/credits-balance.tsx`、`components/admin-accounts-view.tsx`、`app/workspace/page.tsx`、`use-resume-import.ts`、`ai-errors.ts`/`.test.ts`、`errors.ts`。有意未改动：在线支付/订阅/套餐/兑换码/订单/new-api 管理 API（Non-Goals）；`point_tagging` 计费接入（当前无业务调用方，不新增调用）；`connection_test` 计费；`DELETE /api/profile/{user_id}` 既有语义（不动账号与积分）；既有 7 条静态路由与旧页面清理结果；无新增依赖。
- **4. 实现方案**：见 `design.md` 与阶段 2 独立工程评审（0 必须/0 建议/2 可不管）。同库整数积分账本（1 分 = 1,000 总 token）；普通账号首次需要时幂等开立钱包并写单条 `signup`（初始 0 不写），注册不自动开立、迁移不批量发放；网关对 5 个活动计费用途在调用上游前 `ensure_can_call`，余额 <1 抛 402 且不调用上游；成功调用把用量行、余额扣减与 `usage` 流水写入同一事务，任一步失败整体回滚且业务结果正常返回；并发写按账号→钱包行锁序保证余额与流水 `balance_after` 一致；单次扣费允许余额为负；`SuggestionTaskManager` 增加可选 `ensure_can_call` 并在创建前/执行期处理 402 与 `insufficient_credits`；`POST /api/experience/structure` 按当前会话用户计费；运维三接口沿用管理令牌 401/503 语义并只返回白名单字段；前端 402 不进入鉴权失败分支，只触发余额刷新与统一提示。放弃方案与取舍见 `design.md`。
- **5. 测试与验证**：见本文件“任务验证”“回归验证”“QA”“验收条件”；全量 pytest `1814 passed, 1 skipped in 963.96s`（唯一 skip 为既有 Windows/POSIX 条件跳过）；`pip_audit -r requirements.txt` → `No known vulnerabilities found`；`npm audit --omit=dev --audit-level=high` → `found 0 vulnerabilities`；前端 `npm run lint`、`npx tsc --noEmit`、`npm run build` 通过（7 条静态路由）；真实 PG18.6 v2→v3 单 worker API QA `ALL 110 CHECKS PASSED`；真实 Chromium 浏览器 QA `ALL BROWSER QA CHECKS PASSED: 115`（审查修复后复跑仍 115 项）；规格一致性 18/18 任务、43/43 需求、219/219 场景、8/8 设计决定、规格外 0；独立只读审查 0 CRITICAL/0 WARNING/4 SUGGESTION（S1 `396ed93`、S2 `4224172` 已修复，S3/S4 判不处理并记为残留风险/未覆盖项）；对照基线无新增失败；CI 远端尚未运行（未推送），本地等价命令与 `check-commit-msg.sh` 已通过。
- **6. 影响与风险**：数据库从 9 表/v2 升到 11 表/v3（纯增量，不改旧表旧数据）；存量普通账号首次需要积分数据时按当时配置发放一次初始积分，已有钱包不追发；所有业务 AI 接口在普通账号余额 <1 时新增 402 `INSUFFICIENT_CREDITS`（固定消息），后台建议任务新增 `insufficient_credits` 失败原因；`/api/experience/structure` 由原先无计费改为按当前会话用户计费（需登录会话不变）；运维面新增 3 条管理令牌路由并登记 `OPS_REQUESTS`；账号删除事务扩展清理积分两表；新增环境变量 `FLUXCV_SIGNUP_CREDITS`（启动非法拒绝、热更新非法忽略）；单 worker 部署前提不变。回退：应用回退到不识别 v3 的旧版会忽略积分两表但停止扣费/402，需先评估已发放余额与消费记录并按 `design.md` Rollback 处置（迁移为增量，旧表结构未变）；生产迁移前先备份。
- **7. 效果展示**：真实浏览器 QA 截图（未入库辅助材料）：`01-workspace-balance.png`、`02-jd-402.png`、`03-import-402.png`、`04-suggestion-failed.png`、`05-demo-workspace-390.png`、`06-admin-loaded.png`、`07-admin-adjusted.png`、`08-admin-transactions.png`、`09-admin-after-actions.png`、`10-admin-390px.png`、`11-admin-503.png`；QA 记录见 `## QA`。
- **8. 其他说明**：未覆盖的真实 Docker/Compose/Caddy/远端 GitHub Actions/生产主机迁移前备份恢复演练、完整 WCAG 2.2 AA 专项与 4.3 未覆盖前端交互见“未覆盖的范围”；审查 S3（同一账号累计大额调增可能 `integer` 溢出 500）与 S4（建议任务陈旧结果防护与成功追加渲染缺前端自动化 DOM 断言）未处理并记残留风险/未覆盖项；阶段 6 规格与文档同步已完成；阶段 7 归档完成后更新交付状态。
- **9. 提交前自检**：只勾已实际做到项——PR 仅含本任务改动（待推送前复核）；Lint/类型/测试已在最终提交运行；AC 逐条有证据（AC12 已随阶段 6 关闭）；文档已随阶段 6 更新；第 6 节已写明影响与回退；diff 无密钥/凭证/个人数据/本机路径（阶段 5 与阶段 6 扫描通过）。

### 阶段 6 规格同步报告

#### 一、门禁前要用户处理的

无（全部能力合并/新建成功，无阻塞、无 `TBD` Purpose、无退役能力）。

#### 二、本次同步明细

- `.viberigor/specs/credits-billing/spec.md`：**新建**（11 需求 / 45 场景，Purpose 取自规格变更原文）。
  - 新增（11 条）：积分单位与初始积分配置、钱包首次开立与幂等发放、成功扣费规则与流水、失败与取消不扣费、余额不足准入与 402 语义、用量与扣费原子事务、并发扣费一致性、会话面余额接口、运维积分列表、运维积分流水查询、运维积分调整。
- `.viberigor/specs/llm-management/spec.md`：**合并**（12 需求 / 67 场景）。
  - 新增（1 条）：积分计费与余额准入（6 场景）。
  - 修改（4 条）：统一调用入口（2→3 场景）、输出校验与失败分类（4→5 场景）、用量记录（7→8 场景）、现有行为不变（3→4 场景）。
- `.viberigor/specs/api-access-control/spec.md`：**合并**（15 需求 / 53 场景）。
  - 新增（1 条）：前端积分接口凭据与 402 门禁语义（2 场景）。
  - 修改（3 条）：受保护接口需要管理令牌（9→10 场景）、业务接口需要登录会话（5→6 场景）、请求身份与会话一致（3→4 场景）。
- `.viberigor/specs/data-storage/spec.md`：**合并**（8 需求 / 38 场景）。
  - 修改（6 条）：PostgreSQL 唯一运行时存储（4→5 场景）、数据库表与写入原子性（5→9 场景）、数据库迁移与版本记录（4→5 场景，正式规格旧场景“空库自动迁移到版本 2”“版本 1 数据库原地升级到版本 2”在规格变更中有意改写为版本 3 对应场景，并新增“版本 2 数据库原地升级到版本 3”）、测试数据库隔离（3→3 场景）、数据库备份脚本（3→3 场景）、数据库恢复脚本（4→5 场景）。
- `.viberigor/specs/user-auth/spec.md`：**合并**（10 需求 / 40 场景）。
  - 修改（2 条）：账号注册（5→6 场景）、预置演示账号（4→5 场景）。
- `.viberigor/specs/account-governance/spec.md`：**合并**（8 需求 / 37 场景）。
  - 修改（3 条）：删除账号与数据（6→7 场景）、演示账号治理约束（2→3 场景）、前端账号管理页（6→12 场景）。
- `.viberigor/specs/workspace-ai/spec.md`：**合并**（13 需求 / 69 场景）。
  - 新增（1 条）：工作区积分余额展示与刷新（6 场景）。
  - 修改（3 条）：导入抽取接口契约（5→6 场景）、AI 错误提示不泄露输入与上游（3→4 场景）、缺口追问补点（5→5 场景）。
- `.viberigor/specs/resume-selection/spec.md`：**合并**（9 需求 / 48 场景）。
  - 修改（2 条）：LLM 失败的处理（7→9 场景）、选择只读（1→1 场景）。
- `.viberigor/specs/gap-fill/spec.md`：**合并**（8 需求 / 36 场景）。
  - 修改（3 条）：追问接口（4→4 场景）、回答接口（6→6 场景）、LLM 失败（3→4 场景）。
- `.viberigor/specs/resume-import/spec.md`：**合并**（22 需求 / 118 场景）。
  - 修改（3 条）：抽取失败与错误分类（3→4 场景）、现有点建议后台任务（6→8 场景）、界面建议分析状态与陈旧结果防护（5→6 场景）。

自检：10 份正式规格均无 `## ADDED/MODIFIED/REMOVED/RENAMED Requirements` 标题，所有需求位于唯一 `## Requirements` 下且含 SHALL/MUST、至少一个符合 WHEN/GIVEN+THEN 的场景；修改/新增块与规格增量逐字节一致，未提及的需求块与改前逐字节一致且顺序不变；无同名需求、无 `\ufffd`；十份均判定为已同步（脚本输出 `SELF-CHECK OK: all 10 formal specs pass structural + delta + preservation checks`）。同步脚本：`C:\Users\ThinkPad\AppData\Local\Temp\opencode\s68_sync_specs.py`，自检脚本：`C:\Users\ThinkPad\AppData\Local\Temp\opencode\s68_check_synced_specs.py`。未改动 `prd.md`、需求目录内的规格增量原文与未涉及的正式规格。

### 交付状态

- **本地提交**：已完成（阶段 1–5 提交见 `git log`；阶段 6 规格与文档同步本地提交）。
- **推送**：未做（未获用户当次明确同意）。
- **创建 PR**：未做（未获用户当次明确同意；PR 描述草稿见上）。
- **合并**：未做（未获用户当次明确同意）。
- **发布**：未做（未获用户当次明确同意）。
- **阶段 6（规格与文档同步）**：已完成——正式规格 10 份已更新（见上报告）；`backend/API.md`、`README.md`、架构/领域模型、`.viberigor/rules/project.md` 与 `rules/scopes/backend.md` 已同步并本地提交；环境变量示例占位已在 `396ed93` 补充；未改动需求目录内的规格增量原文。
- **阶段 7（归档）**：已完成——已写 `knowledge.md`（`modules`/`tags` 已填），需求目录整体归档到 `.viberigor/changes/archive/2026-12-29-credits-billing/`（归档前核对 `change.yaml`/`proposal.md`/`design.md`/`tasks.md`/`verification.md`/`knowledge.md`/`specs/` 齐全，`tasks.md` 18/18 勾选，正式规格已同步且自足，无缺失警告）；`.viberigor/artifacts/project/context/baseline.md` 已按交付提交 `906ea64` 更新（后端 1814 passed/1 skipped、前端 lint/tsc/build 7 路由、依赖审计 0 漏洞、PG18 API QA 110 项、Chromium QA 115 项、11 表/v3）；`workflow-state.md` 已记录阶段 7 并关闭执行段 68；本地提交后 `git diff --check` 与 `check-commit-msg.sh --range b0d9793..HEAD` 退出 0。
- **范围外问题**：`.viberigor/issues.md` 既有条目未变，本变更未新增范围外问题条目。
