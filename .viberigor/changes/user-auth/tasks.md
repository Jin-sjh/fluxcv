# Tasks

## 1. 后端：账号、会话与双层门

- [x] 1.1 依赖与会话配置
  - Files: `backend/requirements.txt`, `backend/app/config.py`, `backend/.env.example`
  - Steps: `requirements.txt` 增加 `PyJWT` 与 `bcrypt` 并安装；`config.py` 新增 `FLUXCV_JWT_SECRET: Optional[str]`（读取时去首尾空白，空串视为未配置）、`FLUXCV_ACCESS_TOKEN_EXPIRE_DAYS: int = 7`、`FLUXCV_DEMO_ACCOUNT_ENABLED: bool = False`、`FLUXCV_DEMO_ACCOUNT_PASSWORD: Optional[str]`（同样去空白）；`.env.example` 补充四个变量的说明。
  - Verify: `cd backend && ./venv/Scripts/python -c "from app.config import settings; print(settings.fluxcv_jwt_secret)"` 正常导入输出 None；`./venv/Scripts/python -c "import jwt, bcrypt"` 无错误。
  - Depends on: 无

- [x] 1.2 账号存储与账号服务
  - Files: `backend/app/services/accounts.py`（新增）, `backend/tests/test_accounts.py`（新增）
  - Steps: 先写测试再实现。测试覆盖：创建账号（原始大小写存储、`username_lower` 小写折叠查重、生成不可变 `user_id`、重复注册返回 409 `USERNAME_TAKEN`、用户名不符合 3–32 `[A-Za-z0-9_]` 或密码少于 8 字符/超过 72 字节返回 422）、密码校验正确与错误、`password_version` 递增、改密后清空 `active_sessions`、按用户名查询存在与不存在；实现：账号存 `DATA_DIR/accounts.json`，字段 `username`（原始大小写）、`username_lower`（唯一键）、`user_id`（不可变，`user_<epoch_ms>_<rand>` 格式，作全部业务数据键）、`password_hash`、`password_version`、`active_sessions`、`is_demo`、`created_at`；bcrypt 哈希不存明文；原子写（临时文件 + `os.replace`）；文件不存在时视为无账号。
  - Verify: `./venv/Scripts/python -m pytest -q tests/test_accounts.py` 全部通过。
  - Depends on: 1.1

- [x] 1.3 会话令牌服务
  - Files: `backend/app/services/tokens.py`（新增）, `backend/tests/test_token_service.py`（新增）
  - Steps: 先写测试再实现。测试覆盖：签发 HS256 令牌 payload 为 `{sub, ver, sid, exp}`（exp 为签发时间 + 7 天）、校验通过返回会话身份、过期令牌 401、payload `ver` 小于账号当前 `password_version` 401、签名错误 401、`sid` 不在账号 `active_sessions` 401、`FLUXCV_JWT_SECRET` 未配置 503 `AUTH_NOT_CONFIGURED`；实现 `issue_token`/`verify_token`，以及登出（移除 sid）与改密（`password_version+1` 并清空 `active_sessions`）的服务函数。
  - Verify: `./venv/Scripts/python -m pytest -q tests/test_token_service.py` 全部通过。
  - Depends on: 1.2

- [x] 1.4 auth 路由与错误码
  - Files: `backend/app/models/auth.py`（新增）, `backend/app/routes/auth.py`（新增）, `backend/app/exceptions.py`, `backend/tests/test_auth_api.py`（新增）
  - Steps: 先写测试再实现。测试覆盖：`POST /api/auth/register` 公开（201 返回 `token`/`user_id`/`username`；用户名已存在 409 `USERNAME_TAKEN`；用户名或密码不合法 422；响应体不含明文密码与哈希）、`POST /api/auth/login` 公开（成功 200；用户不存在与密码错误统一返回 401 `INVALID_CREDENTIALS` 同一提示；`FLUXCV_JWT_SECRET` 未配置 503 `AUTH_NOT_CONFIGURED`）、`POST /api/auth/logout` 需会话（登出后旧令牌再访问 401）、`POST /api/auth/change-password` 需会话（旧密码错 400 `INVALID_CREDENTIALS` 提示“原密码不正确”；成功后 `password_version+1` 且所有旧会话 401；新密码不合法 422）；鉴权失败与改密的日志不含明文密码；`exceptions.py` 增加 `InvalidCredentials`(401)/`AccessDenied`(403)/`UsernameTaken`(409)/`AuthNotConfigured`(503)；auth 路由器挂载，register/login 不挂会话依赖。
  - Verify: `./venv/Scripts/python -m pytest -q tests/test_auth_api.py` 全部通过。
  - Depends on: 1.3

- [x] 1.5 网关双层门与会话依赖
  - Files: `backend/app/security.py`, `backend/app/routes/__init__.py`, `backend/tests/test_session_gate.py`（新增）
  - Steps: 先写测试再实现。测试覆盖（对照归档网关回归清单）：无会话访问业务接口 401、畸形 JSON `POST` 业务接口 401 非 422、无请求体 `POST` 业务接口 401 非 422、未知 `/api` 路径无会话 401 非 404、有效 Bearer 会话通过、仅带正确管理令牌访问业务接口 401、`OPTIONS` 预检放行、401 响应带 CORS 头、`FLUXCV_JWT_SECRET` 未配置时业务接口与 auth 接口 503；运维面四接口（`GET/POST /api/config`、`DELETE /api/config/api-key`、`POST /api/test-connection`）无令牌 401、带管理令牌通过；实现：`security.py` 中间件按路径分流——运维面走管理令牌校验，其余 `/api` 走会话校验并把会话身份挂 `request.state`；新增 `require_current_user` 依赖；业务路由器挂会话依赖（挂载清单以 `routes/__init__.py` 为准）；`tests/test_admin_auth.py` 既有用例全部保持通过。
  - Verify: `./venv/Scripts/python -m pytest -q tests/test_session_gate.py tests/test_admin_auth.py` 全部通过。
  - Depends on: 1.4

- [x] 1.6 AI 可用性探测端点
  - Files: `backend/app/routes/ai.py`（新增）, `backend/tests/test_ai_status.py`（新增）
  - Steps: 先写测试再实现。测试覆盖：无会话 401；已登录返回 `{"has_api_key": bool, "llm_available": bool}`；当前 provider 为本地免 Key 服务时 `has_api_key=false, llm_available=true`；接口不调用模型。实现 `GET /api/ai/status`：读 LLM 网关同一套 provider 配置判定 `llm_available`（与保存/清除 Key、provider 切换一致），挂会话依赖。
  - Verify: `./venv/Scripts/python -m pytest -q tests/test_ai_status.py` 全部通过。
  - Depends on: 1.5

- [x] 1.7 演示账号预置
  - Files: `backend/app/main.py`, `backend/tests/test_demo_account.py`（新增）
  - Steps: 先写测试再实现。测试覆盖：开关关闭时不创建 `demo` 账号；开启且配置密码时启动后 `demo` 可登录且 `is_demo=true`；重复启动幂等（已存在则只同步密码哈希与 `is_demo`，不动 `active_sessions` 与 `password_version`）；密码为空白时输出警告且不创建账号；`is_demo` 账号仅在运行时开关为 true 时可登录（登录接口再查开关）；实现启动时 ensure 同步。
  - Verify: `./venv/Scripts/python -m pytest -q tests/test_demo_account.py` 全部通过。
  - Depends on: 1.2, 1.4

- [x] 1.8 业务路由换装与既有测试改造
  - Files: `backend/app/routes/` 下挂载清单内的全部业务路由器（`uploads.py`, `resume_export.py`, `gap_fill.py`, `point_library.py`, `resume_selection.py`, `resume_snapshot.py`, `resume_structure.py`, `tags.py` 等，以 `routes/__init__.py` 为准）, `backend/tests/conftest.py`, `backend/tests/test_gap_fill.py`, `backend/tests/test_resume_selection.py`, `backend/tests/test_resume_snapshot.py`, `backend/tests/test_resume_export.py`, `backend/tests/test_resume_structure.py`, `backend/tests/test_point_api.py`, `backend/tests/test_point_library.py`, `backend/tests/test_resume_source.py`, `backend/tests/test_resume_source_api.py`, `backend/tests/test_workspace_ai_flow.py`, `backend/tests/test_legacy_cleanup.py`
  - Steps: `conftest.py` 增加 `auth_user`/`auth_headers` 夹具：真实调用 `POST /api/auth/register` 获得会话（不打桩 JWT），业务测试默认带会话；各业务路由器加身份一致性检查：路径/请求体 `user_id` 与会话身份不一致返回 403 `ACCESS_DENIED`（快照的 `SCENARIO_REQUIRED` 等其余错误码不变）；把既有测试里的 `X-Admin-Token` 头改为会话 Bearer、`INVALID_USER_ID` 400 用例改为 403 语义（含仅大小写不同的用户隔离用例改 403）；运维面用例（`test_admin_auth.py`、`test_llm_config_routes.py`、`test_config_loading.py`）不改。
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests` 全部通过且通过数不少于基线 1296 加本变更新增。
  - Depends on: 1.5, 1.6, 1.7

## 2. 前端：登录注册与会话

- [x] 2.1 会话存储与 api-client 分流
  - Files: `frontend/src/lib/session.ts`（新增）, `frontend/src/lib/api-client.ts`, `frontend/src/lib/admin-token.ts`
  - Steps: `session.ts`：`getSession`/`setSession`/`clearSession`/`getUser`，键 `fluxcv_session` 存 `{token, userId, username}` JSON，SSR 无 `window` 时安全返回 null。`api-client.ts`：请求头合并顺序为默认头 → 调用方头 → 认证头（会话 Bearer 有会话时附带；运维面方法显式附带 `X-Admin-Token`，认证头最后合并不可覆盖；`requestBlob` 同出口）；401 分流：带会话的业务请求 401 清会话并派发 `fluxcv:session-expired`（同一时刻只派发一次），auth 接口自身的 401 不派发；503 `AUTH_NOT_CONFIGURED` 作为普通错误抛出不派发令牌事件；运维面 401/503 `ADMIN_TOKEN_NOT_CONFIGURED` 行为保持；`admin-token.ts` 保持运维面语义。
  - Verify: `cd frontend && npx tsc --noEmit` 错误数不增加；`npm run lint` 不新增错误。
  - Depends on: 无

- [x] 2.2 登录与注册页
  - Files: `frontend/src/app/login/page.tsx`（新增）, `frontend/src/app/register/page.tsx`（新增）
  - Steps: 客户端页面：用户名+密码表单，提交调 `POST /api/auth/login`/`register`；成功 `setSession` 并清除 `fluxcv_current_user` 旧键（design Compatibility），跳 `?next=` 目标页或 `/workspace`；错误用 `APIError.message` 内联显示在表单上（不弹全局提示、不触发会话事件；503 `AUTH_NOT_CONFIGURED` 同样内联、不开令牌框）；已登录访问时重定向 `/workspace`；两页互跳链接。
  - Verify: `npx tsc --noEmit`、`npm run lint` 通过；`npm run build` 成功（构建后还原 `frontend/dist`）。
  - Depends on: 2.1

- [x] 2.3 会话门、跳转回目标页与登出
  - Files: `frontend/src/components/session-gate.tsx`（新增）, `frontend/src/app/workspace/page.tsx`, `frontend/src/app/resumes/page.tsx`
  - Steps: `session-gate.tsx` 客户端组件：无会话时跳 `/login?next=<当前路径>`；监听 `fluxcv:session-expired` 清会话并跳登录页（并发只跳一次）；workspace 与 resumes 页面包一层；工作区与管理页加登出按钮：调 `POST /api/auth/logout` 后 `clearSession` 跳 `/login`。
  - Verify: `npx tsc --noEmit`、`npm run lint` 通过；`npm run build` 成功（构建后还原 `frontend/dist`）。
  - Depends on: 2.2

- [x] 2.4 修改密码入口
  - Files: `frontend/src/components/change-password.tsx`（新增）, `frontend/src/app/workspace/page.tsx`
  - Steps: 旧密码+新密码+确认新密码表单，提交调 `POST /api/auth/change-password`；成功后 `clearSession` 跳登录页（服务端已使全部会话失效）；400 `INVALID_CREDENTIALS`“原密码不正确”与 422 校验消息内联显示；auth 接口的 401/400 不触发会话失效跳转。
  - Verify: `npx tsc --noEmit`、`npm run lint` 通过；`npm run build` 成功（构建后还原 `frontend/dist`）。
  - Depends on: 2.3

- [x] 2.5 AI 入口探测改造
  - Files: `frontend/src/app/workspace/page.tsx`（AI 标签所在组件）, `frontend/src/lib/api-client.ts`
  - Steps: `api-client.ts` 增加 `getAiStatus()`（`GET /api/ai/status`，业务面凭据）；工作区 AI 入口改为：已登录时探测并以 `llm_available` 决定显示「AI 增强」，未登录不发起探测，登录状态变化后重新探测，探测失败静默（不显示 AI 报错）；移除打开工作区时对 `GET /api/config` 的 AI 探测依赖（运维面令牌读写与连接测试行为不变）。
  - Verify: `npx tsc --noEmit`、`npm run lint` 通过；`npm run build` 成功（构建后还原 `frontend/dist`）。
  - Depends on: 2.1, 1.6

## 3. 收尾：演示数据、文档与集成检查

- [ ] 3.1 演示数据入库
  - Files: `backend/data/user_demo_showcase.json`
  - Steps: 准备演示用户数据文件：点库项目与已确认点、档案（基本信息、教育、技能、自我评价等）、至少两份演示简历快照（`draft` 与 `submitted` 各一）；顶层键为用户名 `user_demo_showcase`，格式与现有单用户数据文件一致；不放入真实个人信息。
  - Verify: No test needed（由 1.7 的测试与 3.3 的手工走查覆盖）。
  - Depends on: 1.7

- [ ] 3.2 文档同步
  - Files: `backend/API.md`, `backend/.env.example`, `frontend/.env.example`, `README.md`
  - Steps: `API.md` 增加认证章节：注册/登录/登出/改密接口、Bearer 会话用法、公开清单新增两个 auth 接口、401/403/409/503 错误码、两层门语义（业务会话/运维令牌）；`.env.example` 与 1.1 同步；`README.md` 部署节补 `FLUXCV_JWT_SECRET` 与演示账号两个开关的说明。
  - Verify: `grep -n "FLUXCV_JWT_SECRET" backend/.env.example backend/API.md README.md` 均有匹配；No test needed。
  - Depends on: 1.8, 2.5

- [ ] 3.3 端到端集成检查
  - Files: 无新文件（检查任务，结论记入 verification.md）
  - Steps: 手工走查：注册 → 录入 → 选点 → 快照 → 导出 → 登出 → 重新登录 → 改密后旧会话失效 → 会话过期自动跳登录并回跳；演示账号开启后 `demo` 登录可见演示数据、关闭后被拒；运维面令牌流程（配置读写、连接测试）不受影响；刷新页面会话保持；跑最终全量检查。
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests` 全部通过；`cd frontend && npm run lint && npx tsc --noEmit && npm run build` 通过（构建后还原 `frontend/dist`）；走查结论记入 verification.md。
  - Depends on: 3.1, 3.2
