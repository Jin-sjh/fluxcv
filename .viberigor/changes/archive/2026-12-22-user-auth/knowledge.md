---
modules: [backend/security, backend/routes, backend/app.main, backend/services.auth, backend/tests, frontend/api-client, frontend/session-gate, frontend/login-register, frontend/workspace]
tags: [登录会话, JWT, bcrypt, 两层鉴权, 大小写折叠, 身份一致, 会话失效, 改密, 演示账号, playwright, msedge, next-dev, frontend-dist, PowerShell, Invoke-RestMethod]
problem_type: 其他
---

# 经验记录：用户管理与登录体系

## 现象

1. 会话校验需要满足与旧管理令牌网关相同的三条硬性顺序：鉴权先于请求体解析（无会话的畸形 JSON 得 401 而非 422）、未知 `/api` 路径默认 401 而非 404、管理令牌对业务接口没有效力。业务路由有几十条，靠每条路由挂依赖无法保证顺序一致。
2. 用户名唯一性按小写折叠（`Alice` 与 `alice` 同名），而各业务数据文件以 `user_id` 为键、以原始用户名派生路径的旧习惯会让两个仅大小写不同的账号互读写文件；仅改后端校验不够，测试必须分别覆盖「重名拒绝」与「点库文件隔离」两层。
3. 阶段 5 定向浏览器走查时：本机 venv 里的 playwright 启动 chromium 直接失败（缺 chromium-1259 build，ms-playwright 缓存只有 1260）；同一时期前端 `:3000` 被上次会话遗留的 `next dev` 进程占用且返回 500/404，停服后发现 tracked 的 `frontend/dist` 被 dev 输出覆盖。
4. 用 PowerShell `curl -d` 发 JSON 请求时请求体被引号规则搅坏，得到莫名其妙的 422。

## 根因

- FastAPI 路由依赖在请求体解析之后执行（上一变更已验证）；两层鉴权若各自为政，业务面的会话门与运维面的令牌门会在「未知路径」「畸形请求体」上行为不一致。
- 账号身份的唯一键是 `username_lower`，数据键是注册时分配的不可变 `user_id`；任何按用户名拼路径的读写都会把大小写折叠语义漏进数据层。
- venv 安装的 playwright 版本与共享浏览器缓存的 build 号不匹配；`next dev` 会把开发输出写进 `frontend/dist`（该目录被纳入版本控制），遗留进程不清理就会占端口并污染工作树。
- PowerShell 5 对原生 exe 的参数引号传递规则与 POSIX shell 不同，`curl -d '{"a":"b"}'` 的内层引号会被剥掉。

## 失败的尝试

- `p.chromium.launch(headless=True)`（默认 channel）：报缺 chromium-1259，与缓存 1260 不匹配，无法用。
- 直接复用上次会话留下的 `:3000` 服务做走查：状态已坏（500/404），浪费一轮排查才确认是遗留 dev 进程而非本次代码问题。
- `curl -d` 传 JSON：改用 `Invoke-RestMethod`（`-ContentType 'application/json' -Body $json`）后请求体原样到达。

## 有效的方案

- 业务面新增 `AuthSessionGate`（ASGI 外层网关，挂在 CORS 之内、AdminTokenGate 之外）：解析 `Authorization: Bearer`、校验 `exp/ver/sid`，把身份放 `request.state` 供路由依赖注入；开放清单（health、词表、scenarios、`/api/auth/*`、docs）与运维面 (方法, 路径) 清单显式列举，默认拒绝。管理令牌门收窄到运维面五端点（含 `GET /api/profiles`，W1 裁决），两门互不承认对方凭据。
- 账号全部经 `user_id` 访问数据；`accounts.json` 记录 `username`（原始大小写）与 `username_lower`（唯一键）；改密递增 `password_version` 并清空 `active_sessions`，使 `ver/sid` 双重校验天然让旧会话失效。
- 走查用 `channel="msedge"`（本机 Edge 存在，绕开 build 号匹配）；走查前 `taskkill /F /T` 清掉遗留 dev 进程，走查后 `git checkout -- frontend/dist; git clean -fd frontend/dist` 还原 tracked 目录，测试账号与测试简历从数据文件手工剔除。
- PowerShell 一律 `Invoke-RestMethod` 发 JSON。

## 验证证据

- 后端全量 `pytest -q tests`：1375 passed + 1 skipped（389.8s，在 `79681dc` 实跑）；大小写隔离、畸形请求体 401、垃圾令牌逐条 401 等均在 test_auth/test_token_service/test_admin_auth 覆盖。
- 前端 lint/tsc/build 0 错误；定向浏览器走查 11/11 断言通过（错误密码内联、登录、改密回登录页、旧密 401/新密 200、垃圾令牌跳转 `?next=`、并发 401 单次处理），服务端日志逐条佐证。
- 提交链：`79681dc`（修复与文档）→ `1279f02`（验证回填）→ `aa75178`（CP 裁决）→ `5b30c28`（规格同步）。

## 预防

- 浏览器走查前先核对：有无遗留 dev/uvicorn 进程占端口（`netstat -ano | findstr :3000`）；走查涉及 tracked 产物目录（`frontend/dist`）时，结束必须还原。
- 本项目 venv playwright 不带匹配浏览器，浏览器自动化统一 `channel="msedge"`。
- PowerShell 环境：发 JSON 用 `Invoke-RestMethod`，不要用 `curl -d`。
- 鉴权类改动的测试清单固定包含：畸形请求体（401 非 422）、未知路径、跨面凭据（管理令牌打业务接口、会话打运维面接口）、大小写变体身份隔离。
- 凡按用户名派生文件路径的读写都要改为按 `user_id`；新增用户维度数据时先确认身份键是 `user_id` 而非用户名。
