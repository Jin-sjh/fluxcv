# production-deployment Specification

## Purpose

To C 小规模公网首发的生产交付基线：仓库不跟踪运行产物，前端依赖与静态构建可控，单机同源 HTTPS 部署可启动，响应带统一安全头，数据可备份恢复，CI 持续执行质量门禁。

## Requirements

### Requirement: 仓库运行产物隔离
仓库 SHALL 只跟踪源码、测试、规格与演示数据，MUST NOT 跟踪运行数据（旧的 `backend/data/accounts.json*`、`backend/data/resumes/`、`backend/data/point_library/`、`backend/data/uploads/`、`backend/data/llm_usage.jsonl`、非演示的 `backend/data/user_*.json`）、数据库备份归档与校验文件（`backups/`）、日志、`.env` 与 `frontend/dist/`。`.gitignore` SHALL 忽略这些路径，同时保留现有演示数据文件被跟踪的能力；`backend/data/` 中现有演示数据 MUST NOT 被修改或删除。

#### Scenario: 运行文件不会进入版本库
- **WHEN** 在工作区创建 `backend/data/accounts.json`、`backend/data/resumes/` 下的文件、`backups/fluxcv-db-test.dump` 与校验文件、根目录 `frontend.log` 或执行 `npm run build` 生成 `frontend/dist/`
- **THEN** `git status --short` 不显示这些文件，`git ls-files` 不包含它们

#### Scenario: 演示数据仍被跟踪
- **WHEN** 检查 `git ls-files backend/data`
- **THEN** 现有演示数据文件（如 `user_demo_showcase.json`、`user_demo_001.json` 等）仍在索引中且内容未变化

#### Scenario: 前端构建产物不再由仓库提供
- **WHEN** 在干净克隆中检查 `frontend/dist` 与 `git ls-files frontend/dist`
- **THEN** 仓库索引为空，前端通过 `npm run build` 或容器构建生成部署产物

### Requirement: 依赖安全审计门禁
前端生产依赖 SHALL 无已知 critical/high 漏洞，`npm audit --omit=dev --audit-level=high`（官方 registry）MUST 退出码为 0；后端 `requirements.txt` SHALL 通过 `pip-audit`，任何忽略项 MUST 有明确理由记录。锁文件 SHALL 与 `package.json` 一致且 `npm ci` 可重现安装。

#### Scenario: 前端生产依赖审计通过
- **WHEN** 在 `frontend/` 运行 `npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org`
- **THEN** 命令退出码为 0，输出无 critical/high 漏洞

#### Scenario: 锁文件可重现安装
- **WHEN** 删除 `node_modules` 后运行 `npm ci`
- **THEN** 安装成功且 `package-lock.json` 不发生变更

### Requirement: 单机同源 HTTPS 容器部署
系统 SHALL 提供单机 `docker-compose` 编排与 Caddy 反向代理，Caddy 终止 TLS、将 HTTP 自动跳转到 HTTPS、托管由容器构建的前端静态页并转发 `/api`、`/uploads`、健康检查与文档路径到后端；前端构建 MUST 使用显式空 `NEXT_PUBLIC_API_URL` 生成同源请求。数据库 SHALL 由 Compose 内的 PostgreSQL 服务提供（使用 `postgres:18-alpine` 或兼容的固定版本镜像、带健康检查、命名卷挂载到 `/var/lib/postgresql`、不向宿主发布端口），后端 MUST 等待其健康后启动并注入数据库连接串与演示数据 seed 开关。后端 MUST 以生产模式（无 `reload`、单 worker）启动，且不向宿主公网直接暴露后端端口；`DATA_DIR` 文件产物与 PostgreSQL 数据 SHALL 分别持久化，日志 SHALL 配置大小轮转。

#### Scenario: 一次构建启动全部服务
- **WHEN** 在具备域名/DNS 与 Docker 的环境按 README 配置 `DOMAIN`、根目录 `.env` 的 `POSTGRES_PASSWORD` 与 `deploy/config/.env` 后执行 `docker compose up -d --build`
- **THEN** PostgreSQL 健康检查通过，后端与 Caddy 服务健康，`https://<DOMAIN>/` 返回前端静态页，HTTP 请求跳转 HTTPS

#### Scenario: 同源 API 经代理可用
- **WHEN** 浏览器访问 `https://<DOMAIN>/api/health`，或页面通过相对路径调用注册、登录及业务接口
- **THEN** 请求由 Caddy 转发到单 worker 后端并返回正常响应，前端产物中的 API 基地址为空（同源相对路径）

#### Scenario: 后端不直接暴露且无开发热重载
- **WHEN** 检查编排文件与后端进程命令
- **THEN** 后端仅 `expose` 内部端口，启动命令包含 `--workers 1`，不包含 `reload`；PostgreSQL 不发布宿主端口

#### Scenario: PostgreSQL 数据持久化与装配
- **WHEN** 检查 `docker-compose.yml` 的 postgres 服务、卷与 backend 环境
- **THEN** postgres 使用命名卷挂载 `/var/lib/postgresql`，带 `pg_isready` 健康检查；backend 的 `depends_on` 等待 postgres 健康，并设置指向 `postgres:5432` 的 `FLUXCV_DATABASE_URL` 与 `FLUXCV_SEED_DEMO_DATA=true`

### Requirement: 生产健康检查
后端 SHALL 提供无需凭据的 `GET /health` 与 `GET /api/health` 健康检查，返回 HTTP 200 与包含 `status: "healthy"` 的 JSON；容器健康检查 SHALL 使用该接口判断后端就绪。

#### Scenario: 健康检查公开可用
- **WHEN** 不带凭据请求 `/health` 或 `/api/health`
- **THEN** 返回 200 且 JSON 的 `status` 为 `healthy`，不泄露密钥或内部配置

### Requirement: 安全响应头
前端静态页面与后端 API 响应 SHALL 统一包含 `Content-Security-Policy`、`X-Content-Type-Options: nosniff`、`X-Frame-Options: DENY`、`Referrer-Policy: strict-origin-when-cross-origin` 与 `Permissions-Policy`；HTTPS 响应（或后端收到 `X-Forwarded-Proto: https`）SHALL 包含 `Strict-Transport-Security`。CSP MUST 至少包含 `default-src 'self'`、`script-src 'self' 'unsafe-inline'`、`style-src 'self' 'unsafe-inline'`、`img-src 'self' data: blob: https:`、`connect-src 'self'`、`object-src 'none'`、`frame-ancestors 'none'`，且不得阻断现有核心页面功能。

#### Scenario: API 响应带安全头
- **WHEN** 请求 `/api/health`、`/health` 或一个未认证的受保护 API 得到 401
- **THEN** 响应包含全部安全头（HTTPS/转发的请求包含 HSTS），且原有状态码与 JSON 错误体不变

#### Scenario: 静态页安全头且不破坏页面
- **WHEN** 在 HTTPS 部署下请求首页，并用浏览器走查登录、工作区、信息库与简历编辑/导出
- **THEN** 静态页响应包含安全头与 HSTS，浏览器无 CSP 违规、无新增 console error 或 pageerror

### Requirement: 数据备份与恢复
系统 SHALL 保留 `tools/backup-data.sh` 与 `tools/restore-data.sh` 对 `DATA_DIR` 文件产物的备份恢复：打包带 UTC 时间戳的 `tar.gz` 与 SHA-256 校验文件，归档 MUST NOT 包含 `.env*`、临时文件或 `.git`，恢复拒绝非空目录。另提供 `tools/backup-db.sh [BACKUP_DIR]`（custom dump + SHA-256 成对原子发布、拒绝覆盖；`FLUXCV_DATABASE_URL` 非空用本地 `pg_dump`，否则在仓库根用 `docker compose exec -T postgres`）与 `tools/restore-db.sh <DUMP> <TARGET_URL>`（校验和匹配、目标 public schema 无表、单事务恢复，失败不留半恢复）。脚本输出 MUST NOT 含连接串或密码；README SHALL 给出备份恢复步骤、Compose 步骤与恢复演练结果。

#### Scenario: 备份排除环境配置并生成校验和
- **WHEN** 对包含上传文件与一个 `.env` 诱饵文件的测试 `DATA_DIR` 运行 `tools/backup-data.sh`
- **THEN** 生成 `fluxcv-data-<时间戳>.tar.gz` 与对应 `.sha256`，归档列表不包含 `.env`，校验和校验通过

#### Scenario: 恢复到全新目录
- **WHEN** 将归档用 `tools/restore-data.sh` 恢复到全新的空目录
- **THEN** 恢复目录内文件与源数据逐个哈希一致，后端可读取其中演示用户数据

#### Scenario: 拒绝覆盖非空目录
- **WHEN** 目标恢复目录已存在且非空
- **THEN** 恢复脚本返回非零退出码，不删除或覆盖该目录

#### Scenario: 数据库备份生成成对归档和校验
- **WHEN** 对含数据的测试数据库以 URL 模式运行 `tools/backup-db.sh <临时目录>`
- **THEN** 生成 `fluxcv-db-<时间戳>.dump` 与匹配的 `.sha256`，stdout 输出路径且退出码为 0，不输出连接串或密码

#### Scenario: 数据库恢复到空库并拒绝不安全输入
- **WHEN** 将有效 dump 恢复到空数据库，再分别用缺失/不匹配校验和、非空目标库与损坏 dump 重试
- **THEN** 空库恢复成功且行数/抽样数据与源库一致；其余情况均返回非零退出码且不改变目标库、不留半恢复状态

### Requirement: 持续集成门禁
仓库 SHALL 提供 GitHub Actions 工作流，在 push 与 pull request 上运行后端 pytest、前端 `tsc`/Lint/构建、前后端依赖安全审计与提交信息检查；后端测试 job MUST 提供 PostgreSQL service（固定版本镜像、健康检查、测试用户与 `_test` 数据库）并设置 `FLUXCV_TEST_DATABASE_URL` 连接该 service；工作流 MUST NOT 把构建产物提交回仓库。

#### Scenario: 工作流包含全部门禁
- **WHEN** 检查 `.github/workflows/ci.yml`
- **THEN** 存在后端测试与 `pip-audit`、前端 `tsc --noEmit`/`npm run lint`/`npm run build`/`npm audit`、提交信息 `tools/check-commit-msg.sh --range` 检查步骤

#### Scenario: 后端 job 连接 PostgreSQL service
- **WHEN** 检查 `.github/workflows/ci.yml` 的后端 job
- **THEN** 定义了带健康检查的 PostgreSQL service，job 环境变量 `FLUXCV_TEST_DATABASE_URL` 指向库名以 `_test` 结尾的该 service，且未设置生产 `FLUXCV_DATABASE_URL`

#### Scenario: 提交信息格式被远程门禁拒绝
- **WHEN** push 或 PR 中存在不符合 `<type>[(scope)][!]: <description>` 格式的提交标题
- **THEN** 提交信息检查 job 失败
