# Spec Delta

## ADDED Requirements

### Requirement: 前端积分接口凭据与 402 门禁语义
前端 SHALL 按接口面附带凭据：会话面余额接口 `GET /api/credits/balance` 使用业务登录会话并附带 `Authorization: Bearer <会话令牌>`；运维面积分接口 `GET /api/admin/credits`、`GET /api/admin/credit-transactions`、`POST /api/admin/credits/adjust` 使用管理令牌并附带 `X-Admin-Token`，不附带业务会话令牌。业务接口返回 HTTP 402 `INSUFFICIENT_CREDITS` 时，前端 MUST NOT 视为会话失效（不清除 `fluxcv_session`、不跳转登录页），也 MUST NOT 打开管理令牌输入框或触发管理令牌事件；既有业务 401/503 与运维面 401/503 行为保持不变。

#### Scenario: 余额与积分运维请求各用各的凭据
- **WHEN** 已登录用户请求余额，以及管理员在 `/admin/accounts` 请求积分列表、流水或调整
- **THEN** 余额请求携带会话令牌且不带管理令牌；积分运维请求携带 `X-Admin-Token` 且不带业务会话令牌

#### Scenario: 402 不触发登录失效或管理令牌事件
- **WHEN** 工作区 AI 请求返回 402 `INSUFFICIENT_CREDITS`
- **THEN** 页面保留当前输入与登录状态，不跳转登录页、不弹出管理令牌输入框

## MODIFIED Requirements

### Requirement: 受保护接口需要管理令牌
管理令牌只保护运维面接口：`GET /api/config`、`POST /api/config`、`DELETE /api/config/api-key`、`POST /api/test-connection`、`GET /api/profiles`，账号治理接口 `GET /api/admin/accounts`、`GET /api/admin/account-events`、`POST /api/admin/accounts/disable`、`POST /api/admin/accounts/enable`、`POST /api/admin/accounts/revoke-sessions`、`POST /api/admin/accounts/delete`，以及积分运维接口 `GET /api/admin/credits`、`GET /api/admin/credit-transactions`、`POST /api/admin/credits/adjust`。其中 `GET /api/profiles` 为用户列表接口，前端零调用，归入运维面是 2026-12-22 阶段小结 CP 的裁决。令牌由 `X-Admin-Token` 请求头或 `Authorization: Bearer <token>` 请求头提供，两者任一匹配即可。缺失或不匹配的令牌 MUST 返回 401，错误码为 `UNAUTHORIZED`。管理令牌对业务接口没有效力：带管理令牌访问需要登录会话的业务接口（含 `GET /api/credits/balance`）同样按无会话拒绝。鉴权 MUST 发生在请求体解析之前。

#### Scenario: 无令牌访问运维面接口
- **WHEN** 客户端不带任何令牌请求 `GET /api/config`
- **THEN** 返回 HTTP 401，错误码 `UNAUTHORIZED`，且不执行业务逻辑

#### Scenario: 用户列表接口在运维面
- **WHEN** 客户端不带任何令牌（或仅带有效登录会话）请求 `GET /api/profiles`
- **THEN** 返回 HTTP 401，错误码 `UNAUTHORIZED`，且不返回任何用户列表数据

#### Scenario: 账号治理接口在运维面
- **WHEN** 客户端不带令牌或仅带有效登录会话请求任一账号治理接口
- **THEN** 返回 HTTP 401，错误码 `UNAUTHORIZED`，不执行治理动作、不返回账号或事件数据

#### Scenario: 积分运维接口在运维面
- **WHEN** 客户端不带令牌或仅带有效登录会话请求 `GET /api/admin/credits`、`GET /api/admin/credit-transactions` 或 `POST /api/admin/credits/adjust`
- **THEN** 返回 HTTP 401，错误码 `UNAUTHORIZED`，不返回积分数据、不执行调整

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
- **WHEN** 客户端不带令牌，发送内容为非法 JSON 的 `POST` 到运维面接口（含 `POST /api/admin/credits/adjust`）
- **THEN** 返回 HTTP 401，而不是请求体校验错误（422），且请求体不被解析

### Requirement: 业务接口需要登录会话
除开放清单与运维面接口外，每个 `/api` 路由 SHALL 要求有效登录会话，包括新增的 `GET /api/credits/balance`。会话由 `Authorization: Bearer <token>` 请求头提供；网关 MUST 在请求体解析之前完成会话校验。缺失、无效或过期的会话 MUST 返回 401，错误码为 `UNAUTHORIZED`；仅带管理令牌访问该接口同样按无会话拒绝。会话有效时请求进入路由处理，路由通过依赖注入取到会话身份。

#### Scenario: 无会话访问业务接口
- **WHEN** 客户端不带任何凭据请求 `GET /api/resumes/{user_id}`
- **THEN** 返回 HTTP 401，错误码 `UNAUTHORIZED`，且不执行业务逻辑、不解析请求体

#### Scenario: 用有效会话访问业务接口
- **WHEN** 客户端带有效的 `Authorization: Bearer <会话令牌>` 请求业务接口
- **THEN** 请求按原有业务行为处理

#### Scenario: 无请求体的写入请求先被拒绝
- **WHEN** 客户端不带会话也不带请求体发送 `POST` 到业务接口
- **THEN** 返回 HTTP 401，而不是 422

#### Scenario: 畸形请求体在鉴权前被拒绝
- **WHEN** 客户端不带会话，发送内容为非法 JSON 的 `POST` 到业务接口
- **THEN** 返回 HTTP 401，而不是请求体校验错误（422），且请求体不被解析

#### Scenario: 未知路径默认拒绝
- **WHEN** 客户端不带会话请求一个不存在的 `/api` 路径
- **THEN** 返回 HTTP 401，而不是 404

#### Scenario: 余额接口需要业务会话
- **WHEN** 客户端不带凭据或只带管理令牌请求 `GET /api/credits/balance`
- **THEN** 返回 HTTP 401 `UNAUTHORIZED`，不返回余额

### Requirement: 请求身份与会话一致
业务接口收到的路径或请求体里的用户 id MUST 与会话身份一致：不一致时路由 SHALL 返回 403，错误码为 `ACCESS_DENIED`，且 MUST NOT 读写该 id 对应的数据。会话身份等值的 id 必然满足各业务接口对 id 格式的要求。仅大小写不同的 id 视为不同身份。`GET /api/credits/balance` 与 `POST /api/experience/structure` 不接收客户端指定或作为计费对象的 `user_id`，身份只取自会话。`POST /api/experience/structure` 按当前会话用户计费。

#### Scenario: 路径身份不一致
- **WHEN** 已登录用户用路径 `user_id` 为其他用户 id 的业务接口发请求
- **THEN** 返回 HTTP 403，错误码 `ACCESS_DENIED`，不返回对方数据是否存在的信息

#### Scenario: 请求体身份不一致
- **WHEN** 已登录用户在请求体里填写了与会话身份不同的用户 id
- **THEN** 返回 HTTP 403，错误码 `ACCESS_DENIED`，不执行写入

#### Scenario: 会话身份与路径一致时正常处理
- **WHEN** 已登录用户访问路径 `user_id` 与会话身份一致的接口
- **THEN** 请求按原有业务行为处理

#### Scenario: 会话身份只取自会话
- **WHEN** 已登录用户请求余额接口时携带其他 `user_id` 查询参数，或调用 `POST /api/experience/structure` 时在请求体附加 `user_id`
- **THEN** 余额接口仍只返回会话用户余额；经历整理接口对多余字段返回 422，无法替他人计费
