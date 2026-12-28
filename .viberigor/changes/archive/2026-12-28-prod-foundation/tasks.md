# Tasks

## 1. 仓库卫生与前端依赖升级

- [x] 1.1 清理仓库跟踪的运行产物与构建产物
  - Files: `.gitignore`、`frontend/dist/`（从索引移除）
  - Steps: 更新 `.gitignore` 覆盖运行数据/日志/env/`frontend/dist` 并保留演示数据白名单；`git rm -r --cached frontend/dist`（保留工作区文件）；确认未跟踪运行文件不再显示
  - Verify: `git ls-files frontend/dist` 输出为空；`git check-ignore -v backend/data/accounts.json backend/data/resumes/x.json backend/data/point_library/x.json backend/data/uploads/x.png backend/data/user_random.json frontend/dist/index.html frontend.log backend/data/llm_usage.jsonl` 全部命中；`git status --short` 不含这些运行文件
- [x] 1.2 升级 Next.js/React/ESLint/PostCSS 并修复兼容问题
  - Files: `frontend/package.json`、`frontend/package-lock.json`、`frontend/next.config.mjs`、`frontend/eslint.config.mjs`、必要的 `frontend/src/**` 类型/构建兼容修复
  - Steps: 升级 `next@16.5.3`、`react@^19.2.0`、`react-dom@^19.2.0`、`eslint-config-next@16.5.3`、`postcss@^8.5.23`、ESLint 9 与相应类型；把 `lint` 脚本改为 `eslint .`（Next 16 无 `next lint`）并添加扁平配置；按 tsc/Lint/构建报错做最小兼容修复；运行 `npm audit fix` 处理 nanoid、source-map-js、postcss-selector-parser 等传递依赖
  - Verify: `cd frontend && npm ci` 后 `npx tsc --noEmit` 退出码 0；`npm run lint` 0 error 0 warning；`npm run build` 静态导出成功；`npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org` 退出码 0
  - Depends on: 1.1
- [x] 1.3 前端 API 基地址显式区分未设置与空值，429 提示等待秒数
  - Files: `frontend/src/lib/api-base.ts`、`frontend/src/lib/api-base.test.ts`、`frontend/src/lib/api-client.ts`、`frontend/src/lib/api-error.ts`、`frontend/src/lib/api-error.test.ts`、`frontend/src/app/login/page.tsx`、`frontend/src/app/register/page.tsx`、`frontend/.env.example`
  - Steps: 新增 `resolveApiBase(configured: string | undefined)` 纯函数与 node 单元测试（未设置→`http://localhost:8000`，空串→`""`，非空去末尾斜杠，旧变量不参与）先写失败测试；在 `api-client.ts` 用 `process.env.NEXT_PUBLIC_API_URL` 调用；新增 `formatRateLimitMessage` 与测试并由登录/注册页在 429 时展示等待秒数且保留输入；更新 env 示例说明同源空值
  - Verify: `node --experimental-strip-types frontend/src/lib/api-base.test.ts frontend/src/lib/api-error.test.ts` 通过；分别以未设置与显式空值构建前端，检查产物：未设置保留 `http://localhost:8000`，显式空值产物不含该默认地址且同源代码路径以 `/api` 请求（构建后清理 `dist`）
  - Depends on: 1.2

## 2. 后端限流与安全响应头

- [x] 2.1 实现内存限流器服务与单元测试
  - Files: `backend/app/services/rate_limit.py`、`backend/tests/test_rate_limit.py`
  - Steps: 先写失败测试覆盖滑动窗口、达到上限返回等待秒数、过期键清理、reset、不同键隔离、可注入时钟、非正 limit 防御与条目数上限；实现线程安全的 `SlidingWindowLimiter`、`LoginLockoutLimiter`（定期清理过期键 + `max_entries` 上限）与全局实例/清理函数
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_rate_limit.py` 全部通过
- [x] 2.2 接入登录/注册限流与 429 契约
  - Files: `backend/app/config.py`、`backend/app/exceptions.py`、`backend/app/routes/auth.py`、`backend/app/main.py`（异常处理器 headers）、`backend/tests/conftest.py`、`backend/tests/test_auth_rate_limit.py`、`backend/tests/test_auth_api.py`
  - Steps: 先写失败测试覆盖：达到阈值后 429 `RATE_LIMITED` + 正数 `Retry-After`；锁定期正确密码仍 429；其他 IP/用户名不受影响（含 IPv6 结构化键不碰撞、带空白用户名不影响真实账号）；成功登录重置计数；注册按 IP 限流；不同 IP 注册不受影响；响应/日志不泄露密码或账号存在性；在 `Settings` 增加 5 个限流配置项（`gt=0` 拒绝非正数）；实现 `RateLimited` 异常与响应头支持；路由在凭据校验前检查并在失败/注册尝试计数；`conftest.py` 测试前后清空限流器
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_rate_limit.py tests/test_auth_rate_limit.py tests/test_auth_api.py tests/test_accounts.py tests/test_demo_account.py` 全部通过
  - Depends on: 2.1
- [x] 2.3 增加安全响应头中间件与生产启动默认值
  - Files: `backend/app/main.py`、`backend/app/middleware/security_headers.py`、`backend/tests/test_security_headers.py`
  - Steps: 先写失败测试覆盖 `/api/health`、无凭据业务 401、`/health` 的 CSP/nosniff/X-Frame-Options/Referrer-Policy/Permissions-Policy，`X-Forwarded-Proto: https` 才带 HSTS，已有响应头不重复，422/404 与未捕获异常 500 也带同一组头；实现纯 ASGI `SecurityHeadersMiddleware` 并最后注册为最外层，`general_exception_handler` 显式补安全头（Starlette `ServerErrorMiddleware` 在用户中间件外层）；把 `__main__` 的 `reload` 改为仅在 `settings.DEBUG` 时开启
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_security_headers.py tests/test_session_gate.py tests/test_admin_auth.py` 全部通过；`python -m pytest -q tests` 全量通过
  - Depends on: 1.1

## 3. 部署、备份与 CI 文件

- [x] 3.1 添加容器、Compose 与 Caddy 配置
  - Files: `.dockerignore`、`backend/Dockerfile`、`deploy/caddy/Dockerfile`、`deploy/caddy/Caddyfile`、`docker-compose.yml`、`deploy/config.env.example`
  - Steps: 编写多阶段 Caddy 镜像（Node 22 以空 `NEXT_PUBLIC_API_URL` 构建前端并复制静态产物）；编写非 root 后端镜像与 `uvicorn --workers 1 --proxy-headers --forwarded-allow-ips=*`（无 `reload`）；Compose 配置 backend 仅 expose、named data volume、绑定 `deploy/config`、健康检查、日志轮转，Caddy 暴露 80/443；Caddyfile 配置自动 HTTPS、API/上传精确路径与子路径、健康/文档代理与静态页回退，统一安全头
  - Verify: 用 Python 解析 `docker-compose.yml` 断言 backend 无 `ports`、命令含 `--workers 1` 不含 `reload`、caddy 端口 80/443、日志 max-size/max-file；检查 Caddyfile 包含全部代理路径与安全头（若可取得 caddy 二进制则执行 `caddy validate` 并记录）；本地以 uvicorn 同命令启动不 reload 单 worker，用 Python 请求 `/health` 与 `/api/health` 得到 200
  - Depends on: 1.2、2.3
- [x] 3.2 添加数据备份/恢复脚本并执行恢复演练
  - Files: `tools/backup-data.sh`、`tools/restore-data.sh`、`.gitattributes`
  - Steps: 实现只读 DATA_DIR 的 tar.gz 备份、UTC 时间戳、排除 `.env*`/临时文件、成对发布归档与 SHA-256 校验文件；实现校验和验证、拒绝非空目标、路径穿越检查、拒绝链接/特殊条目的恢复脚本；在临时目录构造含 accounts/resumes/point_library/uploads/llm_usage 与诱饵 `.env` 的数据执行备份并恢复到新目录，并验证含符号链接的恶意归档被拒绝
  - Verify: 归档列表无 `.env`；`sha256sum -c`/Python 校验匹配；恢复后每个文件 SHA-256 与源一致；目标非空时恢复脚本非零退出；含符号链接归档非零退出且未解包；记录演练结果供 README
  - Depends on: 1.1
- [x] 3.3 添加 GitHub Actions CI 工作流
  - Files: `.github/workflows/ci.yml`
  - Steps: 编写 push/PR 触发的最小权限工作流，包含 backend（pytest + pip-audit）、frontend（tsc 类型检查、Lint、构建、npm audit）、commit-messages（tools/check-commit-msg.sh --range，含新分支全零 before 处理与 `HEAD~1` 不可达时只查 `HEAD`）三个 job；GitHub Actions 固定到核实的 commit SHA
  - Verify: Python `yaml.safe_load` 解析工作流并断言三个 job 与关键命令；本地等价执行 `commit-msg --range`（含历史合法提交）与依赖审计命令
  - Depends on: 1.2、2.2

## 4. 文档、接口说明与规格同步

- [x] 4.1 更新部署/开发文档与项目规则中的过期描述
  - Files: `README.md`、`backend/.env.example`、`frontend/.env.example`、`backend/API.md`、`.viberigor/artifacts/project/architecture/architecture.md`、`.viberigor/artifacts/project/context/baseline.md`（阶段 7）、`.viberigor/rules/project.md`、`.viberigor/rules/scopes/frontend.md`
  - Steps: README 写清单机 Compose + Caddy 部署、域名/配置目录/权限、单 worker 限流、备份恢复命令与演练结果、开发与验证命令、`frontend/dist` 不再入库；env 示例补 5 个限流变量与同源空值；API.md 补 429 契约；修正架构/规则里“无登录/仅管理令牌/部署待确认/dist 入库/旧测试数量”等过期内容
  - Verify: 全文检索确认不存在“实际部署方式待确认”、`frontend/dist` 入库说明或“无登录”等过期表述；人工核对 README 命令与脚本路径存在
  - Depends on: 2.2、3.1、3.2、3.3
- [x] 4.2 阶段 6 同步正式规格与阶段 7 归档
  - Files: `.viberigor/specs/production-deployment/spec.md`（新增）、`.viberigor/specs/user-auth/spec.md`、`.viberigor/specs/api-access-control/spec.md`、`.viberigor/changes/prod-foundation/verification.md`、`.viberigor/changes/prod-foundation/knowledge.md`、`.viberigor/artifacts/project/context/baseline.md`、`.viberigor/state/workflow-state.md`
  - Steps: 将规格增量合并进正式规格；写 `knowledge.md`；归档需求目录到 `.viberigor/changes/archive/2026-12-28-prod-foundation/`；更新基线/执行记录；按用户指令不推送/PR/合并/发布
  - Verify: 正式规格与 delta 逐条一致；归档目录结构完整；`git status --short` 干净（忽略运行产物）；提交信息检查通过
  - Depends on: 4.1、阶段 5 全部回归

## 集成检查

执行全部任务后运行：

- 后端全量：`cd backend && ./venv/Scripts/python -m pytest -q tests`
- 前端：`cd frontend && npx tsc --noEmit && npm run lint && npm run build`
- 依赖审计：`cd frontend && npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org`；`cd backend && ./venv/Scripts/python -m pip_audit -r requirements.txt`
- 提交信息：`git diff --check` 与 `sh tools/check-commit-msg.sh --range <起点>..HEAD`（如环境无 sh，用等价逻辑复核）
