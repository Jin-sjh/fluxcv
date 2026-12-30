# Spec Delta

## MODIFIED Requirements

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
