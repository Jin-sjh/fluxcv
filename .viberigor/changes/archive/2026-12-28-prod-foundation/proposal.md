# Proposal

## Why

当前应用的核心功能和后端测试已较完整，但按 To C 小规模公网首发标准还缺一层可直接上线的发布底座：

- 运行数据、日志和本地构建产物与仓库混在一起，存在把真实用户简历和账号数据误提交的风险；
- 前端 Next.js 依赖存在 critical/high 漏洞，公开的登录/注册接口没有防爆破，公网暴露风险高；
- 仓库没有容器、反向代理、HTTPS、备份和 CI，生产启动仍以 `reload=True` 开发方式运行；
- 前端 API 地址在构建期固化为跨域绝对地址，无法同源部署；响应缺少 CSP、HSTS 等安全头。

不做这一步，后续的用户管理、积分计费和 Demo 都没有安全可靠的发布载体。

## Classification

- **Type**: other（生产化加固与部署基线）
- **Level**: L4（C4 系统级：跨后端鉴权/配置、前端依赖与构建、部署编排、CI 与仓库卫生；R3 涉及公网鉴权行为和发布稳定性；取较高等级 L4）。本变更不改业务数据格式，但设计需写明环境迁移顺序、兼容窗口、停止条件和回退路径。

## What Changes

1. **仓库发布卫生**
   - `.gitignore` 覆盖运行数据（账号、简历、点库、上传文件、用量日志）、日志、`.env` 和构建产物；`backend/data/` 只保留演示数据。
   - **BREAKING** 不再把 `frontend/dist` 纳入 Git，改为构建/容器产物；依赖仓库内旧 dev 产物的旧部署方式需改用 `npm run build` 或容器镜像。
   - 清理当前工作区中的构建产物和运行产物，保留并补入上一轮归档遗漏的 `knowledge.md`。
2. **前端依赖安全升级**
   - 升级 Next.js 及相关兼容依赖到修复 critical/high 漏洞的受支持版本，更新 `package-lock.json`；修复升级带来的类型、Lint、构建与页面回归问题。
3. **登录与注册防爆破**
   - 为 `POST /api/auth/login` 增加按 IP + 用户名维度的失败计数、退避和临时锁定；为 `POST /api/auth/register` 增加按 IP 的注册频率限制；阈值与窗口可通过环境变量配置。
   - 触发限制返回 HTTP 429、错误码 `RATE_LIMITED` 与 `Retry-After`；锁定期内正确密码同样受限；成功登录后重置失败计数；提示不泄露账号是否存在。
   - 前端登录/注册页内联显示限流提示，不跳转、不清空已输入内容。
   - 在变更 B 落库前，限流状态使用单进程内存实现，并明确生产只运行单 worker；多实例共享限流留到存储迁移之后。
4. **同源 HTTPS 部署**
   - 生产构建显式使用空 `NEXT_PUBLIC_API_URL` 时，前端以同源相对路径访问 `/api` 等接口；未设置变量时的本地开发默认仍为 `http://localhost:8000`。
   - 新增后端与前端镜像/静态产物、`docker-compose` 编排与 Caddy 反向代理：Caddy 终止 TLS、HTTP 自动跳转 HTTPS、托管前端静态页并转发 `/api`、`/uploads` 与健康检查路径；后端生产入口不使用 `reload`，按单 worker 启动。
   - 提供生产环境变量示例、健康检查和容器日志大小限制。
5. **安全响应头**
   - 后端 API 响应与 Caddy 提供的静态页面统一补 CSP、`X-Content-Type-Options: nosniff`、点击劫持防护、`Referrer-Policy`、`Permissions-Policy`；HTTPS 响应补 `Strict-Transport-Security`。CSP 需兼容现有页面与导出预览，不破坏现有交互。
6. **备份与恢复基线**
   - 新增数据目录备份脚本：生成带时间戳、校验和的归档，只包含 `DATA_DIR` 下的数据，不包含 `.env` 或密钥；README 写明恢复步骤和一次恢复演练结果。
7. **CI 门禁**
   - 新增 GitHub Actions 工作流，在 push/PR 上运行后端 pytest、前端 `tsc`/Lint/构建、前后端依赖安全审计与提交信息检查；构建产物不提交回仓库。真实浏览器 QA 仍按阶段 5 本地执行，不纳入本变更的 CI。
8. **文档与规格同步**
   - 更新 README、`backend/.env.example`、`frontend/.env.example` 与实际部署、单 worker 约束、备份恢复说明；修正架构文档中与当前登录体系和测试数量不符的过期描述；同步相关正式规格。

## Existing Behavior To Preserve

- 注册、登录、登出、修改密码的既有成功路径、HTTP 状态码、错误码和统一错误文案；bcrypt 密码哈希、HS256 JWT 7 天有效期、密码版本与有效会话列表机制、改密使旧会话失效、演示账号开关与初始化行为均不变。限流只增加限制，不改变正常凭据校验。
- 双层鉴权面：业务面登录会话与运维面 `FLUXCV_ADMIN_TOKEN` 相互独立；未知路径默认拒绝、鉴权在请求体解析之前、CORS 白名单与不返回 `Access-Control-Allow-Credentials`、公开接口清单（含 `/docs`、`/redoc`、`/openapi.json`）保持现状。
- 前端既有路由、页面结构、交互与文案；`fluxcv_session` 与 `fluxcv_admin_token` 本地存储键；业务 401 跳转登录、运维 401 弹令牌框、503 配置提示与导出下载/上传路径行为不变；静态导出与本地开发流程仍可用。
- 业务 API 契约、Pydantic/TypeScript 数据结构、本地 JSON 存储格式与文件路径不变；`backend/data/` 中现有演示数据和演示账号数据不被改写或删除。
- 后端基线测试（1518 passed, 1 skipped）和前端 Lint/`tsc`/构建保持通过，新增限制逻辑以新增测试覆盖。

## Acceptance Criteria

1. 仓库卫生：`git ls-files` 不包含运行数据（`backend/data/accounts.json`、`resumes/`、`point_library/`、上传文件、用量日志）、日志、`.env` 或 `frontend/dist`；`.gitignore` 能阻止这些文件再次被跟踪；`backend/data/` 只保留演示数据；任务完成后 `git status --short` 干净。
2. 依赖安全：前端 `npm audit --omit=dev --audit-level=high` 退出码 0（无 critical/high）；后端 `pip-audit` 对 `requirements.txt` 无已知 high/critical 漏洞，任何忽略项有明确理由和记录；依赖版本与锁文件可重现安装。
3. 发布卫生功能：后端全套测试通过（含既有基线及新增用例）；前端 `npx tsc --noEmit`、`npm run lint`（0 错误 0 警告）、`npm run build` 均退出码 0，现有页面均可静态导出。
4. 登录/注册限流：使用低阈值配置的测试证明：同一 IP + 用户名达到失败阈值后返回 429、错误码 `RATE_LIMITED` 与正数 `Retry-After`；锁定期内正确密码也返回 429；其他 IP 或其他用户名不受影响；成功登录后失败计数重置；注册按 IP 限流同样返回 429；响应和日志不泄露账号是否存在或密码；前端登录/注册页内联显示限流提示且保留输入。
5. 同源地址：生产构建显式设置空 `NEXT_PUBLIC_API_URL` 时，浏览器请求发往同源相对路径（`/api/...` 等）；不设置变量时本地开发仍默认 `http://localhost:8000`；旧变量 `NEXT_PUBLIC_API_BASE_URL` 仍不生效；导出下载、Logo 上传与管理员配置请求经同源反代可用。
6. 部署可启动：在有域名/DNS 的验证环境中按 README 执行 `docker compose up -d --build`，所有服务健康；`https://<domain>/` 返回前端页面，HTTP 自动跳转 HTTPS，`https://<domain>/api/health` 与健康检查路径返回 200，注册/登录及业务请求经同源代理成功；后端进程无 `reload` 且仅单 worker。若测试环境无法使用公网 ACME，允许使用 Caddy 内部/本地可信 CA 验证同等行为。
7. 安全响应头：对 `/` 静态页、`/api/health` 与一个 401 API 响应执行 `curl -I`，均包含 CSP、`X-Content-Type-Options: nosniff`、点击劫持防护、`Referrer-Policy`、`Permissions-Policy`；HTTPS 响应包含 `Strict-Transport-Security`；Playwright 走查核心页面无 CSP 违规、无新增 console error/pageerror。
8. 备份恢复：备份脚本在测试数据目录生成带时间戳与校验和的归档，归档不包含 `.env`/密钥；将归档恢复到全新目录后文件哈希与源数据一致，后端可启动并读取演示用户数据。
9. CI 门禁：GitHub Actions 工作流包含后端 pytest、前端 `tsc`/Lint/构建、前后端依赖审计与提交信息检查；这些命令在本地等价执行全部通过；推送经用户同意后，首次远程工作流运行全部 job 成功（未获推送同意时在交付记录中写明未验证项）。
10. 文档与回归：README 不再写“实际部署方式待确认”，明确单机容器部署、HTTPS、环境变量、单 worker 约束、备份恢复与开发命令；架构文档和规格与当前鉴权、测试数量及部署方式一致；Playwright 核心路径（登录 → 工作区 → 信息库 → 简历编辑/导出）回归通过；构建产物中不包含服务端密钥。

## Capabilities

### New Capabilities

- `production-deployment`: 单机容器化同源 HTTPS 部署、生产启动与健康检查、安全响应头、数据备份恢复与 CI 门禁的可验证行为。

### Modified Capabilities

- `user-auth`: 新增登录失败防爆破与注册频率限制的需求及前端限流提示；既有注册、登录、会话与改密需求保持不变。
- `api-access-control`: 修改「前端后端地址统一」，支持空 `NEXT_PUBLIC_API_URL` 的同源相对地址模式，保留本地默认行为与其他访问控制需求。

## Impact

- 后端：`backend/app/main.py`、`backend/app/routes/auth.py`、配置与新增限流模块/中间件、相关测试、`backend/.env.example`；不改业务模型与本地 JSON 数据格式。
- 前端：`frontend/package.json`、`frontend/package-lock.json`、Next/ESLint/TypeScript 相关配置、`frontend/src/lib/api-client.ts` 与登录/注册页错误展示、`frontend/.env.example`；移除已跟踪的 `frontend/dist`。
- 部署与工程：新增 Dockerfile、`docker-compose.yml`、Caddyfile、备份/恢复脚本、`.github/workflows` 工作流；更新 `.gitignore`、README、架构文档。
- 外部依赖与运维：依赖 npm Registry、PyPI 与 GitHub Actions；生产需要域名/DNS 以签发 TLS 证书；Docker 构建需可访问基础镜像源；旧的 ModelScope/直接使用仓库内 `frontend/dist` 方式需要改为构建产物或容器部署。
- 规格：新增 `production-deployment`，修改 `user-auth` 与 `api-access-control`。
- 不在本变更范围：PostgreSQL 迁移、用户管理后台、积分/套餐/new-api、Demo 模式、投递管理、短信/邮箱找回密码与在线支付。
