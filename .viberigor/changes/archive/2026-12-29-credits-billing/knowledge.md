---
modules: [backend/db, backend/services, backend/routes, backend/security, backend/config, backend/modules, frontend/workspace, frontend/admin, backend/tests, workflow/spec-sync]
tags: [积分计费, migration v3, credit_wallets, credit_transactions, 积分钱包, 积分流水, 初始积分, FLUXCV_SIGNUP_CREDITS, 余额准入, 402, INSUFFICIENT_CREDITS, 扣费事务, 并发扣费, 行锁, 演示账号免扣, OPS_REQUESTS, 两层门, LLM 网关, BILLABLE_PURPOSES, insufficient_credits, 运维积分调整, DEMO_ACCOUNT_PROTECTED, 浏览器 QA, 正式规格同步]
problem_type: 架构
---

# 经验记录：credits-billing

## 现象

- 变更 A/B/C 后已有 PostgreSQL 存储、账号治理与两层门，但 AI 调用没有任何余额、扣费或归属：登录用户可无限调用大模型，公网首发无法控制上游成本，也不能按“软件免费、按处理量收积分差价”运营。
- 全部业务 LLM 调用已经统一经 `llm_gateway`，但网关签名没有用户上下文、没有准入检查，业务模块也没有把当前会话用户传进来；`POST /api/experience/structure` 原先不带会话身份。
- 现有 9 张表/迁移 v2，没有钱包或流水表；演示账号、普通账号、账号删除之间没有积分数据边界；前端没有余额展示、402 提示或管理页积分操作。
- 规格增量跨 10 个能力（新建 `credits-billing` + 修改 9 个），迁移 v3 牵动大量测试硬编码（表清单、版本 `[1,2,3]`、启动输出 `3 1 1`、备份恢复快照 11 表、`TRUNCATE` 10 张业务表）。
- 阶段 4 先红后绿时既有测试大量依赖 `business_digest` 或首次调用无钱包状态：首次准入会开立钱包并写一条 `signup`，导致既有断言需要按设计成组适配。

## 根因

- 计费是横切面：规则必须落在唯一 LLM 入口（网关）并在调用上游前做准入，业务模块只需携带当前会话 `user_id` 并把 402 原样透传，否则各模块各自计费会出现口径分叉或把 402 吞成 502/503。
- 余额与流水一致性要求“用量行 + 余额扣减 + `usage` 流水”在同一 PostgreSQL 事务内提交或整体回滚，并发调用必须用账号→钱包行锁序 + 数据库相对更新，否则会丢失扣费或留下只扣余额不记流水。
- 首次开立钱包的幂等性要求锁内二次检查；初始积分配置 `FLUXCV_SIGNUP_CREDITS` 既要启动时拒绝非法值，也要在 `.env` 热更新路径做显式整数范围校验，否则会带入负数/非整数或越界。
- 演示账号的免扣边界必须在所有路径统一：不创建钱包、不写流水、余额接口与列表返回 `balance=null, exempt=true`、调整返回 409 `DEMO_ACCOUNT_PROTECTED`；否则“免扣”会被首次列表/余额读取破坏。
- 402 是业务错误不是鉴权错误：前端若把 402 送入 401/503 鉴权分支会误清会话或弹管理令牌；余额刷新依赖 `runBillable` 在成功与 402 后通知 `CREDITS_CHANGED_EVENT`，轮询任务终态也需通知。
- 规格同步的新增能力需要 Purpose、已有能力不能带 Purpose；正式规格修改块必须覆盖原需求全部场景，未点名需求逐字节不变。

## 失败的尝试

- 在业务模块分别判断余额或各自扣费：会绕过网关唯一入口且各模块错误映射不一致；改为网关 `_admit` 对 `BILLABLE_PURPOSES` 统一 `credits.ensure_can_call`，业务层只透传 402。
- 在 `llm_usage.record` 内顺手扣费：`record` 设计为永不抛错且无返回值，无法表达“用量与扣费同事务整体回滚”；改为网关成功路径调用 `credits.record_usage_and_charge`，合并写入用量行/余额/`usage` 流水，失败整体回滚只记类型日志且不影响业务返回。
- 先预扣再按实际 token 结算退款：提案明确失败不扣费、不预扣，且失败类型多；改为准入只查余额、成功后按 `max(1, ceil(total_tokens/1000))` 扣费，单次可扣为负但后续需 ≥1。
- 注册时直接开钱包发初始积分：会让“注册不自动开立、首次需要时按当时配置发放一次、存量账号同样适用”难以统一；改为首次需要（读余额/准入/运维列表/调整/扣费）时幂等开立，初始 0 只建钱包不写 `signup`。
- 让 `GET /api/admin/credits` 对演示账号也建钱包：会破坏演示免扣边界；改为演示不开钱包返回 `balance=null, exempt=true`。
- 在 `SuggestionTaskManager` 内硬编码 `credits.ensure_can_call`：既有无账户单测无法注入；改为构造参数可选 `ensure_can_call`（默认 `credits.ensure_can_call`），创建前 402 不建任务，执行期不足终态 `failed/insufficient_credits`。
- 前端把 402 当作会话失效或只在提示文本层处理：会触发登录跳转或余额不刷新；改为 `api-client` 6 个可计费方法经 `runBillable` 在成功/402 后 `notifyCreditsChanged()`，402 不进入 `notifyAuthFailure`，统一固定提示常量。
- 只改生产代码不更新测试硬编码：旧版本/9 表/8 业务表断言会失败或假阴性；成组更新迁移/隔离/启动/备份/账号删除/LLM 打桩测试并保留 v1/v2 存量升级、失败注入与并发用例。

## 有效的方案

- **迁移 v3**：`migrations.py` 追加 `(3, "credits_billing", ...)`——`credit_wallets`（`user_id` 主键、整数 `balance` 默认 0、时间戳）与 `credit_transactions`（`id` 自增、`user_id`、`action` 约束 `signup/usage/admin_adjust`、`delta <> 0`、`balance_after`、`reason`、`purpose`、`model`、`total_tokens`、`usage_event_id` 部分唯一索引、`created_at` 与按时间/用户+时间索引，无外键）；不改 v1/v2，失败整体回滚；同步测试表清单/版本/启动输出/备份恢复快照与 10 张业务表 `TRUNCATE`。
- **配置**：`FLUXCV_SIGNUP_CREDITS` 默认 100、整数 0..1,000,000；启动非法拒绝不泄露密钥；`.env` 热更新非法值告警并保留上一有效值，删除键恢复默认；示例文件 `backend/.env.example`、`deploy/config.env.example` 只写占位说明。
- **积分服务 `services/credits.py`**：`get_balance` 返回 `{balance, exempt}`；`ensure_can_call` 普通账号余额 <1 抛 `InsufficientCredits`（402 `INSUFFICIENT_CREDITS`、固定消息「积分不足，请联系管理员调整后再试」、`details.balance/required=1`）；`_ensure_wallet` 在账号→钱包行锁下幂等开立，`initial > 0` 才写 `signup`；`calculate_cost = max(1, ceil(total_tokens/1000))`；`record_usage_and_charge` 单事务写用量行+扣余额+`usage` 流水（演示只写用量）；`list_credit_accounts` 白名单视图、`list_credit_transactions(user_id?, limit 1..200 默认 50)` 倒序、`adjust_user_credits` 校验 delta 非零严格整数 `|delta| ≤ 1,000,000` 与 reason 去空白 1–200 字、演示 409、调减致负 422 且整体回滚。
- **网关与调用方**：`BILLABLE_PURPOSES = {resume_selection, gap_fill, experience_structuring, resume_import, resume_import_suggestions}`；`structured`/`text`/`text_sync` 透传 `user_id` 并在上游调用前 `_admit`；成功经 `record_usage_and_charge`；失败/取消/`connection_test`/`point_tagging`/无 user 只写用量不扣费；业务模块（选点、缺口、经历整理路由身份、导入抽取、建议任务）全部携带会话用户并原样透传 402；建议任务新增 `insufficient_credits`。
- **接口与两层门**：会话面 `GET /api/credits/balance`（`require_current_user`，不接受客户端 `user_id`，演示 `{balance:null,exempt:true}`）；运维面 `admin_credits.py` 3 路由并登记 `OPS_REQUESTS`（共 14 条精确路径，鉴权先于请求体解析，未配置 503 `ADMIN_TOKEN_NOT_CONFIGURED`、错误 401 `UNAUTHORIZED`）；`accounts._DELETABLE_USER_TABLES` 增加积分两表，旧 `DELETE /api/profile/{user_id}` 不动积分。
- **前端**：`api-client` 新增余额与 3 个运维积分方法，6 个可计费 AI 方法经 `runBillable` 成功/402 通知刷新；`credits-balance.tsx` 挂载/聚焦/可见/事件/手动刷新、失败保留旧值可重试、演示显示免扣；`ai-errors.ts` 统一 402 与 `insufficient_credits` 固定提示；建议任务轮询终态通知余额；`admin-accounts-view.tsx` 合并展示余额、调整对话框（客户端校验、提交中禁用、409/422 内联、成功后刷新）、流水对话框（加载/错误重试/空态/数据），演示账号无调整入口。
- **测试与验证**：新增 `test_credits_service.py`/`test_credits_api.py`/`test_credits_billing.py` 并适配既有测试；全量 pytest 真实 PG 18.6 `1814 passed, 1 skipped in 963.96s`；真实 PG18.6 `fluxcv_qa_d` v2→v3 单 worker API QA 110 项；真实 Chromium 浏览器 QA 115 项（审查修复后复跑 115 项）；规格一致性 18/18 任务、43/43 需求、219/219 场景、8/8 设计决定、规格外 0；独立只读审查 0 CRITICAL/0 WARNING/4 SUGGESTION（S1 示例占位、S2 删除确认文案已修复，S3 累计余额 int32 溢出、S4 建议任务前端交互缺自动化断言判不处理）。
- **规格同步**：脚本按需求标题匹配整块替换修改需求、逐字节比对增量、验证未点名需求与顺序不变；新建 `credits-billing` 正式规格（11 需求/45 场景），合并 `llm-management`（12/67）、`api-access-control`（15/53）、`data-storage`（8/38，迁移场景有意改写为版本 3）、`user-auth`（10/40）、`account-governance`（8/37）、`workspace-ai`（13/69）、`resume-selection`（9/48）、`gap-fill`（8/36）、`resume-import`（22/118）；同步 `backend/API.md` 第 12 节与 14 条运维路径/11 表/v3、`README.md`、`architecture.md`、`domain-model.md`（积分与计费术语）、`rules/project.md`、`rules/scopes/backend.md`。

## 验证证据

- 后端全量（真实临时 PG 18.6，`FLUXCV_TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:55600/fluxcv_test`）：`pytest -q tests` → `1814 passed, 1 skipped in 963.96s`（唯一 skip 为既有 Windows/POSIX 条件跳过 `test_model_config_service.py:191`）；迁移/隔离/启动/备份恢复 45 passed 含真实 PG18 往返与 11 表/三类流水。
- 前端：`npm run lint`（0 错误 0 警告）、`npx tsc --noEmit`、`npm run build` 通过（7 条静态路由：`/`、`/_not-found`、`/admin/accounts`、`/login`、`/register`、`/resumes`、`/workspace`）；`ai-errors.test.ts` 6 tests passed。
- 真实服务 QA：PG 18.6 v2→v3 单 worker API QA `ALL 110 CHECKS PASSED`；真实 Chromium 浏览器 QA `ALL BROWSER QA CHECKS PASSED: 115`（11 张截图仅作辅助材料未入库）。
- 安全与审查：`pip-audit -r requirements.txt` `No known vulnerabilities found`、`npm audit --omit=dev --audit-level=high` `found 0 vulnerabilities`；敏感扫描 diff/QA 日志/`llm_usage.jsonl`/`frontend/dist`/`frontend/.next` 无真实密钥、连接串、提示词、回答或管理令牌；独立只读审查 0 CRITICAL / 0 WARNING / 4 SUGGESTION；提交信息检查 `tools/check-commit-msg.sh --range b0d9793..HEAD` 退出 0。
- 规格同步自检：10 份正式规格全部 OK，无变更标题、无 TBD Purpose、无退役；归档前复核 `tasks.md` 18/18 勾选、目录齐全、目标归档目录不存在。

## 预防

- 计费/额度这类横切规则一律落在唯一入口（网关），业务层只传身份与透传错误码；新增业务 LLM 用途时同步核对 `BILLABLE_PURPOSES`、调用方是否传 `user_id` 与错误映射，并补“失败/取消不扣费、内部重试只扣一次、402 上游零调用”用例。
- 资金类账本变更必须单事务 + 行锁序（账号→钱包）+ 相对更新 + 注入失败整体回滚 + 并发无丢失测试；余额允许为负的边界写进规格，不临时改语义。
- 首次需要时开立/发放必须锁内幂等，注册不自动开立、迁移不批量发放；演示账号在余额、列表、调整、删除等所有路径保持“不开钱包、不写流水、不可调整”的统一边界。
- 新增环境变量必须同时处理启动校验、热更新显式校验、删除恢复默认与示例占位；测试覆盖默认值/边界/非法/热更新。
- 前端业务错误（如 402）不得进入鉴权失败分支；余额类跨组件刷新用显式事件并在调用成功与拒绝时通知；运维面与业务会话隔离继续由 `face` 与事件机制保证。
- 迁移版本升级时把测试硬编码的版本号、表计数、清库清单、备份/恢复快照期望与启动输出当作同一改动成组更新，保留旧版本存量升级、失败回滚与幂等用例。
- 规格同步后归档前再跑一次自检脚本核对增量与正式规格一致、任务全勾选、目录文件齐全，再 `git add` 新文件后 `git mv` 整体归档；缺 `knowledge.md` 不得归档。
