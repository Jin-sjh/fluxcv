# api-access-control Specification

## Purpose
服务端 API 的访问控制：除少数公开接口外，所有接口都需要管理令牌；未配置令牌时拒绝而不是放行；跨域来源由配置决定；前端负责保存令牌并在需要时请求输入。

## Requirements
### Requirement: 受保护接口需要管理令牌
除开放清单外，每个 `/api` 路由 SHALL 要求管理令牌。令牌由 `X-Admin-Token` 请求头或 `Authorization: Bearer <token>` 请求头提供，两者任一匹配即可。缺失或不匹配的令牌 MUST 返回 401，错误码为 `UNAUTHORIZED`。

#### Scenario: 无令牌访问受保护接口
- **WHEN** 客户端不带任何令牌请求 `GET /api/profiles`
- **THEN** 返回 HTTP 401，错误码 `UNAUTHORIZED`，且不执行业务逻辑

#### Scenario: 用请求头 X-Admin-Token 通过
- **WHEN** 客户端带正确的 `X-Admin-Token` 请求头访问受保护接口
- **THEN** 请求按原有行为处理，返回业务结果

#### Scenario: 用 Bearer 令牌通过
- **WHEN** 客户端带 `Authorization: Bearer <正确令牌>` 访问受保护接口
- **THEN** 请求按原有行为处理

#### Scenario: 错误令牌被拒绝
- **WHEN** 客户端带错误的令牌访问受保护接口
- **THEN** 返回 HTTP 401，错误码 `UNAUTHORIZED`

#### Scenario: 无请求体的写入请求先被拒绝
- **WHEN** 客户端不带令牌也不带请求体发送 `POST` 到受保护接口
- **THEN** 返回 HTTP 401，而不是 422

#### Scenario: 畸形请求体在鉴权前被拒绝
- **WHEN** 客户端不带令牌，发送内容为非法 JSON 的 `POST` 到受保护接口
- **THEN** 返回 HTTP 401，而不是请求体校验错误（422），且请求体不被解析

#### Scenario: 未知路径默认拒绝
- **WHEN** 客户端不带令牌请求一个不存在的 `/api` 路径
- **THEN** 返回 HTTP 401，而不是 404

### Requirement: 未配置令牌时拒绝访问
当服务端的 `FLUXCV_ADMIN_TOKEN` 未设置或为空白时，受保护接口 MUST 返回 HTTP 503，错误码为 `ADMIN_TOKEN_NOT_CONFIGURED`，消息说明需要在服务端配置该变量。服务端 SHALL 在启动时输出一条警告日志。

#### Scenario: 未配置时请求被拒绝
- **WHEN** `FLUXCV_ADMIN_TOKEN` 未设置，客户端请求受保护接口（即使带了任意令牌）
- **THEN** 返回 HTTP 503，错误码 `ADMIN_TOKEN_NOT_CONFIGURED`，且不执行业务逻辑

#### Scenario: 启动时警告
- **WHEN** 服务端启动且 `FLUXCV_ADMIN_TOKEN` 未设置
- **THEN** 日志中出现一条警告，内容不包含任何令牌值

### Requirement: 公开接口保持开放
以下接口 SHALL 不需要令牌即可访问：`GET /health`、`GET /api/health`、`GET /api/tags/vocabulary`、`GET /api/scenarios`，以及 `/docs`、`/redoc` 和 `/openapi.json`。其他接口不属于开放清单。

#### Scenario: 词表接口开放且返回词表
- **WHEN** 客户端不带令牌请求 `GET /api/tags/vocabulary`
- **THEN** 返回词表内容（包含能力域与标签），而不是某个用户的标签状态

#### Scenario: 健康检查开放
- **WHEN** 客户端不带令牌请求 `GET /api/health`
- **THEN** 返回 HTTP 200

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

### Requirement: 前端保存并附带令牌
前端 SHALL 把管理令牌保存在浏览器 `localStorage` 的 `fluxcv_admin_token` 键下。所有经过 api-client 的请求（包括导出文件和连接测试）MUST 在有令牌时附带 `X-Admin-Token` 请求头，且调用方传入的请求头 MUST NOT 覆盖该请求头。

#### Scenario: 有令牌时请求自动附带
- **WHEN** 令牌已保存，前端调用任意 api-client 方法
- **THEN** 请求包含 `X-Admin-Token` 请求头，且 `Content-Type` 仍为 `application/json`

#### Scenario: 调用方请求头不覆盖令牌
- **WHEN** 调用方传入自定义 `headers`
- **THEN** 默认请求头与令牌请求头都保留，调用方的字段被合并

### Requirement: 前端在 401 时请求输入令牌
前端 SHALL 在收到 401 时打开令牌输入框。同一时间最多打开一个输入框，并发的 401 只合并为一次提示。失败的请求不自动重试。令牌保存后输入框关闭。

#### Scenario: 首次 401 弹出输入框
- **WHEN** 没有保存令牌的情况下，前端收到 401
- **THEN** 打开令牌输入框，且只打开一个

#### Scenario: 并发 401 只提示一次
- **WHEN** 多个请求同时收到 401
- **THEN** 页面上只出现一个输入框

### Requirement: 前端在 503 时显示配置提示
前端 SHALL 在收到错误码 `ADMIN_TOKEN_NOT_CONFIGURED` 的 503 时，显示提示“服务端未设置 FLUXCV_ADMIN_TOKEN，请在服务端 .env 中配置后重启”，并且 MUST NOT 打开令牌输入框。

#### Scenario: 服务端未配置令牌
- **WHEN** 前端收到 503，错误码为 `ADMIN_TOKEN_NOT_CONFIGURED`
- **THEN** 页面显示配置提示，没有令牌输入框

### Requirement: 前端可以清除令牌
前端 SHALL 提供清除已保存令牌的入口。清除后，下一次受保护请求不再携带令牌，并且收到 401 时重新请求输入。

#### Scenario: 清除后重新输入
- **WHEN** 用户清除令牌，然后发起受保护请求
- **THEN** 请求不带令牌，收到 401，并重新打开输入框

### Requirement: 前端后端地址统一
前端 SHALL 通过 `NEXT_PUBLIC_API_URL` 读取后端地址，未设置时使用 `http://localhost:8000`。前端 MUST NOT 读取 `NEXT_PUBLIC_API_BASE_URL`。连接测试 SHALL 通过 api-client 发出，与其他请求使用同一地址。

#### Scenario: 连接测试与其他请求同一地址
- **WHEN** 用户在简历页点击连接测试
- **THEN** 请求发往 `NEXT_PUBLIC_API_URL` 指定的地址，并附带令牌

#### Scenario: 旧变量不再生效
- **WHEN** 只设置了 `NEXT_PUBLIC_API_BASE_URL`
- **THEN** 请求仍发往默认地址，旧变量被忽略
