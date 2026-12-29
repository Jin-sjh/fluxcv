# fluxCV 工程规则

## 编码准则

这四条准则针对 AI 编码时最常见的问题：没弄清就动手、做得比要求的多、顺手改了不相干的代码、没验证就说完成。它们偏向稳妥而不是速度，改一个错别字这类小事按常识处理即可。

### 1. 先弄清，再动手

- 把你的假设说出来。拿不准的地方直接问，不要自己选一个默默往下做。
- 需求有多种理解时，把几种理解都列出来，让用户选。
- 发现有更简单的做法，或者觉得要求本身有问题，说出来。
- 看不懂的地方先停下，指出具体哪里不明白。

### 2. 只做需要的

- 只实现被要求的功能，不加没人要的功能、配置项和扩展点。
- 只用一次的代码不抽象。
- 不为不可能发生的情况写错误处理。
- 写完回头看：如果能用明显更少的代码做到同样的事，就改短。判断标准是一位资深工程师会不会觉得它绕。

### 3. 改动要小而准

- 只碰完成任务必须改的地方。旁边的代码、注释和格式即使不合你的习惯也不动。
- 沿用文件里现有的写法。
- 没坏的东西不重构。看到无关的死代码，告诉用户，不要顺手删。
- 自己的改动造成的多余导入、变量和函数要清理干净；改动之前就存在的不清理，除非用户要求。
- 检查方法：每一行改动都能说出它对应需求里的哪一点。

### 4. 用可验证的目标驱动

- 动手前把任务换成能验证的目标：“加校验”换成“先写非法输入的测试，再让它们通过”；“修 Bug”换成“先写能复现的测试，再让它通过”；“重构”换成“改动前后测试都通过”。
- 多步任务先列出每一步和它的验证方式，再逐步执行。
- 验证通过了才算完成。目标写得含糊（“让它能用”）时，先把它问清楚。

这些准则起作用的表现是：改动里不相干的内容变少，因为做复杂了而返工的次数变少，问题在动手前被问出来而不是出错后才暴露。

---

## fluxCV 全局约束

- 仓库是前后端两部分：`frontend/`（Next.js 16 + React 19 + TypeScript + Tailwind + shadcn/ui，静态导出，产物 `frontend/dist` 不入库）和 `backend/`（Python 3.12 + FastAPI + Pydantic + Uvicorn，运行数据持久化在 PostgreSQL 18：`psycopg[binary,pool]`、`FLUXCV_DATABASE_URL` 必填、启动版本化迁移与可选 seed；`DATA_DIR` 仅存 Logo 上传等文件产物与演示 seed 源）。依据：`frontend/package.json`、`frontend/next.config.mjs`、`backend/requirements.txt`、`backend/app/db/`、`docker-compose.yml`。
- 项目现状、架构、术语和测试基线在 `.viberigor/artifacts/project/` 下：`context/overview.md`、`architecture/architecture.md`、`architecture/domain-model.md`、`context/baseline.md`。与代码或 `.viberigor/specs/` 冲突时以代码和正式规格为准，测试基线以 `context/baseline.md` 为准。术语尽量按 `domain-model.md`，不用其中列为 _Avoid_ 的叫法。
- 鉴权是两层门：业务面用用户名/密码登录会话（JWT，`FLUXCV_JWT_SECRET`，Bearer；停用或删除账号后旧 JWT 立即失效；会话面含 `GET /api/credits/balance`），运维面（模型配置读写/清除、连接测试、用户列表、账号治理、积分运维与 `/admin/accounts` 页）用管理令牌 `FLUXCV_ADMIN_TOKEN`（请求头 `X-Admin-Token` 或 `Authorization: Bearer`）；两者相互独立，未配置时分别返回 503 `AUTH_NOT_CONFIGURED` / `ADMIN_TOKEN_NOT_CONFIGURED`，开放接口只限 `app/security.py` 的 `PUBLIC_REQUESTS`，运维面精确路径登记在 `OPS_REQUESTS`（当前 14 条，含 6 条账号治理与 3 条积分运维路由）。登录/注册按 IP（登录另加用户名）做内存滑动窗口限流，超限返回 429 `RATE_LIMITED`、`Retry-After` 与 `details.retry_after`；生产为单 worker。所有响应带统一安全响应头（CSP、nosniff、X-Frame-Options、Referrer-Policy、Permissions-Policy，HTTPS 时加 HSTS）。LLM Key 与 Base URL 保存在服务端 `backend/.env`（生产为 `deploy/config/.env`），经运维面令牌保护的 `POST /api/config` 写入、`DELETE /api/config/api-key` 清除，接口不回显密钥。新增接口不得扩大这一暴露面，涉及 Key、`.env`、限流或用户数据的接口先按安全加固检查。
- 存储是单实例 PostgreSQL：表结构由启动时幂等迁移（advisory lock + `schema_migrations`，当前版本 3，共 11 张表含 `credit_wallets`/`credit_transactions`）管理，`python -m app.db.migrate` 与 `python -m app.db.seed` 为运维入口；`FLUXCV_SEED_DEMO_DATA` 默认 false，为 true 时启动迁移后从 `DATA_DIR` 白名单幂等导入演示数据。`FLUXCV_DATABASE_URL` 必填，缺失/不可连快速失败且错误与日志不输出连接串/密码；psycopg 只允许在 `app/db/connection.py` 导入；JSONB 不保留键序，点库/快照顺序由服务层按 `created_at` 恢复。积分账本：普通账号首次需要时按 `FLUXCV_SIGNUP_CREDITS`（默认 100，整数 0..1,000,000；启动非法拒绝、热更新非法告警并保留旧值）幂等开立钱包并写 `signup` 流水（初始 0 只建钱包），演示账号免扣不建钱包；5 个业务 LLM 用途（`resume_selection`、`gap_fill`、`experience_structuring`、`resume_import`、`resume_import_suggestions`）成功调用按 `max(1, ceil(total_tokens/1000))` 扣费，用量行、余额更新与 `usage` 流水同事务写入，失败不扣费；普通账号余额 <1 在调用上游前返回 402 `INSUFFICIENT_CREDITS`；`point_tagging` 与 `connection_test` 不计费。数据库备份恢复用 `tools/backup-db.sh`/`tools/restore-db.sh`，`backup-data.sh`/`restore-data.sh` 仅归档 `DATA_DIR` 文件产物与 seed 来源。
- 已知缺陷集中记录在 `.viberigor/issues.md`。做任务时遇到其中的条目，按编号引用，不重复记录。
- 前后端的数据结构分别定义在 `backend/app/models/` 和 `frontend/src/types/`，没有共享或生成机制，改一边时核对另一边和 api-client。
- 根目录的 `README.md`、`项目说明文档.md` 记录当前能力与运行方式，`PROJECT_AUDIT_REPORT.md`、`API_ENCRYPTION_DEPLOYMENT_FIX.md` 是历史文档，内容可能与代码不一致；与代码冲突时以代码为准，并在小结里指出。

## 工程流程与恢复入口

开始工作前先读执行记录 `.viberigor/state/workflow-state.md`，核对未完成步骤的实际状态，再从那里继续。

- 工程流程：`.viberigor/workflow/engineering.md`
- 项目版 Engine：`.viberigor/workflow/engine.md`
- 执行记录：`.viberigor/state/workflow-state.md`

## 规则维护

- 沉淀新规则时，AI 提出内容、适用范围、三层落位与验证方式，经人审核确认后写入。
- 反复违反的 L3 规则评估提升到 L2 或 L1，L2 中能机械判定的评估提升到 L1。提升、迁移及原条目调整均提交审核。
- 一条规范只保留一份权威正文。其他位置以索引或链接引用。
- 工作中发现规则与代码不符或规则之间矛盾时，不自行选一边，停下列出双方和出处请人裁定，裁定后修正规则或把代码偏离记为待修。
- L2、L3 规则尽量配上验证方式，完成任务时报告实际执行的命令与结果。
- 每季度回顾规则，关注无人违反、已失效、重复或已被工具覆盖的条目。AI 提出保留、修订、提升或删除建议及依据，所有变动均经人审核确认后执行。

## 目录索引

| 适用路径 | 规则文件 | 加载方式 |
|---|---|---|
| `backend/**` | `.viberigor/rules/scopes/backend.md` | Trae 自动加载（`.trae/rules/backend.md`） |
| `frontend/**` | `.viberigor/rules/scopes/frontend.md` | Trae 自动加载（`.trae/rules/frontend.md`） |

自动加载没有生效时：分析、设计、修改或审查代码前，按计划涉及的文件路径匹配上表，读取全部命中的规则；新增文件按计划落点匹配，移动文件按源和目标两个路径匹配；任务范围扩大时先补读，再继续。

## 专题索引

| 任务条件 | 专题文件 | 对应的 Skill | 读取时机 |
|---|---|---|---|
| 提交、分支、PR、合并、版本与发布 | `.viberigor/rules/topics/git-workflow.md` | `vr-git` | 提交、分支、PR、合并、版本与发布之前 |
| 代码任务的设计 | 无专题文件，按 Skill 执行 | `vr-simplify` | 代码任务的设计阶段 |
| 修改界面、组件、交互、状态或布局 | 无专题文件，按 Skill 执行；项目约定见前端目录规则 | `vr-frontend` | 界面相关的设计与修改之前 |
| 新增或修改 `/api` 接口、前后端数据结构 | 无专题文件，按 Skill 执行；项目约定见后端目录规则 | `vr-interface-design` | 接口、契约和系统边界的设计与修改之前 |

## 验证

| 改了 | 跑 | 检查状态（已接入必经入口／只能手工运行／待接入） |
|---|---|---|
| `frontend/` 源码 | `cd frontend && npm run lint`、`cd frontend && npx tsc --noEmit`；两者都应 0 错误（Lint 不应有警告），判定见前端目录规则 | 只能手工运行 |
| `frontend/` 页面、构建配置或依赖 | 再加 `cd frontend && npm run build`（`frontend/dist` 为忽略的构建产物，无需还原） | 只能手工运行 |
| `backend/` | 先准备真实测试库（默认 `postgresql://postgres@127.0.0.1:5432/fluxcv_test`，或设 `FLUXCV_TEST_DATABASE_URL` 指向 `_test` 结尾的库；缺 PostgreSQL 18 的 `pg_dump`/`pg_restore`/`psql` 时 `test_backup_db_scripts.py` 真实工具用例显式 skip 并如实记录），再 `cd backend && ./venv/Scripts/python -m pytest -q tests`，全部通过（条件跳过项逐条记录） | 只能手工运行；CI 同步运行 pytest（`postgres:18-alpine` service + `FLUXCV_TEST_DATABASE_URL`）与 `pip_audit` |
| 任何提交 | `sh tools/check-commit-msg.sh --range <任务起点>..HEAD` | 已接入本地 commit-msg hook 与 CI `commit-messages` job |

- 提交信息检查的启用命令（每个克隆执行一次）：`git config core.hooksPath tools/git-hooks`。

- 已知失败和覆盖缺口见 `.viberigor/artifacts/project/context/baseline.md`：其中列出的失败属于历史遗留，新出现的失败才算本任务造成。
- 首次在新克隆上工作时：`cd backend && python -m venv venv && ./venv/Scripts/python -m pip install -r requirements.txt pytest`，并准备可连接的 PostgreSQL 测试库（见上表）；`cd frontend && npm ci`。
- 说「做完」前报实际跑过的命令和结果；没跑或跑不了要说明原因。


## 安全与授权

- 不提交 `.env`、`.env.local`、`deploy/config/`、任何真实 API Key、数据库连接串或密码（含根目录 `.env` 的 `POSTGRES_PASSWORD`）；新环境变量只在 `backend/.env.example`、`frontend/.env.example` 或 `deploy/config.env.example` 里写占位值（含 `FLUXCV_DATABASE_URL` 占位连接串与 `FLUXCV_SEED_DEMO_DATA` 注释）。
- `backend/data/` 只跟踪演示 JSON（白名单 `user_demo_*.json`、`user_fullstack_001.json`、`user_foauujth.json` 与 `chat_sessions.json`，也是 `seed_demo_data` 的唯一来源：6 个演示档案 + 4 条演示会话，按 `ON CONFLICT DO NOTHING` 幂等导入，不导入本地运行数据）；运行数据（`accounts.json*`、`resumes/`、`point_library/`、`uploads/`、`llm_usage.jsonl`、随机 `user_*.json`）与 `backups/` 均被忽略，生产运行数据在 PostgreSQL（Compose `postgres-data` 卷），`backend-data` 卷只保存上传文件产物与 seed 来源。
- `frontend/dist` 不再入库；构建产物由 `npm run build` 或 Caddy 镜像内构建生成。`NEXT_PUBLIC_` 开头的变量会打进前端产物，不得写入密钥。

推送、开 PR、合并、部署、改线上数据：每次都要发起人在当前会话里明确同意。

## 审查

对照需求查正确性，跳过风格；按影响排序；不要为了过审查加抽象。
