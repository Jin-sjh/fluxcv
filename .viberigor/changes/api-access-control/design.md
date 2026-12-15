# Design

## Context

- 相关经验：`llm-management` 的 knowledge 记录了密钥边界（密钥只在服务端读取，配置接口只接受模型名，日志和错误信息脱敏）。本设计沿用这一边界：令牌不进入响应、日志和错误详情。
- `two-layer-selection` 和 `resume-snapshot` 的设计里把 I-003 记为“无鉴权”的已知风险，并约定新接口不扩大这个暴露面。本变更把它关闭。
- 当前状况（已读代码核实）：
  - `backend/app/main.py` 中 `CORSMiddleware` 写死 `allow_origins=["*"]`、`allow_credentials=True`，没有使用 `settings.cors_origins_list`。
  - `backend/app/config.py` 的 `CORS_ORIGINS` 默认值包含 `https://qoder.com` 和 `https://aicoding.aicoding-agent` 等非本项目来源。
  - `backend/app/routes/__init__.py` 用 `api_router.include_router(...)` 挂载 12 个路由器，没有任何鉴权依赖。
  - 三个接口需要保持开放：`GET /api/health`（`backend/app/routes/config.py:31`）、`GET /api/tags/vocabulary`（`backend/app/routes/tags.py:19`）、`GET /api/scenarios`（`backend/app/routes/resume_structure.py:17`）。根路径 `GET /health`（`backend/app/main.py:103`）在 `api_router` 之外，本来就不受影响。
  - `tags.py` 里 `/vocabulary` 与 `/{user_id}` 同在一个路由器，文件注释要求 `/vocabulary` 必须先注册。把它移到公共路由器后，公共路由器必须先于 `tags_router` 挂载。
  - `backend/tests/conftest.py` 的 `client` 夹具是 `TestClient(app)`；全仓库只有这一处和另一个测试文件创建 `TestClient`。
  - 前端只有 `frontend/src/lib/api-client.ts` 统一发请求，唯一例外是 `frontend/src/app/resume/page.tsx` 中的连接测试直接调用 `fetch`。
  - `frontend/src/components/ui/dialog.tsx` 已存在，可复用。
  - 错误响应统一为 `{"status": "error", "code", "message", "details"}`（`FluxCVException.to_dict`）。

## Goals and non-goals

目标：
- 除三个开放接口外，每个 `/api` 路由都要求管理令牌；未带或带错令牌返回 401，服务端未配置令牌返回 503。
- CORS 来源来自 `CORS_ORIGINS`，默认只包含本地开发来源；不再允许凭证。
- 前端：401 时弹出令牌输入框，503 时只显示配置提示。

非目标：
- 用户级权限、登录、令牌轮换和过期。
- 修改 `/docs` 和 `/openapi.json` 的可见性（保持开放，记录在风险里）。
- I-005 的两个导出接口（单独变更）。

## Alternatives considered

1. **在每个路由器上挂依赖（采用）**。`include_router(..., dependencies=[Depends(require_admin_token)])`。优点：符合 FastAPI 习惯，依赖在路由解析阶段执行，早于请求体校验；开放接口可以放进单独的公共路由器，不挂依赖。缺点：新增路由器时要记得挂依赖，所以用覆盖测试兜底（遍历路由表）。
2. **中间件做默认拒绝**。按路径前缀检查，开放清单写在中间件里。优点：新路由默认受保护。缺点：绕过 FastAPI 的依赖注入，错误格式要在中间件里手写，测试和调试更绕；与用户要求的“FastAPI 依赖”不一致。
3. **按来源 IP 放行（127.0.0.1）**。被用户否决：Docker 桥接网络下来源地址不是 127.0.0.1，会误拒或误放。

采用 1，并用覆盖测试检查“受保护路由数量 = 全部 `/api` 路由 − 三个开放接口”。

## 修订记录（阶段 4 之后）

- **鉴权前置于请求体解析**（用户决定）：路由依赖在 FastAPI 解析请求体之后才执行，畸形 JSON 会先得到 422。因此新增 ASGI 外层 `AdminTokenGate`（`app/security.py`），在路由和请求体解析之前检查令牌，采用默认拒绝：除 `PUBLIC_REQUESTS` 中的 (方法, 路径) 外，所有 HTTP 请求都需要令牌，包括不存在的路径。OPTIONS（CORS 预检）直接放行。路由上的 `require_admin_token` 依赖保留，作为每个路由器的显式声明。
- 该网关注册在 CORS 之前，因此 CORS 是最外层，401/503 响应也带有允许来源的 CORS 头。

## Modification points

后端：
- `app/config.py`：新增 `FLUXCV_ADMIN_TOKEN: Optional[str]`（读取时去掉首尾空白，空串视为未配置）；`CORS_ORIGINS` 默认值改为仅本地开发来源 `http://localhost:3000` 至 `http://localhost:3005` 与 `http://127.0.0.1:3000`（去掉两个非本项目域名）。
- `app/security.py`（新增）：`AdminTokenNotConfigured(FluxCVException)`（状态 503，代码 `ADMIN_TOKEN_NOT_CONFIGURED`，消息为“服务端未设置 FLUXCV_ADMIN_TOKEN，请在服务端 .env 中配置后重启”；前端据代码判断，不依赖消息文本）、`AdminTokenInvalid(FluxCVException)`（代码 `UNAUTHORIZED`，构造时必须显式传 `status_code=401`，否则 `main.py` 的处理器会用默认值 400）、`require_admin_token(request)`：
  - 每次请求读取 `settings.FLUXCV_ADMIN_TOKEN`（不缓存，便于测试替换）；
  - 为空 → 503；
  - 从 `X-Admin-Token` 或 `Authorization: Bearer` 取令牌，缺失或不匹配 → 401；比较前两边都用 `.encode("utf-8")` 转成字节，再用 `hmac.compare_digest`（Starlette 把请求头按 latin-1 解码，非 ASCII 字符串直接传给 `compare_digest` 会抛 TypeError，变成 500）；
  - 鉴权失败记录为 WARNING，不记为 ERROR（`main.py` 会把所有 `FluxCVException` 记为 ERROR，未授权探测会刷屏）；
  - 异常消息不包含令牌内容。
- `app/routes/config.py`：`GET /api/health` 移到新的 `public_router`；`/test-connection`、`GET /config`、`POST /config` 保留在受保护的 `config_router`。
- `app/routes/tags.py`：`/vocabulary` 移到 `public_router`，其余保留。
- `app/routes/resume_structure.py`：`/scenarios` 移到 `public_router`，其余保留。
- `app/routes/__init__.py`：`public_router` 不挂依赖，并且在 `tags_router` 之前挂载；其余路由器各自 `dependencies=[Depends(require_admin_token)]`。已核实：嵌套路由器（`data_entry`、`resume_gen`）会先被展平到父路由器，依赖会作用于所有子路由。
- `app/main.py`：
  - `CORSMiddleware(allow_origins=settings.cors_origins_list, allow_credentials=False, allow_methods=["*"], allow_headers=["*"])`；
  - 启动时若令牌为空，输出一条 WARNING 日志，内容不含令牌。
- 日志：不记录请求头。

前端：
- `src/lib/admin-token.ts`（新增）：`getAdminToken()`、`setAdminToken()`、`clearAdminToken()`，键 `fluxcv_admin_token`，读写 `localStorage`。
- `src/lib/api-client.ts`：
  - 请求头合并写成 `{ ...defaults, ...callerHeaders, ...adminHeaders() }`，其中 `const { headers: callerHeaders, ...rest } = options ?? {}`，再 `fetch(url, { ...rest, headers })`。现在的代码是 `headers: {...}, ...options`，调用方传 `headers` 会整体覆盖默认值，连 `Content-Type` 也丢（已核实 `api-client.ts:26`、`:42`）。令牌头放最后，调用方不能覆盖；

  - `request` 和 `requestBlob` 统一附带 `X-Admin-Token`（有令牌时）；
  - `requestBlob` 现在抛普通 `Error`，改为同样抛 `APIError` 并走同一套 401 / 503 处理。否则导出接口（`exportPdf`、`exportResume`）不会弹出令牌输入框；
  - `APIError` 增加 `code` 字段，从响应的 `code` 读取（后端错误体为 `{status, code, message, details}`，现在只读 `detail`/`message`）；
  - `testConnection` 的返回类型补齐后端实际字段：`success`、`error?`、`response?`、`model_used?`、`config?: { base_url, model }`（`backend/app/routes/config.py:43-73`）。连接测试失败时后端返回 HTTP 200 且 `success: false`，所以迁移后成功和失败的判断方式不变；
  - 401 时派发 `window` 事件 `fluxcv:admin-token-required`；503 且代码为 `ADMIN_TOKEN_NOT_CONFIGURED` 时派发 `fluxcv:admin-token-unconfigured`；两者仍抛出 `APIError`。
- `src/app/resume/page.tsx`：连接测试改为调用 `apiClient.testConnection()`，删除直接 `fetch`（I-007）。页面里的错误处理与令牌处理因此统一由 api-client 负责，不再重复。页面读取的 `data.model_used || data.config?.model`、`data.error` 与新类型一致。
- `frontend/src/lib/api-client.ts`：环境变量统一为 `NEXT_PUBLIC_API_URL`（已是现状，默认 `http://localhost:8000`）。`.env.example` 与文档改用同一名字，不再出现 `NEXT_PUBLIC_API_BASE_URL`。

- `src/components/admin-token-gate.tsx`（新增，客户端组件，因为 `layout.tsx` 是服务端组件）：
  - 监听上面两个事件。401 时打开输入框（复用 `ui/dialog.tsx`），保存后关闭；同一时间只打开一个对话框，多个并发 401 合并为一次提示；
  - 失败的请求不自动重试，用户保存令牌后由用户重新操作；
  - 503 时显示提示条“服务端未设置 FLUXCV_ADMIN_TOKEN，请在服务端 .env 中配置后重启”，不打开输入框；
  - 提供“清除令牌”按钮。
  - 预期行为：首次加载时，在用户输入令牌之前发出的请求（例如挂载时的 `useModelConfig` 读取 `GET /api/config`）会触发一次输入框。这是设计内的，不是缺陷。
- `src/app/layout.tsx`：挂载 `AdminTokenGate`。

文档与配置：
  - `backend/.env.example`：增加 `FLUXCV_ADMIN_TOKEN` 与 `CORS_ORIGINS` 的说明注释；
  - `backend/API.md`：增加鉴权章节（受保护与开放清单、401 / 503 错误码、令牌头格式）；
  - `frontend/.env.example`：`NEXT_PUBLIC_API_BASE_URL` 改为 `NEXT_PUBLIC_API_URL=http://localhost:8000`，注释写明：静态导出时此值在构建时写入产物，部署后必须指向后端的公开地址，修改后需要重新构建前端；
  - `API_ENCRYPTION_DEPLOYMENT_FIX.md`（根目录部署说明）：第 83、118、199 行的 `NEXT_PUBLIC_API_BASE_URL`（“部署时应为空”）改为 `NEXT_PUBLIC_API_URL` 并写明须填后端公开地址。该文档说“留空即同源”，与 api-client 的 `||` 默认值相矛盾，不能保留；
  - `.viberigor/rules/scopes/frontend.md` 第 16 行：删去“只有 resume/page.tsx 的测试连接用 NEXT_PUBLIC_API_BASE_URL”的例外说明；
  - `.viberigor/artifacts/project/context/overview.md` 第 80 行：同步变量名；
  - `.viberigor/issues.md` I-007：标注为由本变更关闭。
- `frontend/dist`：环境变量在静态导出时写入产物，改动后必须重新构建并提交 `dist`。按规则单独作为 `build(frontend)` 提交，不与功能提交混在一起。

测试：
- `tests/conftest.py`：`client` 夹具设置 `FLUXCV_ADMIN_TOKEN` 为固定测试值（monkeypatch），并给 `TestClient` 设置默认请求头。
- `tests/test_admin_auth.py`（新增）：覆盖以下内容。
  - 路由覆盖：遍历 `app.router.routes` 及其 `.methods`（包含 HEAD、OPTIONS，不依赖 `include_in_schema`）。除开放清单外，每个 `/api` 路由无令牌请求必须返回 401（或未配置时 503）。不用 `app.openapi()`，因为它会跳过 `include_in_schema=False` 的路由，也不列出 HEAD、OPTIONS。
  - 401 / 503 / 通过三种情况，两种请求头都测。
  - 无请求体也无令牌的 POST 返回 401，而不是 422（依赖先于请求体字段校验执行）。
  - 开放接口无令牌返回正常结果：`GET /api/tags/vocabulary` 返回词表主体（不是 `/{user_id}` 的用户状态），`GET /api/scenarios`、`GET /api/health` 同样。
  - 尾斜杠和双斜杠变体（如 `/api/profile/x/`、`//api/...`）不能绕过依赖。
  - CORS：白名单来源返回 `Access-Control-Allow-Origin`，非白名单不返回，`Access-Control-Allow-Credentials` 不出现。
  - 令牌不出现在响应、错误详情中。
  - 已存在的探测路由（`test_resume_selection.py:125`、`test_resume_snapshot.py:168`）在 `finally` 中移除，不需要改动。

## Interface impact

- 所有受保护接口新增两种失败：401 `UNAUTHORIZED`、503 `ADMIN_TOKEN_NOT_CONFIGURED`。成功响应和请求体不变。
- 开放接口不变：`/health`、`/api/health`、`/api/tags/vocabulary`、`/api/scenarios`。
- `/api/config` 的 GET 和 POST 现在需要令牌，响应结构不变。
- `CORS_ORIGINS` 的默认值变化：仅影响未显式设置该变量的部署。

## Stored data impact

无。不修改 `backend/data`、点库、简历快照或标签数据。`POST /api/config` 写 `.env` 的逻辑不变，其余行（包括 `FLUXCV_ADMIN_TOKEN`）保持原样。

## Technical decisions

- **请求头**：同时接受 `X-Admin-Token` 和 `Authorization: Bearer`。前端只发送 `X-Admin-Token`，因为它不会被代理当作标准认证头处理。
- **令牌比较**：两边转为 UTF-8 字节后用 `hmac.compare_digest`。等长时间恒定；长度会泄露，对单一共享令牌可以接受。
- **CORS 与凭证**：`allow_credentials=False`。鉴权只靠请求头，不用 cookie；这样即使 `CORS_ORIGINS` 配置了多个来源，也不会因凭证共享而扩大风险。
- **默认 CORS 来源**：去掉两个非本项目域名。这是对 I-003 的一部分修正，需要在评审中确认。
- **令牌不缓存**：`require_admin_token` 每次读取设置，允许测试替换；代价是一次属性读取，可忽略。
- **503 与 401 分开**：未配置是部署问题，不应让用户输入令牌；前端据此区分提示。

## Compatibility

- 已部署的旧前端不带令牌，会收到 401 或 503；这是本变更的有意行为，需要同时发布前端和后端。
- 发布顺序：先部署后端并确保 `FLUXCV_ADMIN_TOKEN` 已设置，再部署前端。若反过来，所有受保护调用会返回 503，前端只显示配置提示。
- 现有 Docker 部署需要在 `.env` 中新增 `FLUXCV_ADMIN_TOKEN`，并在容器中重启后端。
- 依赖默认 `CORS_ORIGINS` 中 `qoder.com` 或 `aicoding.aicoding-agent` 来源的部署，会因默认值变窄而静默失败。发布说明必须写明。
- 环境变量改名：`NEXT_PUBLIC_API_BASE_URL` 不再被读取，发布说明必须写明。原先把它留空的同源部署，现在所有请求都会回落到 `http://localhost:8000`（api-client 一直如此，只有连接测试例外）。这些部署必须设置 `NEXT_PUBLIC_API_URL` 为后端的公开地址，然后重新构建前端。
- 连接测试的请求目标从同源或 `NEXT_PUBLIC_API_BASE_URL` 变为 `NEXT_PUBLIC_API_URL`。对只设置了 `NEXT_PUBLIC_API_BASE_URL` 的部署，连接测试会改走 `NEXT_PUBLIC_API_URL`，所以设置必须一起迁移。
- 旧的 `CORS_ORIGINS` 设置（显式配置）不受影响；只有没有设置该变量的部署，默认来源会变窄。
- `FLUXCV_ADMIN_TOKEN` 未配置时，本地开发需要先在 `.env` 设置。

## Regression scope

- 后端全量测试（基线 799）。特别关注：所有依赖 `client` 夹具的测试；`test_point_api.py` 等直接构造请求的测试。
- `tests/test_tag_routes.py`（词表接口，`/vocabulary` 必须保持开放）。
- `tests/test_resume_structure*`（`/scenarios` 保持开放）。
- `test_llm_*` 和 `config` 相关测试：`/api/test-connection` 与 `GET/POST /api/config` 现在需要令牌。
- 前端：类型检查错误数不增加；lint 不新增错误；build 通过；浏览器手工检查：无令牌 401 弹窗、保存后请求通过、503 提示、清除令牌。

## Rollback

- 后端：从各路由器的 `include_router` 去掉 `dependencies`，把 CORS 恢复为原配置。配置项可以保留。
- 前端：`AdminTokenGate` 和 `admin-token.ts` 可以删除，api-client 去掉附带的请求头。令牌存储的键留在用户浏览器里，不影响功能。
- 数据层没有改动，无需数据回滚。

## Risks
- 前端多个并发请求同时 401 时只弹一次对话框，失败请求不重试。用户保存令牌后需要重新操作。
- I-007 由本变更关闭。风险是部署方忘记迁移环境变量名：这会让所有请求回落到 `localhost:8000`。发布说明与部署检查清单必须包含此项。

- localStorage 中的令牌可被页面内任何脚本读取（已在提案中确认接受）。缓解：不引入第三方脚本，并在 API.md 里写明。
- `/docs` 与 `/openapi.json` 保持开放，会暴露接口结构；风险低，但需在部署说明中提及。
- 覆盖测试依赖 `openapi()` 的路径列表；如果新增路由但不挂依赖，且没有加入开放清单，测试会失败——这是期望的行为。

## Checkpoints (L3)

- **CP1（后端）**：完成后端改动和 `test_admin_auth.py`，全量后端测试通过。停下给用户看：受保护路由清单、开放清单、CORS 默认值变化。
- **CP2（前端）**：完成前端改动后，`tsc`、`lint`、`build` 结果，以及浏览器中的 401 弹窗、503 提示、令牌保存与清除的截图或描述。
- **CP3（文档与收尾）**：`.env.example`、`API.md` 更新，issues 状态回写。

## Open questions

- 无阻塞项。已在本设计中写明并待用户确认的两点：默认 CORS 来源变窄，以及 `/docs` 与 `/openapi.json` 保持开放。
- 评审的 11 条意见已全部吸收到本设计（见修订记录）。环境变量统一与连接测试迁移由本变更关闭 I-007。

## 修订记录（评审后）

评审的 11 条意见逐条处理：
1. 公共路由器挂载顺序（已吸收）；
2. 请求头被覆盖、`requestBlob` 错误路径（已吸收，改写为显式合并，令牌头放最后）；
3. 连接测试基地址（原先推迟到 I-007；本次已解决：统一为 `NEXT_PUBLIC_API_URL`，连接测试迁移到 api-client）；
4. compare_digest 非 ASCII 问题（已吸收）；
5. 覆盖测试改用 `app.router.routes`（已吸收）；
6. 无请求体无令牌返回 401 的测试（已吸收）；
7. `/health` 路径引用（已修正）；
8. `AdminTokenInvalid` 显式 401、鉴权失败改为 WARNING（已吸收）；
9. 测试夹具与探测路由（已核实：除共享夹具和一个生命周期测试外，没有其他地方直接构造客户端；网关测试只打桩 HTTP 传输层，不调用路由）；
10. 并发 401 单对话框、不自动重试、首次加载的预期提示、`AdminTokenGate` 为客户端组件（已吸收；`ui/dialog.tsx` 为 Radix 模态框，已核实）；
11. 发布顺序与 `.env` 步骤（已吸收）。

本次新增：I-007 关闭（环境变量统一、resume 页迁移到 api-client）、api-client 请求头合并的具体写法、`APIError.code`、`testConnection` 类型补齐、`frontend/dist` 单独提交、`CORS_ORIGINS` 与环境变量改名的发布说明。
