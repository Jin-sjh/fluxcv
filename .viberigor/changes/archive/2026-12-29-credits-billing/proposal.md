# Proposal

## Why

变更 A、B、C 已经补上发布底座、PostgreSQL 存储和账号治理，但 AI 能力目前没有成本与准入控制：

- 任何登录用户都可以无限调用大模型，没有余额、扣费或用量归属，公网首发后无法控制上游成本，也无法按“软件免费、按处理量收积分差价”的模式运营；
- 新用户无法获得初始体验额度，运营也无法给早期用户发放低价体验套餐或人工调整积分；
- 余额不足时没有统一的拒绝语义和界面提示，后台建议任务也无法说明失败原因；
- 演示账号、普通账号、账号删除之间没有积分数据边界，后续接入 new-api 与在线支付时缺少可信的本地积分账本。

这一步是 To C 小规模公网首发前的积分计费层：在保留现有用户名密码认证、两层门、LLM 统一网关和所有业务功能的前提下，建立自管积分账本，把现有全部业务 LLM 调用接入按 token 扣费，并补齐新用户初始额度、运维发放/查询、用户余额展示与不足提示。首发不做在线支付、订阅套餐商品、兑换码或 new-api 管理 API 对接。

## Classification

- **Type**: feature（积分账户、扣费规则与计费运营能力）
- **Level**: L3（C3 跨数据库迁移 v3、积分账本/网关计费、全部业务 LLM 调用路径、会话面与运维面接口、前端工作区与账号管理页；R3 涉及资金类积分余额一致性、全部 AI 调用准入、运维调整权限与账号删除数据；取较高 L3。阶段 2 需独立工程评审，阶段 4 按检查点分段。）

## What Changes

1. **积分账户、流水与迁移 v3**
   - 追加迁移版本 3，新建 `credit_wallets`（每个普通账号一行余额）与 `credit_transactions`（只追加的积分流水，含动作、变动积分、变动后余额、可选原因与关联用量事件标识），并为按用户和时间查询建索引；不改版本 1/2 已发布 DDL，不改变现有 9 张表的字段与存量数据。
   - 普通账号在首次需要积分账户时（读取余额、发起 AI 调用、运维查询或调整）幂等开立钱包，按 `FLUXCV_SIGNUP_CREDITS`（默认 100，整数范围 0..1,000,000）发放初始积分并写入一条 `signup` 流水，只发一次；配置为 0 时只建余额 0 钱包、不写 `signup` 流水；迁移前已存在的普通账号同样适用。演示账号（`is_demo=true`）不开钱包、不发放初始积分。
   - 运维面删除账号时，在同一事务中一并清理该用户的 `credit_wallets` 与 `credit_transactions`；`account_events` 继续保留。旧 `DELETE /api/profile/{user_id}` 仍只删除档案/点库/备份/快照，不动账号与积分。

2. **积分单位、获取与消耗规则**
   - 积分为整数，不存小数；1 积分 = 1,000 总 token（`prompt_tokens + completion_tokens`，取网关写入 `llm_usage_events` 的数值，上游未返回 usage 时沿用现有字数估算）。每次成功扣 `max(1, ceil(total_tokens / 1000))` 积分，并写入一条 `usage` 流水（记录用途、模型、token 数、关联用量事件标识，不含提示词、回答或密钥）。
   - 调用前普通账号余额必须 ≥ 1；不足时在请求上游之前拒绝，返回 HTTP 402、错误码 `INSUFFICIENT_CREDITS`、`details` 含当前余额与所需最低积分 1。调用成功后在同一数据库事务内扣减余额并追加流水；未配置、超时、上游失败、输出无效或取消均不扣费，因此不设预扣与退款动作；同一网关调用内部的重试按最终成功结果只扣一次，用户重新发起的调用另算。
   - 单次成功调用的实际扣费可能超过调用前余额，此时余额可为负；在余额恢复到 ≥ 1 之前，该账号后续普通 AI 调用一律 402 拒绝。
   - 首发积分获取途径只有新用户初始积分与运维面发放/调整；所有已登录且余额足够的普通用户都可调用现有全部 AI 功能，不按套餐、模型或用途限制权限。首发不做在线支付、订阅计划、套餐商品表、兑换码、自助充值或订单；低价体验套餐由运营人工收款后通过运维面调整接口加积分，并在原因中注明套餐。
   - 演示账号 AI 调用免扣且不检查余额；余额接口返回免扣标识；运维面不对演示账号调整积分，返回 409 `DEMO_ACCOUNT_PROTECTED`。
   - new-api 边界：fluxCV 数据库是唯一积分权威；大模型调用仍通过现有 `FLUXCV_BASE_URL`、`FLUXCV_API_KEY`、`FLUXCV_PROVIDER` 走 OpenAI 兼容接口，运维可将 Base URL 指向 new-api，但不调用 new-api 管理 API、不同步账号或额度。运维面模型连接测试（`connection_test`）不计费。

3. **全部业务 LLM 调用接入计费**
   - 选点、缺口追问/回答、经历整理（`POST /api/experience/structure`）、导入抽取和后台现有点建议任务都携带当前登录用户的 `user_id` 给网关；`POST /api/experience/structure` 增加会话身份依赖并按当前用户计费；已有路径含 `{user_id}` 的接口继续校验本人（403 `ACCESS_DENIED`）。
   - 当前活动业务用途为 5 个：`resume_selection`、`gap_fill`、`experience_structuring`、`resume_import`、`resume_import_suggestions`，全部接入计费；用途表预留的 `point_tagging` 当前没有业务调用方，不在本次计费接入范围，也不新增调用；`connection_test` 不计费。
   - 各业务模块不得把积分不足吞成 502/503，统一返回 402 `INSUFFICIENT_CREDITS`；后台建议任务创建前余额不足时直接返回 402 不创建任务；若后台执行时余额已不足，任务失败原因新增 `insufficient_credits`。
   - 网关仍是唯一 LLM 入口；用途表、超时重试、失败分类、密钥边界与用量记录（含写入失败不影响业务）保持不变；成功调用的用量事件与积分流水可按标识追溯关联。
   - 扣减余额与写入流水必须原子完成，任一步失败整体回滚，不产生只扣余额不记流水或只记流水不改余额；并发成功调用使用锁定/原子更新，避免丢失扣费。

4. **接口与两层门**
   - 会话面新增 `GET /api/credits/balance`：不需要路径 `user_id`，只返回当前会话用户的整数余额与免扣标识。
   - 运维面新增并登记到 `OPS_REQUESTS`（管理令牌的 401 `UNAUTHORIZED`、503 `ADMIN_TOKEN_NOT_CONFIGURED` 语义不变）：
     - `GET /api/admin/credits`：账号积分列表（含普通账号余额、演示账号免扣标识，字段白名单，不返回凭据）；
     - `GET /api/admin/credit-transactions?user_id=&limit=`：积分流水查询，按时间与 id 倒序，`limit` 1–200 默认 50，`user_id` 可选过滤；
     - `POST /api/admin/credits/adjust`：请求体 `{user_id, delta, reason}`，`delta` 非零整数且绝对值不超过 1,000,000，`reason` 必填非空且不超过 200 字；未知账号返回 404 `ACCOUNT_NOT_FOUND`，演示账号返回 409 `DEMO_ACCOUNT_PROTECTED`，会使普通账号余额为负的调减返回 422 `VALIDATION_ERROR` 且余额与流水不变；成功在同一事务更新余额并写入 `admin_adjust` 流水，返回更新后余额与流水。
   - 前端错误映射补充 402 `INSUFFICIENT_CREDITS` 与后台建议任务的 `insufficient_credits` 原因；402 不作为登录失效或管理令牌事件处理。

5. **前端展示与交互**
   - 工作区顶部会话操作附近显示当前用户积分余额，演示账号显示免扣标识；在页面加载、窗口重新聚焦、AI 调用/后台建议任务完成或点击刷新按钮后重新读取；读取失败显示轻量内联可重试提示，不阻断编辑。
   - 所有 AI 面板与后台建议任务遇到 402 或 `insufficient_credits` 时显示统一的“积分不足”固定中文提示，保留当前输入/历史内容，不跳转登录页、不清会话、不崩溃。
   - `/admin/accounts` 页面在既有账号列表上展示积分余额与演示免扣标识，提供“发放/调整积分”对话框（整数变动、必填原因、提交中禁用、成功后刷新、内联错误）及流水查看；演示账号不提供调整入口。既有账号治理动作、管理令牌门禁与跨标签行为不变，不新增前端路由。

## Existing Behavior To Preserve

- **账号与鉴权**：用户名 + 密码注册/登录/登出/修改密码的路径、请求响应字段、状态码与错误码不变；JWT payload `{sub, ver, sid, exp}`、7 天有效期、密码版本与活跃会话校验不变；停用或删除账号仍立即拒绝登录和既有 JWT；登录/注册内存滑动窗口限流与 429 `RATE_LIMITED` 不变；演示账号仍只在运行时开关启用时登录，仍可停用/解封但不可删除，启动不自动解封。
- **两层门隔离**：`PUBLIC_REQUESTS` 与公开 GET 图样保持原样；运维面精确路径集合继续拒绝其他 `/api` 路径走管理令牌或会话混用；运维面未配置令牌返回 503 `ADMIN_TOKEN_NOT_CONFIGURED`、令牌错误返回 401 `UNAUTHORIZED`；业务接口 401 触发前端会话失效跳转登录页、运维面 401/503 保留管理令牌事件且不触碰业务会话；`ensure_own_identity` 的 403 `ACCESS_DENIED` 语义不变；前端 `localStorage` 键名不变。
- **LLM 网关契约**：所有大模型调用仍只经 `llm_gateway`；7 个用途（含 `connection_test`）的模型来源、超时、重试次数、温度、环境变量覆盖和非法配置拒绝不变；失败分类与固定中文提示（`not_configured`/`timeout`/`upstream_error`/`invalid_output`）不变，除新增积分不足 402 外不改变既有错误语义；密钥只在服务端读取，不出现在响应、日志、用量或流水；用量字段、估算标记、费用估算、`summarize` 结构及“用量写入失败不影响业务结果”不变；管理员连接测试仍不计费。
- **业务接口**：选点、缺口追问/回答、经历整理、导入抽取/保存/确认、后台建议任务、点库/标签/档案/快照/导出等现有成功响应结构和既有失败码不变；后台建议任务仍为进程内单 worker 有界 TTL、不保存原文或上游错误文本，除新增失败原因 `insufficient_credits` 外状态与响应结构不变。
- **存储与数据**：PostgreSQL 18 单实例运行时存储不变，`psycopg` 仍只允许在 `app/db/connection.py` 导入；版本化迁移仍由 advisory lock 串行、单事务原子应用并写 `schema_migrations`；JSONB 文档结构与按 `created_at` 恢复顺序不变；旧 `DELETE /api/profile/{user_id}` 只删档案/点库/备份/快照；运维面删除账号仍清理 `accounts` 与既有业务数据并在失败时整体回滚、保留 `account_events`；`account_events.retention` 行为不变；测试库 `_test` 保护、逐测试清库与真实 PG 备份恢复脚本行为不变（表列表随 v3 扩展）。
- **前端既有页面**：`/`、`/login`、`/register`、`/workspace`、`/resumes` 与 `/admin/accounts` 既有功能、URL 与 `?tab=` 行为不变；静态导出仍不新增业务路由；管理页既有列表/停用/解封/撤销/删除、错误与提交中状态、键盘可达和窄屏不横向溢出保持。

## Acceptance Criteria

1. **迁移 v3 与存储基线**：空库迁移到版本 3 得到 11 张表（原 9 张 + `credit_wallets` + `credit_transactions`），`schema_migrations` 记录 1/2/3；版本 2 库原地升级保留全部存量账号、治理列/事件、JSONB 文档与用量行；重复迁移幂等；任一语句失败整次回滚且不残留新表/新版本；迁移/隔离/启动/备份相关测试硬编码表清单与版本断言同步，真实 PostgreSQL 18 `pg_dump`/`pg_restore` 往返包含新表。
2. **初始积分与钱包**：新注册普通账号首次读取余额（或首次 AI 调用/运维查询）得到 `FLUXCV_SIGNUP_CREDITS` 积分（默认 100），流水恰有一条 `signup`；已有普通账号首次同样只发一次；配置为 0 时余额 0 且无 `signup` 流水；并发首次访问不会重复发放；演示账号不开钱包、余额接口返回免扣标识且无初始发放。
3. **成功扣费与失败免扣**：普通账号每次成功业务 LLM 调用扣 `max(1, ceil(total_tokens/1000))` 积分并恰写一条 `usage` 流水，5 个活动业务用途（`resume_selection`、`gap_fill`、`experience_structuring`、`resume_import`、`resume_import_suggestions`）均生效，`point_tagging` 当前无业务调用方不纳入本次接入，`connection_test` 不扣费；上游未返回 usage 时按估算 token 扣费；同一调用内部重试只扣一次；`not_configured`、`timeout`、`upstream_error`、`invalid_output` 与取消均不扣费、不写 `usage` 积分流水；首次准入仍可按 AC2 开立钱包并写一条 `signup`（余额不变）。
4. **余额不足语义**：普通账号余额 < 1 时调用任一 AI 接口在调用上游前返回 402 `INSUFFICIENT_CREDITS`，`details` 含当前余额与所需最低积分，上游被调用次数为 0、无积分扣减（首次准入若尚未开立钱包会按 AC2 开立，余额判定基于开立后的余额）；选点、缺口追问/回答、经历整理、导入抽取均原样返回 402 而非 502/503；后台建议任务创建时余额不足返回 402 且不创建任务，执行时余额不足任务状态为 failed 且 `reason=insufficient_credits`；运维调增到 ≥ 1 后可正常调用。
5. **余额一致性与并发**：余额扣减与流水写入在同一事务，注入任一步失败后余额与流水均保持调用前状态；并发成功调用后余额等于初始值减各次扣费之和、流水条数与扣费总额一致，无丢失更新；单次实际扣费超过余额时允许余额为负并按规则阻止后续调用直到余额 ≥ 1。
6. **运维面积分接口**：三个运维接口沿用既有管理令牌语义——服务端未配置管理令牌返回 503 `ADMIN_TOKEN_NOT_CONFIGURED`，缺失或错误管理令牌返回 401 `UNAUTHORIZED`，且不影响业务会话；`GET /api/admin/credits` 返回字段白名单含余额与免扣标识；`GET /api/admin/credit-transactions` 按时间和 id 倒序、limit 边界校验（1–200，默认 50）、支持 `user_id` 过滤；`POST /api/admin/credits/adjust` 正负调整均原子更新余额并写带必填原因的流水，未知账号 404、演示账号 409、非法 delta/reason 422、调减超过余额 422 且余额与流水不变。
7. **账号删除与兼容**：运维删除普通账号在同一事务清除其钱包、积分流水与既有业务数据，保留治理事件，任一步失败整体回滚；删除演示账号仍 409；旧 `DELETE /api/profile/{user_id}` 不影响账号、钱包与流水；被停用/删除账号的旧会话访问余额接口仍 401。
8. **用户端界面**：工作区顶部显示当前积分余额（演示账号显示免扣标识），加载/聚焦/刷新/成功 AI 调用后更新；积分不足时各 AI 面板与后台建议任务显示统一中文提示且保留输入，不触发登录跳转或管理令牌事件；余额接口失败显示轻量可重试提示且不妨碍编辑；静态构建通过且既有页面不回归。
9. **管理页界面**：`/admin/accounts` 展示普通账号余额与演示免扣标识，可完成发放（调增）与调减并展示更新后余额、查看流水；原因必填、整数校验、提交中禁用、成功后刷新、失败内联可见，演示账号无调整入口；既有治理动作与跨标签/401/503 管理令牌行为不变；前端 `lint`、`tsc --noEmit`、`build` 通过。
10. **new-api 与商业边界**：不新增在线支付、订阅、套餐商品表、兑换码、订单或 new-api 管理 API 调用；现有 Base URL/API Key/Provider 配置指向任何 OpenAI 兼容端点（包括本地桩或 new-api）时调用与计费规则成立；新增配置 `FLUXCV_SIGNUP_CREDITS`（默认 100，整数 0..1,000,000）仅在示例文件写占位/默认说明，非法值（负数、非整数、超上限或非法文本）启动即拒绝且不输出密钥。
11. **回归与质量门禁**：后端全量 pytest 通过（仅已有条件 skip），既有认证/鉴权/门禁/LLM/存储/业务功能测试无新增失败；真实 PostgreSQL 单 worker API 与真实浏览器 QA 覆盖计费、余额不足、运维调整和管理页；独立只读代码审查处理完毕，提交信息检查通过；无敏感数据/提示词/密钥进入登录、流水、测试或日志。
12. **规格与文档同步（阶段 6）**：正式规格新建 `credits-billing` 并同步 `llm-management`、`api-access-control`、`data-storage`、`user-auth`、`account-governance`、`workspace-ai`、`resume-selection`、`gap-fill`、`resume-import`；`backend/API.md`、`README.md`、架构/术语、环境变量示例与项目规则同步 11 张表、v3 迁移、新接口、402 错误与积分规则。

## Capabilities

### New Capabilities

- `credits-billing`: 自管积分钱包与流水、新用户初始额度、按 token 的 AI 扣费与余额不足拒绝、运维积分查询/调整、用户余额展示与统一不足提示。

### Modified Capabilities

- `llm-management`: 新增积分计费要求并修改统一调用入口、输出校验与失败分类、用量记录、现有行为不变（业务调用绑定当前用户并扣费/402，用量与流水关联；既有用途、密钥、用量与连接测试不变）。
- `api-access-control`: 修改受保护接口需要管理令牌、业务接口需要登录会话、请求身份与会话一致（登记积分会话接口与三个运维积分接口）。
- `data-storage`: 修改数据库表与写入原子性、数据库迁移与版本记录、测试数据库隔离、数据库备份脚本、数据库恢复脚本（11 张表、迁移 v3、账本原子更新与备份恢复覆盖）。
- `user-auth`: 修改账号注册、预置演示账号（普通账号初始积分与演示账号免扣）。
- `account-governance`: 修改删除账号与数据、演示账号治理约束、前端账号管理页（删除一并清积分数据、演示账号不可调整、管理页积分展示与操作）。
- `workspace-ai`: 修改导入抽取接口契约、AI 错误提示不泄露输入与上游（经历整理按当前会话用户计费、402 积分不足提示与工作区余额展示）。
- `resume-selection`: 修改 LLM 失败的处理（新增 402 `INSUFFICIENT_CREDITS` 原样返回）。
- `gap-fill`: 修改 LLM 失败（新增 402 `INSUFFICIENT_CREDITS` 原样返回）。
- `resume-import`: 修改抽取失败与错误分类、现有点建议后台任务（新增 402 与 `insufficient_credits` 失败原因）。

## Impact

- **后端**：`db/migrations.py` 追加 v3；新增积分服务/模型/路由与异常；`llm_gateway`、`llm_usage` 接入计费上下文并修改全部业务调用方（`modules/resume_selection`、`modules/gap_fill`、`modules/data_entry/experience_service`、`modules/resume_import/service`、`suggestion_tasks`）及路由层身份传递；`security.OPS_REQUESTS` 增加 3 条运维路径；`services/accounts.py` 删除账号事务增加积分表；`config.py` 增加 `FLUXCV_SIGNUP_CREDITS`；`models` 与 `exceptions.py` 增加积分错误/请求模型；测试夹具、迁移/隔离/启动/备份硬编码表清单与大量 LLM 打桩测试需要补用户/钱包上下文。
- **前端**：`types/index.ts` 与 `lib/api-client.ts` 增加积分接口类型与调用（会话面/运维面）、错误映射与余额刷新触发；工作区头部与各 AI 面板/导入任务增加余额展示与 402/`insufficient_credits` 提示；`admin-accounts-view.tsx` 增加余额、调整对话框与流水视图；不新增页面/路由，静态导出路由保持 7 个。
- **数据与运维**：数据库从 9 张表/迁移 v2 升到 11 张表/迁移 v3；`tools/backup-db.sh`/`restore-db.sh` 与快照测试覆盖新表；环境变量示例新增 `FLUXCV_SIGNUP_CREDITS`；运维需用新接口按人工收款结果发放体验套餐积分。
- **外部与后续**：不引入支付、套餐商品或 new-api 管理接口；上游可以是任意 OpenAI 兼容服务（含 new-api），现有 Base URL/Key 配置和 `llm_adapter` 厂商档案不变；后续在线支付/套餐购买/兑换码作为独立变更接入本地积分账本。
