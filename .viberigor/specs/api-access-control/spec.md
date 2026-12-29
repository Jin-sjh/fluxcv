# api-access-control Specification

## Purpose
服务端 API 的访问控制分两层：`/api` 下除开放清单外的业务接口需要登录会话，且请求身份必须与会话一致；管理令牌收窄到运维面接口（模型配置与连接测试、用户列表），未配置时拒绝而不是放行；未配置会话密钥时认证接口拒绝而不是放行；跨域来源由配置决定；前端分别保存登录会话与运维令牌，在需要时请求输入。

## Requirements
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

### Requirement: 未配置令牌时拒绝访问
当服务端的 `FLUXCV_ADMIN_TOKEN` 未设置或为空白时，运维面接口 MUST 返回 HTTP 503，错误码为 `ADMIN_TOKEN_NOT_CONFIGURED`，消息说明需要在服务端配置该变量。服务端 SHALL 在启动时输出一条警告日志。

#### Scenario: 未配置时请求被拒绝
- **WHEN** `FLUXCV_ADMIN_TOKEN` 未设置，客户端请求运维面接口（即使带了任意令牌）
- **THEN** 返回 HTTP 503，错误码 `ADMIN_TOKEN_NOT_CONFIGURED`，且不执行业务逻辑

#### Scenario: 启动时警告
- **WHEN** 服务端启动且 `FLUXCV_ADMIN_TOKEN` 未设置
- **THEN** 日志中出现一条警告，内容不包含任何令牌值

### Requirement: 公开接口保持开放
以下接口 SHALL 不需要管理令牌也不需要登录会话即可访问：`GET /health`、`GET /api/health`、`GET /api/tags/vocabulary`、`GET /api/scenarios`、`POST /api/auth/register`、`POST /api/auth/login`，以及 `/docs`、`/redoc` 和 `/openapi.json`。其他接口不属于开放清单。

#### Scenario: 词表接口开放且返回词表
- **WHEN** 客户端不带任何凭据请求 `GET /api/tags/vocabulary`
- **THEN** 返回词表内容（包含能力域与标签），而不是某个用户的标签状态

#### Scenario: 健康检查开放
- **WHEN** 客户端不带任何凭据请求 `GET /api/health`
- **THEN** 返回 HTTP 200

#### Scenario: 注册与登录接口开放
- **WHEN** 客户端不带任何凭据请求 `POST /api/auth/register` 或 `POST /api/auth/login`
- **THEN** 请求按注册/登录的业务行为处理（凭据错误等返回各自的状态码），而不是 401 未认证

### Requirement: 令牌不出现在输出中
管理令牌 MUST NOT 出现在任何响应体、错误详情或日志中。鉴权失败 SHALL 记为警告级别，而不是错误级别。

#### Scenario: 鉴权失败的响应不回显令牌
- **WHEN** 客户端带错误令牌访问受保护接口
- **THEN** 响应体和日志中都不包含该令牌的值

### Requirement: 跨域来源由配置决定
服务端 SHALL 只对 `CORS_ORIGINS` 列出的来源返回跨域许可。未设置 `CORS_ORIGINS` 时，默认值只包含本地开发来源（`localhost:3000` 至 `localhost:3005` 与 `127.0.0.1:3000`）。服务端 MUST NOT 返回 `Access-Control-Allow-Credentials`。

#### Scenario: 白名单内的来源获准
- **WHEN** 来自 `http://localhost:3000` 的跨域请求到达，且该来源在 `CORS_ORIGINS` 中
- **THEN** 响应包含 `Access-Control-Allow-Origin: http://localhost:3000`

#### Scenario: 白名单外的来源不获准
- **WHEN** 来自不在白名单中的来源的跨域请求到达
- **THEN** 响应不包含 `Access-Control-Allow-Origin`

#### Scenario: 默认值不含外部来源
- **WHEN** 未设置 `CORS_ORIGINS`
- **THEN** 默认来源列表中不包含 `qoder.com` 或 `aicoding.aicoding-agent`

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

### Requirement: 前端可以清除令牌
前端 SHALL 提供清除已保存管理令牌的入口。清除后，下一次运维面请求不再携带 `X-Admin-Token`，并且收到 401 时重新请求输入。

#### Scenario: 清除后重新输入
- **WHEN** 用户清除管理令牌，然后发起运维面请求
- **THEN** 请求不带 `X-Admin-Token`，收到 401，并重新打开输入框

### Requirement: 前端后端地址统一
前端 SHALL 通过 `NEXT_PUBLIC_API_URL` 读取后端基地址：变量未定义时使用 `http://localhost:8000`；变量显式定义为空字符串时使用空基地址，使所有请求以同源相对路径发往当前站点（如 `/api/...`、`/uploads/...`、`/api/health`）；变量为非空值时使用该地址（忽略末尾多余的 `/`）。前端 MUST NOT 读取 `NEXT_PUBLIC_API_BASE_URL`。连接测试、导出下载、上传与运维面请求 SHALL 通过 api-client 与同一地址发出。

#### Scenario: 连接测试与其他请求同一地址
- **WHEN** 用户在简历页点击连接测试
- **THEN** 请求发往 `NEXT_PUBLIC_API_URL` 指定的地址（显式空值时发往同源相对路径），并附带令牌

#### Scenario: 旧变量不再生效
- **WHEN** 只设置了 `NEXT_PUBLIC_API_BASE_URL`
- **THEN** 请求仍发往默认地址，旧变量被忽略

#### Scenario: 未设置变量保持本地默认
- **WHEN** 构建或运行时未定义 `NEXT_PUBLIC_API_URL`
- **THEN** 请求发往 `http://localhost:8000`，本地前端开发保持可用

#### Scenario: 显式空值使用同源相对路径
- **WHEN** 以显式空字符串 `NEXT_PUBLIC_API_URL=""` 构建前端
- **THEN** 静态产物中的请求基地址为空，登录、注册、业务请求、导出下载、Logo 上传与管理配置均请求当前站点的 `/api/...` 等同源路径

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

### Requirement: 未配置会话密钥时拒绝认证
当服务端的 `FLUXCV_JWT_SECRET` 未设置或为空白时，注册、登录和会话校验 MUST 返回 HTTP 503，错误码为 `AUTH_NOT_CONFIGURED`，消息说明需要在服务端配置该变量。服务端 SHALL 在启动时输出一条警告日志。

#### Scenario: 未配置时注册登录被拒绝
- **WHEN** `FLUXCV_JWT_SECRET` 未设置，客户端请求 `POST /api/auth/register` 或 `POST /api/auth/login`
- **THEN** 返回 HTTP 503，错误码 `AUTH_NOT_CONFIGURED`，且不创建账号、不签发会话

#### Scenario: 未配置时已有会话被拒绝
- **WHEN** `FLUXCV_JWT_SECRET` 未设置，客户端带会话令牌请求业务接口
- **THEN** 返回 HTTP 503，错误码 `AUTH_NOT_CONFIGURED`，且不执行业务逻辑

#### Scenario: 启动时警告
- **WHEN** 服务端启动且 `FLUXCV_JWT_SECRET` 未设置
- **THEN** 日志中出现一条警告，内容不包含任何密钥值

### Requirement: 前端积分接口凭据与 402 门禁语义
前端 SHALL 按接口面附带凭据：会话面余额接口 `GET /api/credits/balance` 使用业务登录会话并附带 `Authorization: Bearer <会话令牌>`；运维面积分接口 `GET /api/admin/credits`、`GET /api/admin/credit-transactions`、`POST /api/admin/credits/adjust` 使用管理令牌并附带 `X-Admin-Token`，不附带业务会话令牌。业务接口返回 HTTP 402 `INSUFFICIENT_CREDITS` 时，前端 MUST NOT 视为会话失效（不清除 `fluxcv_session`、不跳转登录页），也 MUST NOT 打开管理令牌输入框或触发管理令牌事件；既有业务 401/503 与运维面 401/503 行为保持不变。

#### Scenario: 余额与积分运维请求各用各的凭据
- **WHEN** 已登录用户请求余额，以及管理员在 `/admin/accounts` 请求积分列表、流水或调整
- **THEN** 余额请求携带会话令牌且不带管理令牌；积分运维请求携带 `X-Admin-Token` 且不带业务会话令牌

#### Scenario: 402 不触发登录失效或管理令牌事件
- **WHEN** 工作区 AI 请求返回 402 `INSUFFICIENT_CREDITS`
- **THEN** 页面保留当前输入与登录状态，不跳转登录页、不弹出管理令牌输入框