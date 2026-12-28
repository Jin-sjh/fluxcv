# Design

## Context

- 提案 `.viberigor/changes/prod-foundation/proposal.md` 已确认 To C 小规模公网首发的发布底座范围：仓库卫生、前端依赖安全升级、登录/注册限流、同源 HTTPS 容器部署、安全响应头、备份恢复、CI 门禁与文档同步；不含 PostgreSQL、管理后台、积分计费、Demo、投递管理。
- 当前事实（已核对代码与基线）：
  - 后端 `AuthGate` 是 ASGI 外层默认拒绝网关，`PUBLIC_REQUESTS` 放行健康检查、词表、场景、注册/登录与 `/docs`、`/redoc`、`/openapi.json`；鉴权先于请求体解析。`POST /api/auth/login`、`POST /api/auth/register` 直接调用账号服务，当前没有失败计数或限流。
  - `backend/app/main.py` 的 `__main__` 以 `uvicorn.run(..., reload=True)` 启动；响应没有统一安全头；`/health` 仅返回名称、版本与 `healthy`。
  - `backend/app/config.py` 的 `Settings` 从 `FLUXCV_ENV_FILE`（默认 `backend/.env`）读取配置，进程环境变量优先；模型配置接口会写 `.env`。
  - 前端 `frontend/src/lib/api-client.ts` 用 `process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"`，空字符串会被当成未设置。`next.config.mjs` 为静态导出 `output: 'export'`，产物目录 `frontend/dist`；`next@14.2.35` 在官方 registry 的 `npm audit --omit=dev` 中有 1 critical、3 high、1 moderate（Next 自身、postcss、nanoid、source-map-js、postcss-selector-parser），修复路径要求 `next@16.5.3`。
  - `frontend/dist` 当前被 Git 跟踪且内容包含开发缓存；`.gitignore` 放行了它，也未覆盖 `backend/data/accounts.json`、`backend/data/resumes/`、`backend/data/uploads/`、随机 `user_*.json` 与日志。
  - 本机有 GitHub `tools/check-commit-msg.sh`（`tools/git-hooks` 已启用），没有 `.github/workflows`、容器文件、Caddyfile 或备份脚本；本机没有 Docker 与 Caddy 可执行文件，无法在本地执行 `docker compose up`。
- 归档经验提醒（`changes/archive/*/knowledge.md`）：
  - `2026-12-22-user-auth`：登录/注册必须保留统一 401 文案、bcrypt/JWT 机制、演示账号开关与日志不泄露凭据；测试共用 `TestClient` 且大量注册账号，限流状态必须在测试间隔离。
  - `2026-12-22-unified-library-panel`、`2026-12-17-resume-library`：`next dev` 与 `next build` 同写 `frontend/dist` 会互踩；本变更将 `dist` 移出仓库，并把 QA/构建产物隔离。
  - `2026-12-16-legacy-cleanup`：Next 14 会改写 `tsconfig.json` 的 `include/exclude`；升级 Next 16 后须重新核对静态导出与类型检查配置。
  - `2026-12-15-api-access-control`：鉴权在 ASGI 层先于请求体解析；CORS 外层包裹鉴权键，401/503 也带 CORS 头；新增安全头中间件应位于最外层。

## Goals / Non-Goals

**Goals:**

- 仓库只跟踪源码、测试、规格与演示数据；运行数据、密钥、日志与 `frontend/dist` 不可被误提交。
- 前端依赖无已知 critical/high 漏洞，升级后静态导出、Lint、类型检查与页面行为保持可用。
- 公网登录/注册具备按维度限流与临时锁定，返回明确可重试信息且不泄露账号是否存在。
- 单机 Docker Compose + Caddy 可直接部署：同源前端与 API、自动 HTTPS、单 worker 后端、健康检查、日志轮转、数据持久化与备份恢复。
- 静态页与 API 响应带统一安全响应头，核心页面在 CSP 下无违规。
- CI 在 push/PR 上执行后端测试、前端检查/构建、依赖审计与提交信息检查。

**Non-Goals:**

- 不迁移 PostgreSQL、不做多实例共享限流、不做用户管理后台/审计、不做积分计费/new-api、不做 Demo 预置与投递管理。
- 不引入短信/邮箱找回密码、刷新令牌、OAuth、在线支付。
- 不关闭 `/docs`、`/redoc`、`/openapi.json`（提案已确认保留公开）。
- 不重写前端页面或 API 业务契约，不做 UI 视觉改版。
- 不在本机安装或伪造 Docker 验证；容器验证在具备 Docker 的环境执行并如实记录未验证项。

## Impact Analysis

- **Direct changes**:
  - 后端：`backend/app/main.py`（安全头中间件、异常响应头、生产启动说明）、`backend/app/config.py`（限流配置项）、`backend/app/services/rate_limit.py`（新增内存限流器）、`backend/app/routes/auth.py`（登录/注册限流）、`backend/app/exceptions.py`（`RATE_LIMITED` 与响应头支持）、`backend/.env.example`、`backend/requirements.txt`（若审计需要调整）、后端新测试与 `backend/tests/conftest.py`（测试间清空限流器）、`backend/API.md`。
  - 前端：`frontend/package.json`/`package-lock.json`（Next 16、React 19、ESLint 9、PostCSS 修复）、`frontend/next.config.mjs`、`frontend/eslint.config.mjs`（若 Next 16 不再提供 `next lint`）、`frontend/src/lib/api-client.ts`（显式空变量同源）、`frontend/src/lib/api-base.ts` 与 `api-base.test.ts`（基地址解析纯函数与测试）、`frontend/src/lib/api-error.ts` 与 `api-error.test.ts`（429 等待提示格式化与测试）、`frontend/src/app/login/page.tsx` 与 `register/page.tsx`（429 内联提示，保留输入）、`frontend/.env.example`、必要的类型/依赖兼容修复；移除已跟踪的 `frontend/dist`。
  - 工程与部署：`.gitignore`、`.dockerignore`、`backend/Dockerfile`、`deploy/caddy/Dockerfile`、`deploy/caddy/Caddyfile`、`docker-compose.yml`、`deploy/config.env.example`、`tools/backup-data.sh`、`tools/restore-data.sh`、`.github/workflows/ci.yml`、`README.md`、`.viberigor/artifacts/project/architecture/architecture.md`、`.viberigor/rules/project.md` 与 `scopes/frontend.md` 的过期描述。
- **Upstream / downstream and interfaces**:
  - 新增公开行为：登录/注册在限流时返回 HTTP 429、`{"status":"error","code":"RATE_LIMITED","message":...}`、`Retry-After` 响应头与 `details.retry_after`；正常成功/401/422/409/503 契约不变。
  - `NEXT_PUBLIC_API_URL` 语义扩展：变量未定义 → `http://localhost:8000`；显式定义为空字符串 → 同源相对路径（`/api/...`、`/uploads/...`）。其他值保持绝对基地址。`NEXT_PUBLIC_API_BASE_URL` 继续无效。
  - CI 成为新的合并门禁；本地 `tools/check-commit-msg.sh` 格式不变。
- **Existing data and state**:
  - 不改 `accounts.json`、`user_*.json`、`point_library/`、`resumes/`、`uploads/`、`llm_usage.jsonl` 的结构与路径；`backend/data/` 下现有演示数据（含 `user_demo_*.json` 与既有演示用户文件）保持内容不变。
  - `frontend/dist` 从 Git 索引移除后，旧克隆/部署若依赖仓库内旧产物需改用 `npm run build` 或容器构建（提案已标 **BREAKING**）。
  - 限流状态只在进程内存，重启清空；生产仅单 worker。备份归档包含 `DATA_DIR` 内全部数据（含账号与用户数据），不包含 `backend/.env` 或部署配置。

## Decisions

1. **仓库卫生：演示数据白名单 + 显式忽略运行产物**
   - 选中：`.gitignore` 忽略 `backend/data/accounts.json*`、`backend/data/resumes/`、`backend/data/point_library/`、`backend/data/uploads/`、`backend/data/llm_usage.jsonl`、`backend/data/**/*.tmp`、`backend/data/user_*.json` 但反选现有演示文件（`user_demo_*.json`、`user_fullstack_001.json`、`user_foauujth.json`）、根目录 `*.log`、`frontend/dist/`、`.env.*`（保留 `.env.example`）。
   - 放弃：仅忽略已知固定路径——新注册的随机 `user_*.json` 仍会以未跟踪文件出现，易误提交；放弃删除现有演示用户文件——会改变展示数据。
   - `frontend/dist` 从索引删除但保留本地可重新生成；`git rm -r --cached frontend/dist`，不删除工作区文件。旧 ModelScope 直接读取仓库 `dist` 的方式列为 Breaking，README 给出替换方案。

2. **Next.js 升级到 16.5.3 + React 19，保持静态导出**
   - 选中：升级 `next@16.5.3`、`react@^19.2.0`、`react-dom@^19.2.0`、`eslint-config-next@16.5.3`、`postcss@^8.5.23`（满足审计），并处理 `npm audit` 的传递依赖（`nanoid`、`source-map-js`、`postcss-selector-parser`）通过更新锁文件/`npm audit fix` 修复。Next 16 移除 `next lint`，改用 ESLint 9 扁平配置与 `eslint .` 脚本；构建仍用 `output: 'export'`、`distDir: 'dist'`，并继续单独运行 `tsc --noEmit`（`next.config.mjs` 保留忽略构建错误的现状仅作为保底，验证以独立 Lint/tsc 为准）。
   - 放弃：停留在 Next 14.2.35——官方审计仍报 critical/high 且无已修复的 14.x 版本；改其它框架——超出范围且成本高；降到 Next 15.5.31——审计修复建议为 16.5.3，15.5 backport 仍落在受影响范围内。
   - 迁移注意：Next 16/React 19 可能要求更新类型写法、`useSearchParams` Suspense 边界与 ESLint 规则；以 `tsc`、Lint、静态构建和浏览器走查逐项修复，不改业务逻辑。若 Next 16 静态导出出现无法在合理范围内解决的阻塞，停止条件见 Rollback（不得回到有漏洞的 Next 14 发布）。

3. **登录/注册限流：单进程滑动窗口 + 成功重置**
   - 新增 `app/services/rate_limit.py`：
     - `SlidingWindowLimiter`：`acquire(key, limit, window_seconds)` 记录一次事件并返回 0 或剩余等待秒数；`reset(key)`、`clear()`；基于 `threading.Lock`，记录 `time.monotonic()`，惰性清理过期键（按窗口周期批量清除旧键）；时钟可注入，便于测试；`limit` 非正时防御性钳制为 1，不抛 `IndexError`。
     - `LoginLockoutLimiter`：`retry_after(key)` 返回剩余锁定秒数或 0，`record_failure(key, max_failures, window_seconds, lockout_seconds)` 记录失败并在达到阈值时返回锁定时长；`reset(key)`、`clear()`；达到阈值时清空失败列表并写入 `locked_until`；过期键在再次访问同键、定期（默认 60s）及写入新键前清理，并设 `max_entries`（默认 10000）上限防止攻击者用随机用户名造成内存无界增长。
     - 键使用结构化值而非字符串拼接：登录键为 `(client_ip, username_lower)`，注册键为 `("register", client_ip)`，避免 IPv6 地址中的 `:` 与用户名拼接碰撞；用户名归一化与账号查找一致使用 `username.lower()`（不 strip），首尾空白的登录名只计入其自身键、不影响真实账号。时钟可注入，便于测试。
     - 登录失败限流：窗口内失败达到 `FLUXCV_LOGIN_MAX_FAILURES`（默认 5）后进入锁定 `FLUXCV_LOGIN_LOCKOUT_SECONDS`（默认 900）；达到阈值的那次失败仍返回 401，下一次请求返回 429；锁定期间任何请求（即使密码正确）返回 429；成功登录后清空该键。`FLUXCV_LOGIN_FAILURE_WINDOW_SECONDS` 默认 900。同一 IP 的不同用户名、或不同 IP 的同一用户名互不影响；不存在的用户名同样计数且返回统一文案，不泄露存在性。
     - 注册使用 IP 滑动窗口尝试计数：`FLUXCV_REGISTER_MAX_ATTEMPTS`（默认 10）每 `FLUXCV_REGISTER_WINDOW_SECONDS`（默认 600）；每次进入业务处理（含重名 409 等失败）计数一次，达到后后续请求 429；不做成功重置，防止批量注册。阈值均可通过环境变量和 `settings` 覆盖（`Field(gt=0)` 拒绝非正数），配置同时写入 `backend/.env.example`。
   - 路由层在 `require_secret()` 后、账号读写/密码校验前检查限流；客户端 IP 从 `request.client.host` 取（生产由 Uvicorn `--proxy-headers --forwarded-allow-ips=*` 从 Caddy 的 `X-Forwarded-For` 还原，后端端口不直接暴露到公网）。测试通过 `TestClient(client=(ip, port))` 或 monkeypatch 区分来源，`conftest.py` 每个测试前后清空全局限流器避免跨用例污染。
   - 新增 `RateLimited(FluxCVException)`：状态码 429、错误码 `RATE_LIMITED`、统一消息“尝试过于频繁，请稍后再试”、`Retry-After` 头与 `details.retry_after`；异常处理器输出可选的 `headers`。日志只记事件与限流结果，不记密码、令牌或账号存在性。
   - 放弃：Redis/数据库限流——变更 B 才引入 PostgreSQL，单机首发无需新组件；固定 IP 全局限流——会误伤同公司/校园网用户，按 IP+用户名更有针对性；失败不重置——正常用户偶发输错后改对仍被累计不友好；登录成功重置符合预期。
   - 前端登录/注册页：沿用 `APIError` 内联错误展示，429 时显示后端统一文案（可含等待秒数提示），不跳转、不清空输入；`api-client` 对 auth 面 429 不触发全局登出/令牌框（现有逻辑仅在 401 处理，确认保持）。

4. **同源地址：显式区分“未设置”和“显式为空”**
   - `api-client.ts` 改为调用 `api-base.ts` 的 `resolveApiBase(process.env.NEXT_PUBLIC_API_URL)`（纯函数与 node 单测）：
     ```ts
     export function resolveApiBase(configured: string | undefined): string {
       if (configured === undefined) return "http://localhost:8000";
       return configured.replace(/\/+$/, "");
     }
     ```
     新增 `api-error.ts` 的 `formatRateLimitMessage(message, retryAfter)` 把 429 的 `details.retry_after` 格式化为“尝试过于频繁，请稍后再试（约 N 秒后可重试）”并配单元测试；登录/注册页在 429 时调用它展示内联提示且保留输入。
     生产构建通过 Compose 构建参数 `NEXT_PUBLIC_API_URL=` 显式注入空字符串，Next 内联为 `""`，所有 `${API_BASE}${path}` 变为同源 `/api/...` 等。导出/上传/Logo/配置/连接测试共用同一 API_BASE。保留 `NEXT_PUBLIC_API_BASE_URL` 不读取。
   - 放弃：把默认值改成空字符串让开发也同源——本地 `next dev` + 8000 端口会失效；在运行时读 `window.location` 判断——静态导出可做但增加分支且难以分别测试未设置/空值；改用 Next rewrites——静态导出且生产用 Caddy 反代，无需引入 Node 运行时。
   - 验证：本地分别以未设置变量与显式空变量构建静态产物，检查产物中 API 基地址；Playwright 在本地以同源代理（Caddy 或测试代理）访问页面验证请求路径。

5. **部署：单机 Docker Compose + Caddy，Caddy 镜像内构建前端**
   - `deploy/caddy/Dockerfile` 多阶段：Node 22 构建前端（`NEXT_PUBLIC_API_URL=` 空），第二阶段 `caddy:2.10-alpine` 复制 `frontend/dist` 到 `/srv/frontend` 与 `Caddyfile`。避免在宿主机预置 `frontend/dist`，`docker compose up -d --build` 自包含。
   - `backend/Dockerfile`：`python:3.12-slim`，安装 `requirements.txt`，复制 `app` 与演示 `data`，非 root 用户 `app`（UID 10001）运行；启动命令 `uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1 --proxy-headers --forwarded-allow-ips=*`（无 `reload`）。健康检查用 Python 标准库请求 `http://127.0.0.1:8000/api/health`。
   - `docker-compose.yml`：
     - `backend`：只 `expose` 8000，不 `ports` 到宿主；数据卷 `backend-data:/app/data`（首次从镜像演示数据初始化）；配置目录绑定 `./deploy/config:/app/config`，`FLUXCV_ENV_FILE=/app/config/.env`、`DATA_DIR=/app/data`；`restart: unless-stopped`；`logging` json-file `max-size: 10m`、`max-file: 3`。密钥与 LLM 配置放 `deploy/config/.env`（由 `deploy/config.env.example` 复制并填写），不通过环境变量固定，保持模型配置接口写 `.env` 后可热生效的既有语义；目录需容器用户可写（README 说明权限）。
     - `caddy`：构建上述镜像，`ports` 80/443/443-udp，环境 `DOMAIN=${DOMAIN:-localhost}`，持久化 `caddy-data`/`caddy-config`；依赖 backend 健康；同样日志轮转。
   - `Caddyfile`：`{$DOMAIN:localhost}` 自动 HTTPS（非 localhost 走 ACME，localhost 用内部 CA）；HTTP 自动跳转由 Caddy 默认行为处理；`/api`、`/api/*`、`/uploads`、`/uploads/*`、`/health`、`/docs`、`/docs/*`、`/redoc`、`/openapi.json` 反向代理到 `backend:8000`（含精确路径 `/api`、`/uploads`，避免落入静态回退）；其余静态文件 `root /srv/frontend` + `try_files {path} {path}.html {path}/index.html` + `file_server`。全局响应头在下一决定列出，HTTP 响应允许 HSTS 仅在 HTTPS 响应出现（Caddy 对 HTTPS 站点加头，HTTP 跳转响应不需要 HSTS）。`/api/*` 代理保留原始 Host/X-Forwarded-*，Caddy 默认设置 `X-Forwarded-For`/`X-Forwarded-Proto`。
   - 放弃：Nginx + Certbot——需要额外证书续期容器；把后端 8000 暴露宿主——绕过 TLS/代理且扩大攻击面；在宿主机维护 `frontend/dist`——容易与 dev 输出竞态且破坏可重现构建；CORS 跨域部署——同源后更简单，CORS 默认仍仅本地来源。
   - 本机无 Docker/Caddy，验收中的容器启动验证无法在本机执行；阶段 5 尽量通过下载/其他方式验证 Caddyfile 语法与后端生产启动，并在 `verification.md` 如实记录 `docker compose up` 未验证及原因，不伪造通过。

6. **安全响应头：后端 ASGI 中间件 + Caddy 静态页统一头**
   - 后端新增纯 ASGI `SecurityHeadersMiddleware`（最后注册成为最外层，覆盖 AuthGate 401/503、CORS 预检与业务响应；未捕获异常 500 由 Starlette 最外层 `ServerErrorMiddleware` 生成、绕过用户中间件，因此在 `general_exception_handler` 中通过 `security_headers_for_scope(request.scope)` 显式补上同一组安全头）：无条件加 `X-Content-Type-Options: nosniff`、`X-Frame-Options: DENY`、`Referrer-Policy: strict-origin-when-cross-origin`、`Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=(), usb=()` 与 CSP；当 `scope["scheme"] == "https"` 或请求头 `X-Forwarded-Proto` 首个值为 `https` 时加 `Strict-Transport-Security: max-age=31536000; includeSubDomains`。若响应已含同名头不重复追加。
   - CSP（原样用于 Caddy 静态页与后端 API）：
     `default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: https:; font-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'; worker-src 'self' blob:`
     `'unsafe-inline'` 是静态导出的 Next.js 页面包含内联 hydration 脚本与 React 内联样式的必要折衷；仍禁止外部脚本、object、被嵌入 iframe，并限制连接为同源。若发现现有功能需外部资源（如公司 Logo 远程地址），用 `img-src https:` 覆盖，不放开脚本/连接。
   - Caddy `header` 指令对静态页响应加同一组头（含 HSTS；Caddy 仅在 HTTPS 站点服务时生效，HTTP 自动跳转不担心）；`-Server` 去掉服务器标识。
   - 放弃：CSP nonce——静态导出无法为每个静态 HTML 生成一致 nonce；CSP 仅 Report-Only——不满足验收；在 Next 页面 `<meta>` 中写 CSP——无法覆盖 API 与 401/503 响应且容易出现两套策略。
   - 测试：pytest 断言 `/api/health`、受保护业务 401、`/health` 响应含全部安全头；带 `X-Forwarded-Proto: https` 时含 HSTS、纯 HTTP 不含；Playwright 在带 CSP 的本地代理下走查核心页面无 CSP violation 与 console/pageerror。

7. **备份与恢复：DATA_DIR 归档 + SHA-256 校验 + 不覆盖恢复**
   - `tools/backup-data.sh [DATA_DIR] [BACKUP_DIR]`：默认 `backend/data` 与 `backups`；只打包 `DATA_DIR` 内容，显式排除 `.env*`、`*.tmp`、`.git*`；先写临时归档与临时校验和，成对改名发布（校验和改名失败则删除归档不留半对）；文件名 `fluxcv-data-<UTC时间戳>.tar.gz`，同目录生成 `.sha256`（sha256sum 格式，相对文件名便于移动后校验）；归档前检查源目录存在且非空（允许仅演示但至少目录存在）。
   - `tools/restore-data.sh <archive> <TARGET_DIR>`：若同名 `.sha256` 存在先校验；拒绝写入已存在且非空的目录（防误覆盖）；解压前检查不存在绝对路径/`..` 条目，且只接受普通文件与目录（拒绝符号链接、硬链接与特殊文件，防写穿目标目录）；解压加 `--no-same-owner --no-same-permissions`；默认要求先停后端（README 写）。
   - 放弃：仅复制 JSON——会漏掉 `point_library/`、`resumes/`、`uploads/` 与嵌套目录；备份整仓库——可能带入 `.env` 与开发产物；加密备份——密钥管理超出本变更，依赖宿主盘加密与备份目录权限并在 README 提醒。
   - 测试：用临时 DATA_DIR（含 accounts.json、resumes、point_library、uploads、llm_usage.jsonl 与一个诱饵 `.env`）执行备份，确认归档不含 `.env`、校验和匹配、恢复到新目录后与源文件哈希一致，启动后端读取恢复目录数据（或 pytest 验证数据库可读）。

8. **CI 门禁：三个 job**
   - `.github/workflows/ci.yml` 在 `push` 与 `pull_request` 触发，最小权限 `contents: read`：
     - `backend`：Ubuntu + Python 3.12，`pip install -r requirements.txt pytest pip-audit`，运行 `pip-audit -r requirements.txt`（任何忽略项写入 `pyproject`/命令并记录理由）与 `python -m pytest -q tests`。
     - `frontend`：Ubuntu + Node 22，`npm ci`（用锁文件），`npx tsc --noEmit`、`npm run lint`、`npm run build`、`npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org`。
     - `commit-messages`：`fetch-depth: 0`，PR 检查 `base.sha..head.sha`，push 检查 `before..after`（新分支 before 全零时若 `HEAD~1` 存在用 `HEAD~1..HEAD`，否则只检查 `HEAD`），执行 `sh tools/check-commit-msg.sh --range`。
      - GitHub Actions 固定到经 GitHub API 核实的 commit SHA（`actions/checkout` v4、`actions/setup-python` v5、`actions/setup-node` v4，行内注释版本号），避免浮动主标签被改写。
     - 不使用服务容器；测试全程用临时 DATA_DIR 与桩 LLM，无需外部网络（依赖安装除外）。
   - 放弃：在 CI 里跑 Playwright——阶段 5 真实浏览器 QA 在本地执行，CI 只做确定性门禁；提交构建产物——`frontend/dist` 不再入库；在 CI 生成 `backend/.env`——不需要，conftest 隔离。

9. **文档与规格同步**
   - README：替换“实际部署方式待确认”，写明单机 Docker Compose + Caddy HTTPS 部署步骤、`DOMAIN` 与 `deploy/config/.env`、目录权限、单 worker 与限流内存约束、备份/恢复命令与演练结论、本地开发与 CI 命令、`frontend/dist` 不再入库。
   - 架构/项目规则：修正过期的“无登录/仅管理令牌/1518 等旧数量/待确认部署方式/在仓库内提交 dist”；`backend/.env.example` 与 `frontend/.env.example` 补新变量与同源空值说明；`backend/API.md` 补 429 契约。
   - 阶段 6 同步正式规格：新增 `production-deployment`，修改 `user-auth` 与 `api-access-control`。

## Compatibility

- 既有账号、会话、改密、演示账号、双层鉴权、CORS、公开接口、业务 API 与存储格式不变；限流只对异常高频请求增加 429，正常用户路径与状态码不变。新增限流配置有默认值，未配置时自动生效。
- `NEXT_PUBLIC_API_URL` 未设置行为与旧版一致（`http://localhost:8000`）；只有显式空字符串新增同源模式。旧 `NEXT_PUBLIC_API_BASE_URL` 仍无效。
- **BREAKING（提案已确认）**：`frontend/dist` 不再被 Git 跟踪，依赖仓库内旧 dev 产物的部署方式失效；迁移为 `npm run build`（本地静态托管）或 `docker compose up -d --build`（推荐）。旧分支合并时若仍跟踪 `dist` 会冲突，按新 `.gitignore` 删除该目录索引后重新构建。
- 环境迁移顺序（L4）：
  1. 在目标机准备域名/DNS、Docker Compose、`deploy/config/.env`（从示例复制，填写强随机 `FLUXCV_JWT_SECRET`、`FLUXCV_ADMIN_TOKEN` 与 LLM 配置）和可写 `deploy/config/`。
  2. 先构建镜像并本地/临时验证前端静态页与 API 健康（可先用 `DOMAIN=localhost` 内部 CA 验证），确认无 CSP、限流、启动错误。
  3. 备份现有可迁移的演示/需要保留的数据（本变更仍为 JSON 存储；旧本地运行真实数据按提案不保留，仅演示数据随镜像提供；若运维决定保留则用备份/恢复脚本迁入 `backend-data` 卷）。
  4. 切换 DNS 到目标主机，启动 `docker compose up -d --build`，观察 Caddy 证书签发与三个健康信号（静态页 200、`/api/health` 200、登录/注册可用）。
  5. 验证 HTTPS 跳转、安全头、限流与备份脚本后开放访问。
- 兼容窗口：切换窗口内旧地址与容器新地址不同时对外；DNS 切换后保留旧进程只读观察至确认无主流量，再停止旧服务。停止条件：证书签发失败、后端健康检查持续失败、登录/注册 5xx、静态页 CSP 阻断核心操作或数据卷未初始化——立即停止放量并回退到切换前快照/旧进程。

## Regression Scope

- 后端全套 pytest（基线 1518 passed, 1 skipped），重点回归 `test_auth_api.py`、`test_accounts.py`、`test_session_gate.py`、`test_admin_auth.py`、`test_token_service.py`、`test_demo_account.py`、`test_characterization.py` 与新增限流/安全头测试；确认正常登录/注册、401/409/422/503、限流不泄露凭据日志。
- 前端升级后 `npx tsc --noEmit`、`npm run lint`（0 错误 0 警告）、`npm run build` 静态导出成功；Playwright 回归登录 → 工作区 → 信息库 → 简历编辑/导出，检查 CSP 无违规、无 console error/pageerror，并验证 429 内联提示保留输入。
- 部署脚本：静态检查 compose YAML、Dockerfile/Caddyfile 文本与关键指令；本地以生产命令启动 Uvicorn 验证无 reload/单 worker、安全头与健康检查；用本地静态代理验证同源与 CSP。Docker/Caddy 实际启动与公网 ACME 留待具备环境时验证并记录。

## Rollback

- 代码全部在当前分支以可回退的小提交完成，`git revert` 对应提交即可恢复旧代码；`frontend/dist` 移出索引的 commit 回退后旧产物恢复跟踪（若旧方式仍需）。
- 部署回退：保留切换前旧服务/数据快照；新部署失败时停止 `docker compose down`，恢复旧进程/旧 DNS；`backend-data` 卷数据用 `tools/backup-data.sh` 在升级前备份并用 `tools/restore-data.sh` 恢复，恢复后校验文件哈希与 `/api/health`。
- 数据迁移顺序与停止条件：本变更不修改 JSON 数据结构，无不可逆数据迁移；若已产生新用户数据，回退前先备份 `backend-data` 卷，恢复旧版本后可继续读取同一 JSON 结构。停止条件见 Compatibility。
- 依赖回退仅允许回退到无 critical/high 漏洞的版本；不得回退到 `next@14.2.35` 发布。

## Checkpoints

本任务按用户“一口气完成、默认推荐”指令连续推进，以下为内部质量门禁（不等用户确认，结果写入 `verification.md`）：

1. 仓库卫生与依赖升级完成：`dist` 移出索引、`.gitignore` 验证、Next 16 下 tsc/Lint/build 通过、`npm audit --omit=dev --audit-level=high` 退出码 0。
2. 后端限流与安全头完成：先写失败测试再实现，全套 pytest 通过；401/503/429 头与正常登录回归确认。
3. 部署/备份/CI 文件完成：脚本实跑备份恢复演练、YAML 解析与 Caddyfile 检查、本地生产启动与安全头 curl 验证；记录 Docker/Caddy 未验证项。
4. 前端同源与限流提示完成：构建产物检查空变量同源/未设置默认、Playwright 核心路径与 CSP/429 走查通过。
5. 文档、架构与规格同步后，阶段 5 本地复核、阶段 6 同步正式规格、阶段 7 归档并更新基线。

## Risks / Trade-offs

- Next 16 + React 19 升级可能带来静态导出或第三方组件（antd/framer-motion 等）兼容问题 → 先升级并跑 tsc/build，按报错最小修复；若无法修复则停止升级并记录，不以有漏洞版本发布。
- `npm audit` 修复可能要求升级间接依赖并改变 lockfile → 用 `npm audit fix` 后重新跑构建与测试，拒绝 `--force` 造成的大版本误升级，必要时显式覆盖 resolution。
- 内存限流单 worker 在多实例或重启时失效/清零 → 文档明确单 worker 约束与后续 PostgreSQL 共享限流计划；重启清零对首发可接受。
- 反向代理来源 IP 若配置错误会使所有用户共享同一 IP 限流键 → 后端仅暴露内网、Uvicorn 仅信任 compose 内网代理；README 写明不要把 8000 映射公网。
- CSP `'unsafe-inline'` 弱于 nonce 策略 → 静态导出当前约束下的折衷；禁止外链脚本与 object、限制 connect-src，并在阶段 5 用 Playwright 检查无违规。
- 本机无 Docker/Caddy，容器与 ACME 无法本机实测 → 提供可复核的配置文件与本地等价验证，`verification.md` 明确未验证项与远程验证步骤；不声称已通过。
- 备份归档未加密 → 依赖宿主磁盘与目录权限，README 提醒备份目录访问控制；校验和防止损坏而非防篡改。
- 现有 `backend/data/user_foauujth.json` 等非 `demo_` 命名的演示 JSON 被白名单保留 → 在 `.gitignore` 注释说明其演示属性，避免误以为真实数据；不删除用户现有演示数据。

## Open Questions

None（所有会改变任务清单的取舍已在阶段 1 确认或按推荐方案定案，含 `/docs` 保持公开、单 worker 内存限流、dist 不再入库、CI 远程运行未验证项如实记录）。
