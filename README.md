# fluxCV (千面CV)

> 千面千变，让每一份投递都精准命中招聘需求

面向求职者的 AI 简历助手。核心工作区不依赖 AI 也能使用：把经历整理成可复用的经历点库，按场景模板组装简历，手动或按职位描述（JD）选点，保存为简历快照，在工作区的简历编辑页用表单或源码修改并实时预览 A4 排版，导出源码稿或纯文本；在服务端配置 LLM 后，可启用 AI 增强（完整简历导入、JD 匹配选点、缺口追问补点、AI 草稿审阅）。

## 核心功能

- **经历点库**：用项目与经历点整理经历，支持标签归一与待归位、版本历史和回滚。
- **选点与简历结构**：实习、校招、社招三种场景模板；经历点在信息库面板的项目卡中直接勾选，配置 LLM 后可按 JD 匹配选点并查看未覆盖的要求。
- **简历快照与管理**：冻结所选项目、经历点和档案模块，记录投递与淘汰；草稿可同步点库更新，任意状态可复制为新草稿。「我的简历」管理页 `/resumes` 集中列出全部简历，支持新建空白简历、重命名、标记已投递（记录公司、岗位、投递时间与渠道）、标记已淘汰、复制与删除。
- **简历编辑与预览**：工作区以简历编辑页为主体（在「我的简历」管理页可打开指定简历），左侧表单/源码双视图与模块快捷插入，右侧字体、字号、行距、主题色与 A4 实时预览；教育经历按学校自动显示 985/211/双一流/QS 标签并支持手动覆盖，公司 Logo 支持内置库选择与本地图片上传；草稿可保存源码，已投递/已淘汰只读。
- **导出**：从简历快照导出源码稿（Markdown 源码格式）或纯文本。
- **完整简历导入**：粘贴或上传 `.md`/`.txt`/`.pdf`/`.docx`（≤ 5 MB），原文逐字保存为草稿快照（不依赖 AI）；配置 LLM 后一次主抽取返回经历候选与六类档案字段候选（基本信息、教育、技能、荣誉、证书、自我评价），经历候选带去重标注、逐项确认后写入点库，档案建议在预览中逐子字段/逐条目勾选后由独立「应用到档案」写入档案（空写入、非空去重追加，不静默覆盖）；现有点改写建议由独立后台任务异步分析、轮询取回且不阻塞主抽取与保存；单条经历导入保留。
- **模型配置**：在首页配置弹窗中测试连接、保存或清除服务端 LLM 配置；API 密钥只保存在服务端 `.env`，不进入浏览器。

## 技术栈

| 层级 | 技术 |
|------|------|
| 前端 | Next.js 16（App Router，静态导出）+ React 19 + TypeScript + Tailwind CSS + shadcn/ui + ESLint 9 |
| 后端 | Python 3.12 + FastAPI + Pydantic 2 + Uvicorn |
| AI | OpenAI 兼容接口，经统一 LLM 网关与用途表调用 |
| 存储 | 本地 JSON 文件（`DATA_DIR`，默认 `backend/data`；生产容器挂载 `backend-data` 卷） |
| 鉴权 | 两层门：业务面用用户名/密码登录会话（JWT，`FLUXCV_JWT_SECRET`），运维面（模型配置/连接测试）用管理令牌 `FLUXCV_ADMIN_TOKEN`；注册/登录按 IP 与用户名限流；响应统一带 CSP 等安全头 |
| 部署 | 单机 Docker Compose + Caddy 同源 HTTPS（自动签发证书、静态前端 + `/api` 反向代理）；`frontend/dist` 由构建生成、不再入库 |

## 项目结构

```
fluxCV/
├── backend/
│   ├── app/
│   │   ├── main.py          # FastAPI 应用入口（安全头、异常处理、生产启动默认值）
│   │   ├── routes/          # /api 路由（登录注册、档案、点库、简历结构、选点、快照、导出、补点、标签、Logo 上传、配置）
│   │   ├── modules/         # 业务模块（data_entry、point_library、resume_structure、resume_selection、gap_fill、resume_snapshot、resume_export、tag_vocabulary）
│   │   ├── services/        # LLM 网关、用途表、密钥脱敏、用量记录、模型配置、限流器（rate_limit.py）
│   │   ├── middleware/      # 统一安全响应头（security_headers.py）
│   │   ├── models/          # Pydantic 数据模型
│   │   └── database.py      # 本地 JSON 存储
│   ├── tests/               # 后端 pytest 测试
│   ├── data/                # 演示数据与默认数据目录（只跟踪演示 JSON）
│   ├── API.md               # 后端接口文档
│   ├── requirements.txt
│   ├── Dockerfile           # 非 root 后端镜像（单 worker）
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── app/             # 页面：/（首页）、/login、/register、/resumes（我的简历）、/workspace（简历编辑页）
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
│   ├── backup-data.sh       # DATA_DIR 归档 + SHA-256 校验
│   ├── restore-data.sh      # 校验并恢复到空目录
│   ├── check-commit-msg.sh  # 提交信息格式检查
│   └── git-hooks/           # 本地 commit-msg hook
├── .github/workflows/ci.yml # CI：后端测试/审计、前端检查/构建/审计、提交信息
├── docker-compose.yml       # backend + caddy 单机部署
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

```bash
cd backend

# 创建虚拟环境并安装依赖
python -m venv venv
./venv/Scripts/python -m pip install -r requirements.txt

# 配置环境变量（按需填写 FLUXCV_API_KEY、FLUXCV_JWT_SECRET、FLUXCV_ADMIN_TOKEN 等）
cp .env.example .env

# 启动服务（8000 端口）
./venv/Scripts/python -m app.main
```

后端运行在 http://localhost:8000，接口文档见 [backend/API.md](backend/API.md)。

## 生产部署（单机 Docker Compose + Caddy）

适用于 To C 小规模公网首发：一台装有 Docker Engine 与 Compose 插件的 Linux 服务器，域名 DNS 指向该主机，防火墙开放 80/443（TCP 与 UDP）。Caddy 自动申请并续期 HTTPS 证书，同源提供静态前端与后端 API；后端只暴露在 Compose 内网，不向宿主机发布 8000 端口。

### 1. 准备配置

```bash
# 生产后端配置：密钥与 LLM 设置。模型配置接口会回写该文件，容器以 UID 10001 运行，
# 所以目录与文件需要对 10001 可写（原子写需要目录写权限）。
sudo mkdir -p deploy/config
sudo cp deploy/config.env.example deploy/config/.env
# 编辑 deploy/config/.env：至少填写强随机 FLUXCV_JWT_SECRET、FLUXCV_ADMIN_TOKEN 与 LLM 配置
sudo chown -R 10001:10001 deploy/config
sudo chmod 600 deploy/config/.env

# 访问域名放在 docker-compose.yml 同目录的 .env 中（已被 .gitignore 忽略）
printf 'DOMAIN=resume.example.com\n' > .env
```

生成随机密钥可用：`python -c "import secrets; print(secrets.token_urlsafe(48))"`。`CORS_ORIGINS` 在同源部署下无需额外添加；`BACKEND_URL` 由 Compose 按 `https://${DOMAIN}` 注入。

### 2. 构建并启动

```bash
docker compose up -d --build
docker compose ps
docker compose logs -f backend
```

首次启动时 `backend-data` 命名卷从镜像内的演示数据初始化，之后账号、点库、简历、上传图片与用量日志都保存在该卷；升级重建镜像不会覆盖卷内数据。只跟踪在仓库里的演示 JSON 随镜像提供，本地开发运行数据不会迁移到生产。Caddy 把 `/api/*`、`/uploads/*`、`/health`、`/docs`、`/redoc`、`/openapi.json` 代理到 `backend:8000`，其余请求由 `/srv/frontend` 的静态导出回退（`try_files`）处理。

检查：

```bash
curl -fsS https://resume.example.com/api/health
curl -fsS https://resume.example.com/health
curl -I https://resume.example.com/     # 应有 CSP、X-Content-Type-Options、X-Frame-Options、Referrer-Policy、Permissions-Policy、Strict-Transport-Security
```

本机没有公网域名时可先用 `DOMAIN=localhost` 启动（Caddy 使用内部 CA，`curl -k https://localhost/api/health`）。

### 3. 运行约束与运维

- **单 worker**：后端以 `uvicorn --workers 1 --proxy-headers --forwarded-allow-ips=*` 启动，无 `reload`。登录/注册限流状态保存在进程内存中，重启会清零；如未来横向扩展或多 worker，需要改为共享存储（后续 PostgreSQL 变更）。
- **反向代理与来源 IP**：限流按 `X-Forwarded-For` 还原的客户端 IP 计数。只有后端端口保持内部可见时此信任才安全，不要把 8000 映射到公网。
- **健康检查**：Compose 每 30 秒请求容器内 `/api/health`；`caddy` 等待 `backend` 健康后启动。日志使用 json-file 驱动，单文件 `10m`、保留 3 个。
- **配置热更新**：通过模型配置接口保存/清除 API Key 会原子写入 `deploy/config/.env`（挂载为 `/app/config/.env`），后续调用生效无需重启。

### 4. 备份与恢复

`tools/backup-data.sh` 只打包 `DATA_DIR` 内容（排除 `.env*`、`*.tmp`、`.git`），输出 `fluxcv-data-<UTC时间戳>.tar.gz` 与 `.sha256` 校验文件；`tools/restore-data.sh` 先校验校验和，拒绝写入已存在且非空的目录，并拒绝含绝对路径、`..`、符号链接/硬链接或特殊文件的归档条目（只接受普通文件与目录）。备份包含账号与用户数据，请限制 `backups/` 目录访问权限（归档未加密，依赖宿主盘加密与目录权限）。

本地或可直接访问 `DATA_DIR` 的部署：

```bash
# 备份（默认 DATA_DIR=backend/data、BACKUP_DIR=backups）
./tools/backup-data.sh
# 或指定目录
./tools/backup-data.sh /path/to/data /path/to/backups

# 恢复前先停后端；目标必须是新目录或不存在的目录
./tools/restore-data.sh backups/fluxcv-data-<时间戳>.tar.gz /path/to/empty-data-dir
```

Compose 命名卷部署（卷名一般为 `<项目名>_backend-data`，用 `docker volume ls` 确认）：

```bash
mkdir -p backups
docker run --rm \
  -v <项目名>_backend-data:/data:ro \
  -v "$PWD/backups:/backups" \
  -v "$PWD/tools:/tools:ro" \
  ubuntu:24.04 bash /tools/backup-data.sh /data /backups

# 恢复：停 backend，把归档恢复到一个新卷或空目录，核对后再替换数据卷
docker volume create <项目名>-backend-data-restored
docker run --rm \
  -v <项目名>-backend-data-restored:/data \
  -v "$PWD/backups:/backups:ro" \
  -v "$PWD/tools:/tools:ro" \
  ubuntu:24.04 bash /tools/restore-data.sh /backups/fluxcv-data-<时间戳>.tar.gz /data
```

恢复演练（2026-12-28，临时目录，含 accounts.json、resumes、point_library、uploads、llm_usage.jsonl 与诱饵 `.env`）：归档列表不含 `.env`；`sha256sum -c` 校验匹配；恢复后全部文件 SHA-256 与源一致；目标非空时恢复脚本拒绝退出；篡改校验和时恢复脚本拒绝退出。

## 功能页面

| 页面 | 路径 | 功能描述 |
|------|------|----------|
| 首页 | `/` | 产品介绍与模型配置入口，导航链接进入「我的简历」与工作区 |
| 登录 / 注册 | `/login`、`/register` | 用户名 + 密码登录/注册；限流时内联显示 429 提示（含等待秒数）并保留输入 |
| 我的简历 | `/resumes` | 列出全部简历（草稿/已投递/已淘汰），支持新建空白简历、打开编辑或只读查看、重命名、标记已投递、标记已淘汰、复制与删除；顶部可返回编辑 |
| 工作区 | `/workspace` | 简历编辑页：表单/源码双视图、模块快捷插入、样式工具栏与 A4 实时预览，草稿保存源码；没有草稿时自动创建空白草稿 |
| 工作区功能模态框 | `/workspace?tab=overview\|profile\|entry\|ai\|select\|snapshot\|export` | 居中模态框单层四个一级入口「简历信息库 / AI 增强 / 快照 / 导出」，默认简历信息库：档案、项目点库与选点合并在单一折叠面板——摘要条（统计与新建项目）、档案区（折叠看概况/展开编辑）、项目卡（展开即点列表：勾选、就地编辑、确认/锁定/归档、版本历史与回滚）、归档区与底部「已选 N 个点」操作条；`profile/entry/select` 深链自动展开对应区段；配置服务端 LLM Key 后显示「AI 增强」（JD 匹配选点、缺口追问补点、完整简历导入、AI 草稿审阅）；快照创建（用选点创建快照并提供前往简历管理入口）与导出各自独立入口 |
| 打开指定简历 | `/workspace?resume_id=...` | 从「我的简历」管理页的「编辑/查看」进入 |

## 环境变量配置

后端配置在 `backend/.env`（模板见 `backend/.env.example`；生产模板见 `deploy/config.env.example`）：

```env
FLUXCV_API_KEY=your_api_key_here
FLUXCV_BASE_URL=https://api.openai.com/v1
DEFAULT_MODEL=gpt-4o-mini
INSTRUCTOR_MODEL=gpt-4o-mini
FLUXCV_JWT_SECRET=
FLUXCV_ADMIN_TOKEN=
# FLUXCV_DEMO_ACCOUNT_ENABLED=false
# FLUXCV_DEMO_ACCOUNT_PASSWORD=
CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
```

- `FLUXCV_JWT_SECRET`：登录会话（JWT）签名密钥，业务接口凭它鉴权；为空时认证与业务接口返回 503 `AUTH_NOT_CONFIGURED`。建议用 `python -c "import secrets; print(secrets.token_urlsafe(48))"` 生成长随机值。
- `FLUXCV_ADMIN_TOKEN`：仅运维面（模型配置读写、清除 API Key、连接测试、用户列表）需要；为空时运维面接口返回 503 `ADMIN_TOKEN_NOT_CONFIGURED`；前端首次使用配置页时会要求输入令牌并保存在浏览器本地。普通用户经注册/登录获得 Bearer 会话访问业务接口，与管理令牌相互独立。
- 限流配置（均有默认值）：`FLUXCV_LOGIN_MAX_FAILURES`（5）、`FLUXCV_LOGIN_FAILURE_WINDOW_SECONDS`（900）、`FLUXCV_LOGIN_LOCKOUT_SECONDS`（900）、`FLUXCV_REGISTER_MAX_ATTEMPTS`（10）、`FLUXCV_REGISTER_WINDOW_SECONDS`（600）。超限返回 429 `RATE_LIMITED`、`Retry-After` 响应头与 `details.retry_after`，见 `backend/API.md`。
- 演示账号：`FLUXCV_DEMO_ACCOUNT_ENABLED=true` 且 `FLUXCV_DEMO_ACCOUNT_PASSWORD` 非空时，服务启动创建用户名 `demo` 的演示账号（数据键 `user_demo_showcase`）；登录时会再次检查开关，停用后该账号无法登录。
- 前端通过构建时变量 `NEXT_PUBLIC_API_URL` 指定后端地址：未设置（undefined）默认 `http://localhost:8000`；显式空值 `NEXT_PUBLIC_API_URL=` 表示同源相对路径（`/api/...`、`/uploads/...`），生产镜像即按空值构建。示例见 `frontend/.env.example`。
- 完整变量说明见 [backend/API.md](backend/API.md) 与 `backend/.env.example`。

## 验证与 CI

本地检查（与 `.github/workflows/ci.yml` 等价）：

```bash
cd backend && ./venv/Scripts/python -m pytest -q tests
cd backend && ./venv/Scripts/python -m pip_audit -r requirements.txt
cd frontend && npx tsc --noEmit
cd frontend && npm run lint
cd frontend && npm run build
cd frontend && npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org
sh tools/check-commit-msg.sh --range <起点>..HEAD
```

- `frontend/dist` 是构建产物，已从 Git 跟踪中移除并被 `.gitignore` 忽略（**BREAKING**：不再依赖仓库内旧 `dist` 的部署方式）。本地静态托管前先执行 `npm run build`；标准部署使用 `docker compose up -d --build` 在 Caddy 镜像内构建。
- GitHub Actions 在 push/PR 上运行三个 job：后端（依赖安装、`pip-audit`、全量 pytest）、前端（`npm ci`、`tsc`、Lint、静态构建、`npm audit`）与提交信息格式检查（`fetch-depth: 0`，push 用 `before..after`，新分支在 `HEAD~1` 可用时用 `HEAD~1..HEAD`、否则只查 `HEAD`，PR 用 `base..head`）；Actions 固定到核实的 commit SHA。
- 本机没有 Docker/Caddy 时，可用等价检查：Python 解析 `docker-compose.yml`/CI YAML、检查 Caddyfile 头与代理路径、以相同 uvicorn 参数在本地启动并请求健康检查与安全头；容器构建、`caddy validate`、证书签发与公网部署需在具备 Docker 的环境复核。

## 文档

- 后端接口：[backend/API.md](backend/API.md)
- 工程流程与规则：`.viberigor/README.md`
- 项目资料：`.viberigor/artifacts/project/context/overview.md`、`.viberigor/artifacts/project/architecture/architecture.md`、`.viberigor/artifacts/project/architecture/domain-model.md`
- 产品方向：`docs/ideas/fluxcv-core-first.md`

## License

MIT License
