# 验证记录：prod-foundation

任务起点提交：`7b3d56e`（执行段 64 归档后）

## 任务验证

每项任务完成时追加一行。只有实际通过的检查写入；失败或未验证项在备注说明。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `git rm -r --cached frontend/dist`；`git check-ignore -v` 对 accounts/resumes/point_library/uploads/随机 user JSON/`frontend/dist`/日志/llm_usage.jsonl/deploy config `.env` 全部命中；`git ls-files backend/data` 保留演示数据 | 通过 | `git ls-files frontend/dist` 为空；`.env.example` 未被忽略 |
| 1.2 | `npm install`（next 16.5.3 / react 19.3.1 / eslint 9.39.5 / eslint-config-next 16.5.3 / postcss 8.5.23）；`npm audit fix`；`npx tsc --noEmit`；`npm run lint`；`npm run build`；`npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org` | 通过 | 审计 0 vulnerabilities；lint 0 error 0 warning；静态导出成功；关闭 eslint-config-next 16 新增的 3 条 React Compiler 规则（现有页面旧写法，注释说明），tailwind config 改 ESM import；移除 Next 16 不支持的 `next.config.mjs` `eslint` 键；Next 自动更新 tsconfig（jsx react-jsx、target ES2017、`.next/dev/types`）；本机无 Docker，容器内构建未验证。已知历史失败：`plain-text-to-source.test.ts` 引用已按授权清理的运行数据 `backend/data/resumes/user_1798036151206_c5n1pm.json`（不在 npm scripts/CI 中，与本变更无关） |
| 1.3 | `node --experimental-strip-types src/lib/api-base.test.ts`；`node --experimental-strip-types src/lib/api-error.test.ts`；未设置变量构建与 `.env.production.local` 显式空值构建产物检查 | 通过 | 5 + 3 tests passed；默认构建产物保留 `http://localhost:8000`；显式空值构建产物内联为 `let n=""`（同源相对路径，不再有 API 默认地址）；旧变量不读取 |
| 2.1 | `python -m pytest -q tests/test_rate_limit.py` | 通过 | 5 passed；`LoginLockoutLimiter` 与 `SlidingWindowLimiter` 可注入时钟、线程安全、reset/clear |
| 2.2 | `python -m pytest -q tests/test_rate_limit.py tests/test_auth_rate_limit.py tests/test_auth_api.py tests/test_accounts.py tests/test_demo_account.py` | 通过 | 59 passed；达到阈值的那次失败仍返回 401，下一次返回 429 `RATE_LIMITED` + `Retry-After`；成功登录重置；conftest 每测试清空限流器；日志不含凭据/用户名 |
| 2.3 | `python -m pytest -q tests/test_security_headers.py tests/test_session_gate.py tests/test_admin_auth.py`；全量 `python -m pytest -q tests` | 通过 | 51 passed；全量 1541 passed, 1 skipped；`SecurityHeadersMiddleware` 为最外层，覆盖 401/503/422/CORS 预检，HSTS 仅在 HTTPS/X-Forwarded-Proto=https；`__main__` reload 仅 `settings.DEBUG` |
| 3.1 | Python `yaml.safe_load` 解析 `docker-compose.yml` 与 CI YAML 静态断言；检查后端 Dockerfile CMD、Caddyfile 路径/安全头/CSP 与后端常量一致、Caddy 多阶段 Dockerfile；以 Dockerfile 同参数本地启动 `uvicorn app.main:app --host 127.0.0.1 --port 8765 --workers 1 --proxy-headers --forwarded-allow-ips=*` 跑冒烟脚本 | 通过（容器部分未验证） | 断言：backend 无 `ports`、`expose`、`--workers 1`、无 `reload`、`--proxy-headers --forwarded-allow-ips=*`、非 root `USER app` + `HEALTHCHECK`；caddy 端口 80/443(+udp)、日志 `10m`/`3`、named volumes 与 `deploy/config` 绑定；Caddyfile 全代理路径、静态回退、CSP 与后端逐字一致；本地生产启动 `/health` 与 `/api/health` 200 带全部安全头，受保护 401 带头，`X-Forwarded-Proto: https` 出 HSTS，`X-Forwarded-For` 限流 2×401 后 429 且不同 IP 隔离，服务输出无 reload。**未验证**：本机无 Docker/Caddy，`docker compose up -d --build`、`caddy validate`、证书签发/ACME 未执行，需在具备 Docker 的环境复核 |
| 3.2 | Git Bash 运行 `tools/backup-data.sh` 与 `tools/restore-data.sh`（临时目录，含 `accounts.json`、`resumes/u.json`、`point_library/p.json`、`uploads/logos/x.png`、`llm_usage.jsonl` 与诱饵 `.env`、`note.tmp`）；`sha256sum -c`；源/恢复文件 SHA-256 对比；非空目标与篡改校验和场景 | 通过 | 归档条目不含 `.env`/`.tmp`；校验和 OK；恢复后 5 个文件哈希全部一致；目标已非空时退出码非 0 且未覆盖；篡改 `.sha256` 时校验失败退出；脚本经 `.gitattributes` 固定 LF。README 已记录命令与演练结论 |
| 3.3 | Python `yaml.safe_load` 解析 `.github/workflows/ci.yml` 断言 3 个 job、权限 `contents: read`、关键命令；Git Bash `sh tools/check-commit-msg.sh --range 7b3d56e..HEAD`；`python -m pip_audit -r requirements.txt`；`npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org` | 通过（远程 CI 未运行） | CI 含 backend（`pip_audit -r requirements.txt`、`pytest -q tests`）、frontend（`npx tsc --noEmit`、`npm run lint`、`npm run build`、`npm audit --omit=dev --audit-level=high`）、commit-messages（`fetch-depth: 0`、PR `base.sha..head.sha`、push `before..after`/全零 `HEAD~1..HEAD`）；本地等价命令全通过：提交信息范围退出码 0，`pip-audit` No known vulnerabilities，`npm audit` 0 vulnerabilities。未推送/未触发远程 Actions（需用户当次同意） |
| 4.1 | 更新 `README.md`、`backend/.env.example`、`frontend/.env.example`、`backend/API.md`、`architecture.md`、`rules/project.md`、`rules/scopes/frontend.md`；检索过期表述 | 通过 | README 覆盖单机 Compose+Caddy 部署、`DOMAIN`/`deploy/config/.env` 权限、单 worker 限流、安全头、备份恢复命令与演练结论、本地/CI 验证命令、`frontend/dist` 不再入库；env 示例补 5 个限流变量与同源空值；API.md 补 429 契约与安全头；规则/架构移除“无登录/仅管理令牌/实际部署方式待确认/dist 入库/旧测试数量/项目没有 CI”；全文检索无过期表述。`.viberigor/artifacts/project/context/baseline.md` 在阶段 7 归档后更新 |

## 审查

第 1 轮独立只读审查（子 agent，审查范围 `7b3d56e..1fbee48`）结论：CRITICAL 0 条、WARNING 6 条、SUGGESTION 10 条；处理提交 `a130fde`（代码、测试、部署文件与 `design.md`/`tasks.md`/`README.md`/`API.md` 同步），阶段 6 的 #5 与阶段 5 QA 的 #6 分别由「规格同步」与「QA」两节关闭。

| # | 级别 | 位置 | 问题与建议 | 来源 | 处理 |
|---|---|---|---|---|---|
| 1 | WARNING | `backend/app/main.py:121-134`、`backend/app/middleware/security_headers.py:57-78` | 未捕获异常产生的 500 响应由 Starlette 最外层 `ServerErrorMiddleware` 直接生成，绕过 `SecurityHeadersMiddleware`，与“后端 API 响应统一包含安全头”不一致；现有测试未覆盖 500。建议在 `general_exception_handler` 内补齐响应头。 | 第 1 轮 #1 | `a130fde`：提取 `security_headers_for_scope(scope)`，在 `general_exception_handler` 显式补同一组安全头；`test_security_headers.py::test_unhandled_exception_500_keeps_headers`（临时路由 `/api/_test_boom`）覆盖 |
| 2 | WARNING | `backend/app/services/rate_limit.py:28,60-74` | `LoginLockoutLimiter._state` 无全局过期清理，攻击者用随机用户名可让条目永久驻留、内存无界增长；与设计“惰性清理过期键”不一致且缺测试。 | 第 1 轮 #2 | `a130fde`：`LoginLockoutLimiter` 增加 `prune_interval_seconds=60` 定期 `_prune_all`、写入新键前清理与 `max_entries=10000` 上限（`_make_room`）；`test_rate_limit.py::test_login_limiter_purges_expired_keys_when_other_keys_record`、`test_login_limiter_bounds_entry_count` 覆盖 |
| 3 | WARNING | `backend/app/routes/auth.py:30-31` | 登录限流键字符串拼接 `f"{ip}:{username.strip().lower()}"` 且未校验字符集/长度；IPv6 含 `:` 导致不同（IP、用户名）碰撞；键用 `.strip().lower()` 与账号查找仅 `.lower()` 归一化不一致。建议改用不可歧义键结构并统一归一化。 | 第 1 轮 #3 | `a130fde`：登录键改为元组 `(client_ip, username.lower())`、注册键 `("register", client_ip)`，不使用 strip；测试覆盖 IPv6 冒号碰撞隔离、带首尾空白用户名只计自身键不锁真实账号 |
| 4 | WARNING | `.viberigor/changes/prod-foundation/tasks.md:15,27,58`（及 `design.md:42`） | 任务 Files 未覆盖实际改动的 `api-error.ts`/`api-error.test.ts`/`login/page.tsx`/`register/page.tsx`，设计影响面未列新增文件，范围追踪与 `git diff` 不一致。 | 第 1 轮 #4 | `a130fde`：`tasks.md` 1.3 Files 与 `design.md` Impact Analysis 补入 4 个文件及 `api-error` 纯函数说明 |
| 5 | WARNING | `.viberigor/changes/prod-foundation/tasks.md:62-66` | 任务 4.2 未勾选，正式规格未同步（无 `production-deployment`、`user-auth` 缺限流与前端提示、`api-access-control` 旧表述），`verification.md` 缺规格一致性记录，AC10 未闭环。 | 第 1 轮 #5 | 阶段 6 关闭：新增 `.viberigor/specs/production-deployment/spec.md`，同步 `user-auth` 与 `api-access-control`，本文件补「规格一致性」；阶段 7 勾选 4.2（见「交付」） |
| 6 | WARNING | `.viberigor/changes/prod-foundation/verification.md:1-20` | 无真实浏览器 QA 记录，AC7（CSP 无违规/无新增 console error）、AC10（登录→工作区→信息库→简历编辑/导出回归）及 429 内联提示保留输入未闭环。 | 第 1 轮 #6 | 已补做隔离真实浏览器 QA：P1–P12 全部通过（见「QA」），覆盖 CSP 安全头、会话门、注册、刷新、信息库/导出、源码保存导出、简历列表、改密、登录 429、锁定到期、登出与注册 429 |
| 7 | SUGGESTION | `backend/tests/test_security_headers.py:63-71` | 测试名声称覆盖 404 但实际请求 `/api/health` 断言 200，未真正断言 404/500 响应带安全头。 | 第 1 轮 #7 | `a130fde`：改为已认证会话请求未知路径断言 404 + 安全头，并补未捕获异常 500 用例 |
| 8 | SUGGESTION | `backend/app/services/rate_limit.py:113-117`、`backend/app/config.py:78-82` | `SlidingWindowLimiter.acquire` 在 `limit <= 0` 时 `events[0]` 抛 `IndexError` 致注册 500；配置项无非正数校验与测试。 | 第 1 轮 #8 | `a130fde`：`Settings` 5 个限流字段加 `Field(..., gt=0)`；`acquire` 防御性钳制非正 limit 为 1；补 `test_sliding_window_non_positive_limit_does_not_crash` 与 `Settings(_env_file=None, FLUXCV_LOGIN_MAX_FAILURES=0)` / 注册配置 0 的 `ValidationError` 测试 |
| 9 | SUGGESTION | `backend/tests/test_rate_limit.py:73-99` | 未断言过期键被清理，不满足任务 2.1“覆盖过期键清理”；建议补 `_events`/`_state` 不再保留旧键的断言并覆盖 `LoginLockoutLimiter`。 | 第 1 轮 #9 | `a130fde`：新增 `test_sliding_window_purges_expired_keys`、`test_login_limiter_purges_expired_keys_when_other_keys_record` |
| 10 | SUGGESTION | `design.md:67-68` | 设计写 `check(key)`/`record(key)` 与 `login:login:{ip}:{username_lower}` 键，实现为 `acquire(key, limit, window_seconds)`、`LoginLockoutLimiter` 与无前缀元组键，文档与实现漂移。 | 第 1 轮 #10 | `a130fde`：`design.md` Decision 3、`tasks.md` 2.1/2.2/2.3 Steps 与实现同步（含元组键、`max_entries`、`prune_interval_seconds` 与非正 limit 防御） |
| 11 | SUGGESTION | `.github/workflows/ci.yml:23,25,50,52,78` | Actions 使用浮动主版本标签 `@v4`/`@v5`，存在上游标签被改写风险，建议固定 commit SHA（附版本注释）。 | 第 1 轮 #11 | `a130fde`：固定 `actions/checkout@11d5960a326750d5838078e36cf38b85af677262`（v4）、`actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065`（v5）、`actions/setup-node@49933ea5288caeca8642d1e84afbd3f7d6820020`（v4），SHA 已通过 GitHub API 核实；静态断言校验无 `@v4/@v5` |
| 12 | SUGGESTION | `.github/workflows/ci.yml:94-97` | push 新分支 `before` 全零时统一回退 `HEAD~1..HEAD`，仓库首个提交/单提交历史推送时 `HEAD~1` 不存在导致误报失败。 | 第 1 轮 #12 | `a130fde`：先 `git rev-parse --verify HEAD~1`，不可达时只检查 `HEAD` |
| 13 | SUGGESTION | `tools/restore-data.sh:82` | 解包仅检查绝对路径与 `..`，未拒绝符号链接/硬链接等特殊条目，未加 `--no-same-owner --no-same-permissions`；校验和缺失/可伪造时符号链接可写穿目标目录。 | 第 1 轮 #13 | `a130fde`：`tar -tzf` 校验只允许 `d`/`-` 条目（拒绝链接与特殊文件），解包加 `--no-same-owner --no-same-permissions`；恶意符号链接归档演练 `SYMLINK_REFUSED_OK`/`NO_TARGET_CREATED_OK` |
| 14 | SUGGESTION | `tools/backup-data.sh:70-72` | 先 `mv` 归档并 `trap -` 再写 `.sha256`，校验和写入失败会留下无校验和归档，配对不原子。 | 第 1 轮 #14 | `a130fde`：校验和先写临时文件，成对落盘；校验和移动失败时删除归档与临时校验和，不留半对 |
| 15 | SUGGESTION | `backend/app/middleware/security_headers.py:41-48` | `_is_https` 无条件信任任意请求自带的 `X-Forwarded-Proto: https` 决定是否输出 HSTS，未限定可信代理，建议用安全专项复核。 | 第 1 轮 #15 | 保留设计 Decision 6 的信任模型并记录理由：`docker-compose.yml` 中 backend 仅 `expose` 8000、不映射宿主端口，只有 Compose 内网的 Caddy 能到达后端；Caddy 代理时设置/覆盖 `X-Forwarded-Proto`、Uvicorn 仅以 `--proxy-headers --forwarded-allow-ips=*` 从内网代理还原客户端信息；同时支持直连 `scope["scheme"] == "https"`。最坏情况只是内网请求多带 HSTS 头，无凭据或数据泄露风险，接受为低风险 |
| 16 | SUGGESTION | `deploy/caddy/Caddyfile:17-22` | `@backend path /api/* /uploads/* ...` 不匹配精确路径 `/api` 与 `/uploads`，会落入静态 `try_files` 返回 `index.html` 200 而非后端 401/404；建议 matcher 补 `/api /uploads`，并保留实际环境 `caddy validate` 复核项。 | 第 1 轮 #16 | `a130fde`：`@backend path /api /api/* /uploads /uploads/* /health /docs /docs/* /redoc /openapi.json`；`check-static-deploy.py` 静态断言通过；实际 `caddy validate` 仍列未验证项 |

## 规格一致性

检查时间：2026-12-28　轮次：第 1 轮
改动范围：`7b3d56e..a130fde`，共 188 个文件
检查方式：逐条对照代码、测试、脚本、部署文件与文档（只读；对照需求 delta、`design.md`、`tasks.md` 后按实现位置核对，未运行测试）

### 对照汇总

| 承诺来源 | 行数 | 符合 | 有问题 | 不适用 | 未核实 |
|---|---|---|---|---|---|
| 任务 | 11 | 10 | 0 | 0 | 1 |
| 需求（新增、修改） | 11 | 11 | 0 | 0 | 0 |
| 需求（删除） | 0 | — | — | 无删除操作 | — |
| 需求（改名） | 0 | — | — | 无改名操作 | — |
| 场景 | 34 | 33 | 0 | 0 | 1 |
| 设计决定 | 9 | 9 | 0 | 0 | 0 |
| 规格外行为 | — | — | 0 | — | — |

- 任务 11 项：1.1–4.1 共 10 项符合；4.2（阶段 6 同步正式规格与阶段 7 归档）在本次检查时属后续阶段，未核实（阶段 6/7 完成后关闭）。
- 需求 11 条：`production-deployment` 新增 7 条（仓库运行产物隔离、依赖安全审计门禁、单机同源 HTTPS 容器部署、生产健康检查、安全响应头、数据备份与恢复、持续集成门禁）；`user-auth` 新增 2 条（登录失败限流与临时锁定、注册频率限制）并修改 1 条（前端登录、注册页与会话门）；`api-access-control` 修改 1 条（前端后端地址统一）。逐条有对应实现与测试/脚本/配置。
- 场景 34 个：`production-deployment` 16 个（33 个符合；「一次构建启动全部服务」需真实 `docker compose up` 与 Caddy/ACME，本机无 Docker/Caddy，未核实）；`user-auth` 14 个；`api-access-control` 4 个。修改过的两条需求的原有场景全部保留，新增场景对应新测试/前端实现。
- 设计决定 9 项（Decision 1–9）均有对应实现；与初稿的偏差（500 响应头补全、限流键与清理上限、CI 固定 SHA 与 `HEAD~1` 兜底、恢复脚本拒绝链接条目、校验和成对落盘、Caddy 精确路径）已在 `a130fde` 同步到代码、测试与 `design.md`/`tasks.md`。
- 规格外行为：未发现未在需求/设计约定内的新增对外行为；新增的 404/500 安全头测试、配置非正数校验、限流器条目上限为规格与审查修复的测试加固。

### CRITICAL

无

### WARNING

无（第 1 轮 6 条 WARNING 已全部在 `a130fde` 修复或在阶段 5/6 关闭，见「审查」表）

### SUGGESTION

无（第 1 轮 10 条 SUGGESTION 已全部处理或按记录理由保留，见「审查」表；#15 保留理由已记录）

### 未核实

- 任务 4.2「阶段 6 同步正式规格与阶段 7 归档」：检查时为待执行步骤，缺少正式规格同步、`knowledge.md` 与归档证据；在阶段 6/7 完成并提交后关闭。
- `production-deployment` 场景「一次构建启动全部服务」及真实 Caddy HTTPS/ACME 行为：本机无 Docker 与 Caddy CLI，无法执行 `docker compose up -d --build`、`caddy validate` 与证书签发；已有静态 YAML/Caddyfile 断言、Dockerfile 等价命令本机 uvicorn 生产启动冒烟与同源本地代理 QA 作为替代证据，需在具备 Docker + 域名/DNS 或本地可信 CA 的环境按 README 步骤复核。
- 持续集成门禁的远程运行：`.github/workflows/ci.yml` 结构、固定 SHA 与本地等价命令均已验证，但未推送（需用户当次明确同意），远程 GitHub Actions 首次运行结果未核实。

### 结论

已检查的部分没有 CRITICAL；未核实项：任务 4.2（阶段 6/7 待执行）、真实 Docker/Caddy 构建启动与 ACME 证书（本机无 Docker/Caddy）、远程 GitHub Actions 运行（未推送）。WARNING 0 条、SUGGESTION 0 条（第 1 轮共 6 WARNING + 10 SUGGESTION 均已处理或记录理由）。本检查未运行测试，验收证据见本文件后续各节。

## 回归验证

以下命令均在最终代码提交 `a130fde` 上执行（后续仅改设计文档与验证记录，不改代码）；前端构建产物 `frontend/dist` 被忽略，不提交。

| 检查 | 命令或方法 | 结果 | 备注 |
|---|---|---|---|
| 后端全量测试（审查修复后） | `cd backend && ./venv/Scripts/python -m pytest -q tests` | 通过：`1549 passed, 1 skipped in 420.88s` | 跳过项为基线 Windows 平台 POSIX 权限位用例；日志 `C:\Users\ThinkPad\AppData\Local\Temp\opencode\pytest-full-after-fix.log`；较基线 1518 passed 新增 31 项限流/安全头/边界测试 |
| 后端依赖审计 | `cd backend && ./venv/Scripts/python -m pip_audit -r requirements.txt` | 通过：`No known vulnerabilities found` | 无忽略项 |
| 前端锁定安装可重现 | `cd frontend && npm ci --no-audit --no-fund`；`git diff --exit-code -- package-lock.json` | 通过：`NPM_CI_OK_LOCK_UNCHANGED` | 删除 `node_modules` 后按锁文件安装成功，锁文件无变更 |
| 前端类型检查 | `cd frontend && npx tsc --noEmit` | 通过：退出码 0 | `npm ci` 后复跑 |
| 前端 Lint | `cd frontend && npm run lint` | 通过：0 error 0 warning | ESLint 9 扁平配置，关闭 3 条 React Compiler 新规则并注释说明 |
| 前端构建 | `cd frontend && npm run build` | 通过：Next.js 16.5.3 静态导出 6 个路由（`/`、`/_not-found`、`/login`、`/register`、`/resumes`、`/workspace`） | `npm ci` 后复跑 |
| 前端依赖审计 | `cd frontend && npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org` | 通过：`found 0 vulnerabilities` | 本机默认 npm 镜像不支持 audit，已显式指定官方 registry；CI 同样指定 |
| 前端纯函数测试 | `node --experimental-strip-types frontend/src/lib/api-base.test.ts`；`api-error.test.ts` | 通过：5 + 3 tests passed | 未设置变量 → `http://localhost:8000`；显式空串 → `""`；旧变量不读取；429 等待秒数格式化 |
| 构建产物 API 基地址 | 分别以未设置与 `.env.production.local` 显式 `NEXT_PUBLIC_API_URL=` 构建并检索 `dist/_next/static/chunks/*.js` | 通过 | 默认构建保留 `http://localhost:8000`；显式空值构建产物中 `resolveApiBase` 生成空基地址（残留的 `http://localhost:8000` 仅为配置弹窗的 vLLM 建议基地址 `http://localhost:8000/v1`，不是 API 基地址）；同源 QA 时用显式空值构建 |
| 部署静态断言 | `backend\venv\Scripts\python.exe C:\Users\ThinkPad\AppData\Local\Temp\opencode\check-static-deploy.py` | 通过：`DEPLOY_STATIC_CHECKS_OK` | 断言 Caddyfile CSP/安全头/`@backend path` 含精确 `/api` `/uploads` 与 `try_files`、CI 三个固定 SHA 且无浮动 `@v4/@v5` 与 3 jobs、compose backend 无 `ports` 仅 `expose` 8000、Dockerfile `CMD [` 含 `--workers 1` 无 `reload`；YAML 可解析 `CI_YAML_OK` |
| 生产启动/安全头/限流冒烟 | `backend\venv\Scripts\python.exe C:\Users\ThinkPad\AppData\Local\Temp\opencode\verify-prod-uvicorn.py` | 通过：`smoke test passed` | 以 Dockerfile 同参数启动真实单 worker uvicorn（无 reload）：`/health` 200、`/api/health` 200、受保护 401 均带全部安全头；`X-Forwarded-Proto: https` 带 HSTS；`X-Forwarded-For` 下 2×401 后 429 且不同 IP 隔离；服务输出无 reload |
| 备份恢复演练（含后端读取） | `backend\venv\Scripts\python.exe C:\Users\ThinkPad\AppData\Local\Temp\opencode\restore-read-verify.py`（Git Bash 运行 `tools/backup-data.sh`/`tools/restore-data.sh`） | 通过：归档不含 `.env`/`.tmp`、`sha256sum -c` OK、`RESTORE_MATCH_OK 8 files`、`NONEMPTY_REFUSED_OK`、`RESTORE_BACKEND_OK`（登录演示账号并读取恢复目录档案） | 另验证篡改 `.sha256` 校验失败退出；恶意符号链接归档被拒绝：`SYMLINK_REFUSED_OK`、`NO_TARGET_CREATED_OK` |
| 提交信息检查 | `D:\Git\bin\sh.exe tools/check-commit-msg.sh --range 7b3d56e..HEAD` | 通过：退出码 0 | 提交历史 8 个提交均符合格式；`git diff --check` 无空白错误 |
| 文档过期表述检索 | 检索 README/架构/规则中“实际部署方式待确认”“无登录”“仅管理令牌”“1518”（作为当前数量）“项目没有 CI”“frontend/dist 入库” | 通过 | 已更新为当前部署、鉴权、测试数量（阶段 7 更新为 1549）与 CI；历史变更记录与规格说明中的历史数值不属于过期表述 |

## QA

- 执行日期：2026-12-28；代码 HEAD：`a130fde`（`a130fde` 之后未改业务代码）。
- 环境：Windows 11；临时 `DATA_DIR` 与临时 `FLUXCV_ENV_FILE` 启动真实单 worker `uvicorn app.main:app --host 127.0.0.1 --port 8770 --proxy-headers --forwarded-allow-ips=*`（无 reload）；`frontend/dist` 以显式 `NEXT_PUBLIC_API_URL=` 构建静态导出，通过本地同源代理（4174，模拟 Caddy 的静态 `try_files`、`/api` `/uploads` `/health` `/docs` `/redoc` `/openapi.json` 反代与统一安全头/CSP）访问；真实 Chromium 1260（Playwright）。
- 脚本与报告：`C:\Users\ThinkPad\AppData\Local\Temp\opencode\qa-prod.py` → `C:\Users\ThinkPad\AppData\Local\Temp\opencode\qa-prod-report.json`（临时目录 `C:\Users\ThinkPad\AppData\Local\Temp\fluxcv-qa-jr_gcpqj`）；结果 12/12 通过，`failed: []`。
- 已知环境与基线现象（不计为本次失败）：
  - Windows 下 Next.js 16.5.3 静态导出已知 bug（vercel/next.js#85374/#92339/#92399 系列）：`__next.<segment>.__PAGE__.txt` 被写成嵌套目录，导致客户端路由 prefetch 请求 404；Linux Docker 构建路径分隔符为 `/`，会生成扁平文件。各路径的 `prefetch_404` 单独记录。
  - 首页无本地会话时 `useModelConfig` 调用 `GET /api/config` 返回 401 并打印 `Failed to load model config`；该行为在基线提交 `7b3d56e` 已存在（既有页面探测模型配置逻辑），与本次变更无关，记入「未覆盖的范围」作为范围外既有现象，本次不改代码。
- 每条记录：

| 编号 | 路径 | 来源 | 实际观察 | 控制台与网络 | 结论 |
|---|---|---|---|---|---|
| P1 | 打开首页 `/` | AC7，production-deployment / Static frontend blocks unsafe browser features；回归：首页 | 标题含 fluxCV=True，正文长度 2950；文档响应头 CSP/nosniff/X-Frame-Options/Referrer-Policy/Permissions-Policy 逐项一致=True | prefetch_404=4（Windows 导出 bug）；允许的既有 4xx：`GET /api/config 401`（无会话首页既有探测）；无意外 HTTP/console/pageerror/failed/external 请求；CSP 违规=[] | 通过 |
| P2 | 未登录访问 `/workspace` 与 `/resumes` | AC10，user-auth / Session gate redirects to login；回归：登录会话门 | `/workspace` → `/login?next=%2Fworkspace`；`/resumes` → `/login?next=%2Fresumes` | prefetch_404=0；无意外请求/console/pageerror/CSP 违规 | 通过 |
| P3 | 注册页填写新用户名/密码并提交 | AC10，user-auth / Register also signs in；api-access-control 同源请求 | 落地 `/workspace?resume_id=e1124656-...`；本地会话已写入=True；工作台元素存在=True | prefetch_404=2（Windows 导出 bug）；无意外请求/console/pageerror/CSP 违规 | 通过 |
| P4 | 刷新工作台页面 | 回归：登录会话（刷新保持登录） | URL 保持 `/workspace?resume_id=e1124656-...`；对话框数量=0 | prefetch_404=1（Windows 导出 bug）；无意外请求/console/pageerror/CSP 违规 | 通过 |
| P5 | 通过 `?tab=profile` 与 `?tab=export` 打开功能面板模态框 | AC10，回归：信息库与导出面板 | profile 面板文本长度=114；export 面板含导出按钮=True | prefetch_404=2（Windows 导出 bug）；无意外请求/console/pageerror/CSP 违规 | 通过 |
| P6 | 工作台源码模式追加内容 → 保存 → 导出 `.md` | AC10，回归：简历编辑/保存/导出 | 保存 `PUT /source` 状态=200；出现已保存提示=True；下载文件名=`2026-12-28 #1.md` | prefetch_404=1（Windows 导出 bug）；无意外请求/console/pageerror/CSP 违规 | 通过 |
| P7 | `/resumes` 列表 → 新建简历 → 进入工作台 | AC10，回归：简历列表页 | 列表含草稿=True；新工作台 URL `/workspace?resume_id=167225a8-...` | prefetch_404=2（Windows 导出 bug）；无意外请求/console/pageerror/CSP 违规 | 通过 |
| P8 | 修改密码：错误原密码 → 正确原密码改为新密码 | 回归：修改密码后会话失效并重新登录 | 错误提示=原密码不正确；修改后 URL `/login` | prefetch_404=0；允许的 4xx：`POST /api/auth/change-password 400`（预期错误旧密码）；无意外请求/console/pageerror/CSP 违规 | 通过 |
| P9 | 登录页错误密码 2 次 → 第 3 次提交正确密码 | AC6，user-auth / Login lockout returns 429；api-access-control / Rate limit response carries security headers；回归：登录限流前端提示 | 第 1 次提示=用户名或密码不正确；第 3 次状态=429、`Retry-After=2`、`code=RATE_LIMITED`、`details={"retry_after": 2}`；提示=尝试过于频繁，请稍后再试（约 2 秒后可重试）；输入保留 first=True/third=True；无管理令牌对话框=True | prefetch_404=1（Windows 导出 bug）；允许的 4xx：2×401 + 1×429（预期）；无意外请求/console/pageerror/CSP 违规；429 响应带 CSP/nosniff=True | 通过 |
| P10 | 锁定到期后用新密码登录 | 回归：登录限流成功重置与正常登录 | 落地 `/workspace?resume_id=167225a8-...` | prefetch_404=1（Windows 导出 bug）；无意外请求/console/pageerror/CSP 违规 | 通过 |
| P11 | 工作台点击登出 → 再访问受保护页 | 回归：登出后会话失效 | 登出后本地存储登录键=[]；再访问 `/workspace` → `/login?next=%2Fworkspace` | prefetch_404=0；无意外请求/console/pageerror/CSP 违规 | 通过 |
| P12 | 同 IP 注册尝试达到上限后，在注册页提交合法新账号 | AC4，user-auth / 同一 IP 超限注册返回 429；user-auth / 登录页限流提示保留输入（注册页同样要求） | 前 9 次重复注册均 409；注册页请求状态=429、`Retry-After=579`、`code=RATE_LIMITED`；提示=尝试过于频繁，请稍后再试（约 579 秒后可重试）；输入保留=True；无对话框=True | prefetch_404=1（Windows 导出 bug）；允许的 4xx：`POST /api/auth/register 429`（预期）；无意外请求/console/pageerror/CSP 违规 | 通过 |

## 验收条件

| 编号 | 验收条件 | 证据 | 结论 |
|---|---|---|---|
| AC1 | 仓库卫生：`git ls-files` 不含运行数据/日志/`.env`/`frontend/dist`；`.gitignore` 阻止再次跟踪；`backend/data/` 只保留演示数据；完成后 `git status --short` 干净 | `git ls-files frontend/dist` 为空；`git check-ignore -v` 对 accounts/resumes/point_library/uploads/随机 user JSON/`frontend/dist`/日志/llm_usage/deploy `.env` 全部命中；`git ls-files backend/data` 仅演示数据且内容未改；阶段 7 最终提交后工作区干净（见「交付」） | 通过 |
| AC2 | 依赖安全：`npm audit --omit=dev --audit-level=high` 退出码 0；`pip-audit -r requirements.txt` 无已知 high/critical；锁文件可重现安装 | `npm audit` found 0 vulnerabilities；`pip-audit` No known vulnerabilities found（无忽略项）；`npm ci` 后 `NPM_CI_OK_LOCK_UNCHANGED` | 通过 |
| AC3 | 后端全套测试通过；前端 `tsc`/`lint`（0 错 0 警告）/`build` 退出码 0，现有页面均可静态导出 | 后端 `1549 passed, 1 skipped`（基线 1518 + 新增 31）；前端 `npx tsc --noEmit` 0、`npm run lint` 0 error 0 warning、`npm run build` 6 路由静态导出 | 通过 |
| AC4 | 登录/注册限流：低阈值证明达到阈值后 429 `RATE_LIMITED` + 正数 `Retry-After`；锁定期正确密码 429；其他 IP/用户名不受影响；成功登录重置；注册按 IP 限流 429；响应/日志不泄露存在性或密码；前端 429 内联提示保留输入 | `tests/test_rate_limit.py`、`tests/test_auth_rate_limit.py`、`tests/test_auth_api.py`（全量通过，含 IPv6 键隔离、空白用户名、正确密码锁定、成功重置、不泄露凭据）；QA P9（登录 2×401→正确密码 429 保留输入/无令牌框/带安全头）、P10（到期登录成功）、P12（注册 429 保留输入）；后端全量 1549 passed | 通过 |
| AC5 | 同源地址：显式空 `NEXT_PUBLIC_API_URL` 时浏览器请求同源相对路径；未设置默认 `http://localhost:8000`；旧变量不生效；导出下载、Logo 上传与管理配置请求经同源反代可用 | `api-base.test.ts` 5 tests + `api-error.test.ts` 3 tests；显式空值构建产物基地址为空、默认构建保留默认地址；QA 在同源代理（显式空值构建）下完成注册、登录、业务、导出 `.md`、Logo/信息库页面等请求，无跨主机请求；后端 `test_logo_upload.py`、`test_llm_config_routes.py` 通过 | 通过 |
| AC6 | 部署可启动：有域名/DNS 环境按 README `docker compose up -d --build` 服务健康，HTTPS 页面/HTTP 跳转/健康检查/同源业务可用，后端无 reload 且单 worker；无法公网 ACME 时允许本地 CA | 本机无 Docker/Caddy/ACME：已完成等价验证——YAML/Caddyfile 静态断言 `DEPLOY_STATIC_CHECKS_OK`、Caddyfile 代理路径与精确 `/api` `/uploads`、CSP 与后端一致、compose 仅 expose、Dockerfile 单 worker 无 reload；本地同参数 uvicorn 冒烟 `smoke test passed`（无 reload、健康 200、安全头/HSTS/限流）；同源代理 QA 12/12；**未执行**真实 `docker compose up -d --build`、`caddy validate`、证书签发与 HTTP→HTTPS 跳转 | 部分验证（真实 Docker/Caddy 未验证，需具备环境复核） |
| AC7 | 安全响应头：`/`、`/api/health`、401 均含 CSP/nosniff/点击劫持/Referrer-Policy/Permissions-Policy；HTTPS 响应含 HSTS；Playwright 核心页面无 CSP 违规、无新增 console error/pageerror | 生产冒烟 `/health`、`/api/health`、401 全部安全头；`X-Forwarded-Proto: https` 出 HSTS；pytest `test_security_headers.py` 覆盖 401/503/422/404/500/CORS/不重复；QA P1 文档安全头、P9 429 安全头、P1–P12 CSP 违规与意外 console/pageerror 均为空（首页既有 `/api/config` 401 与 Windows prefetch 404 已备注） | 通过（真实 Caddy HTTPS 站点头待 AC6 环境复核） |
| AC8 | 备份恢复：测试数据目录生成带时间戳与校验和归档，不含 `.env`/密钥；恢复到全新目录后哈希一致，后端可启动读取演示用户数据 | `restore-read-verify.py`：归档排除 `.env`/`.tmp`、`sha256sum -c` OK、8 文件哈希一致、非空目标拒绝、后端登录演示账号并读取恢复档案；篡改校验和与恶意符号链接归档均拒绝 | 通过 |
| AC9 | CI 门禁：工作流含后端 pytest/前端 tsc+lint+build/前后端依赖审计/提交信息检查；本地等价命令全通过；推送经同意后首次远程运行成功（未同意时写明未验证项） | `.github/workflows/ci.yml` 三个 job、权限 `contents: read`、Action 固定 SHA、`CI_YAML_OK`；本地等价命令：后端 1549 passed、pip-audit 0、前端 tsc/lint/build 通过、npm audit 0、commit-msg 范围退出码 0；**未推送**（需用户当次明确同意），远程首次运行未验证 | 本地部分通过；远程未验证 |
| AC10 | 文档与回归：README 不再写“实际部署方式待确认”，写明单机容器部署/HTTPS/env/单 worker/备份恢复/开发命令；架构与规格与当前鉴权、测试数量及部署方式一致；Playwright 核心路径（登录→工作区→信息库→简历编辑/导出）回归通过；构建产物不含服务端密钥 | README/API/env/架构/规则已更新并经检索；正式规格阶段 6 同步；QA P2–P8 覆盖会话门、注册、刷新、信息库、导出面板、源码保存导出、简历列表、改密；P9–P11 覆盖限流/登出；`frontend/dist` 未发现任何服务端密钥值（仅既有 503 提示文案中的变量名 `FLUXCV_JWT_SECRET` 等，非密钥值） | 通过 |

## 未覆盖的范围

- 真实 Docker/Caddy 构建与运行：`docker compose up -d --build`、`caddy validate`、HTTPS/HTTP→HTTPS 跳转、公网 ACME 或本地可信 CA 证书签发与真实 Caddy 静态页头未在本机执行（本机无 Docker、无 Caddy 可执行文件）；按 README 在具备 Docker + 域名/DNS 的环境验证。
- 远程 CI：未推送、未开 PR，GitHub Actions 首次远程运行未验证（推送/PR 需用户当次明确同意）。
- 真实 HTTPS 下的 `Strict-Transport-Security` 行为仅通过后端 `X-Forwarded-Proto` 与本地代理头验证；真实浏览器对 HSTS 的缓存行为未测。
- 浏览器覆盖：仅 Chromium 1260 走查，不含 Firefox/Safari/Edge、移动设备与真实窄屏 QA、无障碍（键盘/读屏/对比度）专项；未在真实公网域名下走查。
- 管理面浏览器流程：账号设置区的管理令牌配置页、连接测试与 Logo 上传的同源浏览器实测未纳入本次 P1–P12（Logo 上传/配置接口由后端测试覆盖，API 基地址由构建产物与 P3/P6 等同源请求覆盖）；导出 PDF 打印未纳入本次回归。
- 限流边界：未做并发压测/多进程共享限流（单 worker 设计约束）；限流状态重启清空是预期行为，未测进程重启后计数保留。
- 备份安全：归档未加密（依赖宿主磁盘与目录权限），未验证真实数据卷备份/恢复耗时与容量；校验和只防损坏不防篡改已有记录。
- 依赖与平台：容器基础镜像（`python:3.12-slim`、`node:22`、`caddy:2.10-alpine`）实际拉取与构建未验证；Windows 下 Next 16.5.3 静态导出 prefetch 路径已知 bug 未在 Linux 容器内复测（生产镜像构建于 Linux）。
- 范围外既有现象：首页无本地会话时 `useModelConfig` 探测 `GET /api/config` 返回 401 并在控制台打印 `Failed to load model config`（基线 `7b3d56e` 已存在）；`plain-text-to-source.test.ts` 引用已清理的历史运行数据导致该非 CI 脚本历史失败（不在 npm scripts/CI 中）；本次均不改动。
- 未执行用户当次未同意的操作：推送、创建 PR、合并、发布、部署到公网。

## 规格同步报告

### 一、门禁前要用户处理的

无。三个能力均无阻塞：`production-deployment` 为新建且 Purpose 取自规格变更原文，无退役能力，无 `TBD` 项；`user-auth` 与 `api-access-control` 合并时修改块内原有场景全部保留，无缺失或只差大小写/标点的需求名冲突。本变更与 `verification.md` 记录的实际交付一致，无需回退修改规格变更。

### 二、本次同步的明细

- `production-deployment` → `.viberigor/specs/production-deployment/spec.md`：**新建**（正式规格原不存在，规格变更仅含 `ADDED`）。新增需求（7 条，16 个场景）：仓库运行产物隔离、依赖安全审计门禁、单机同源 HTTPS 容器部署、生产健康检查、安全响应头、数据备份与恢复、持续集成门禁。Purpose 沿用 delta 原文“To C 小规模公网首发的生产交付基线：仓库不跟踪运行产物，前端依赖与静态构建可控，单机同源 HTTPS 部署可启动，响应带统一安全头，数据可备份恢复，CI 持续执行质量门禁。”无删除/改名。
- `user-auth` → `.viberigor/specs/user-auth/spec.md`：**合并**。新增需求：登录失败限流与临时锁定（5 个场景）、注册频率限制（2 个场景）；修改需求：前端登录、注册页与会话门（正文补 429 `RATE_LIMITED` 内联展示、429 保留用户名与密码并展示限流提示；保留原有 6 个场景，新增场景“登录页限流提示保留输入”）；无删除/改名。同步后 10 条需求、30 个场景，原有需求正文与顺序未改动。
- `api-access-control` → `.viberigor/specs/api-access-control/spec.md`：**合并**。修改需求：前端后端地址统一（正文补显式空字符串使用空基地址与同源相对路径、非空值忽略末尾 `/`，连接测试/导出下载/上传/运维面请求均经 api-client 同一地址；保留原有 2 个场景并补显式空值说明，新增场景“未设置变量保持本地默认”“显式空值使用同源相对路径”）；无新增、删除、改名。同步后 14 条需求、43 个场景，其余需求未改动。
- 自检：三份正式规格均无 `## ADDED/MODIFIED/REMOVED/RENAMED Requirements` 标题，所有需求在唯一 `## Requirements` 下；每条需求含 `SHALL`/`MUST` 与至少一个 `#### Scenario:`，每个场景含 `WHEN`/`GIVEN` 与 `THEN`；无同名需求、无空 Requirements；delta 的每条需求与场景在正式规格中逐条存在，修改过的需求原场景均保留；未点名内容与顺序不变；重新按“已同步”标准比对三份能力全部为已同步。忽略的 Purpose/跳过项：无。

## 交付

### 变更说明

为 To C 小规模公网首发建立生产交付底座（变更 A `prod-foundation`）：运行数据/日志/构建产物从 Git 索引隔离并保留演示数据白名单；Next.js 14.2.35 升级到 16.5.3（React 19.3.1、ESLint 9 扁平配置、PostCSS 修复），生产依赖审计 0 漏洞；新增按 IP+用户名失败计数的登录临时锁定与按 IP 的注册频率限制（HTTP 429 `RATE_LIMITED`、`Retry-After`、前端内联提示保留输入）；后端新增纯 ASGI 安全响应头中间件（CSP、nosniff、X-Frame-Options、Referrer-Policy、Permissions-Policy、HTTPS HSTS，500 响应也补齐），生产启动改为单 worker 无 reload；前端支持 `NEXT_PUBLIC_API_URL` 显式空值同源模式，新增后端与 Caddy 多阶段镜像、`docker-compose.yml`（仅内部 expose、数据卷、日志轮转、健康检查）与 `deploy/caddy/Caddyfile`（自动 HTTPS、精确路径反代与静态安全头）；新增带 SHA-256 校验的备份脚本与防覆盖/防链接写穿的恢复脚本；新增固定 commit SHA 的 GitHub Actions CI 门禁；同步 README、`.env.example`、`backend/API.md`、架构与项目规则、正式规格。

### PR 描述草稿

- 标题：`feat(deploy): 生产发布底座（仓库卫生、Next 16 安全升级、限流与安全头、Compose+Caddy、备份恢复、CI）`
- 摘要：本变更对应变更 A `prod-foundation`，为后续 PostgreSQL、账号治理、积分计费、Demo 与投递管理提供可上线底座；范围与验收见 `proposal.md`，设计与回退/停止条件见 `design.md`。
- 主要改动：仓库 `.gitignore`/索引卫生与演示数据白名单；Next 16/React 19/ESLint 9 升级与 `api-base`/`api-error` 纯函数；后端 `rate_limit` 服务/限流配置与 429 契约、`SecurityHeadersMiddleware` 与 500 补头；`frontend` auth 页面 429 提示；Dockerfile/Compose/Caddy/备份恢复/CI；文档、API 与正式规格同步。
- 验证：后端 `1549 passed, 1 skipped`（`pytest -q tests`）；前端 `npx tsc --noEmit`、`npm run lint`（0/0）、`npm run build`（6 静态路由）、`npm audit --omit=dev --audit-level=high`（0 漏洞）；`pip-audit` 无已知漏洞；`npm ci` 锁文件不变；生产启动/安全头/限流冒烟、备份恢复演练（含后端读取与恶意归档拒绝）、部署静态断言、真实浏览器 QA P1–P12 全部通过；提交信息检查通过。
- 未验证项：真实 `docker compose up -d --build`/`caddy validate`/ACME（本机无 Docker/Caddy，按 README 在具备环境复核）；远程 GitHub Actions 首次运行（未推送/PR）。
- 破坏性变更：`frontend/dist` 不再入库，旧部署改为 `npm run build` 或容器镜像（提案已确认）。
- 审查：第 1 轮独立审查 0 CRITICAL / 6 WARNING / 10 SUGGESTION，全部修复或记录理由于 `a130fde`（#15 保留内网 `X-Forwarded-Proto` 信任并记录理由）。

### 交付状态

| 项目 | 状态 | 说明 |
|---|---|---|
| 阶段 1–5（提案、设计、规格增量与任务、实现、回归/审查/QA） | 已完成 | 提交 `d6277b4`、`694e9ba`、`80f4ca3`、`7f5ebc4`、`c8fa68f`、`0793856`、`1fbee48`、`a130fde`、`269b175` |
| 阶段 6 正式规格同步 | 已完成 | 提交 `21643c6`；`.viberigor/specs/production-deployment/spec.md` 新建（7 需求/16 场景）；`user-auth` 合并（10 需求/30 场景）；`api-access-control` 合并（14 需求/43 场景）；自检通过，同步报告见上一节 |
| 阶段 7 归档与基线/执行记录 | 已完成（阶段 7 归档提交） | 需求目录已归档至 `.viberigor/changes/archive/2026-12-28-prod-foundation/`（`proposal.md`、`design.md`、`specs/`、`tasks.md` 4.2 已勾选、`verification.md`、`knowledge.md`、`change.yaml`）；`baseline.md` 已更新本次基线段；`workflow-state.md` 执行段 65 已补 S65-4 至 S65-7、事件历史、本次交付与结束时间 |
| 推送 | 未做 | 需用户当次明确同意 |
| 创建 PR | 未做 | 需用户当次明确同意 |
| 合并 | 未做 | 需用户当次明确同意 |
| 发布/部署到公网 | 未做 | 需用户当次明确同意及具备 Docker/域名环境 |
| 发布后验证（远程 CI、公网证书、真实 HTTPS 头、备份定时任务） | 未做 | 依赖推送/部署，且本机无 Docker/Caddy |
