# fluxCV (千面CV)

> 千面千变，让每一份投递都精准命中招聘需求

面向求职者的 AI 简历助手。核心工作区不依赖 AI 也能使用：把经历整理成可复用的经历点库，按场景模板组装简历，手动或按职位描述（JD）选点，保存为简历快照，在工作区的简历编辑页用表单或源码修改并实时预览 A4 排版，导出 Markdown、纯文本、PDF（打印另存）或 PNG 长图；在服务端配置 LLM 后，可启用 AI 增强（完整简历导入、JD 匹配选点、缺口追问补点、AI 草稿审阅）。登录后的用户中心提供预置数据与 18 步引导的演示模式，零 AI 消耗、零积分扣费、零真实账号数据写入。

## 核心功能

- **经历点库**：用项目与经历点整理经历，支持标签归一与待归位、版本历史和回滚。
- **选点与简历结构**：实习、校招、社招三种场景模板；经历点在信息库面板的项目卡中直接勾选，配置 LLM 后可按 JD 匹配选点并查看未覆盖的要求。
- **简历快照与管理**：冻结所选项目、经历点和档案模块，记录投递与淘汰；草稿可同步点库更新，任意状态可复制为新草稿。用户中心 `/resumes` 集中展示当前账号信息（用户名、积分余额、修改密码与登出）、演示使用入口与全部简历，支持新建空白简历、重命名、标记已投递（记录公司、岗位、投递时间与渠道）、标记已淘汰、复制与删除。
- **简历编辑与预览**：工作区以简历编辑页为主体（在用户中心可打开指定简历），左侧表单/源码双视图与模块快捷插入，右侧字体、字号、行距、主题色与 A4 实时预览；教育经历按学校自动显示 985/211/双一流/QS 标签并支持手动覆盖，公司 Logo 支持内置库选择与本地图片上传；草稿可保存源码，已投递/已淘汰只读。
- **导出**：简历编辑页顶部「导出」下拉菜单针对当前打开的简历提供四种格式：Markdown（`.md`，`format=markup`）、纯文本（`.txt`，`format=text`）、PDF（浏览器打印另存，`format=markup` 渲染 A4）与 PNG 长图（纯前端生成单张 A4 宽完整长图，不新增后端接口）。
- **演示模式**：独立页面 `/demo` 使用只读预置简历与人设，通过引导面板与唯一高亮控件走完 18 步流程（简历列表 → 信息库选点 → 快照 → 导出菜单与 PNG 预设 → AI 增强四项 → 完成态）；全程不调用真实 AI、不扣积分、不读写真实账号数据，支持上一步、重新开始与退出回用户中心。
- **完整简历导入**：粘贴或上传 `.md`/`.txt`/`.pdf`/`.docx`（≤ 5 MB），原文逐字保存为草稿快照（不依赖 AI）；配置 LLM 后一次主抽取返回经历候选与六类档案字段候选（基本信息、教育、技能、荣誉、证书、自我评价），经历候选带去重标注、逐项确认后写入点库，档案建议在预览中逐子字段/逐条目勾选后由独立「应用到档案」写入档案（空写入、非空去重追加，不静默覆盖）；现有点改写建议由独立后台任务异步分析、轮询取回且不阻塞主抽取与保存；单条经历导入保留。
- **积分计费与余额**：普通账号首次使用积分时按 `FLUXCV_SIGNUP_CREDITS`（默认 100）幂等发放初始积分；5 个业务 LLM 用途成功调用按总 token 整数扣费（1 积分 = 1,000 token，`max(1, ceil(total_tokens/1000))`），失败不扣费；余额不足在调用上游前返回 402 `INSUFFICIENT_CREDITS`；演示账号免扣。工作区顶部显示余额并在调用后刷新，`/admin/accounts` 可查看余额、人工调整与积分流水。首发不含在线支付、套餐商品、兑换码或 new-api 管理接口。
- **模型配置**：在首页配置弹窗中测试连接、保存或清除服务端 LLM 配置；API 密钥只保存在服务端 `.env`，不进入浏览器。

## 技术栈

| 层级 | 技术 |
|------|------|
| 前端 | Next.js 16（App Router，静态导出）+ React 19 + TypeScript + Tailwind CSS + shadcn/ui + ESLint 9 |
| 后端 | Python 3.12 + FastAPI + Pydantic 2 + Uvicorn |
| AI | OpenAI 兼容接口，经统一 LLM 网关与用途表调用 |
| 存储 | PostgreSQL 18（`psycopg[binary,pool]` 连接池，`FLUXCV_DATABASE_URL` 必填；账号与治理事件、积分钱包与流水、档案、点库与备份、简历快照、会话、用量存数据库，启动时幂等迁移，当前版本 3）；`DATA_DIR` 仅保存 Logo 上传等文件产物与演示 seed 来源（默认 `backend/data`；生产容器挂载 `backend-data` 卷） |
| 鉴权 | 两层门：业务面用用户名/密码登录会话（JWT，`FLUXCV_JWT_SECRET`，停用或删除账号后旧会话立即失效），运维面（模型配置/连接测试/账号治理/积分运维）用管理令牌 `FLUXCV_ADMIN_TOKEN`；注册/登录按 IP 与用户名限流；响应统一带 CSP 等安全头 |
| 部署 | 单机 Docker Compose + Caddy 同源 HTTPS（自动签发证书、静态前端 + `/api` 反向代理）+ `postgres:18-alpine` 数据库服务；`frontend/dist` 由构建生成、不再入库 |

## 项目结构

```
fluxCV/
├── backend/
│   ├── app/
│   │   ├── main.py          # FastAPI 应用入口（lifespan 迁移/seed/演示账号、安全头、异常处理）
│   │   ├── routes/          # /api 路由（登录注册、档案、点库、简历结构、选点、快照、导出、补点、标签、Logo 上传、配置、运维面账号治理与积分）
│   │   ├── modules/         # 业务模块（data_entry、point_library、resume_structure、resume_selection、gap_fill、resume_snapshot、resume_export、tag_vocabulary、resume_import）
│   │   ├── services/        # LLM 网关、用途表、密钥脱敏、用量记录、模型配置、积分账本（credits.py）、账号、限流器（rate_limit.py）
│   │   ├── middleware/      # 统一安全响应头（security_headers.py）
│   │   ├── models/          # Pydantic 数据模型
│   │   ├── db/              # PostgreSQL 存储层（connection、ids、documents、migrations、migrate/seed 命令）
│   │   └── database.py      # 存储门面（组合 app/db，保留既有同步/异步方法签名）
│   ├── tests/               # 后端 pytest 测试（真实 PostgreSQL 测试库）
│   ├── data/                # 演示数据与默认文件目录（只跟踪演示 JSON）
│   ├── API.md               # 后端接口文档
│   ├── requirements.txt
│   ├── Dockerfile           # 非 root 后端镜像（单 worker）
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── app/             # 页面：/（首页）、/login、/register、/resumes（用户中心）、/demo（演示模式）、/workspace（简历编辑页）、/admin/accounts
│   │   ├── components/      # 管理令牌门禁、模型配置弹窗、shadcn/ui 组件
│   │   ├── hooks/           # useModelConfig
│   │   ├── lib/             # api-client、api-base、api-error、admin-token、session、storage 等
│   │   └── types/           # 前端类型
│   ├── eslint.config.mjs    # ESLint 9 扁平配置
│   └── .env.example
├── deploy/
│   ├── caddy/               # Caddyfile（HTTPS/反代/安全头）与多阶段前端构建 Dockerfile
│   └── config.env.example   # 生产后端配置模板（复制到 deploy/config/.env）
├── tools/
│   ├── backup-db.sh         # PostgreSQL 自定义格式 dump + SHA-256 校验（本地或 Compose 模式）
│   ├── restore-db.sh        # 校验 dump 并恢复到空目标库
│   ├── backup-data.sh       # DATA_DIR 文件产物归档 + SHA-256 校验
│   ├── restore-data.sh      # 校验并恢复到空目录
│   ├── check-commit-msg.sh  # 提交信息格式检查
│   └── git-hooks/           # 本地 commit-msg hook
├── .github/workflows/ci.yml # CI：后端测试（含 PostgreSQL service）/审计、前端检查/构建/审计、提交信息
├── docker-compose.yml       # postgres + backend + caddy 单机部署
├── docs/ideas/              # 产品方向文档
└── .viberigor/              # 工程流程、规则、正式规格与项目资料
```

## 快速开始（本地开发）

### 前端开发

```bash
cd frontend
npm ci
npm run dev
```

访问 http://localhost:3000。

### 后端开发

后端运行数据全部保存在 PostgreSQL；`FLUXCV_DATABASE_URL` 必填，缺失、空白或不可连接时启动/迁移/存储路由快速失败，错误与日志不输出连接串或密码。

```bash
cd backend

# 创建虚拟环境并安装依赖
python -m venv venv
./venv/Scripts/python -m pip install -r requirements.txt

# 配置环境变量（按需填写 FLUXCV_API_KEY、FLUXCV_JWT_SECRET、FLUXCV_ADMIN_TOKEN 等）
cp .env.example .env
# 编辑 .env：FLUXCV_DATABASE_URL 必须是可连接且可写的 PostgreSQL 连接串，例如：
# FLUXCV_DATABASE_URL=postgresql://fluxcv:replace_me@127.0.0.1:5432/fluxcv

# 启动本地 PostgreSQL（二选一：本机安装或 Docker；下面用 Docker 示例，生产勿用示例密码）
docker run -d --name fluxcv-postgres \
  -e POSTGRES_USER=fluxcv -e POSTGRES_DB=fluxcv -e POSTGRES_PASSWORD=replace_me \
  -p 5432:5432 postgres:18-alpine
# 或使用已有实例并创建数据库：createdb -U fluxcv fluxcv

# 应用迁移（幂等；服务启动时 lifespan 也会自动执行）
./venv/Scripts/python -m app.db.migrate

# 可选：把 DATA_DIR 白名单演示数据导入（幂等；默认启动不自动 seed）
./venv/Scripts/python -m app.db.seed

# 启动服务（8000 端口）
./venv/Scripts/python -m app.main
```

Git Bash 直接使用上面的命令（`export FLUXCV_DATABASE_URL=...` 设置环境变量）；Windows PowerShell 等价写法：

```powershell
cd backend
.\venv\Scripts\python -m pip install -r requirements.txt
$env:FLUXCV_DATABASE_URL = 'postgresql://postgres@127.0.0.1:5432/fluxcv'
.\venv\Scripts\python -m app.db.migrate
.\venv\Scripts\python -m app.db.seed
.\venv\Scripts\python -m app.main
```

- `python -m app.db.migrate`：在 advisory lock 下按序执行未应用的 SQL 迁移（`schema_migrations` 记录版本），成功 stdout 打印 `schema version: N` 并退出 0；失败 stderr 打印固定 `migrate failed: ...` 并退出 1（不含 URL、密码或 SQL 参数）。
- `python -m app.db.seed`：从 `settings.DATA_DIR` 读取白名单演示文件并 `ON CONFLICT DO NOTHING` 幂等导入，成功 stdout 打印 `profiles inserted=N skipped=M chat_sessions inserted=K` 并退出 0；源目录缺失或数据库错误 stderr 打印固定 `seed failed: ...` 并退出 1。白名单为 `user_demo_*.json`、`user_fullstack_001.json`、`user_foauujth.json` 与 `chat_sessions.json`；不导入 `accounts.json`、`point_library/`、`resumes/`、`llm_usage.jsonl` 或随机 `user_*.json`，旧本地运行数据不迁移到生产。
- `FLUXCV_SEED_DEMO_DATA=true` 时启动流程在迁移后自动 seed，再执行演示账号创建/同步；默认 `false`，测试中也默认关闭。
- `DATA_DIR` 不再保存账号、档案、点库、快照或用量，仅用于 Logo 上传等文件产物与 seed 来源。

后端运行在 http://localhost:8000，接口文档见 [backend/API.md](backend/API.md)。

## 生产部署（单机 Docker Compose + Caddy）

适用于 To C 小规模公网首发：一台装有 Docker Engine 与 Compose 插件的 Linux 服务器，域名 DNS 指向该主机，防火墙开放 80/443（TCP 与 UDP）。Caddy 自动申请并续期 HTTPS 证书，同源提供静态前端与后端 API；后端与 PostgreSQL 只暴露在 Compose 内网，不向宿主机发布 8000 或 5432 端口。

### 1. 准备配置

```bash
# 生产后端配置：密钥与 LLM 设置。模型配置接口会回写该文件，容器以 UID 10001 运行，
# 所以目录与文件需要对 10001 可写（原子写需要目录写权限）。
sudo mkdir -p deploy/config
sudo cp deploy/config.env.example deploy/config/.env
# 编辑 deploy/config/.env：至少填写强随机 FLUXCV_JWT_SECRET、FLUXCV_ADMIN_TOKEN 与 LLM 配置
sudo chown -R 10001:10001 deploy/config
sudo chmod 600 deploy/config/.env

# 访问域名与数据库密码放在 docker-compose.yml 同目录的 .env 中（已被 .gitignore 忽略）
printf 'DOMAIN=resume.example.com\nPOSTGRES_PASSWORD=%s\n' '<强随机密码>' > .env
```

生成随机密钥/密码可用：`python -c "import secrets; print(secrets.token_urlsafe(48))"`。`POSTGRES_PASSWORD` 未设置或为空时 Compose 直接报错拒绝启动；真实密码不要提交。`CORS_ORIGINS` 在同源部署下无需额外添加；`BACKEND_URL` 由 Compose 按 `https://${DOMAIN}` 注入；`FLUXCV_DATABASE_URL` 由 Compose 注入为 `postgresql://fluxcv:${POSTGRES_PASSWORD}@postgres:5432/fluxcv`，`FLUXCV_SEED_DEMO_DATA=true`。非 Compose 运行时应在 `deploy/config/.env` 或进程环境中设置 `FLUXCV_DATABASE_URL`（`deploy/config.env.example` 有注释占位）。

### 2. 构建并启动

```bash
docker compose up -d --build
docker compose ps
docker compose logs -f backend
```

Compose 启动 `postgres`（`postgres:18-alpine`，`POSTGRES_USER=fluxcv`、`POSTGRES_DB=fluxcv`，健康检查 `pg_isready -U fluxcv -d fluxcv`，数据存 `postgres-data` 命名卷并挂载到 `/var/lib/postgresql`）与 `backend`（`depends_on` 等待 `postgres` healthy）。backend 启动时 lifespan 依次执行幂等迁移 `ensure_schema()` → 若 `FLUXCV_SEED_DEMO_DATA=true` 则从 `DATA_DIR` seed 演示数据 → `ensure_demo_account()`；关闭时依次停止后台建议任务并关闭连接池。

`backend-data` 卷在首次创建时从镜像内的 `backend/data` 初始化，因此新卷包含 7 个演示 JSON（6 个演示档案 + `chat_sessions.json` 的 4 条会话），seed 会自动导入（幂等，重复启动不重复插入）。该卷此后只承载文件产物（`uploads/logos/` 上传图片）与演示 seed 来源，不保存数据库数据；若已有旧卷缺少演示文件，seed 会记 warning 并导入 0 条（不中断启动），可将仓库跟踪的演示 JSON 复制到 `backend-data` 卷的 `data` 目录后重跑 `python -m app.db.seed`（Compose 中为 `docker compose exec -T backend python -m app.db.seed`，工作目录 `/app`、`DATA_DIR=/app/data`）。只跟踪在仓库里的演示 JSON 随镜像提供，本地开发运行数据不会迁移到生产。Caddy 把 `/api/*`、`/uploads/*`、`/health`、`/docs`、`/redoc`、`/openapi.json` 代理到 `backend:8000`，其余请求由 `/srv/frontend` 的静态导出回退（`try_files`）处理。

检查：

```bash
curl -fsS https://resume.example.com/api/health
curl -fsS https://resume.example.com/health
curl -I https://resume.example.com/     # 应有 CSP、X-Content-Type-Options、X-Frame-Options、Referrer-Policy、Permissions-Policy、Strict-Transport-Security
```

本机没有公网域名时可先用 `DOMAIN=localhost` 启动（Caddy 使用内部 CA，`curl -k https://localhost/api/health`）。

### 3. 运行约束与运维

- **单 worker**：后端以 `uvicorn --workers 1 --proxy-headers --forwarded-allow-ips=*` 启动，无 `reload`。登录/注册限流状态仍保存在进程内存中，重启会清零；如未来横向扩展或多 worker，需要改为共享存储。
- **反向代理与来源 IP**：限流按 `X-Forwarded-For` 还原的客户端 IP 计数。只有后端端口保持内部可见时此信任才安全，不要把 8000 映射到公网。
- **健康检查**：Compose 每 30 秒请求容器内 `/api/health`；`postgres` 每 10 秒 `pg_isready`（超时 5 秒、5 次重试），`caddy` 等待 `backend` 健康后启动。日志使用 json-file 驱动，单文件 `10m`、保留 3 个（postgres 与 backend）。
- **配置热更新**：通过模型配置接口保存/清除 API Key 会原子写入 `deploy/config/.env`（挂载为 `/app/config/.env`），后续调用生效无需重启。
- **数据库连接**：`FLUXCV_DATABASE_URL` 缺失/不可连时启动与存储路由快速失败；错误与日志不输出连接串或密码。迁移在启动 lifespan 以 advisory lock 串行执行，多实例同时启动也幂等。

### 4. 备份与恢复

生产数据分两部分，分别备份：

- **PostgreSQL 数据库**（账号与治理事件、积分钱包与流水、档案、点库与点库备份、简历快照、会话、LLM 用量）：用 `tools/backup-db.sh` 与 `tools/restore-db.sh`。
- **`DATA_DIR` 文件产物**（`uploads/logos/` 上传图片与演示 seed JSON 来源；Compose 即 `backend-data` 卷）：用 `tools/backup-data.sh` 与 `tools/restore-data.sh`。文件备份仅覆盖 `DATA_DIR`，不包含 PostgreSQL 数据库数据；数据库数据不能依赖该脚本。

备份归档未加密，含账号哈希与用户数据，请限制 `backups/` 目录访问权限（依赖宿主盘加密与目录权限）。

#### PostgreSQL 数据库备份与恢复脚本

`tools/backup-db.sh [BACKUP_DIR]`（默认 `<repo>/backups`）：

- `FLUXCV_DATABASE_URL` 非空：本地 `pg_dump`（`${PG_DUMP:-pg_dump}`，需与服务端版本兼容）导出 custom 格式（`--no-owner --no-privileges`）。
- `FLUXCV_DATABASE_URL` 为空：在仓库根自动走 `docker compose exec -T postgres` 容器内 `pg_dump`（Compose 部署用这种，宿主机无需 `pg_dump`，也不暴露 5432）。
- 生成成对原子发布的 `fluxcv-db-<UTC时间戳>.dump` 与 `.dump.sha256`（`<hex>  <文件名>`，兼容 `sha256sum -c`），拒绝覆盖已有同名归档或校验文件；成功 stdout 打印 `archive:` 与 `checksum:` 路径。
- 失败（缺 `pg_dump`/`docker`、`pg_dump` 失败、sha256 工具缺失等）stderr 固定 `backup-db: ...` 并退出 1，清理临时文件且不留下半成品；输出不含连接串或密码；多于 1 个参数退出 2。sha256 工具可为 `sha256sum`/`shasum -a 256`/`openssl dgst -sha256` 任一。

`tools/restore-db.sh <DUMP> <TARGET_URL>`（仅本地 URL 模式，不默认覆盖任何库）：

- 先要求 `<DUMP>` 与 `<DUMP>.sha256` 同时存在且校验匹配（缺失/篡改在连接数据库前拒绝），再要求 `${PSQL:-psql}` 与 `${PG_RESTORE:-pg_restore}` 在 PATH。
- 目标库的 public schema 表数必须严格为 0（非空报 `target database is not empty`）；随后执行 `pg_restore --no-owner --no-privileges --exit-on-error --single-transaction -d <TARGET_URL> <DUMP>`。
- 失败 stderr 固定 `restore-db: ...` 并退出 1（不含 URL/密码），失败恢复由单事务回滚、目标库不变；成功 stdout 仅打印 `restored <DUMP 文件名>`；参数不为 2 个退出 2。

本地/直连示例（Git Bash；PostgreSQL 18 客户端工具需在 PATH，或设置 `PG_DUMP`/`PG_RESTORE`/`PSQL` 指向实际工具）：

```bash
# 备份源库（设置 FLUXCV_DATABASE_URL 指向源库）
export FLUXCV_DATABASE_URL=postgresql://postgres@127.0.0.1:55600/fluxcv_test
./tools/backup-db.sh

# 恢复前先创建全新空目标库（示例；目标库必须不存在同名表）
createdb -h 127.0.0.1 -p 55600 -U postgres fluxcv_test_restore
./tools/restore-db.sh backups/fluxcv-db-<UTC>.dump postgresql://postgres@127.0.0.1:55600/fluxcv_test_restore
```

当前 Windows 临时 PostgreSQL 18.6 实例（127.0.0.1:55600）上的恢复演练与自动化测试已完成：`tools/backup-db.sh` 生成成对 dump + `.sha256`（`sha256sum -c` 通过），`tools/restore-db.sh` 恢复到全新空库退出 0 且 stdout 仅输出 `restored <DUMP 文件名>`；当前 schema（版本 3）共 11 张表（含 `account_events`、`credit_wallets`、`credit_transactions`），备份恢复往返测试核对 11 张表行数与完整行内容一致；篡改/缺失校验和、非空目标库、校验和匹配但损坏的 dump 均被拒绝且目标库保持空或原样。演练命令、负例与结果见变更 `verification.md` 阶段 5 与各任务验证。

#### Compose 部署备份与恢复步骤

```bash
# 1) 备份数据库（未设置 FLUXCV_DATABASE_URL 时自动走 Compose postgres 模式）
./tools/backup-db.sh

# 2) 备份 DATA_DIR 文件卷（卷名一般为 <项目名>_backend-data，用 docker volume ls 确认）
mkdir -p backups
docker run --rm \
  -v <项目名>_backend-data:/data:ro \
  -v "$PWD/backups:/backups" \
  -v "$PWD/tools:/tools:ro" \
  ubuntu:24.04 bash /tools/backup-data.sh /data /backups
```

Compose 恢复（仅演练或恢复确认后执行重建库；更稳妥可先恢复到新库验证后再切换）：

1. 停后端：`docker compose stop backend`；必要时先对当前库再备份一次。
2. 在主机校验归档：`cd backups && sha256sum -c fluxcv-db-<UTC>.dump.sha256`。
3. 复制归档进容器：`docker compose cp backups/fluxcv-db-<UTC>.dump postgres:/tmp/fluxcv-db-<UTC>.dump`。
4. 重建空库：`docker compose exec -T postgres sh -c 'dropdb -U "$POSTGRES_USER" "$POSTGRES_DB" && createdb -U "$POSTGRES_USER" "$POSTGRES_DB"'`（会清空现有库，先确认已备份；不要跳过校验直接执行）。
5. 恢复：`docker compose exec -T postgres pg_restore --no-owner --no-privileges --exit-on-error --single-transaction -U fluxcv -d fluxcv /tmp/fluxcv-db-<UTC>.dump`。
6. 清理容器内临时文件：`docker compose exec -T postgres rm -f /tmp/fluxcv-db-<UTC>.dump`。
7. 启动后端：`docker compose start backend`（lifespan 幂等迁移兜底；若归档 schema 版本较新，先部署匹配代码；较旧则启动自动升级）。
8. 验证：`curl -fsS https://resume.example.com/api/health` 返回正常，并抽样确认账号可登录、点库/简历数据存在。
9. 如同时恢复了 `DATA_DIR` 文件产物：先恢复到新卷或空目录，核对后再替换 `backend-data` 卷（步骤同下）。

`DATA_DIR` 文件卷恢复（既有 `backup-data.sh`/`restore-data.sh` 行为，只适用于 uploads 等文件产物与演示 JSON）：

```bash
# 恢复前停 backend；把归档恢复到一个新卷，核对后再替换数据卷
docker volume create <项目名>-backend-data-restored
docker run --rm \
  -v <项目名>-backend-data-restored:/data \
  -v "$PWD/backups:/backups:ro" \
  -v "$PWD/tools:/tools:ro" \
  ubuntu:24.04 bash /tools/restore-data.sh /backups/fluxcv-data-<时间戳>.tar.gz /data
```

#### 恢复演练、目标主机检查点与未验证项

- 数据库备份恢复演练：已在临时 PostgreSQL 18.6 实例（127.0.0.1:55600）上实测通过——备份 → `sha256sum -c` 校验 → 恢复到全新空库（退出 0，stdout 仅 `restored <DUMP 文件名>`）→ 当前版本 3 的 11 张表行数与完整行内容均与源库一致；篡改/缺失校验和、非空目标库、校验和匹配但损坏的 dump 均退出 1 且目标库保持空或原样；输出不含连接串或密码、无临时文件残留。命令与结果见变更 `verification.md` 阶段 5 与任务验证。
- 目标主机放量前硬门槛：在目标主机生产 Compose 环境执行一次备份 → 恢复到全新临时库或重建空库 → 核对 11 张表行数与抽样 JSON → 重启 backend 后数据仍在 → 切回正式库；确认 `schema_migrations` 存在版本 3、`user_profiles` 演示档案数符合预期，并复核备份/恢复输出不含连接串或密码。
- 未验证项：本机无 Docker/Caddy，Compose 容器启动、`postgres:18-alpine` 首次拉取 digest 记录、Compose 恢复步骤与远端 GitHub Actions 首跑未在本地验证（按阶段 5 `verification.md` 如实记录，列入发布前检查）；`pg_dump`/`pg_restore` 在本地使用 PostgreSQL 18.6 客户端与临时实例验证。

## 功能页面

| 页面 | 路径 | 功能描述 |
|------|------|----------|
| 首页 | `/` | 产品介绍与模型配置入口（弹窗内含账号管理入口），导航链接进入「我的简历」与工作区 |
| 账号管理 | `/admin/accounts` | 运维面（管理令牌）账号治理页：账号列表与状态/停用信息/活跃会话数/积分余额，最近治理事件，停用（可填原因）、解封、撤销全部会话、删除（二次确认，演示账号禁删）、调整积分与查看积分流水；401 打开令牌输入框、503 显示未配置提示，不清除业务登录会话 |
| 登录 / 注册 | `/login`、`/register` | 用户名 + 密码登录/注册；成功且无 `?next=` 时默认进入用户中心 `/resumes`，带同站深链时优先跳原目标；限流时内联显示 429 提示（含等待秒数）并保留输入 |
| 用户中心 | `/resumes` | 账号信息区（当前用户名、积分余额、修改密码、登出）与「演示使用」入口（进入 `/demo`）；列出全部简历（草稿/已投递/已淘汰），支持新建空白简历、打开编辑或只读查看、重命名、标记已投递、标记已淘汰、复制与删除；顶部可返回编辑 |
| 演示模式 | `/demo` | 独立预置演示页（需登录）：18 步引导 + 当前控件唯一高亮与「点这里」徽标，覆盖简历列表、信息库选点、快照、导出菜单与 PNG 预设、AI 增强四项与完成态；全程无业务 `/api` 请求、不调用真实 AI、不扣积分、不写真实账号数据；支持上一步、重新开始、刷新重置与退出回用户中心 |
| 工作区 | `/workspace` | 简历编辑页：表单/源码双视图、模块快捷插入、样式工具栏与 A4 实时预览，草稿保存源码；没有草稿时自动创建空白草稿；顶部提供「导出」下拉菜单（Markdown `.md` / 纯文本 `.txt` / PDF 打印另存 / PNG 长图）与当前账号积分余额（演示账号显示「免扣」），AI 调用成功后或 402 时自动刷新并统一提示「积分不足，请联系管理员调整后再试」 |
| 工作区功能模态框 | `/workspace?tab=overview\|profile\|entry\|ai\|select\|snapshot` | 居中模态框单层两或三个一级入口「简历信息库 / AI 增强（可用时）/ 快照」（无「导出」入口），默认简历信息库：档案、项目点库与选点合并在单一折叠面板——摘要条（统计与新建项目）、档案区（折叠看概况/展开编辑）、项目卡（展开即点列表：勾选、就地编辑、确认/锁定/归档、版本历史与回滚）、归档区与底部「已选 N 个点」操作条；`profile/entry/select` 深链自动展开对应区段；配置服务端 LLM Key 后显示「AI 增强」（JD 匹配选点、缺口追问补点、完整简历导入、AI 草稿审阅）；快照创建（用选点创建快照并提供前往简历管理入口）；旧 `?tab=export` 按未知值处理（模态框不展开） |
| 打开指定简历 | `/workspace?resume_id=...` | 从用户中心的「编辑/查看」进入 |

## 环境变量配置

后端配置在 `backend/.env`（模板见 `backend/.env.example`；生产模板见 `deploy/config.env.example`）：

```env
FLUXCV_API_KEY=your_api_key_here
FLUXCV_BASE_URL=https://api.openai.com/v1
DEFAULT_MODEL=gpt-4o-mini
INSTRUCTOR_MODEL=gpt-4o-mini
FLUXCV_DATABASE_URL=postgresql://fluxcv:replace_me@127.0.0.1:5432/fluxcv
# FLUXCV_SEED_DEMO_DATA=false
# FLUXCV_SIGNUP_CREDITS=100
FLUXCV_JWT_SECRET=
FLUXCV_ADMIN_TOKEN=
# FLUXCV_DEMO_ACCOUNT_ENABLED=false
# FLUXCV_DEMO_ACCOUNT_PASSWORD=
CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
```

- `FLUXCV_DATABASE_URL`：必填的 PostgreSQL 连接串（至少带 `psycopg[binary,pool]>=3.2,<4.0`）；缺失、空白或不可连时启动、迁移与存储路由快速失败，错误与日志不输出连接串/密码。Compose 自动注入；非 Compose 在 `.env` 或进程环境设置。表结构由版本化迁移（advisory lock + `schema_migrations`，当前版本 3：v2 新增账号状态列与 `account_events`，v3 新增 `credit_wallets` 与 `credit_transactions`，共 11 张表）创建和升级，也可用 `python -m app.db.migrate` 单独执行。
- `FLUXCV_SIGNUP_CREDITS`：普通账号首次需要时开立钱包发放的初始积分，默认 100，整数范围 0..1,000,000；0 只建余额 0 钱包不写 `signup` 流水；启动时非法值拒绝启动，运行中热更新非法值记录警告并保留上一有效值，删除配置恢复默认；已有钱包不追发或追扣。
- `FLUXCV_SEED_DEMO_DATA`：默认 `false`；为 `true` 时启动在迁移后从 `DATA_DIR` 白名单幂等导入演示档案与会话，再执行演示账号开关；Compose 设为 `true`。也可手动执行 `python -m app.db.seed`。白名单 `user_demo_*.json`、`user_fullstack_001.json`、`user_foauujth.json`、`chat_sessions.json`，不导入旧本地运行数据。
- `DATA_DIR`：仍用于 Logo 上传等文件产物与演示 seed 来源（默认 `backend/data`；生产挂载 `backend-data` 卷），不再存储账号、档案、点库、快照或用量。
- `FLUXCV_JWT_SECRET`：登录会话（JWT）签名密钥，业务接口凭它鉴权；为空时认证与业务接口返回 503 `AUTH_NOT_CONFIGURED`。建议用 `python -c "import secrets; print(secrets.token_urlsafe(48))"` 生成长随机值。
- `FLUXCV_ADMIN_TOKEN`：仅运维面（模型配置读写、清除 API Key、连接测试、用户列表、账号治理、积分列表/流水/调整）需要；为空时运维面接口返回 503 `ADMIN_TOKEN_NOT_CONFIGURED`；前端首次使用配置页或账号管理页时会要求输入令牌并保存在浏览器本地。普通用户经注册/登录获得 Bearer 会话访问业务接口，与管理令牌相互独立。
- 限流配置（均有默认值）：`FLUXCV_LOGIN_MAX_FAILURES`（5）、`FLUXCV_LOGIN_FAILURE_WINDOW_SECONDS`（900）、`FLUXCV_LOGIN_LOCKOUT_SECONDS`（900）、`FLUXCV_REGISTER_MAX_ATTEMPTS`（10）、`FLUXCV_REGISTER_WINDOW_SECONDS`（600）。超限返回 429 `RATE_LIMITED`、`Retry-After` 响应头与 `details.retry_after`，见 `backend/API.md`。
- 演示账号：`FLUXCV_DEMO_ACCOUNT_ENABLED=true` 且 `FLUXCV_DEMO_ACCOUNT_PASSWORD` 非空时，服务启动创建用户名 `demo` 的演示账号（数据键 `user_demo_showcase`）；登录时会再次检查开关，开关停用后该账号无法登录。运维面账号治理允许停用/解封演示账号但禁止删除；被人工停用的演示账号在服务重启时不会被自动解封。
- 前端通过构建时变量 `NEXT_PUBLIC_API_URL` 指定后端地址：未设置（undefined）默认 `http://localhost:8000`；显式空值 `NEXT_PUBLIC_API_URL=` 表示同源相对路径（`/api/...`、`/uploads/...`），生产镜像即按空值构建。示例见 `frontend/.env.example`。
- 完整变量说明见 [backend/API.md](backend/API.md) 与 `backend/.env.example`。

## 验证与 CI

本地检查（与 `.github/workflows/ci.yml` 等价）：

```bash
cd backend
export FLUXCV_TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:55600/fluxcv_test
./venv/Scripts/python -m pytest -q tests
./venv/Scripts/python -m pip_audit -r requirements.txt
cd ../frontend && npx tsc --noEmit
cd ../frontend && npm run lint
cd ../frontend && npm run build
cd ../frontend && npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org
cd ../ && sh tools/check-commit-msg.sh --range <起点>..HEAD
```

- **测试数据库隔离**：`backend/tests/conftest.py` 只读取 `FLUXCV_TEST_DATABASE_URL`（未设置时默认 `postgresql://postgres@127.0.0.1:5432/fluxcv_test`；库名必须以 `_test` 结尾否则拒绝运行；绝不读取 `FLUXCV_DATABASE_URL`）。会话开始执行迁移，每个测试前对 10 张业务表（含 `account_events`、`credit_wallets`、`credit_transactions`）执行 `TRUNCATE ... RESTART IDENTITY`（保留 `schema_migrations`），会话结束关闭连接池。本机自建示例可用 `createdb -U postgres fluxcv_test` 或临时实例端口 `55600`；PowerShell 写法：`$env:FLUXCV_TEST_DATABASE_URL = 'postgresql://postgres@127.0.0.1:55600/fluxcv_test'`。连接不上时错误提示检查 `FLUXCV_TEST_DATABASE_URL`（不含连接串）。
- **数据库备份恢复脚本测试**：`tests/test_backup_db_scripts.py` 的假工具用例不依赖 PG 客户端；真实 dump/restore 用例要求 PATH 中有 PostgreSQL 18 的 `pg_dump`/`pg_restore`/`psql`（或通过 `PG_DUMP`/`PG_RESTORE`/`PSQL` 指定），否则显式 skip 并在测试输出与 `verification.md` 如实登记。PowerShell 可用 `$env:PATH="D:\Postgres\bin;$env:PATH"`，Git Bash 可用 `export PATH="/d/Postgres/bin:$PATH"`，并需 Git Bash 工具目录提供 `sha256sum`/`awk`/`date` 等。
- `frontend/dist` 是构建产物，已从 Git 跟踪中移除并被 `.gitignore` 忽略（**BREAKING**：不再依赖仓库内旧 `dist` 的部署方式）。本地静态托管前先执行 `npm run build`；标准部署使用 `docker compose up -d --build` 在 Caddy 镜像内构建。
- GitHub Actions 在 push/PR 上运行三个 job：后端（`services.postgres` 使用 `postgres:18-alpine` 并健康检查，job env 设置 `FLUXCV_TEST_DATABASE_URL` 指向 `127.0.0.1:5432/fluxcv_test`、不设置 `FLUXCV_DATABASE_URL`；安装依赖、`pip-audit`、全量 pytest）、前端（`npm ci`、`tsc`、Lint、静态构建、`npm audit`）与提交信息格式检查（`fetch-depth: 0`，push 用 `before..after`，新分支在 `HEAD~1` 可用时用 `HEAD~1..HEAD`、否则只查 `HEAD`，PR 用 `base..head`）；Actions 固定到核实的 commit SHA。CI runner 通常缺 PostgreSQL 18 客户端工具，备份恢复脚本的真实工具用例会显式跳过；远端 CI 首跑尚未验证。
- 本机没有 Docker/Caddy 时，可用等价检查：Python 解析 `docker-compose.yml`/CI YAML、检查 Caddyfile 头与代理路径、以相同 uvicorn 参数在本地启动并请求健康检查与安全头；容器构建、`caddy validate`、证书签发、Compose postgres 服务真实启动与 `postgres:18-alpine` digest 首次拉取需在具备 Docker 的环境复核，远端 CI 首跑同样待验证。

## 文档

- 后端接口：[backend/API.md](backend/API.md)
- 工程流程与规则：`.viberigor/README.md`
- 项目资料：`.viberigor/artifacts/project/context/overview.md`、`.viberigor/artifacts/project/architecture/architecture.md`、`.viberigor/artifacts/project/architecture/domain-model.md`
- 产品方向：`docs/ideas/fluxcv-core-first.md`

## License

MIT License
