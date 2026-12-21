# Spec Delta

## Purpose

账号与会话体系：用户名加密码的注册、登录、登出与修改密码，登录会话（Bearer JWT）作为业务接口的凭据来源；支持通过环境变量预置演示账号，让没有运维令牌的普通用户也能使用自己的数据空间。

## ADDED Requirements

### Requirement: 账号注册
系统 SHALL 提供 `POST /api/auth/register`（公开接口，无需任何凭据）：接收 `{"username": ..., "password": ...}`，创建账号并直接返回可用的登录会话。用户名 MUST 为 3–32 个字符、仅含 `A-Z`、`a-z`、`0-9`、`_`；密码长度 MUST 不小于 8 且不超过 72 字节。用户名唯一性按小写折叠判断：仅大小写不同的用户名视为同一个用户名，重复时返回 HTTP 409，错误码 `USERNAME_TAKEN`。用户名或密码格式不合法返回 422 校验错误。创建的账号 SHALL 分配不可变的内部 `user_id`（沿用 `user_<epoch_ms>_<rand>` 格式），它此后作为该账号全部业务数据的键。注册成功 SHALL 返回 JWT 会话令牌、`user_id` 与用户名。

#### Scenario: 注册成功并获得会话
- **WHEN** 用未占用的用户名 `alice_dev` 与长度 10 的密码调用注册
- **THEN** 返回 201，响应包含会话令牌、`user_id`（`user_` 前缀）与用户名；用该用户名与密码可登录

#### Scenario: 大小写折叠的重名被拒绝
- **WHEN** 用户名 `Alice` 已存在，再用 `alice` 注册
- **THEN** 返回 HTTP 409，错误码 `USERNAME_TAKEN`，不创建新账号

#### Scenario: 用户名或密码不合法
- **WHEN** 用户名为 `a`（过短）或含 `-`（字符不合法）；或密码长度小于 8、超过 72 字节
- **THEN** 返回 422 校验错误，不创建账号

### Requirement: 登录
系统 SHALL 提供 `POST /api/auth/login`（公开接口）：用户名按小写折叠匹配账号，密码经哈希校验。成功 SHALL 返回 JWT 会话令牌、`user_id` 与用户名，并将会话加入该账号的有效会话列表。凭据错误（用户名不存在或密码错误）MUST 返回 HTTP 401，错误码 `INVALID_CREDENTIALS`，提示统一为“用户名或密码不正确”，不区分账号是否存在。服务端 `FLUXCV_JWT_SECRET` 未设置或为空白时，登录 MUST 返回 HTTP 503，错误码 `AUTH_NOT_CONFIGURED`（见 `api-access-control`）。

#### Scenario: 正确凭据登录成功
- **WHEN** 用已注册账号的用户名（原始大小写或任意大小写变体）与正确密码登录
- **THEN** 返回 200，包含 JWT 会话令牌与该账号的 `user_id`

#### Scenario: 凭据错误统一提示
- **WHEN** 分别用不存在的用户名、存在的用户名加错误密码登录
- **THEN** 都返回 HTTP 401，错误码 `INVALID_CREDENTIALS`，提示均为“用户名或密码不正确”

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
登录会话 SHALL 为 HS256 签名的 JWT，有效期 7 天，payload 含 `sub`（`user_id`）、`ver`（签发时的密码版本）、`sid`（登录时生成的随机会话标识）与 `exp`。会话有效 SHALL 要求：签名与 `exp` 有效、`ver` 与账号当前密码版本一致、`sid` 在该账号的有效会话列表内。任一不满足 MUST 判为无效会话（业务接口返回 401，见 `api-access-control`）。

#### Scenario: 过期会话被拒绝
- **WHEN** 用 `exp` 已过期的令牌访问业务接口
- **THEN** 返回 HTTP 401，错误码 `UNAUTHORIZED`

#### Scenario: 密码版本过旧的会话被拒绝
- **WHEN** 令牌的 `ver` 与账号当前密码版本不一致（改密前签发）
- **THEN** 返回 HTTP 401，错误码 `UNAUTHORIZED`

### Requirement: 账号存储与凭据安全
账号 SHALL 存储在数据目录的 `accounts.json`，每条记录含 `username`（原始大小写）、`username_lower`（唯一键）、`user_id`、`password_hash`、`password_version`、`active_sessions`、`is_demo`、`created_at`；写入 SHALL 沿用现有数据文件的原子写方式。密码 MUST 只以 bcrypt 哈希存储。明文密码、密码哈希与会话密钥 MUST NOT 出现在任何响应体、错误详情或日志中。删除 `accounts.json` 即回到无账号状态，业务数据文件不受影响。

#### Scenario: 响应与日志不含凭据
- **WHEN** 注册、登录、改密请求与它们的响应、服务端日志
- **THEN** 任何位置不出现请求中的明文密码、bcrypt 哈希或 `FLUXCV_JWT_SECRET` 的值

#### Scenario: 删除账号文件回到无账号状态
- **WHEN** 删除 `accounts.json` 后用任意用户名登录
- **THEN** 返回 HTTP 401，错误码 `INVALID_CREDENTIALS`（按账号不存在处理）

### Requirement: 预置演示账号
环境变量 `FLUXCV_DEMO_ACCOUNT_ENABLED`（默认 `false`）与 `FLUXCV_DEMO_ACCOUNT_PASSWORD` SHALL 控制演示账号：enabled 为 true 且密码非空时，服务端启动 SHALL 确保存在用户名 `demo`、`user_id` 固定为 `user_demo_showcase`、`is_demo` 为 `true` 的账号，其密码哈希按当前环境变量值同步（`.env` 改密后重启即更新）；enabled 为 true 但密码空白时视为未启用并输出启动警告。登录时对 `is_demo` 账号 SHALL 再查运行时开关：未启用时按凭据错误拒绝。演示账号的数据键为 `user_demo_showcase`，登录后档案、点库与简历即该数据键下的现有展示数据。

#### Scenario: 启用时演示账号可登录并看到展示数据
- **WHEN** enabled 为 true 且密码非空，服务端启动后用用户名 `demo` 与该密码登录
- **THEN** 登录成功，`user_id` 为 `user_demo_showcase`；该会话读取的档案、点库与简历为 `user_demo_showcase` 现有数据

#### Scenario: 未启用时无法登录
- **WHEN** enabled 为 false（或缺省），用用户名 `demo` 与正确密码登录
- **THEN** 返回 HTTP 401，错误码 `INVALID_CREDENTIALS`

#### Scenario: 启用但密码空白
- **WHEN** enabled 为 true 且 `FLUXCV_DEMO_ACCOUNT_PASSWORD` 为空白，服务端启动
- **THEN** 日志输出警告，演示账号按未启用处理

### Requirement: 前端登录、注册页与会话门
前端 SHALL 提供 `/login` 与 `/register` 页面：表单提交调用对应 auth 接口；成功后 SHALL 保存会话（localStorage 的 `fluxcv_session`，含令牌、`user_id` 与用户名）、清除废弃的 `fluxcv_current_user` 旧键，并跳转来源目标页或 `/workspace`；接口错误（401 `INVALID_CREDENTIALS`、409 `USERNAME_TAKEN`、422、503 `AUTH_NOT_CONFIGURED`）SHALL 在页面内联展示，不触发全局跳转。未登录访问 `/workspace` 或 `/resumes` SHALL 跳转登录页，登录成功后回到原目标页。会话 SHALL 持久保存，刷新页面不丢失。设置区 SHALL 提供修改密码入口（旧密码、新密码、确认新密码），改密成功后清除本地会话并回到登录页。工作区 SHALL 提供登出入口，登出后清除本地会话并回到登录页。

#### Scenario: 未登录访问工作区跳登录
- **WHEN** 无本地会话时访问 `/workspace`
- **THEN** 跳转 `/login`；登录成功后回到 `/workspace` 并正常加载

#### Scenario: 刷新保持登录
- **WHEN** 登录后刷新 `/resumes`
- **THEN** 仍为登录状态，页面正常加载，不再跳登录页

#### Scenario: 登录页错误内联展示
- **WHEN** 在登录页提交错误密码
- **THEN** 页面内联显示“用户名或密码不正确”，不跳转、不清空已输入的用户名

#### Scenario: 注册成功直接进入工作区
- **WHEN** 在注册页用合法用户名与密码注册成功
- **THEN** 保存会话、清除 `fluxcv_current_user` 旧键并进入 `/workspace`

#### Scenario: 修改密码成功回到登录页
- **WHEN** 已登录用户在设置区用正确旧密码完成改密
- **THEN** 本地会话被清除并跳转登录页；再次访问 `/workspace` 需要重新登录

#### Scenario: 登出回到登录页
- **WHEN** 已登录用户点击登出
- **THEN** 本地会话被清除并跳转登录页
