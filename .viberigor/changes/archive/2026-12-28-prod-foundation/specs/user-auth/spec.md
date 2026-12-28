# Spec Delta

## ADDED Requirements

### Requirement: 登录失败限流与临时锁定
系统 SHALL 对 `POST /api/auth/login` 按来源 IP 与用户名（小写折叠）维度统计窗口内的失败次数；达到配置阈值后 SHALL 临时锁定该维度，锁定期内即使密码正确也 MUST 返回 HTTP 429、错误码 `RATE_LIMITED`、统一提示“尝试过于频繁，请稍后再试”、正数 `Retry-After` 响应头与 `details.retry_after`。不同 IP 或不同用户名 MUST 互不影响；成功登录 SHALL 清空该维度的失败计数；用户名不存在与密码错误的计数与提示 MUST 一致，不泄露账号是否存在。阈值、统计窗口与锁定时长 SHALL 可通过环境变量配置；在 PostgreSQL 迁移前限流状态为单进程内存实现，生产仅运行单 worker。

#### Scenario: 达到失败阈值后返回 429
- **WHEN** 同一 IP 对同一用户名在窗口内连续提交错误密码达到 `FLUXCV_LOGIN_MAX_FAILURES` 次
- **THEN** 下一次登录请求返回 HTTP 429，错误码 `RATE_LIMITED`，`Retry-After` 为正整数，响应不区分账号是否存在

#### Scenario: 锁定期内正确密码也被限制
- **WHEN** 某 IP + 用户名已进入锁定状态，再用正确密码登录
- **THEN** 返回 HTTP 429，错误码 `RATE_LIMITED`，不签发会话、不更新失败计数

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

## MODIFIED Requirements

### Requirement: 前端登录、注册页与会话门
前端 SHALL 提供 `/login` 与 `/register` 页面：表单提交调用对应 auth 接口；成功后 SHALL 保存会话（localStorage 的 `fluxcv_session`，含令牌、`user_id` 与用户名）、清除废弃的 `fluxcv_current_user` 旧键，并跳转来源目标页或 `/workspace`；接口错误（401 `INVALID_CREDENTIALS`、409 `USERNAME_TAKEN`、422、429 `RATE_LIMITED`、503 `AUTH_NOT_CONFIGURED`）SHALL 在页面内联展示，不触发全局跳转；收到 429 时 MUST 保留已输入的用户名与密码并展示限流提示。未登录访问 `/workspace` 或 `/resumes` SHALL 跳转登录页，登录成功后回到原目标页。会话 SHALL 持久保存，刷新页面不丢失。设置区 SHALL 提供修改密码入口（旧密码、新密码、确认新密码），改密成功后清除本地会话并回到登录页。工作区 SHALL 提供登出入口，登出后清除本地会话并回到登录页。

#### Scenario: 未登录访问工作区跳登录
- **WHEN** 无本地会话时访问 `/workspace`
- **THEN** 跳转 `/login`；登录成功后回到 `/workspace` 并正常加载

#### Scenario: 刷新保持登录
- **WHEN** 登录后刷新 `/resumes`
- **THEN** 仍为登录状态，页面正常加载，不再跳登录页

#### Scenario: 登录页错误内联展示
- **WHEN** 在登录页提交错误密码
- **THEN** 页面内联显示“用户名或密码不正确”，不跳转、不清空已输入的用户名

#### Scenario: 登录页限流提示保留输入
- **WHEN** 登录或注册请求返回 HTTP 429 `RATE_LIMITED`
- **THEN** 页面内联显示限流提示，不跳转、不清空已输入的用户名与密码，不弹出管理令牌输入框

#### Scenario: 注册成功直接进入工作区
- **WHEN** 在注册页用合法用户名与密码注册成功
- **THEN** 保存会话、清除 `fluxcv_current_user` 旧键并进入 `/workspace`

#### Scenario: 修改密码成功回到登录页
- **WHEN** 已登录用户在设置区用正确旧密码完成改密
- **THEN** 本地会话被清除并跳转登录页；再次访问 `/workspace` 需要重新登录

#### Scenario: 登出回到登录页
- **WHEN** 已登录用户点击登出
- **THEN** 本地会话被清除并跳转登录页
