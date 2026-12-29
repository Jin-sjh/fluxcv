# Spec Delta

## MODIFIED Requirements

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
