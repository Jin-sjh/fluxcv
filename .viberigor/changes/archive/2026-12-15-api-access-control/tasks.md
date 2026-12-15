# Tasks

## 1. 后端鉴权与配置

- [x] 1.1 新增配置项与默认 CORS 来源
  - Files: `backend/app/config.py`, `backend/.env.example`
  - Steps: 新增 `FLUXCV_ADMIN_TOKEN: Optional[str]`，读取时去掉首尾空白，空串视为未配置；`CORS_ORIGINS` 默认值改为 `http://localhost:3000` 至 `http://localhost:3005` 与 `http://127.0.0.1:3000`，去掉 `qoder.com` 和 `aicoding.aicoding-agent`；`.env.example` 补充两个变量的说明。
  - Verify: `cd backend && ./venv/Scripts/python -c "from app.config import settings; print(settings.cors_origins_list)"` 不含 `qoder.com`；`pytest -q tests/test_admin_auth.py::test_cors_default_origins`（在 2.2 中实现）通过。
  - Depends on: 无

- [x] 1.2 实现鉴权依赖与错误类型
  - Files: `backend/app/security.py`（新增）
  - Steps: 新增 `AdminTokenNotConfigured`（503，`ADMIN_TOKEN_NOT_CONFIGURED`，消息“服务端未设置 FLUXCV_ADMIN_TOKEN，请在服务端 .env 中配置后重启”）和 `AdminTokenInvalid`（401，`UNAUTHORIZED`，构造时显式传 `status_code=401`）；`require_admin_token(request)` 每次读取设置；令牌来自 `X-Admin-Token` 或 `Authorization: Bearer`；两边都转 UTF-8 字节后用 `hmac.compare_digest` 比较；鉴权失败记 WARNING，日志不含令牌和请求头。
  - Verify: 在 1.3 后由 `tests/test_admin_auth.py` 覆盖；本任务单独的检查是 `./venv/Scripts/python -c "import app.security"` 无错误。
  - Depends on: 1.1

- [x] 1.3 挂载依赖并调整路由归属
  - Files: `backend/app/routes/__init__.py`, `backend/app/routes/config.py`, `backend/app/routes/tags.py`, `backend/app/routes/resume_structure.py`
  - Steps: 新增 `public_router`，包含 `GET /api/health`、`GET /api/tags/vocabulary`、`GET /api/scenarios`，不挂依赖，并且在 `tags_router` 之前挂载；其余 11 个路由器各自 `dependencies=[Depends(require_admin_token)]`；从原路由器中移出上述三个开放接口，其他路由保持不变。
  - Verify: `pytest -q tests/test_admin_auth.py::test_public_routes_open` 与 `test_vocabulary_not_shadowed` 通过。
  - Depends on: 1.2

- [x] 1.4 CORS 与启动警告
  - Files: `backend/app/main.py`
  - Steps: `CORSMiddleware` 改为 `allow_origins=settings.cors_origins_list`，`allow_credentials=False`，其余保持；启动时若令牌为空，记录一条 WARNING，不含令牌值。
  - Verify: `pytest -q tests/test_admin_auth.py::test_cors_*` 通过；`tests/test_admin_auth.py::test_startup_warning_without_token` 通过。
  - Depends on: 1.1

## 2. 后端测试与文档

- [x] 2.1 测试夹具带令牌，现有测试保持通过
  - Files: `backend/tests/conftest.py`
  - Steps: 用 `monkeypatch` 把 `FLUXCV_ADMIN_TOKEN` 设为固定测试值；`client` 夹具设置默认的 `X-Admin-Token` 请求头；不读写 `backend/data`，不调用真实 LLM（沿用现有打桩）。
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests` 全部通过，数量不少于基线 799（新增测试在 2.2 计入）。
  - Depends on: 1.3

- [x] 2.2 鉴权测试
  - Files: `backend/tests/test_admin_auth.py`（新增）
  - Steps: 覆盖路由表：遍历 `app.router.routes` 及其 `.methods`（含 HEAD、OPTIONS），除开放清单外每个 `/api` 路由无令牌返回 401（未配置时 503）；401 / 503 / 通过，两种请求头都测；无请求体且无令牌的 POST 返回 401；`GET /api/tags/vocabulary` 无令牌返回词表主体；`/docs`、`/redoc`、`/openapi.json` 无令牌可访问；尾斜杠与 `//api` 变体不能绕过；CORS 白名单来源获准、外部来源不获准、不返回 `Access-Control-Allow-Credentials`、默认值不含外部来源；鉴权失败时响应与日志不含令牌。
  - Verify: `./venv/Scripts/python -m pytest -q tests/test_admin_auth.py` 全部通过。
  - Depends on: 1.4, 2.1

- [x] 2.3 后端文档
  - Files: `backend/API.md`, `backend/.env.example`
  - Steps: `API.md` 增加鉴权章节：令牌请求头格式、开放清单、401 与 503 错误码、`CORS_ORIGINS` 默认值变化；`.env.example` 的说明与 1.1 一致。
  - Verify: `grep -n "ADMIN_TOKEN\|CORS_ORIGINS" backend/API.md backend/.env.example` 两个文件都有匹配；No test needed: 文档改动，内容由 2.2 的测试间接约束。
  - Depends on: 1.4

## 3. 前端令牌与 api-client

- [x] 3.1 令牌存储模块
  - Files: `frontend/src/lib/admin-token.ts`（新增）
  - Steps: 导出 `getAdminToken()`、`setAdminToken(token)`、`clearAdminToken()`，键为 `fluxcv_admin_token`，读写 `localStorage`；导出 `adminHeaders()`，有令牌时返回 `{ "X-Admin-Token": token }`，否则返回空对象；去掉首尾空白，空串等同于未保存；服务端渲染时（无 `window`）安全返回空。
  - Verify: `cd frontend && npx tsc --noEmit -p tsconfig.json` 错误数不增加。
  - Depends on: 无

- [x] 3.2 api-client 请求头合并、错误处理与连接测试类型
  - Files: `frontend/src/lib/api-client.ts`
  - Steps: `request` 与 `requestBlob` 改为 `const { headers: callerHeaders, ...rest } = options ?? {}`，`fetch(url, { ...rest, headers: { ...defaults, ...callerHeaders, ...adminHeaders() } })`；`requestBlob` 失败时抛 `APIError` 并走同一套 401 / 503 处理；`APIError` 增加 `code`，读取响应中的 `code`，并兼容 `message`；401 派发 `fluxcv:admin-token-required`，503 且 `code === "ADMIN_TOKEN_NOT_CONFIGURED"` 派发 `fluxcv:admin-token-unconfigured`，两者仍抛出；`testConnection` 返回类型补齐 `model_used?`、`config?: { base_url: string; model: string }`；`API_BASE` 保持读取 `NEXT_PUBLIC_API_URL`，默认 `http://localhost:8000`。
  - Verify: `npx tsc --noEmit -p tsconfig.json` 错误数不增加；`npx next lint` 不新增错误；`grep -n "NEXT_PUBLIC_API_BASE_URL" frontend/src/lib/api-client.ts` 无匹配。
  - Depends on: 3.1

- [x] 3.3 令牌输入框与配置提示组件
  - Files: `frontend/src/components/admin-token-gate.tsx`（新增）, `frontend/src/app/layout.tsx`
  - Steps: 客户端组件，监听两个事件：`admin-token-required` 打开输入框（复用 `components/ui/dialog.tsx`），同一时间只开一个，保存后关闭；`admin-token-unconfigured` 显示提示条（文字与 1.2 消息一致），不开输入框；提供“清除令牌”按钮；`layout.tsx` 挂载该组件（服务端组件中只引入客户端组件，不加 `use client`）。
  - Verify: `npx tsc --noEmit` 与 `npx next lint` 无新增错误；浏览器检查（4.2）中无令牌访问页面，出现输入框；保存后请求成功。
  - Depends on: 3.2

- [x] 3.4 简历页连接测试迁移到 api-client
  - Files: `frontend/src/app/resume/page.tsx`
  - Steps: `handleTestConnection` 改为 `await apiClient.testConnection()`，删除直接 `fetch` 与 `NEXT_PUBLIC_API_BASE_URL` 引用；成功消息使用 `data.model_used || data.config?.model`，失败使用 `data.error`；异常分支保持现有提示格式。
  - Verify: `grep -n "fetch(" frontend/src/app/resume/page.tsx` 无匹配；`grep -rn "NEXT_PUBLIC_API_BASE_URL" frontend/src` 无匹配；`npx tsc --noEmit` 错误数不增加。
  - Depends on: 3.2

## 4. 文档、构建与集成检查

- [x] 4.1 环境变量与部署文档统一
  - Files: `frontend/.env.example`, `API_ENCRYPTION_DEPLOYMENT_FIX.md`, `.viberigor/rules/scopes/frontend.md`, `.viberigor/artifacts/project/context/overview.md`, `.viberigor/issues.md`
  - Steps: `.env.example` 改为 `NEXT_PUBLIC_API_URL=http://localhost:8000` 并注明静态导出时写入产物、部署后必须指向后端公开地址、修改后需重新构建；部署文档第 83、118、199 行改为 `NEXT_PUBLIC_API_URL` 并删去“留空即同源”的说法；frontend 规则第 16 行删去 resume 页例外；overview 第 80 行同步变量名；`issues.md` I-007 状态改为已修复（由 api-access-control 关闭），I-003 状态在阶段 7 更新。
  - Verify: `grep -rn "NEXT_PUBLIC_API_BASE_URL" --exclude-dir=node_modules --exclude-dir=.next --exclude-dir=dist --exclude-dir=.git .` 只剩 `.viberigor/changes/` 与 `.viberigor/issues.md` 中描述历史的文字。
  - Depends on: 3.4

- [ ] 4.2 前端构建与提交 dist（暂缓：构建已通过，dist 不提交，等部署方式确定后处理，由用户决定）
  - Files: `frontend/dist/`
  - Steps: 在 `frontend` 下执行 `npm run build`；确认 `dist` 与新环境变量一致；`dist` 作为单独的 `build(frontend)` 提交，不混入功能提交。
  - Verify: `npm run build` 退出码 0；`git status` 显示 `dist` 的改动只出现在该提交中。
  - Depends on: 3.3, 3.4, 4.1

- [x] 4.3 端到端集成检查（本需求）
  - Files: 无代码改动
  - Steps: 设置 `FLUXCV_ADMIN_TOKEN` 启动后端；无令牌请求 `GET /api/profiles` 返回 401；带令牌返回 200；未设置令牌时返回 503 与 `ADMIN_TOKEN_NOT_CONFIGURED`；`GET /api/health` 无令牌返回 200；浏览器中 localStorage 写入 `fluxcv_admin_token` 后页面请求成功；清除后再次弹出输入框；简历页连接测试发往 `NEXT_PUBLIC_API_URL`。
  - Verify: 每一步的实际响应记录在 `verification.md` 中；项目级回归留给阶段 5。
  - Depends on: 4.2
