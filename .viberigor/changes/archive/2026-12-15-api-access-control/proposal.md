# Proposal

## Why

I-003：后端 CORS 放开所有来源且允许凭证，写配置和触发 LLM 的接口没有任何鉴权。应用可能在 Docker、局域网或远程环境运行，任何能访问服务的人都能消耗 LLM 费用或改写用户数据。

## Classification

- **Type**: feature（新增鉴权与来源限制，属于安全加固）
- **Level**: L3。C3：跨后端路由层、中间件配置、前端请求层和设置界面，影响约 50 个路由。R3：涉及访问控制、LLM 费用和用户档案（含姓名、电话、邮箱）。取较高者 L3。

## What Changes

- **BREAKING** 后端新增 `FLUXCV_ADMIN_TOKEN` 配置项（来自 `.env`）。部署方必须设置它，前端必须提供它，否则受保护接口不可用。
- 新增 FastAPI 依赖 `require_admin_token`，挂在全部 `/api` 路由上，以下几个除外：`GET /api/health`、`GET /api/tags/vocabulary`、`GET /api/scenarios`（静态或健康检查数据）。这包括：
  - 所有写入或删除用户数据的路由（非 GET）；
  - 所有触发 LLM 或连接测试的路由（`/api/chat`、`/api/test-connection` 等）；
  - 所有读取用户数据的 GET 路由（姓名、电话、邮箱）；
  - `GET /api/config`（返回上游地址和密钥状态）。
- 令牌通过 `Authorization: Bearer <token>` 或 `X-Admin-Token` 请求头提供，用常量时间比较。
- 未配置令牌时，受保护接口返回 503 `ADMIN_TOKEN_NOT_CONFIGURED`，不放行（关闭式默认，已确认）。启动时输出一条警告。
- `CORSMiddleware` 的 `allow_origins` 改为读取 `CORS_ORIGINS`，默认值为本地开发来源（`localhost:3000` 起的几个端口）；`allow_credentials` 改为 `False`，因为鉴权用请求头而不用 cookie。
- 前端：api-client 对所有受保护请求自动附带令牌；收到 401 时弹出令牌输入框；收到 503（服务端未配置令牌）时不弹输入框，而是显示明确提示，要求管理员在服务端设置 `FLUXCV_ADMIN_TOKEN`；令牌保存在 `localStorage`（键 `fluxcv_admin_token`，已确认），设置界面提供清除入口。
- 文档与配置：`backend/.env.example` 增加 `FLUXCV_ADMIN_TOKEN` 说明；`backend/API.md` 写明鉴权规则、受保护接口清单和错误码。
- 测试：`conftest.py` 注入测试令牌；新增鉴权测试（遍历应用路由表检查覆盖、401/503、CORS、令牌不出现在响应和日志中）。

## Existing Behavior To Preserve

- 所有接口的请求体和成功响应结构不变；鉴权只新增 401 和 503 两种失败情况。
- 模型配置只接受模型名，密钥和地址不能通过 API 修改（llm-management 规格）。
- `/health`、`/api/health`、`/api/tags/vocabulary`、`/api/scenarios` 以及 OpenAPI 文档保持开放。
- LLM 调用路径、重试与超时、用量记录、标签归一与迁移行为不变。
- 后端测试基线 799 通过；测试不读写 `backend/data`，不调用真实 LLM。

## Acceptance Criteria

1. 除开放清单外的每个 `/api` 路由（包括所有 GET 读取接口和 `GET /api/config`），不带令牌请求返回 401 `UNAUTHORIZED`。测试遍历应用路由表，新增路由若未受保护且不在开放清单中，则测试失败。
2. 带正确令牌（`Authorization: Bearer` 或 `X-Admin-Token`）时请求通过；错误令牌返回 401；比较使用 `hmac.compare_digest`。
3. `FLUXCV_ADMIN_TOKEN` 未设置或为空时，受保护接口返回 503 `ADMIN_TOKEN_NOT_CONFIGURED`，且启动日志有一条警告。
4. `/health`、`/api/health`、`/api/tags/vocabulary`、`/api/scenarios` 和 `/docs` 不需要令牌即可访问；其他路由一律需要。
5. `CORS_ORIGINS` 决定 `Access-Control-Allow-Origin`：白名单内的来源返回该来源，白名单外的预检请求不返回该响应头；`Access-Control-Allow-Credentials` 不返回。未设置 `CORS_ORIGINS` 时默认为本地开发来源。
6. 令牌不出现在任何响应体、错误信息或日志中（测试搜索响应与日志文本验证）。
7. 前端：首次收到 401 时弹出令牌输入框；收到 503 时显示提示“服务端未设置 FLUXCV_ADMIN_TOKEN，请管理员在服务端 .env 中配置后重启”，不弹输入框；保存后写入 `localStorage` 的 `fluxcv_admin_token`；此后 api-client 的请求自动带上令牌；清除后下次请求重新要求输入。
8. 前端类型检查错误数不增加，`next lint` 不新增错误，`npm run build` 通过（构建后按规则还原 `frontend/dist`）。
9. 后端全量测试通过；测试用固定测试令牌，不读写 `backend/data`，不调用真实 LLM。
10. `backend/API.md` 写明鉴权规则、受保护接口清单和错误码；`backend/.env.example` 包含 `FLUXCV_ADMIN_TOKEN` 和 `CORS_ORIGINS` 示例。
11. 写入 `.viberigor/issues.md`：I-003 按本变更的结果更新状态。

## Decisions Confirmed

- **A. 读取接口也加鉴权**（用户确认，推荐项）。
- **B. 未配置令牌时返回 503，不放行**（用户确认，推荐项）。
- **C. 令牌存 `localStorage`**（用户要求）。已知风险：页面中的任何脚本都能读取它，所以前端需要避免引入不可信脚本。
- **D. 单一共享管理令牌，没有用户级权限**（用户确认）。

## Capabilities

### New Capabilities
- `api-access-control`: 受保护接口的令牌校验、未配置时的处理、CORS 来源白名单，以及前端令牌的输入与附带规则。

### Modified Capabilities
- 无。各业务能力的请求和响应规格不变，鉴权作为新能力的横切要求；若确认时认为应逐个修改已有规格，再补记。

## Impact

- 后端：`app/config.py`（新增 `FLUXCV_ADMIN_TOKEN`）、`app/main.py`（CORS 与启动警告）、新增 `app/security.py`（依赖函数）、`app/routes/*`（挂载依赖，约 50 个路由，其中 3 个 GET 开放）、`tests/`（conftest 与新增鉴权测试）。
- 前端：`src/lib/api-client.ts`（附带令牌、401/503 处理）、`src/hooks/useModelConfig.ts` 和模型配置弹窗（令牌输入与清除）、必要时的全局提示组件。
- 文档与配置：`backend/.env.example`、`backend/API.md`。
- 部署：Docker 或局域网部署需要设置 `FLUXCV_ADMIN_TOKEN` 和 `CORS_ORIGINS`（包含前端访问地址）。
