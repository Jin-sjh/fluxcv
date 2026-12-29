# credits-billing Specification

## Purpose

为 To C 小规模公网服务提供自管积分账本：普通账号首次需要时获得初始积分，成功的业务 LLM 调用按总 token 扣费并原子写入积分流水，余额不足时统一拒绝，运维可查询余额/流水并人工调整积分，演示账号免扣。

## Requirements

### Requirement: 积分单位与初始积分配置
积分 SHALL 为整数（不存小数），1 积分 = 1,000 总 token。`FLUXCV_SIGNUP_CREDITS` SHALL 控制普通账号首次开立钱包的初始积分：默认 100，整数范围 0..1,000,000。启动时非法值（负数、非整数、超上限或非法文本）MUST 拒绝启动；运行中 `.env` 热更新非法值 MUST 记录警告并保留上一有效值，删除配置后恢复默认 100。配置为 0 时只建余额 0 钱包、不写 `signup` 流水；钱包开立后不受配置变更影响，不追发或追扣。

#### Scenario: 默认初始积分为 100
- **WHEN** 未设置 `FLUXCV_SIGNUP_CREDITS` 且普通账号首次开立钱包
- **THEN** 钱包余额为 100，且写入一条 `action=signup`、`delta=100`、`balance_after=100` 的积分流水

#### Scenario: 配置为 0 只建钱包
- **WHEN** `FLUXCV_SIGNUP_CREDITS=0` 且普通账号首次开立钱包
- **THEN** 创建余额 0 的钱包，不写入任何 `signup` 积分流水

#### Scenario: 非法配置被拒绝或忽略
- **WHEN** 启动时 `FLUXCV_SIGNUP_CREDITS` 为 -1、`abc` 或 1000001；或运行中把 `.env` 改为这些非法值
- **THEN** 启动被拒绝且不输出密钥；运行中热更新记录警告并保留之前有效值，其余合法配置照常生效

#### Scenario: 配置变更不追发
- **GIVEN** 普通账号钱包已按初始值 100 开立
- **WHEN** 把 `FLUXCV_SIGNUP_CREDITS` 改为 500 后再次读取余额或调用
- **THEN** 余额保持 100，不补发积分、不新增 `signup` 流水

### Requirement: 钱包首次开立与幂等发放
普通账号在首次需要积分数据时（读取余额、AI 调用准入、运维积分列表查询、运维积分调整）SHALL 幂等开立 `credit_wallets` 行并按当时 `FLUXCV_SIGNUP_CREDITS` 发放一次初始积分；初始积分大于 0 时同事务写入一条 `action=signup` 流水，等于 0 时不写流水。注册只创建账号、迁移不批量发放，存量普通账号升级后同样在首次需要时发放。并发首次访问 MUST NOT 重复发放或产生两条 `signup`。演示账号（`is_demo=true`）任何路径都不开钱包、不发放初始积分。

#### Scenario: 首次读取余额发放初始积分
- **WHEN** 普通账号首次请求余额或首次执行 AI 调用准入
- **THEN** 创建钱包并恰有一条 `signup` 流水；再次读取或调用不重复发放

#### Scenario: 并发首次访问只发放一次
- **WHEN** 多个并发请求同时为同一普通账号首次读取余额或首次准入
- **THEN** 钱包只有一行、余额为配置的初始值、`signup` 流水恰有一条

#### Scenario: 存量普通账号升级后发放
- **GIVEN** 迁移版本 2 库中已存在普通账号且没有钱包
- **WHEN** 升级到版本 3 后该账号首次需要积分数据
- **THEN** 按其首次需要时的 `FLUXCV_SIGNUP_CREDITS` 开立钱包并发放一次初始积分

#### Scenario: 演示账号不开钱包
- **WHEN** 演示账号读取余额、执行 AI 调用或出现在运维积分列表
- **THEN** `credit_wallets` 中没有该账号行，不发放积分，余额接口与列表返回 `exempt=true`

### Requirement: 成功扣费规则与流水
普通账号对 5 个活动业务用途（`resume_selection`、`gap_fill`、`experience_structuring`、`resume_import`、`resume_import_suggestions`）的网关调用成功（`outcome=ok`）且携带当前登录用户时 SHALL 扣费：`cost = max(1, ceil(total_tokens / 1000))`，`total_tokens` 取用量行归一化值（优先上游 `total_tokens`，缺失时用 token 明细或在无 usage 时按既有字数估算并标 `tokens_estimated`）。扣费 MUST 写一条 `action=usage`、`delta=-cost`、`balance_after`、`purpose`、`model`、`total_tokens` 与 `usage_event_id` 的流水并关联用量行，不含提示词、回答或密钥。同一网关调用内部重试只扣一次；`connection_test` 不计费；`point_tagging` 无业务调用方、不新增调用也不纳入计费；用户重新发起的调用各自计费。

#### Scenario: 按总 token 扣费并写流水
- **WHEN** 普通账号对 `resume_selection` 成功调用，用量行 `total_tokens=2500`
- **THEN** 扣 3 积分，余额减 3，恰写一条 `usage` 流水且 `delta=-3`、`balance_after` 为扣后余额、`purpose=resume_selection`、`total_tokens=2500`、`usage_event_id` 等于该用量行 id

#### Scenario: 无 usage 按估算扣费与最少 1 分
- **WHEN** 上游未返回 usage 或归一化后 `total_tokens` 为 0
- **THEN** 无 usage 时沿用既有估算并标 `tokens_estimated` 后计费；0 token 仍至少扣 1 积分

#### Scenario: 内部重试只扣一次
- **WHEN** 一次网关调用因可重试错误重试一次后成功
- **THEN** 只按最终成功响应扣一次费并只写一条 `usage` 流水

#### Scenario: 五个活动用途均计费
- **WHEN** 分别通过选点、缺口追问/回答、经历整理、导入抽取和后台建议任务成功调用大模型
- **THEN** 每个用途都按当前登录用户扣费并写对应 `usage` 流水

#### Scenario: 连接测试与预留用途不计费
- **WHEN** 运维面调用连接测试（`connection_test`），或调用网关时用途为 `point_tagging` 且未传用户标识
- **THEN** 不扣余额、不写积分流水，仅按既有规则记录用量

#### Scenario: 演示账号免扣
- **WHEN** 演示账号成功调用任一活动用途
- **THEN** 不扣余额、不写积分流水、不创建钱包，用量照常记录

#### Scenario: 选点多次调用分别扣费
- **WHEN** 普通账号余额足够时一次简历选点请求内部完成 3 次成功网关调用
- **THEN** 每次调用各扣一次费并各写一条 `usage` 流水

### Requirement: 失败与取消不扣费
网关调用最终结果为非 `ok`（`not_configured`、`timeout`、`upstream_error`、`invalid_output`、`cancelled` 等）时 MUST NOT 扣减余额、MUST NOT 写 `usage` 积分流水，继续按既有规则写用量行（用量写入失败不影响业务结果）。失败调用若首次触发准入，仍可按上文开立钱包并写一条 `signup`（余额不变）；之后同一账号的失败调用不写任何积分流水。

#### Scenario: 未配置或上游失败不扣费
- **WHEN** 普通账号调用时返回 `not_configured`、`timeout`、`upstream_error` 或 `invalid_output`
- **THEN** 余额与已有 `usage` 流水不变，仅按既有规则写入失败用量行

#### Scenario: 取消不扣费
- **WHEN** 网关调用被取消
- **THEN** 不扣余额、不写 `usage` 流水

#### Scenario: 首次失败只留初始发放
- **GIVEN** 普通账号尚未开立钱包
- **WHEN** 其首次 AI 调用因上游失败结束
- **THEN** 可能已开立钱包并写一条 `signup`（余额不变），但不写 `usage` 流水、不扣费；再次失败不再新增任何积分流水

### Requirement: 余额不足准入与 402 语义
普通账号调用任一可计费业务 AI 接口前 SHALL 由网关执行余额准入：余额小于 1 时 MUST 在发起上游请求前抛 `InsufficientCredits` 并返回 HTTP 402、错误码 `INSUFFICIENT_CREDITS`、固定消息「积分不足，请联系管理员调整后再试」、`details` 含当前余额 `balance` 与 `required: 1`，不写用量事件、不写 `usage` 积分流水、不扣余额（首次准入若尚未开立钱包按上文开立）。演示账号免扣且不检查余额。单次成功扣费允许使余额为负；在运维调增至 ≥1 前后续调用一律 402 拒绝。各业务包装层 MUST 原样返回 402，MUST NOT 吞成 502/503；后台建议任务创建时不足 402 且不创建任务，执行时不足以 `failed` 且 `reason=insufficient_credits` 结束。

#### Scenario: 余额 0 在调用上游前被拒绝
- **GIVEN** 普通账号余额为 0 或负数
- **WHEN** 调用任一可计费 AI 接口
- **THEN** 返回 402 `INSUFFICIENT_CREDITS`，`details` 含 `balance` 与 `required: 1`，上游调用次数为 0，无 `usage` 流水

#### Scenario: 业务入口原样透传 402
- **WHEN** 余额不足时分别调用选点、缺口追问/回答、经历整理与导入抽取接口
- **THEN** 均返回 402 `INSUFFICIENT_CREDITS`，而不是 502 `LLM_FAILED` 或 503

#### Scenario: 余额为负后阻断直到调增至至少 1
- **GIVEN** 一次成功扣费后普通账号余额为 -2
- **WHEN** 再次调用 AI 接口，随后运维调增 3 积分
- **THEN** 调增前返回 402 `INSUFFICIENT_CREDITS`；调增至余额 1 后可正常调用

#### Scenario: 演示账号不受余额限制
- **WHEN** 演示账号（无钱包）调用任一计费接口
- **THEN** 正常调用且不扣费

#### Scenario: 建议任务创建与执行的 402 语义
- **WHEN** 普通账号余额小于 1 时创建后台建议任务，或任务执行时余额已不足
- **THEN** 创建请求返回 402 且不创建任务、不调用模型；执行中不足时任务终态为 `failed`、`reason=insufficient_credits`

### Requirement: 用量与扣费原子事务
成功计费调用的 `llm_usage_events` 行插入、余额扣减与 `usage` 积分流水写入 MUST 在同一 PostgreSQL 事务内提交或整体回滚；任一步失败（含约束冲突或注入错误）MUST NOT 留下部分状态（余额不变、无流水、该事务用量行不存在），网关只记录不含提示词、回答、密钥或连接串的异常类型日志，业务结果仍正常返回。`credit_transactions.usage_event_id` 上的部分唯一索引 MUST 保证一条用量事件至多对应一条 `usage` 流水。

#### Scenario: 注入用量写入失败整体回滚
- **WHEN** 成功调用后事务内插入用量行失败
- **THEN** 余额保持调用前值、无 `usage` 流水、无该用量行，业务调用仍返回成功结果

#### Scenario: 注入余额更新或流水写入失败整体回滚
- **WHEN** 事务内余额更新或流水插入失败
- **THEN** 余额、流水与该事务用量行均保持调用前状态，业务结果仍正常返回

#### Scenario: 用量事件唯一关联一条流水
- **WHEN** 尝试为同一 `usage_event_id` 再写入一条 `usage` 流水
- **THEN** 数据库唯一索引拒绝写入

### Requirement: 并发扣费一致性
钱包读取与变更 SHALL 通过账户行锁与钱包行锁（锁顺序账户 → 钱包）及数据库相对更新保证一致；并发成功调用后最终余额 MUST 等于初始余额减去各次扣费之和，流水条数与扣费总额一致，`usage_event_id` 唯一且 `balance_after` 与最终余额一致，MUST NOT 丢失更新。并发首次访问 MUST NOT 重复发放。

#### Scenario: 并发成功调用无丢失扣费
- **WHEN** 同一普通账号并发执行多次成功计费调用
- **THEN** 最终余额 = 初始余额 - Σ每次扣费，`usage` 流水条数与 Σ扣费一致，`balance_after` 链与最终余额一致

### Requirement: 会话面余额接口
系统 SHALL 提供 `GET /api/credits/balance`（需要有效登录会话，见 `api-access-control`）：只依据会话身份返回当前用户余额，不接受客户端指定用户，不要求路径 `user_id`。响应 200 为 `{"balance": 整数或 null, "exempt": 布尔}`；普通账号返回当前整数余额且 `exempt=false`（首次读取按上文开立钱包），演示账号返回 `balance=null`、`exempt=true` 且不创建钱包；被停用或删除账号的旧会话返回 401；仅带管理令牌访问 MUST 返回 401；响应不含任何凭据。

#### Scenario: 普通账号首次读取余额
- **WHEN** 已登录普通账号首次请求 `GET /api/credits/balance`
- **THEN** 返回 200 `{"balance": 100, "exempt": false}`，并开立钱包、写一条 `signup` 流水

#### Scenario: 演示账号返回免扣标识
- **WHEN** 已登录演示账号请求 `GET /api/credits/balance`
- **THEN** 返回 200 `{"balance": null, "exempt": true}`，不创建钱包

#### Scenario: 只返回本人余额
- **WHEN** 用户携带查询参数或请求体中的其他 `user_id` 请求余额接口
- **THEN** 仍只返回会话身份对应余额；不读取或返回他人余额

#### Scenario: 停用、删除账号或仅管理令牌被拒绝
- **WHEN** 被停用或删除账号的旧会话，或不带会话仅带管理令牌请求余额接口
- **THEN** 返回 401 `UNAUTHORIZED`，不返回余额

### Requirement: 运维积分列表
系统 SHALL 提供 `GET /api/admin/credits`（管理令牌运维面接口）：返回 `{"accounts": [...], "total": N}`，按账号 `created_at` 倒序、`user_id` 升序排列；每项为字段白名单 `{user_id, username, status, is_demo, exempt, balance, created_at}`。普通账号 `balance` 为整数、`exempt=false`（首次查询会为其幂等开立钱包并发放初始积分）；演示账号 `balance=null`、`exempt=true`、`is_demo=true` 且不创建钱包。响应 MUST NOT 包含 `password_hash`、`password_version`、`active_sessions`、管理令牌或任何凭据；任一事务步骤失败整次回滚。

#### Scenario: 列出普通与演示账号积分
- **GIVEN** 存在普通账号与演示账号
- **WHEN** 带有效管理令牌请求 `GET /api/admin/credits`
- **THEN** 返回 200，按创建时间倒序、`user_id` 升序；普通账号显示整数余额，演示账号显示 `balance=null`、`exempt=true`

#### Scenario: 首次列表查询开立钱包
- **WHEN** 带有效管理令牌首次请求积分列表且存在尚未开立钱包的普通账号
- **THEN** 为该普通账号开立钱包并发放一次初始积分，响应返回提交后的余额

#### Scenario: 列表不泄露凭据
- **WHEN** 检查 `GET /api/admin/credits` 响应
- **THEN** 字段仅含白名单项，不出现密码哈希、密码版本、活跃会话、会话令牌或管理令牌

### Requirement: 运维积分流水查询
系统 SHALL 提供 `GET /api/admin/credit-transactions`（管理令牌运维面接口）：返回 `{"transactions": [...], "count": N}`，按 `created_at` 倒序、`id` 倒序排列。查询参数 `limit` SHALL 为 1–200 的整数、默认 50；`user_id` 可选，提供时须匹配 `^[A-Za-z0-9_-]{1,64}$`；越界或非法参数返回 422 且不返回流水数据（`user_id` 格式非法返回 `VALIDATION_ERROR` 且 `details.field=user_id`），合法但无记录或账号不存在返回空列表与 `count=0`。每条为字段白名单 `{id, user_id, action, delta, balance_after, reason, purpose, model, total_tokens, usage_event_id, created_at}`，`action` 为 `signup`、`usage` 或 `admin_adjust`，不含提示词、回答、密钥或管理令牌。

#### Scenario: 按时间与 id 倒序返回流水
- **GIVEN** 同一账号有多条 `signup`、`usage`、`admin_adjust` 流水
- **WHEN** 带有效管理令牌请求流水查询
- **THEN** 返回按 `created_at` 倒序、同时间按 `id` 倒序的流水，字段仅含白名单项

#### Scenario: 条数与时间相同都稳定排序
- **WHEN** 多条流水创建时间相同且使用不同 `limit` 查询
- **THEN** 结果顺序按 `id` 倒序且截取前 `limit` 条

#### Scenario: limit 边界与默认值
- **WHEN** 分别不带 `limit`、`limit=1`、`limit=200`、`limit=0`、`limit=201` 或 `limit=abc` 查询
- **THEN** 默认返回最多 50 条；1 与 200 合法；0、201、非整数返回 422 且不返回流水数据

#### Scenario: user_id 过滤与非法值
- **WHEN** 提供合法 `user_id` 过滤，并提供不存在的合法 `user_id`，或提供非法格式 `user_id`
- **THEN** 合法过滤只返回该账号流水；不存在返回空列表与 `count=0`；非法格式返回 422 `VALIDATION_ERROR` 且 `details.field=user_id`

#### Scenario: 流水不泄露敏感内容
- **WHEN** 检查流水查询响应
- **THEN** 不出现提示词、回答、密钥、连接串或管理令牌

### Requirement: 运维积分调整
系统 SHALL 提供 `POST /api/admin/credits/adjust`（管理令牌运维面接口），请求体为 `{"user_id": 字符串, "delta": 严格整数, "reason": 字符串}` 且禁止多余字段。`delta` MUST 非零且绝对值不超过 1,000,000；`reason` 去首尾空白后 MUST 非空且不超过 200 字；`user_id` 须符合账号 id 格式；不合法返回 422（`user_id` 格式非法、`delta` 为零或越界、`reason` 非法返回 `VALIDATION_ERROR` 且 `details.field` 指明字段；非整数/布尔 `delta` 或多余字段按请求校验 422）。未知账号返回 404 `ACCOUNT_NOT_FOUND`；演示账号返回 409 `DEMO_ACCOUNT_PROTECTED`（消息「演示账号不可调整积分」）；`delta < 0` 且当前余额 + `delta` < 0 时返回 422 `VALIDATION_ERROR`（`details.field=delta`）并整体回滚（余额、流水与首次开立均不变）。成功时在同一事务内更新余额并写一条 `action=admin_adjust` 流水（`delta`、`balance_after`、去除首尾空白的 `reason`），返回 200 `{"success": true, "balance": 调整后余额, "transaction": 流水}`；正调整允许从负余额继续为负。

#### Scenario: 调增积分并写入流水
- **WHEN** 带有效管理令牌对普通账号提交 `delta=50`、`reason="体验套餐 A"`
- **THEN** 返回 200，余额增加 50，新增一条 `admin_adjust` 流水 `delta=50`、`balance_after` 为新余额、`reason="体验套餐 A"`，响应含新余额与流水

#### Scenario: 调减积分
- **WHEN** 普通账号余额为 100，提交 `delta=-30` 与合法原因
- **THEN** 返回 200，余额变为 70，新增一条 `admin_adjust` 流水 `delta=-30`、`balance_after=70`

#### Scenario: 首次开立与调整同事务
- **WHEN** 对尚未开立钱包的普通账号提交合法调增
- **THEN** 同一事务内开立钱包、发放初始积分（按配置写 `signup`）并写入 `admin_adjust`，响应返回最终余额

#### Scenario: 调减导致负余额被拒绝且不留痕迹
- **GIVEN** 普通账号余额为 10 且尚无钱包以外的调整记录
- **WHEN** 提交 `delta=-20` 与合法原因
- **THEN** 返回 422 `VALIDATION_ERROR` 且 `details.field=delta`；余额仍为 10，不新增 `admin_adjust` 流水，首次开立与 `signup` 也回滚不提交

#### Scenario: 未知账号与演示账号
- **WHEN** 对不存在的 `user_id` 调整，或对演示账号调整
- **THEN** 分别返回 404 `ACCOUNT_NOT_FOUND` 与 409 `DEMO_ACCOUNT_PROTECTED`，不修改任何数据、不写流水

#### Scenario: 非法调整输入被拒绝
- **WHEN** 提交 `delta=0`、`delta=1000001`、非整数或布尔 `delta`、空白/超 200 字 `reason` 或多余字段
- **THEN** 返回 422，余额与流水不变