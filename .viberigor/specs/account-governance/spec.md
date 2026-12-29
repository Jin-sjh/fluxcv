# account-governance Specification

## Purpose

运维面账号治理：在保留用户名密码认证与登录会话契约的前提下，提供账号状态（启用/停用）、账号列表与治理事件查询、停用/解封/撤销全部会话/删除账号及数据，并通过前端 `/admin/accounts` 页面让运营在浏览器中完成操作与留痕查看。

## Requirements

### Requirement: 账号列表
系统 SHALL 提供 `GET /api/admin/accounts`（管理令牌运维面接口），返回全部账号的公开元数据：`user_id`、`username`、`status`（`active` 或 `disabled`）、`is_demo`、`created_at`、`disabled_at`、`disabled_reason` 与 `active_session_count`（活跃会话数量）。结果 MUST 按 `created_at` 倒序、`user_id` 升序稳定排序，响应形如 `{"accounts": [...], "total": N}`，且 MUST NOT 包含 `password_hash`、`password_version`、任何会话令牌或 `active_sessions` 原始列表。

#### Scenario: 列出账号与状态
- **GIVEN** 存在启用账号与已停用账号（含演示账号）
- **WHEN** 带有效管理令牌请求 `GET /api/admin/accounts`
- **THEN** 返回 200，包含全部账号及各自状态、演示标识、创建时间、停用信息与活跃会话数，按创建时间倒序、`user_id` 升序排列

#### Scenario: 列表不泄露凭据
- **WHEN** 检查 `GET /api/admin/accounts` 响应
- **THEN** 响应中不出现 `password_hash`、密码哈希值、活跃会话标识或管理令牌

### Requirement: 治理事件查询
系统 SHALL 提供 `GET /api/admin/account-events`（管理令牌运维面接口），按 `created_at` 倒序、`id` 倒序返回治理事件，每条含 `id`、`user_id`、`username`、`action`（`disable`、`enable`、`revoke_sessions` 或 `delete`）、`reason` 与 `created_at`；响应形如 `{"events": [...], "count": N}`。查询参数 `limit` SHALL 为 1–200 的整数，默认 50；越界或非整数 MUST 返回 422。响应 MUST NOT 包含密码哈希、会话令牌、管理令牌或数据库连接串。

#### Scenario: 按时间倒序返回治理事件
- **GIVEN** 已对多个账号执行停用、解封、撤销会话与删除
- **WHEN** 带有效管理令牌请求 `GET /api/admin/account-events`
- **THEN** 返回 200，事件按时间从新到旧排列，包含目标 `user_id`、用户名、动作、时间与可选原因

#### Scenario: 条数上限校验
- **WHEN** 带有效管理令牌以 `limit=0`、`limit=201` 或 `limit=abc` 请求 `GET /api/admin/account-events`
- **THEN** 返回 422，不返回事件数据

### Requirement: 停用账号
系统 SHALL 提供 `POST /api/admin/accounts/disable`（管理令牌运维面接口），请求体为 `{"user_id": 字符串, "reason": 可选字符串}`。对存在且处于启用状态的账号，MUST 在单个事务中把 `status` 置为 `disabled`、记录停用时间与原因、递增 `password_version` 并清空 `active_sessions`，同时写入一条 `action` 为 `disable` 的治理事件，返回 200 与 `{"success": true, "changed": true, "account": {...}}`，其中 `account` 反映动作后的状态、停用信息与活跃会话数。账号已处于停用状态时 SHALL 保持原停用时间/原因与密码版本不变，返回 `changed: false` 且不写重复事件，`account` 反映当前状态。停用账号（含演示账号）此前签发的所有 JWT 访问业务接口 MUST 立即返回 401 `UNAUTHORIZED`；用正确密码登录 MUST 返回 401 `INVALID_CREDENTIALS` 与统一提示、不签发会话并计入登录失败限流；同用户名注册 MUST 仍返回 409 `USERNAME_TAKEN`。账号不存在返回 404 `ACCOUNT_NOT_FOUND`；非法 `user_id` 或超过 200 字符的原因返回 422 `VALIDATION_ERROR`。

#### Scenario: 停用后状态与会话立即失效
- **GIVEN** 启用账号拥有多个活跃会话，且某旧会话令牌可访问业务接口
- **WHEN** 带管理令牌请求停用该账号并附原因
- **THEN** 返回 200 且 `changed` 为 true，响应 `account` 与随后列表中该账号的状态、停用信息、活跃会话数一致（状态 `disabled`、活跃会话数 0）；账号状态为 `disabled`，停用时间与原因已记录，`password_version` 递增，`active_sessions` 为空；该账号此前所有 JWT 访问业务接口返回 401 `UNAUTHORIZED`；正确密码登录返回 401 `INVALID_CREDENTIALS`、不签发令牌且计为一次登录失败；同用户名注册返回 409 `USERNAME_TAKEN`

#### Scenario: 重复停用幂等
- **WHEN** 对已停用账号再次请求停用
- **THEN** 返回 200 且 `changed` 为 false，停用时间、停用原因与 `password_version` 保持不变，治理事件不新增重复记录

#### Scenario: 停用不存在的账号
- **WHEN** 带管理令牌请求停用不存在的 `user_id`
- **THEN** 返回 404，错误码 `ACCOUNT_NOT_FOUND`

#### Scenario: 停用演示账号
- **WHEN** 带有效管理令牌请求停用演示账号
- **THEN** 请求成功，演示账号状态变为 `disabled` 并写入治理事件

### Requirement: 解封账号
系统 SHALL 提供 `POST /api/admin/accounts/enable`（管理令牌运维面接口），请求体为 `{"user_id": 字符串, "reason": 可选字符串}`。对存在且处于停用状态的账号，MUST 把 `status` 恢复为 `active` 并清空停用时间与原因，不修改密码哈希与 `password_version`、不恢复旧会话，并写入一条 `action` 为 `enable` 的治理事件，返回 200 与 `{"success": true, "changed": true, "account": {...}}`；解封后旧 JWT 仍无效，用户用原密码重新登录后可访问业务接口。账号已处于启用状态时 SHALL 无操作，返回 `changed: false` 且不写事件。账号不存在返回 404 `ACCOUNT_NOT_FOUND`；非法请求返回 422。

#### Scenario: 解封后可重新登录
- **GIVEN** 账号已停用且其旧 JWT 此前有效
- **WHEN** 带管理令牌请求解封该账号
- **THEN** 返回 200 且 `changed` 为 true；状态恢复 `active`，停用时间与原因清空；旧 JWT 仍返回 401 `UNAUTHORIZED`；用原密码登录成功并可访问业务接口；写入一条 `enable` 事件

#### Scenario: 重复解封幂等
- **WHEN** 对已启用账号再次请求解封
- **THEN** 返回 200 且 `changed` 为 false，不修改任何字段，不新增治理事件

#### Scenario: 解封不存在的账号
- **WHEN** 带管理令牌请求解封不存在的 `user_id`
- **THEN** 返回 404，错误码 `ACCOUNT_NOT_FOUND`

### Requirement: 撤销全部会话
系统 SHALL 提供 `POST /api/admin/accounts/revoke-sessions`（管理令牌运维面接口），请求体为 `{"user_id": 字符串, "reason": 可选字符串}`。当账号存在活跃会话时，MUST 在单个事务中递增 `password_version` 并清空 `active_sessions`、不修改密码哈希与账号状态，写入一条 `action` 为 `revoke_sessions` 的治理事件，返回 200 与 `{"success": true, "changed": true, "account": {...}}`；此后该账号此前签发的所有 JWT 访问业务接口 MUST 立即返回 401 `UNAUTHORIZED`，可用原密码重新登录。对停用账号执行同样成功且不改变其 `disabled` 状态。账号无活跃会话时 SHALL 无操作，返回 `changed: false` 且不写事件、不递增 `password_version`（重复无变化动作不新增重复事件；停用动作已清空 `active_sessions`，因此对已停用账号再次撤销通常落在该无操作分支）。账号不存在返回 404 `ACCOUNT_NOT_FOUND`；非法请求返回 422。

#### Scenario: 撤销多会话且保留密码
- **GIVEN** 启用账号拥有多个活跃会话且已知原密码
- **WHEN** 带管理令牌请求撤销全部会话
- **THEN** 返回 200 且 `changed` 为 true；`password_version` 递增、`active_sessions` 为空、`password_hash` 不变；所有旧 JWT 访问业务接口返回 401 `UNAUTHORIZED`；原密码登录成功并写入一条 `revoke_sessions` 事件

#### Scenario: 撤销停用账号的会话
- **GIVEN** 停用账号仍有一条活跃会话记录
- **WHEN** 带管理令牌请求撤销其全部会话
- **THEN** 请求成功，`password_version` 递增、`active_sessions` 清空，账号状态仍为 `disabled`，写入 `revoke_sessions` 事件

#### Scenario: 无活跃会话时重复撤销幂等
- **WHEN** 对 `active_sessions` 为空的账号（含已停用账号）请求撤销全部会话
- **THEN** 返回 200、`success` 为 true 且 `changed` 为 false，`password_version` 不变，不新增治理事件，响应 `account` 反映当前状态

#### Scenario: 撤销不存在的账号
- **WHEN** 带管理令牌请求撤销不存在账号的会话
- **THEN** 返回 404，错误码 `ACCOUNT_NOT_FOUND`

### Requirement: 删除账号与数据
系统 SHALL 提供 `POST /api/admin/accounts/delete`（管理令牌运维面接口），请求体为 `{"user_id": 字符串, "reason": 可选字符串}`。对存在的非演示账号，MUST 在单个事务中删除 `user_profiles`、`point_libraries`、`point_library_backups`、`resume_snapshots`、`credit_wallets`、`credit_transactions` 中该 `user_id` 的全部行与 `accounts` 中该账号行，并写入一条 `action` 为 `delete` 的治理事件（事件保留），任一步失败 MUST 整体回滚。删除后旧 JWT 与登录 MUST 返回 401，原用户名可重新注册并获得新的 `user_id` 且旧业务数据与积分数据不可访问，新账号不继承旧钱包或流水。演示账号 MUST 被拒绝并返回 409 `DEMO_ACCOUNT_PROTECTED`，账号与业务数据不变。旧 `DELETE /api/profile/{user_id}` 仍只删除档案/点库/备份/快照，不动账号、钱包与积分流水。账号不存在返回 404 `ACCOUNT_NOT_FOUND`；非法请求返回 422。

#### Scenario: 删除清理账号与业务数据并保留事件
- **GIVEN** 账号在 `user_profiles`、`point_libraries`、`point_library_backups`、`resume_snapshots`、`credit_wallets`、`credit_transactions` 中均有数据且存在治理事件历史
- **WHEN** 带管理令牌请求删除该账号
- **THEN** 返回 200；`accounts`、`user_profiles`、`point_libraries`、`point_library_backups`、`resume_snapshots`、`credit_wallets`、`credit_transactions` 中该 `user_id` 的行全部消失，`account_events` 保留原事件并新增一条 `delete` 事件；旧 JWT 访问业务接口返回 401 `UNAUTHORIZED`，用该账号凭据登录返回 401 `INVALID_CREDENTIALS`

#### Scenario: 删除后用户名可重新注册
- **GIVEN** 用户名 `alice_dev` 的账号已被删除
- **WHEN** 用 `alice_dev` 重新注册
- **THEN** 返回 201 并分配新的 `user_id`，旧的档案、点库、备份、简历快照、钱包与积分流水不可访问

#### Scenario: 删除事务失败整体回滚
- **GIVEN** 删除过程中某一步（删除业务表行、删除积分表行、删除账号或写入事件）注入失败
- **WHEN** 带管理令牌请求删除该账号
- **THEN** 请求失败，账号、业务数据、积分钱包与流水、治理事件均保持删除前状态，不留下部分删除

#### Scenario: 拒绝删除演示账号
- **WHEN** 带管理令牌请求删除演示账号
- **THEN** 返回 409，错误码 `DEMO_ACCOUNT_PROTECTED`，演示账号与业务数据不变，不写入删除事件

#### Scenario: 删除不存在的账号
- **WHEN** 带管理令牌请求删除不存在的 `user_id`
- **THEN** 返回 404，错误码 `ACCOUNT_NOT_FOUND`

#### Scenario: 非法输入被拒绝
- **WHEN** 带管理令牌发送 `user_id` 为空或含非法字符、或原因超过 200 字符的治理动作请求
- **THEN** 返回 422，错误码 `VALIDATION_ERROR`，不修改账号与事件

#### Scenario: 旧档案删除接口不影响积分
- **GIVEN** 普通账号有档案、钱包与积分流水
- **WHEN** 调用既有 `DELETE /api/profile/{user_id}`
- **THEN** 档案数据按原行为删除，账号、积分钱包与积分流水保持原值

### Requirement: 演示账号治理约束
演示账号（`is_demo=true`）SHALL 可被停用、解封与撤销全部会话，但 MUST NOT 被删除，也 MUST NOT 被调整积分（返回 409 `DEMO_ACCOUNT_PROTECTED`，消息「演示账号不可调整积分」）；演示账号不开立积分钱包、不发放初始积分。服务端启动时 `ensure_demo_account` 同步 `is_demo` 与密码哈希的既有行为不变，且 MUST NOT 把人工停用的演示账号重新置为 `active`；停用期间登录仍按凭据错误拒绝，解封且运行时开关启用后可正常登录。

#### Scenario: 停用演示账号后启动不解封
- **GIVEN** 演示账号被治理停用，且 `FLUXCV_DEMO_ACCOUNT_ENABLED=true` 与密码已配置
- **WHEN** 服务端重新启动
- **THEN** 演示账号仍为 `disabled`，启动不改写停用信息；用正确密码登录返回 401 `INVALID_CREDENTIALS`

#### Scenario: 解封演示账号后可登录
- **GIVEN** 演示账号已停用且运行时开关启用
- **WHEN** 带管理令牌解封演示账号后再用正确密码登录
- **THEN** 解封成功且账号为 `active`，登录返回 200 并签发会话

#### Scenario: 演示账号不可调整积分
- **WHEN** 带有效管理令牌对演示账号请求 `POST /api/admin/credits/adjust`
- **THEN** 返回 409 `DEMO_ACCOUNT_PROTECTED`，消息为「演示账号不可调整积分」，不创建钱包、不新增流水、余额与流水不变

### Requirement: 前端账号管理页
前端 SHALL 提供 `/admin/accounts` 页面，通过运维面凭据调用账号治理接口与积分运维接口，展示账号列表、状态（启用/停用）、演示账号标识、创建时间、停用时间与原因、活跃会话数、最近治理事件以及每个账号的积分余额或演示免扣标识；提供停用（可填原因）、解封、撤销全部会话、删除（需二次确认）、调整积分（仅普通账号）与查看流水操作，演示账号删除入口 MUST 禁用并说明原因，演示账号 MUST NOT 显示调整积分入口并显示不可调整说明。调整积分对话框 SHALL 收集整数变动（严格整数文本，非零且绝对值不超过 1,000,000）与必填原因（去空白后非空且不超过 200 字），提交中禁用输入与确认按钮，成功后关闭并刷新积分列表与流水，失败时内联显示可读错误；流水对话框按账号展示时间、动作、变动、变动后余额、原因、用途、模型、token 数与关联用量事件 id，并覆盖加载、错误重试与空态。页面 MUST 覆盖加载中、空列表、加载失败与重试（积分列表失败时清空旧积分数据）、提交中禁用、操作成功后刷新（响应 `changed: false` 时显示无变化提示）与内联错误，并在同标签或跨标签保存/清除管理令牌后重新加载且清理调整/流水对话框状态；运维面 401 SHALL 打开管理令牌输入框、503 错误码 `ADMIN_TOKEN_NOT_CONFIGURED` SHALL 显示未配置提示，且 MUST NOT 清除登录会话或跳转业务登录页。页面主操作可纯键盘完成，窄屏不横向溢出；首页既有模型配置弹窗 SHALL 提供进入账号管理页的入口。

#### Scenario: 查看账号并停用
- **WHEN** 管理员打开 `/admin/accounts`，列表展示账号后对某启用账号填写原因并确认停用
- **THEN** 列表刷新为该账号显示停用状态、停用原因与 0 个活跃会话，治理事件区出现新的 `disable` 记录

#### Scenario: 删除需二次确认且演示账号禁删
- **WHEN** 管理员点击普通账号的删除入口并确认二次确认对话框；或查看演示账号行
- **THEN** 确认后账号从列表消失；演示账号删除按钮处于禁用状态并显示不可删除说明

#### Scenario: 加载与错误状态可见
- **GIVEN** 服务端未配置管理令牌或返回错误
- **WHEN** 打开 `/admin/accounts`
- **THEN** 加载期间显示加载状态；空列表显示说明；失败时显示内联错误与重试按钮；503 显示未配置令牌提示且不打开令牌输入框；未保存令牌时 401 打开管理令牌输入框，页面不跳转业务登录页

#### Scenario: 提交中禁用并内联展示失败
- **WHEN** 某操作或积分调整请求尚未返回
- **THEN** 对应按钮与确认按钮处于禁用状态；若请求失败，错误消息内联展示且不静默失败

#### Scenario: 动作无变化时提示并刷新
- **WHEN** 管理页发起的动作返回 200 且 `changed` 为 false（如对无活跃会话账号撤销会话）
- **THEN** 页面内联提示未产生变化并重新加载列表与事件，不把该动作展示为已成功留痕的新事件

#### Scenario: 从首页进入账号管理
- **WHEN** 在首页打开既有模型配置弹窗并点击「账号管理」链接
- **THEN** 跳转 `/admin/accounts`，无需登录会话即可用管理令牌使用页面

#### Scenario: 展示积分余额与免扣标识
- **GIVEN** 存在普通账号（余额 100）与演示账号
- **WHEN** 管理员打开 `/admin/accounts`
- **THEN** 普通账号行显示 `100 积分`，演示账号行显示免扣标识且不显示数字余额；账号信息与积分列表按 `user_id` 合并

#### Scenario: 调整积分成功与刷新
- **WHEN** 管理员对普通账号打开调整积分对话框，输入 `50` 与原因「体验套餐 A」并确认
- **THEN** 提交中按钮禁用；成功后对话框关闭，页面显示调整成功提示并重新加载积分列表与流水，该账号余额更新

#### Scenario: 调整积分校验与失败内联
- **WHEN** 管理员输入 `0`、`abc`、`1000001`、空白原因或提交调减致负的变动
- **THEN** 非法本地输入不发送请求并显示可读校验错误；服务端拒绝（如 422、409）时在对话框内联显示错误消息，保留输入，余额与流水不变

#### Scenario: 演示账号无调整入口
- **WHEN** 管理员查看演示账号行
- **THEN** 不渲染「调整积分」按钮，并显示演示账号不可调整积分的说明

#### Scenario: 查看积分流水
- **GIVEN** 普通账号存在 `signup`、`usage` 或 `admin_adjust` 流水
- **WHEN** 管理员点击该账号「流水」按钮
- **THEN** 对话框显示该账号按时间倒序的流水（含动作、带正负号的变动、变动后余额、原因、用途、模型、token 数与关联用量事件 id）；加载失败时可重试，空流水显示说明而非伪造数据

#### Scenario: 令牌变更清理对话框
- **WHEN** 管理令牌在同标签保存/清除或跨标签 `storage` 变化时管理页重新加载
- **THEN** 已打开的调整积分或流水对话框及其输入被关闭清理，不保留旧令牌下的操作状态