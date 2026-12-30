# 用户管理与登录体系

## Purpose

账号与会话体系：用户名加密码的注册、登录、登出与修改密码，登录会话（Bearer JWT）作为业务接口的凭据来源；支持通过环境变量预置演示账号，让没有运维令牌的普通用户也能使用自己的数据空间。

## Requirements

### Requirement: 账号注册
系统 SHALL 提供 `POST /api/auth/register`（公开接口，无需任何凭据）：接收 `{"username": ..., "password": ...}`，创建账号并直接返回可用的登录会话。用户名 MUST 为 3–32 个字符、仅含 `A-Z`、`a-z`、`0-9`、`_`；密码长度 MUST 不小于 8 且不超过 72 字节。用户名唯一性按小写折叠判断：仅大小写不同的用户名视为同一个用户名，重复时返回 HTTP 409，错误码 `USERNAME_TAKEN`；停用账号仍占用用户名，只有账号被删除后才释放。用户名或密码格式不合法返回 422 校验错误。创建的账号 SHALL 分配不可变的内部 `user_id`（沿用 `user_<epoch_ms>_<rand>` 格式），它此后作为该账号全部业务数据的键，初始状态为 `active`。注册只创建账号，不自动开立积分钱包或发放初始积分；初始积分在首次需要积分数据时按 `credits-billing` 开立钱包并发放。注册成功 SHALL 返回 JWT 会话令牌、`user_id` 与用户名。

#### Scenario: 注册成功并获得会话
- **WHEN** 用未占用的用户名 `alice_dev` 与长度 10 的密码调用注册
- **THEN** 返回 201，响应包含会话令牌、`user_id`（`user_` 前缀）与用户名；用该用户名与密码可登录

#### Scenario: 大小写折叠的重名被拒绝
- **WHEN** 用户名 `Alice` 已存在，再用 `alice` 注册
- **THEN** 返回 HTTP 409，错误码 `USERNAME_TAKEN`，不创建新账号

#### Scenario: 停用账号仍占用用户名
- **GIVEN** 用户名 `alice_dev` 的账号已被治理停用
- **WHEN** 用 `alice_dev` 或 `ALICE_DEV` 注册
- **THEN** 返回 HTTP 409，错误码 `USERNAME_TAKEN`，不创建新账号

#### Scenario: 删除后用户名释放
- **GIVEN** 用户名 `alice_dev` 的账号已被治理删除
- **WHEN** 用 `alice_dev` 注册
- **THEN** 返回 201，分配新的 `user_id`，不恢复旧账号的业务数据

#### Scenario: 用户名或密码不合法
- **WHEN** 用户名为 `a`（过短）或含 `-`（字符不合法）；或密码长度小于 8、超过 72 字节
- **THEN** 返回 422 校验错误，不创建账号

#### Scenario: 注册不自动发放积分
- **WHEN** 用合法用户名与密码注册新账号
- **THEN** 注册成功且数据库中没有该账号的积分钱包或积分流水；首次读取余额或调用 AI 时按 `FLUXCV_SIGNUP_CREDITS` 开立钱包并发放一次初始积分

### Requirement: 登录
系统 SHALL 提供 `POST /api/auth/login`（公开接口）：用户名按小写折叠匹配账号，密码经哈希校验。成功 SHALL 返回 JWT 会话令牌、`user_id` 与用户名，并将会话加入该账号的有效会话列表。凭据错误（用户名不存在或密码错误）、停用账号（即使密码正确）与未启用的演示账号 MUST 返回 HTTP 401，错误码 `INVALID_CREDENTIALS`，提示统一为“用户名或密码不正确”，不签发会话且不区分账号是否存在或状态；这些失败尝试 MUST 计入既有登录失败限流。服务端 `FLUXCV_JWT_SECRET` 未设置或为空白时，登录 MUST 返回 HTTP 503，错误码 `AUTH_NOT_CONFIGURED`（见 `api-access-control`）。

#### Scenario: 正确凭据登录成功
- **WHEN** 用已注册账号的用户名（原始大小写或任意大小写变体）与正确密码登录
- **THEN** 返回 200，包含 JWT 会话令牌与该账号的 `user_id`

#### Scenario: 凭据错误统一提示
- **WHEN** 分别用不存在的用户名、存在的用户名加错误密码登录
- **THEN** 都返回 HTTP 401，错误码 `INVALID_CREDENTIALS`，提示均为“用户名或密码不正确”

#### Scenario: 停用账号登录被拒绝并计限流
- **GIVEN** 账号已被治理停用
- **WHEN** 用该账号用户名与正确密码登录
- **THEN** 返回 HTTP 401，错误码 `INVALID_CREDENTIALS`，提示“用户名或密码不正确”，不签发令牌，并记录一次登录失败；达到阈值后后续登录返回 429 `RATE_LIMITED`

#### Scenario: 会话密钥未配置时登录被拒绝
- **WHEN** `FLUXCV_JWT_SECRET` 未设置，客户端请求登录
- **THEN** 返回 HTTP 503，错误码 `AUTH_NOT_CONFIGURED`，不签发任何令牌

### Requirement: 登出使会话失效
系统 SHALL 提供 `POST /api/auth/logout`（需要登录会话）：从该账号的有效会话列表移除请求方的会话标识。登出后，原会话令牌再访问任何业务或会话接口 MUST 返回 HTTP 401，错误码 `UNAUTHORIZED`。

#### Scenario: 登出后原令牌失效
- **WHEN** 用户登录取得令牌后调用登出，再用该令牌请求任一业务接口
- **THEN** 返回 HTTP 401，错误码 `UNAUTHORIZED`

### Requirement: 修改密码
系统 SHALL 提供 `POST /api/auth/change-password`（需要登录会话）：请求为 `{"old_password": ..., "new_password": ...}`。旧密码校验通过后 SHALL 更新密码哈希、递增账号的密码版本并清空有效会话列表，使已发的全部会话（含当前设备）立即失效；原密码立即失效，新密码可登录。旧密码错误返回 HTTP 400，错误码 `INVALID_CREDENTIALS`，提示“原密码不正确”，不修改任何数据。新密码的长度与字节上限规则与注册相同，不合法返回 422 校验错误。

#### Scenario: 改密成功旧会话全部失效
- **WHEN** 用户登录后修改密码成功，再用改密前取得的任意会话令牌（含改密所用设备的令牌）访问业务接口
- **THEN** 均返回 HTTP 401，错误码 `UNAUTHORIZED`；用旧密码登录返回 401 `INVALID_CREDENTIALS`；用新密码登录成功

#### Scenario: 旧密码错误
- **WHEN** 用错误的旧密码请求改密
- **THEN** 返回 HTTP 400，错误码 `INVALID_CREDENTIALS`，提示“原密码不正确”；密码哈希与有效会话不变

### Requirement: 登录会话的构成与校验
登录会话 SHALL 为 HS256 签名的 JWT，有效期 7 天，payload 含 `sub`（`user_id`）、`ver`（签发时的密码版本）、`sid`（登录时生成的随机会话标识）与 `exp`。会话有效 SHALL 要求：签名与 `exp` 有效、账号存在且状态为 `active`、`ver` 与账号当前密码版本一致、`sid` 在该账号的有效会话列表内。任一不满足（含账号停用或删除）MUST 判为无效会话（业务接口返回 401，见 `api-access-control`）。

#### Scenario: 过期会话被拒绝
- **WHEN** 用 `exp` 已过期的令牌访问业务接口
- **THEN** 返回 HTTP 401，错误码 `UNAUTHORIZED`

#### Scenario: 密码版本过旧的会话被拒绝
- **WHEN** 令牌的 `ver` 与账号当前密码版本不一致（改密前签发）
- **THEN** 返回 HTTP 401，错误码 `UNAUTHORIZED`

#### Scenario: 停用账号的既有会话立即被拒绝
- **GIVEN** 账号停用前签发的 JWT 尚未过期
- **WHEN** 该账号被治理停用后，用旧 JWT 访问业务接口
- **THEN** 返回 HTTP 401，错误码 `UNAUTHORIZED`

#### Scenario: 删除账号的既有会话被拒绝
- **GIVEN** 账号删除前签发的 JWT 尚未过期
- **WHEN** 该账号被治理删除后，用旧 JWT 访问业务接口
- **THEN** 返回 HTTP 401，错误码 `UNAUTHORIZED`

#### Scenario: 解封不恢复旧会话
- **GIVEN** 账号停用前签发的 JWT 在解封后尚未过期
- **WHEN** 账号被治理解封后用旧 JWT 访问业务接口
- **THEN** 返回 HTTP 401，错误码 `UNAUTHORIZED`；用原密码重新登录的新会话有效

### Requirement: 账号存储与凭据安全
账号 SHALL 存储在 PostgreSQL 的 `accounts` 表，每条记录含 `username`（原始大小写）、`username_lower`（主键、唯一键）、`user_id`（唯一）、`password_hash`、`password_version`、`active_sessions`、`is_demo`、`created_at`、`status`（`active`/`disabled`，默认 `active`）、`disabled_at` 与 `disabled_reason`；治理事件存储在 `account_events` 表。写入 MUST 以单条原子 SQL 或事务完成，数据库唯一约束保证同一 `username_lower` 与同一 `user_id` 不重复。密码 MUST 只以 bcrypt 哈希存储。明文密码、密码哈希、会话密钥、管理令牌与数据库连接串 MUST NOT 出现在任何响应体、错误详情或日志中。清空 `accounts` 表即回到无账号状态，其余业务数据表不受影响。

#### Scenario: 响应与日志不含凭据
- **WHEN** 注册、登录、改密请求与它们的响应、服务端日志
- **THEN** 任何位置不出现请求中的明文密码、bcrypt 哈希、`FLUXCV_JWT_SECRET` 的值或 `FLUXCV_DATABASE_URL` 的值

#### Scenario: 清空账号表回到无账号状态
- **WHEN** 清空 `accounts` 表后用任意用户名登录
- **THEN** 返回 HTTP 401，错误码 `INVALID_CREDENTIALS`（按账号不存在处理），档案与点库数据仍在

### Requirement: 预置演示账号
环境变量 `FLUXCV_DEMO_ACCOUNT_ENABLED`（默认 `false`）与 `FLUXCV_DEMO_ACCOUNT_PASSWORD` SHALL 控制演示账号：enabled 为 true 且密码非空时，服务端启动 SHALL 确保存在用户名 `demo`、`user_id` 固定为 `user_demo_showcase`、`is_demo` 为 `true` 的账号，其密码哈希按当前环境变量值同步（`.env` 改密后重启即更新）；enabled 为 true 但密码空白时视为未启用并输出启动警告。启动同步 MUST 只更新 `is_demo` 与密码哈希，不得把人工停用的演示账号状态改为 `active`，也不改动 `password_version`、`active_sessions` 与停用信息；启动同步 MUST NOT 开立积分钱包或发放初始积分。登录时对 `is_demo` 账号 SHALL 再查运行时开关：未启用时按凭据错误拒绝。演示账号可被治理停用、解封与撤销会话，但不可被删除且不可调整积分（见 `account-governance`）；演示账号 AI 调用免扣且不检查余额（见 `credits-billing`）。演示账号的数据键为 `user_demo_showcase`，登录后档案、点库与简历即该数据键下的现有展示数据。

#### Scenario: 启用时演示账号可登录并看到展示数据
- **WHEN** enabled 为 true 且密码非空，服务端启动后用用户名 `demo` 与该密码登录
- **THEN** 登录成功，`user_id` 为 `user_demo_showcase`；该会话读取的档案、点库与简历为 `user_demo_showcase` 现有数据

#### Scenario: 未启用时无法登录
- **WHEN** enabled 为 false（或缺省），用用户名 `demo` 与正确密码登录
- **THEN** 返回 HTTP 401，错误码 `INVALID_CREDENTIALS`

#### Scenario: 启用但密码空白
- **WHEN** enabled 为 true 且 `FLUXCV_DEMO_ACCOUNT_PASSWORD` 为空白，服务端启动
- **THEN** 日志输出警告，演示账号按未启用处理

#### Scenario: 启动不自动解封人工停用的演示账号
- **GIVEN** 演示账号处于 `disabled` 状态且 enabled 为 true、密码非空
- **WHEN** 服务端重新启动
- **THEN** 演示账号仍为 `disabled`，停用时间与原因不变，密码哈希按配置同步；登录仍返回 401 `INVALID_CREDENTIALS`

#### Scenario: 演示账号不开钱包且免扣
- **WHEN** 启用演示账号并登录后读取余额或调用 AI 接口
- **THEN** 余额接口返回 `exempt=true`、`balance=null`，数据库中没有演示账号钱包与积分流水，AI 调用不扣费且正常返回

### Requirement: 前端登录、注册页与会话门
前端 SHALL 提供 `/login` 与 `/register` 页面：表单提交调用对应 auth 接口；成功后 SHALL 保存会话（localStorage 的 `fluxcv_session`，含令牌、`user_id` 与用户名）、清除 `fluxcv_current_user` 旧键，并跳转 `?next=` 指定的站内目标页，无 `next` 时默认进入 `/resumes` 用户中心；非站内 `next`（如 `//evil`、`https://...`）MUST 回退 `/resumes`。接口错误（401、409、422、429、503）SHALL 页面内联展示，不触发全局跳转；429 时 MUST 保留用户名与密码并展示限流提示。未登录访问 `/workspace`、`/resumes` 或 `/demo` SHALL 跳转登录页并携带 `next`，登录后回到原目标页。会话 SHALL 刷新不丢失。用户中心账号信息区与工作区 SHALL 提供修改密码（成功后清除会话回登录页）与登出（清除会话回登录页）入口。

#### Scenario: 未登录访问工作区跳登录
- **WHEN** 无本地会话时访问 `/workspace`
- **THEN** 跳转 `/login`；登录成功后回到 `/workspace` 并正常加载

#### Scenario: 未登录访问用户中心跳登录
- **WHEN** 无本地会话时访问 `/resumes`
- **THEN** 跳转 `/login?next=%2Fresumes`；登录成功后回到 `/resumes` 并显示用户中心

#### Scenario: 未登录访问演示页跳登录并回跳
- **WHEN** 无本地会话时访问 `/demo`
- **THEN** 跳转 `/login?next=%2Fdemo`；登录或注册成功后回到 `/demo`

#### Scenario: 无 next 登录与注册默认进入用户中心
- **WHEN** 用户直接打开 `/login` 或 `/register` 并在无 `next` 参数下登录或注册成功
- **THEN** 保存会话、清除 `fluxcv_current_user` 旧键并进入 `/resumes` 用户中心，而不是 `/workspace`

#### Scenario: 带 next 深链登录
- **WHEN** 用户从 `/login?next=%2Fworkspace%3Fresume_id%3Dabc` 登录成功，或从 `/register?next=%2Fdemo` 注册成功
- **THEN** 分别回到 `/workspace?resume_id=abc` 与 `/demo`，不被默认 `/resumes` 覆盖

#### Scenario: 非法 next 回退用户中心
- **WHEN** 用户打开 `/login?next=//evil.example` 或 `/login?next=https%3A%2F%2Fevil.example` 并登录成功
- **THEN** 跳到 `/resumes` 用户中心，不跳出本站

#### Scenario: 登录与注册互跳保留 next
- **WHEN** 用户从带 `?next=/demo` 的登录页点击去注册，或从带 `?next=/workspace%3Fresume_id%3Dabc` 的注册页点击去登录
- **THEN** 目标页地址保留原 `next` 参数；不带 `next` 时互跳地址分别为 `/register` 与 `/login`

#### Scenario: 刷新保持登录
- **WHEN** 登录后刷新 `/resumes`
- **THEN** 仍为登录状态，页面正常加载，不再跳登录页

#### Scenario: 登录页错误内联展示
- **WHEN** 在登录页提交错误密码
- **THEN** 页面内联显示“用户名或密码不正确”，不跳转、不清空已输入的用户名

#### Scenario: 登录页限流提示保留输入
- **WHEN** 登录或注册请求返回 HTTP 429 `RATE_LIMITED`
- **THEN** 页面内联显示限流提示，不跳转、不清空已输入的用户名与密码，不弹出管理令牌输入框

#### Scenario: 修改密码成功回到登录页
- **WHEN** 已登录用户在用户中心账号信息区或工作区设置区用正确旧密码完成改密
- **THEN** 本地会话被清除并跳转登录页；再次访问 `/workspace` 或 `/resumes` 需要重新登录

#### Scenario: 登出回到登录页
- **WHEN** 已登录用户在用户中心账号信息区或工作区点击登出
- **THEN** 本地会话被清除并跳转登录页

### Requirement: 登录失败限流与临时锁定
系统 SHALL 对 `POST /api/auth/login` 按来源 IP 与用户名（小写折叠）维度统计窗口内的失败次数；达到配置阈值后 SHALL 临时锁定该维度，锁定期内即使密码正确也 MUST 返回 HTTP 429、错误码 `RATE_LIMITED`、统一提示“尝试过于频繁，请稍后再试”、正数 `Retry-After` 响应头与 `details.retry_after`。不同 IP 或不同用户名 MUST 互不影响；成功登录 SHALL 清空该维度的失败计数；用户名不存在、密码错误、停用账号与未启用演示账号的计数与提示 MUST 一致，不泄露账号是否存在或状态。阈值、统计窗口与锁定时长 SHALL 可通过环境变量配置；在 PostgreSQL 迁移前限流状态为单进程内存实现，生产仅运行单 worker。

#### Scenario: 达到失败阈值后返回 429
- **WHEN** 同一 IP 对同一用户名在窗口内连续提交错误密码达到 `FLUXCV_LOGIN_MAX_FAILURES` 次
- **THEN** 下一次登录请求返回 HTTP 429，错误码 `RATE_LIMITED`，`Retry-After` 为正整数，响应不区分账号是否存在

#### Scenario: 锁定期内正确密码也被限制
- **WHEN** 某 IP + 用户名已进入锁定状态，再用正确密码登录
- **THEN** 返回 HTTP 429，错误码 `RATE_LIMITED`，不签发会话、不更新失败计数

#### Scenario: 停用账号失败计入同一限流
- **GIVEN** 某账号已被治理停用
- **WHEN** 同一 IP 对该用户名连续提交正确密码达到 `FLUXCV_LOGIN_MAX_FAILURES` 次
- **THEN** 每次均返回 401 `INVALID_CREDENTIALS`，达到阈值后的下一次请求返回 429 `RATE_LIMITED`

#### Scenario: 其他来源或用户名不受影响
- **WHEN** IP A 对用户名 `alice` 被锁定后，IP B 登录 `alice` 或 IP A 登录 `bob`
- **THEN** 只要凭据正确，仍按正常登录返回 200 并签发会话

#### Scenario: 成功登录重置失败计数
- **WHEN** 同一 IP + 用户名在达到阈值前有一次失败，随后用正确密码登录成功
- **THEN** 失败计数清零，之后再出现一次失败不会立即触发锁定

#### Scenario: 限流响应与日志不泄露凭据
- **WHEN** 触发登录限流
- **THEN** 响应与日志均不包含请求密码、bcrypt 哈希、令牌密钥，也不说明用户名是否存在

### Requirement: 注册频率限制
系统 SHALL 对 `POST /api/auth/register` 按来源 IP 统计窗口内的注册尝试次数；达到配置阈值后，后续请求 MUST 返回 HTTP 429、错误码 `RATE_LIMITED`、统一提示与正数 `Retry-After` 响应头。不同 IP MUST 互不影响；阈值与窗口 SHALL 可通过环境变量配置。

#### Scenario: 同一 IP 超限注册返回 429
- **WHEN** 同一 IP 在窗口内注册尝试达到 `FLUXCV_REGISTER_MAX_ATTEMPTS` 次
- **THEN** 下一次注册请求返回 HTTP 429，错误码 `RATE_LIMITED`，`Retry-After` 为正整数，不创建账号、不签发会话

#### Scenario: 其他 IP 的注册不受影响
- **WHEN** IP A 的注册尝试已被限流
- **THEN** IP B 用新用户名注册仍返回 201 并获得会话
