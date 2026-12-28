# Spec Delta

## MODIFIED Requirements

### Requirement: 受保护接口需要管理令牌
管理令牌只保护运维面接口：`GET /api/config`、`POST /api/config`、`DELETE /api/config/api-key`、`POST /api/test-connection`、`GET /api/profiles`，以及账号治理接口 `GET /api/admin/accounts`、`GET /api/admin/account-events`、`POST /api/admin/accounts/disable`、`POST /api/admin/accounts/enable`、`POST /api/admin/accounts/revoke-sessions`、`POST /api/admin/accounts/delete`。其中 `GET /api/profiles` 为用户列表接口，前端零调用，归入运维面是 2026-12-22 阶段小结 CP 的裁决。令牌由 `X-Admin-Token` 请求头或 `Authorization: Bearer <token>` 请求头提供，两者任一匹配即可。缺失或不匹配的令牌 MUST 返回 401，错误码为 `UNAUTHORIZED`。管理令牌对业务接口没有效力：带管理令牌访问需要登录会话的业务接口同样按无会话拒绝。鉴权 MUST 发生在请求体解析之前。

#### Scenario: 无令牌访问运维面接口
- **WHEN** 客户端不带任何令牌请求 `GET /api/config`
- **THEN** 返回 HTTP 401，错误码 `UNAUTHORIZED`，且不执行业务逻辑

#### Scenario: 用户列表接口在运维面
- **WHEN** 客户端不带任何令牌（或仅带有效登录会话）请求 `GET /api/profiles`
- **THEN** 返回 HTTP 401，错误码 `UNAUTHORIZED`，且不返回任何用户列表数据

#### Scenario: 账号治理接口在运维面
- **WHEN** 客户端不带令牌或仅带有效登录会话请求任一账号治理接口
- **THEN** 返回 HTTP 401，错误码 `UNAUTHORIZED`，不执行治理动作、不返回账号或事件数据

#### Scenario: 用请求头 X-Admin-Token 通过
- **WHEN** 客户端带正确的 `X-Admin-Token` 请求头访问运维面接口
- **THEN** 请求按原有行为处理，返回业务结果

#### Scenario: 用 Bearer 令牌通过
- **WHEN** 客户端带 `Authorization: Bearer <正确令牌>` 访问运维面接口
- **THEN** 请求按原有行为处理

#### Scenario: 错误令牌被拒绝
- **WHEN** 客户端带错误的令牌访问运维面接口
- **THEN** 返回 HTTP 401，错误码 `UNAUTHORIZED`

#### Scenario: 管理令牌不能访问业务接口
- **WHEN** 客户端只带正确的管理令牌（无论以哪种请求头形式）请求需要登录会话的业务接口
- **THEN** 返回 HTTP 401，错误码 `UNAUTHORIZED`，不执行业务逻辑

#### Scenario: 无请求体的写入请求先被拒绝
- **WHEN** 客户端不带令牌也不带请求体发送 `POST` 到运维面接口
- **THEN** 返回 HTTP 401，而不是 422

#### Scenario: 畸形请求体在鉴权前被拒绝
- **WHEN** 客户端不带令牌，发送内容为非法 JSON 的 `POST` 到运维面接口
- **THEN** 返回 HTTP 401，而不是请求体校验错误（422），且请求体不被解析

### Requirement: 前端保存并附带凭据
前端 SHALL 把登录会话令牌保存在 `localStorage` 的 `fluxcv_session` 键下（内容含 token、userId、username），把管理令牌保存在 `fluxcv_admin_token` 键下。经过 api-client 的请求按面附带凭据：业务请求在已登录时附带 `Authorization: Bearer <会话令牌>` 请求头；运维面请求（配置读写、连接测试、账号治理的列表、事件与动作接口）在已保存令牌时附带 `X-Admin-Token` 请求头。调用方传入的请求头 MUST NOT 覆盖这两个认证请求头；导出文件下载与连接测试与对应面的其他请求使用同一凭据出口。

#### Scenario: 登录后业务请求自动附带会话
- **WHEN** 用户已登录（`fluxcv_session` 存在），前端调用任意业务 api-client 方法
- **THEN** 请求包含 `Authorization: Bearer <会话令牌>` 请求头，且 `Content-Type` 仍为 `application/json`

#### Scenario: 运维面请求附带管理令牌
- **WHEN** 管理令牌已保存（`fluxcv_admin_token` 存在），前端请求 `GET /api/config` 或发起连接测试
- **THEN** 请求包含 `X-Admin-Token` 请求头，附带行为与既有实现一致

#### Scenario: 账号治理请求附带管理令牌且不带会话
- **WHEN** 管理令牌已保存，前端在 `/admin/accounts` 调用账号列表、事件查询或治理动作方法
- **THEN** 请求包含 `X-Admin-Token` 请求头，不附带 `Authorization: Bearer <会话令牌>` 请求头

#### Scenario: 调用方请求头不覆盖认证请求头
- **WHEN** 调用方传入自定义 `headers`
- **THEN** 默认请求头与会话/令牌认证请求头都保留，调用方的字段被合并，认证请求头不被覆盖

### Requirement: 前端在 401 时请求输入令牌
前端 SHALL 仅在运维面请求收到 401 时打开令牌输入框，包括 `/admin/accounts` 页面的账号治理请求。同一时间最多打开一个输入框，并发的 401 只合并为一次提示。失败的请求不自动重试。令牌保存后输入框关闭；运维面 401 MUST NOT 清除登录会话或跳转业务登录页。业务接口的 401 不打开令牌输入框（见「业务接口 401 回到登录页」）。

#### Scenario: 运维面首次 401 弹出输入框
- **WHEN** 没有保存管理令牌的情况下，前端在运维面请求（如读取 `GET /api/config`）收到 401
- **THEN** 打开令牌输入框，且只打开一个

#### Scenario: 并发 401 只提示一次
- **WHEN** 多个运维面请求同时收到 401
- **THEN** 页面上只出现一个输入框

#### Scenario: 账号管理页 401 不跳转业务登录页
- **GIVEN** 用户未保存管理令牌且未登录业务会话
- **WHEN** 访问 `/admin/accounts` 并使请求收到 401
- **THEN** 打开管理令牌输入框，停留在管理页，不清除 `fluxcv_session`，不跳转 `/login`

### Requirement: 前端在 503 时显示配置提示
前端 SHALL 在收到错误码 `ADMIN_TOKEN_NOT_CONFIGURED` 的 503 时，显示提示“服务端未设置 FLUXCV_ADMIN_TOKEN，请在服务端 .env 中配置后重启”，并且 MUST NOT 打开令牌输入框；该行为适用于包括 `/admin/accounts` 在内的运维面请求。业务接口返回错误码 `AUTH_NOT_CONFIGURED` 的 503 时，前端 SHALL 把服务端返回的错误消息内联显示在触发请求的界面上（登录、注册、修改密码表单或工作区相应位置），MUST NOT 打开令牌输入框。

#### Scenario: 服务端未配置令牌
- **WHEN** 前端收到 503，错误码为 `ADMIN_TOKEN_NOT_CONFIGURED`
- **THEN** 页面显示配置提示，没有令牌输入框

#### Scenario: 账号管理页未配置令牌提示
- **WHEN** `/admin/accounts` 的账号治理请求收到 503，错误码为 `ADMIN_TOKEN_NOT_CONFIGURED`
- **THEN** 页面显示配置提示，不打开令牌输入框，不跳转业务登录页

#### Scenario: 服务端未配置会话密钥
- **WHEN** 用户提交登录或注册表单，后端返回 503，错误码为 `AUTH_NOT_CONFIGURED`
- **THEN** 错误消息内联显示在表单上，没有令牌输入框，也不跳转登录页

### Requirement: 业务接口 401 回到登录页
前端 SHALL 在业务请求收到 401 时清除本地会话并跳转登录页，登录成功后回到发起请求时所在的页面。同一时间只触发一次跳转，并发的 401 合并处理。登录、注册、修改密码等 auth 接口自身的 401（凭据错误）不触发跳转，按表单内联错误显示；运维面请求（包括 `/admin/accounts` 的账号治理请求）的 401 不触发此逻辑，不清理本地会话、不跳转登录页。

#### Scenario: 会话失效后跳转登录页
- **WHEN** 已登录用户的会话过期或被登出，前端发起业务请求收到 401
- **THEN** 清除 `fluxcv_session`，跳转到登录页；登录成功后回到发起请求时所在的页面

#### Scenario: 并发 401 只处理一次
- **WHEN** 多个业务请求同时收到 401
- **THEN** 只清除一次会话、只跳转一次登录页

#### Scenario: 登录失败不跳转
- **WHEN** 用户在登录页提交错误凭据，后端返回 401 `INVALID_CREDENTIALS`
- **THEN** 错误消息内联显示在表单上，不触发跳转

#### Scenario: 运维面 401 不触发业务登出
- **WHEN** 已登录用户访问 `/admin/accounts` 且运维面请求返回 401
- **THEN** 只打开管理令牌输入框，不清除 `fluxcv_session`，不跳转登录页
