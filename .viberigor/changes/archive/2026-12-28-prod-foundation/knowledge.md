---
modules: [deploy/docker-caddy, backend/security, backend/rate-limit, frontend/nextjs, frontend/api-client, ci/github-actions, workflow/qa]
tags: [Next 16, React 19, ESLint 9 扁平配置, 静态导出, Windows 路径 bug, NEXT_PUBLIC_API_URL, 同源部署, 登录限流, LoginLockoutLimiter, 滑动窗口, 429, 安全响应头, CSP, HSTS, X-Forwarded-Proto, Caddy try_files, Docker Compose, 备份恢复, tar 符号链接, GitHub Actions SHA 固定, npm audit, pip-audit, Playwright QA, frontend/dist, 运行产物卫生]
problem_type: 架构
---

# 经验记录：prod-foundation

## 现象

- `next dev` 与 `next build` 共用 `frontend/dist` 会互相覆盖，构建后工作区出现大量已跟踪 `dist` 改动；运行数据（`accounts.json`、`resumes/`、`point_library/`、`uploads/`、随机 `user_*.json`、`llm_usage.jsonl`）、日志与 `.env` 也可能被误提交。
- 升级到 Next 16.5.3 后出现：`next lint` 不存在；ESLint 9 需要扁平配置；`eslint-config-next` 16 新增的 React Compiler 规则（`react-hooks/set-state-in-effect`、`react-hooks/refs`、`react-hooks/preserve-manual-memoization`）在现有页面旧写法上报错；`tailwind.config.ts` 的 `require("tailwindcss-animate")` 在 ESM/TS 配置下报错；`next.config.mjs` 的 `eslint` 键不再支持；`tsconfig.json` 被自动改写（`jsx: react-jsx`、`target: ES2017`、`.next/dev/types`）。
- `api-client.ts` 用 `process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"`，无法区分“未设置变量”（本地开发默认）与“显式空字符串”（生产同源相对路径）；在 PowerShell 里临时设置环境变量的构建未可靠生效，直到使用 `frontend/.env.production.local` 写 `NEXT_PUBLIC_API_URL=` 后重跑 QA 才得到同源构建。
- Windows 下 Next 16.5.3 静态导出生成的路由 prefetch payload 文件 `__next.<segment>.__PAGE__.txt` 被写成嵌套目录，浏览器 prefetch 请求 404；Linux 容器构建路径分隔符为 `/`，会生成扁平文件。
- 限流初版实现存在：`LoginLockoutLimiter._state` 仅在同一键再次访问时清理，随机用户名可让内存无界增长；登录限流键用 `f"{ip}:{username.strip().lower()}"` 拼接，IPv6 地址中的 `:` 会与用户名造成键碰撞；`.strip()` 与账号查找（仅 `.lower()`）归一化不一致；`SlidingWindowLimiter.acquire` 在配置 `limit <= 0` 时访问空列表抛 `IndexError`；限流配置缺少正数校验。
- 安全头中间件对未捕获异常 500 不生效（响应看似无安全头），因为 Starlette 最外层 `ServerErrorMiddleware` 在用户中间件外层直接生成 500。
- `deploy/caddy/Caddyfile` 的 matcher 只写 `/api/* /uploads/*` 时，精确路径 `/api`、`/uploads` 不匹配，落入静态 `try_files` 返回 `index.html` 200 而不是后端响应。
- 恢复脚本仅拒绝绝对路径与 `..` 条目不足以防目录写穿：符号链接/硬链接条目可写到目标目录外；`tar` 在 Git Bash 下遇到 `C:/...` 形式路径会当成远程主机。
- 本机没有 Docker 与 Caddy 可执行文件，无法本地执行 `docker compose up`、`caddy validate` 与 ACME。
- 本机默认 npm registry 是 `registry.npmmirror.com`，不支持 audit 端点；首页无本地会话时 `useModelConfig` 探测 `GET /api/config` 返回 401 并打印 `Failed to load model config` 是基线 `7b3d56e` 已存在行为。

## 根因

- 静态导出项目仍把 `frontend/dist` 纳入版本控制，且 `next dev` 与 `next build` 共用同一 `distDir`；`.gitignore` 未覆盖运行数据和随机生成文件。
- Next 16 不提供 `next lint`，ESLint 9 默认扁平配置；新版 `eslint-config-next` 把 React Compiler 规则打开，而旧页面未按该模式编写；ESM 配置不允许 `require`；Next 16 移除配置中的 `eslint` 键。
- `||` 把空字符串视为未设置；Next 构建期内联 `NEXT_PUBLIC_*`，构建环境必须明确提供空值；`.env.production.local` 是 Next 优先级较高的本地生产覆盖文件。
- 静态导出在 Windows 上直接用 `path.join`/分段路径生成文件名，`/` 未转成扁平文件名，是上游已知 bug（vercel/next.js#85374/#92339/#92399 系列）；生产镜像在 Linux 构建不受影响。
- 限流状态是进程内存结构，需要显式清理策略和上界；字符串拼接键在 IPv6 下歧义；配置值应校验但运行时也需防御；测试共享全局实例必须隔离。
- Starlette 异常流向为 `ServerErrorMiddleware` → 用户中间件 → 路由；未捕获异常由最外层生成响应，不经过用户中间件；因此安全头需在 `general_exception_handler` 显式补。
- Caddy `path` matcher 通配符 `/api/*` 不涵盖无尾斜杠的精确路径 `/api`；必须显式列出精确路径。
- `tar -tzf` 列表能给出条目类型位（普通文件 `-`、目录 `d`、链接 `l`/`h`），只检查路径字符串无法阻止链接；GNU tar 将带盘符的路径解析为 `host:path`。

## 失败的尝试

- 只在 `next.config.mjs` 保留旧 `eslint` 键或直接删除规则集：Next 16 报不支持的键；最终移除该键，改用 `eslint.config.mjs` 扁平配置并仅关闭 3 条新 React Compiler 规则（带注释说明现有页面写法，保留其余规则），同时把 `lint` 脚本改为 `eslint .`。
- 直接把 `tailwind.config.ts` 的 `plugins: [require("tailwindcss-animate")]` 留着：TS/ESM 下报错；改为顶部 `import tailwindcssAnimate from "tailwindcss-animate"` 并用 `[tailwindcssAnimate]`。
- 以为在 shell 单次命令设置 `NEXT_PUBLIC_API_URL=` 就能覆盖构建：实际 QA 首次仍拿到默认地址构建导致注册流程等待超时；改用 `frontend/.env.production.local` 写 `NEXT_PUBLIC_API_URL=`，重新 `npm run build`（先删/覆盖旧 `dist`），验证 chunk 后移除该文件。
- 用全局搜索 `http://localhost:8000` 判断同源构建是否生效：会在 chunk 中命中模型配置弹窗的 vLLM 建议基地址 `http://localhost:8000/v1`，属假阳性；应查看 `resolveApiBase`/`DEFAULT_API_BASE` 相关上下文或直接验证 `resolveApiBase` 生成的基地址为空。
- 只在 `SecurityHeadersMiddleware` 中补头：500 仍绕过；最终在 `general_exception_handler` 用 `security_headers_for_scope(request.scope)` 补头并加 500 测试。
- 只靠字符串拼接登录限流键：IPv6 与带空白用户名出现隔离问题；改为元组键 `(client_ip, username.lower())` 与 `("register", client_ip)`，与账号查找的 `.lower()` 归一化一致且不 strip。
- 恢复脚本只查绝对路径/`..`：符号链接仍可写穿；改为 `tar -tzf` 逐条只接受 `d`/`-` 类型，解压加 `--no-same-owner --no-same-permissions`。
- 首次在 Python 脚本里把 Windows 路径直接传给 Git Bash：`tar` 报 `Cannot connect to C: resolve failed`；把 `C:/...` 转成 `/c/...` 后备份/恢复通过。
- 使用默认 npm registry 做 audit：`[NOT_IMPLEMENTED]`；显式 `--registry=https://registry.npmjs.org`。

## 有效的方案

- **仓库卫生**：`.gitignore` 覆盖运行数据、日志、`.env.*`（保留 `.env.example`）、`frontend/dist/`，并用反选规则保留演示数据（`user_demo_*.json`、`user_fullstack_001.json`、`user_foauujth.json`）；`git rm -r --cached frontend/dist`；确认 `git check-ignore -v` 命中全部运行路径且 `backend/data/` 仅跟踪演示文件。
- **Next 16 / ESLint 9**：升级 `next@16.5.3`、`react@19.3.1`、`react-dom@19.3.1`、`eslint@9.39.5`、`eslint-config-next@16.5.3`、`postcss@8.5.23`，`npm audit fix` 修传递依赖；`eslint.config.mjs` 扁平配置关闭 `react-hooks/set-state-in-effect`、`react-hooks/refs`、`react-hooks/preserve-manual-memoization` 并注释原因；`tailwind.config.ts` 改 ESM import；`next.config.mjs` 移除 `eslint` 键；接受 Next 自动更新 `tsconfig.json` 的最小兼容设置。
- **同源 API 基地址**：`resolveApiBase(configured: string | undefined)`：`undefined` → `http://localhost:8000`，`""` → `""`，其他去末尾 `/`；`api-client.ts` 直接传 `process.env.NEXT_PUBLIC_API_URL`（不再用 `||`）。本地/CI 构建未设置变量保持默认；生产 Docker 构建参数 `NEXT_PUBLIC_API_URL=` 显式空串；本地同源 QA 用 `.env.production.local` 写 `NEXT_PUBLIC_API_URL=`（测试完删除），构建前确保旧 `dist` 不被复用。
- **登录/注册限流**：`LoginLockoutLimiter`（窗口内失败计数、达到阈值锁定、`prune_interval_seconds=60` 定期清理、写入前清理、`max_entries=10000` 与 `_make_room`）、`SlidingWindowLimiter.acquire(key, limit, window_seconds)`（非正 limit 钳制为 1，惰性清理过期键，`reset`/`clear`）；登录键元组 `(client_ip, username.lower())`，注册键 `("register", client_ip)`；达到阈值的那次失败仍返回 401、下一次请求起 429，锁定期内正确密码也返回 429，成功登录清空该键；`Settings` 5 个限流字段均 `gt=0`；`conftest.py` 每个测试前后清空全局限流器；日志不记录凭据或不泄露账号存在性。
- **安全响应头**：纯 ASGI `SecurityHeadersMiddleware` 最后注册；统一加 `X-Content-Type-Options: nosniff`、`X-Frame-Options: DENY`、`Referrer-Policy: strict-origin-when-cross-origin`、`Permissions-Policy` 与 CSP（`default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: https:; font-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'; worker-src 'self' blob:`）；HSTS 仅在 `scope["scheme"] == "https"` 或 `X-Forwarded-Proto` 首值为 `https` 时追加；`general_exception_handler` 为 500 显式补同一组头；已有同名头不重复。信任 `X-Forwarded-Proto` 的理由：compose 中 backend 仅 `expose` 8000，只有内网 Caddy 可达，Caddy 设置/覆盖该头，Uvicorn 以 `--proxy-headers --forwarded-allow-ips=*` 从内网代理还原。
- **单机部署**：`backend/Dockerfile` 用 `python:3.12-slim`、非 root UID 10001、`CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--proxy-headers", "--forwarded-allow-ips=*"]`（无 reload）、健康检查 `/api/health`；`deploy/caddy/Dockerfile` Node 22 多阶段以显式空 `NEXT_PUBLIC_API_URL` 构建前端，Caddy 2.10-alpine 托管 `/srv/frontend`；`docker-compose.yml` backend 不映射 `ports` 仅 `expose`，数据卷 `backend-data:/app/data`，绑定 `./deploy/config:/app/config`，`FLUXCV_ENV_FILE=/app/config/.env`、`DATA_DIR=/app/data`，日志 json-file `10m`×3；`Caddyfile` `@backend path /api /api/* /uploads /uploads/* /health /docs /docs/* /redoc /openapi.json`，其余静态 `try_files {path} {path}.html {path}/index.html` + `file_server`，静态页与后端 CSP/安全头逐字一致。
- **备份恢复**：`tools/backup-data.sh` 排除 `.env*`、`*.tmp`、`.git*`，临时归档与临时校验和成对 `mv` 发布（校验和失败清理归档）；`tools/restore-data.sh` 校验 `.sha256`、拒绝非空目标、`tar -tzf` 只允许 `d`/`-` 条目并拒绝绝对路径/`..`、解压加 `--no-same-owner --no-same-permissions`；`.gitattributes` 固定 shell/Docker/Caddy 为 LF。
- **CI**：`.github/workflows/ci.yml` push/PR 触发、`permissions: contents: read`、三 job（backend pytest + `pip-audit -r requirements.txt`；frontend `tsc`/`lint`/`build`/`npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org`；commit-messages 检查 `HEAD~1` 不可达时只查 `HEAD`）；Actions 固定经 GitHub API 核实的 commit SHA 并附版本注释（checkout v4 `11d5960a...`、setup-python v5 `a26af69b...`、setup-node v4 `49933ea5...`）。
- **阶段 5 QA**：临时 `DATA_DIR` + 临时 `FLUXCV_ENV_FILE` 启动真实单 worker uvicorn（127.0.0.1:8770，无 reload）；同源本地代理（4174）模拟 Caddy 的静态 `try_files`、代理路径与安全头/CSP；Chromium 1260 走查 P1–P12（首页头/CSP、会话门、注册、刷新、信息库/导出面板、源码保存/导出 `.md`、简历列表、改密、登录 429 保留输入、锁定期满登录、登出、注册 429 保留输入）全部通过；Windows prefetch 404 与首页既有 `/api/config` 401 单列不计失败。

## 验证证据

- 审查修复与回归：提交 `a130fde`；后端全量 `pytest -q tests` → `1549 passed, 1 skipped in 420.88s`（跳过为 Windows POSIX 权限位用例）；`pip-audit -r requirements.txt` → `No known vulnerabilities found`；第 1 轮独立审查 0 CRITICAL / 6 WARNING / 10 SUGGESTION 全部处理或记录理由。
- 前端：`npm ci` 后 `package-lock.json` 无变更（`NPM_CI_OK_LOCK_UNCHANGED`）；`npx tsc --noEmit` 退出码 0；`npm run lint` 0 error 0 warning；`npm run build` Next 16.5.3 静态导出 6 路由；`npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org` → `found 0 vulnerabilities`；`api-base.test.ts` 5 + `api-error.test.ts` 3 tests passed。
- 部署与运维：`check-static-deploy.py` → `DEPLOY_STATIC_CHECKS_OK`（Caddyfile 安全头/精确路径/`try_files`、CI 三固定 SHA 与 3 jobs、compose 仅 expose、Dockerfile 单 worker 无 reload）；`verify-prod-uvicorn.py` → `smoke test passed`（健康/401 安全头、HSTS、`X-Forwarded-For` 限流 2×401→429 且不同 IP 隔离、无 reload）；`restore-read-verify.py` → 归档/校验和、`RESTORE_MATCH_OK 8 files`、`NONEMPTY_REFUSED_OK`、`RESTORE_BACKEND_OK`，恶意符号链接归档 `SYMLINK_REFUSED_OK`/`NO_TARGET_CREATED_OK`；QA `qa-prod.py` → `12/12 passed`，报告 `qa-prod-report.json`。
- 规格同步：`production-deployment` 新建 7 需求/16 场景；`user-auth` 10 需求/30 场景；`api-access-control` 14 需求/43 场景；同步自检全部已同步。
- 未能验证：真实 `docker compose up -d --build`、`caddy validate`、ACME/HTTP→HTTPS 跳转（本机无 Docker/Caddy）；远程 GitHub Actions 首次运行（未推送/PR）；详情见归档 `verification.md`「未覆盖的范围」。

## 预防

- 构建前端前确认没有 `next dev` 在写 `frontend/dist`；`frontend/dist` 不入库，构建后可随时清理；不要恢复旧提交里的 `dist`。
- 改 `NEXT_PUBLIC_*` 构建行为时，分别验证“变量未设置”和“显式空值”两种构建产物；本地模拟生产同源用 `frontend/.env.production.local` 写空值并在测试后删除，必要时清空 `dist` 重新构建；检查 chunk 时排除配置弹窗中的 `http://localhost:8000/v1` 建议值等业务常量假阳性。
- 升级 Next 大版本前列出 `next lint`、ESLint 配置、Tailwind 插件、`next.config` 废弃键与 `tsconfig` 自动改写清单；逐项跑 `tsc`/lint/build 并以浏览器 QA 兜底。
- 新增内存限流/缓存结构必须同时给出过期清理、写入前清理和条目上限，并用注入时钟覆盖；键使用结构化元组并复用业务侧归一化；配置加范围校验，运行时仍做防御。
- 新增全局中间件时核对 Starlette 异常处理顺序：未捕获异常需在异常处理器补安全头，测试覆盖 200/401/404/422/500/503/CORS。
- Caddy 反向代理路径同时写精确路径与子路径（`/api` 与 `/api/*`），并在具备 Caddy 的环境执行 `caddy validate` 与真实 HTTPS 请求验收；没有 Docker/Caddy 时只写等价验证并把未验证项如实带入交付。
- 备份/恢复脚本演练习题除正常路径外必须包含“非空目标、篡改校验和、符号链接/硬链接/绝对路径/`..` 归档”；Windows 下经 Git Bash 传路径要转 `/c/...`。
- 修改 GitHub Actions 时固定到核实的 commit SHA，并检查新分支/首个提交的 range 逻辑；本地用 `tools/check-commit-msg.sh` 与 `pip-audit`/`npm audit` 官方 registry 等价的命令提前验证。
- 浏览器 QA 使用隔离 `DATA_DIR`、临时 ENV 与独立端口；区分基线既有错误（如首页无会话 `/api/config` 401）和平台已知 bug（Windows Next 静态导出 prefetch 路径），在报告中单列而不掩盖。
