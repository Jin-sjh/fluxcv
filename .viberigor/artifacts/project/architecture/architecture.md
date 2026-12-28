# 架构

按 2026-12-28 代码（含 `prod-foundation` 与 `postgres-storage` 变更）与 `.viberigor/specs/` 正式规格更新现状，不是目标设计。代码概况、运行命令与未验证事项见 `../context/overview.md`；术语见 `domain-model.md`；测试与已知失败见 `../context/baseline.md`；已知缺陷见 `.viberigor/issues.md`。历史项目只写现状和能确认的理由，缺少依据的标“待确认”。

## 技术栈与选型

| 选择 | 理由 | 考虑过的其他方案 |
|---|---|---|
| 前后端分离：Next.js 16（App Router）+ React 19 前端 + FastAPI 后端 | 现状；Next 16.5.3 修复旧版 `npm audit` 的 critical/high 漏洞；原始选型理由待确认（`项目说明文档.md` 有描述，未核实） | 待确认 |
| 前端静态导出，`output: 'export'`、产物目录 `frontend/dist` 不入库 | `prod-foundation`：构建产物由 `npm run build` 或 `deploy/caddy/Dockerfile` 内多阶段构建生成，不再跟踪开发缓存；依据 `production-deployment` 规格（BREAKING） | 仓库内提交静态产物（旧做法已移除） |
| 存储：PostgreSQL 18（`psycopg[binary,pool]` 同步连接池，`FLUXCV_DATABASE_URL` 必填；9 张表，JSONB 存档案/点库/备份/快照/会话文档，结构化表存账号、账号治理事件与用量；启动幂等迁移 advisory lock + `schema_migrations`，当前版本 2）；`DATA_DIR` 仅存上传 Logo 等文件产物与 seed 来源 | 多用户公网首发需要事务一致性、并发安全与独立备份；`postgres-storage`、`account-governance` 变更；部署 `postgres-data` 卷且不向宿主发布 5432；依据 `data-storage`、`account-governance` 规格 | 本地 JSON 文档存储（旧做法已移除：并发/备份/事务不足）；Supabase（已移除配置与依赖，不再创建客户端）；独立账号状态表或软删标记（治理字段与事件表并入 v2 迁移） |
| LLM：OpenAI 兼容接口，所有业务调用经过统一网关和用途表 | 统一超时、重试、错误分类、用量记录与脱敏，避免各模块直连客户端；依据 `llm-management` 规格 | 待确认 |
| 鉴权：两层门（业务面登录会话 JWT + 运维面管理令牌）+ 登录/注册内存限流 + 统一安全头 + 账号状态治理 | 多用户公网首发需要账号体系与防爆破；`prod-foundation` 增加 429 契约与安全头；`account-governance` 增加停用/删除后旧 JWT 立即失效与运维面账号治理；依据 `user-auth`、`api-access-control`、`production-deployment`、`account-governance` 规格 | 仅管理令牌（已淘汰）；Redis/数据库共享限流（PostgreSQL 已引入，当前限流仍为进程内存，后续可评估）；多管理员角色体系（首发不做） |
| 部署：单机 Docker Compose + Caddy 同源 HTTPS | 自动证书、静态前端与 `/api` 反代同源、后端 8000 不暴露公网、单 worker 与健康检查；依据 `production-deployment` 规格 | Nginx + Certbot、CORS 跨域（未采用） |
| 场景模板使用仓库内 JSON 配置并在启动时校验 | 模板配置错误在启动时暴露；依据 `resume-structure` 规格 | 待确认 |
| 前后端类型分别手写，无共享生成机制 | 现状；`backend/app/models/` 与 `frontend/src/types/index.ts` 由人工同步 | 待确认 |

## 模块

后端依赖方向为 `routes → modules → services / models / database / security`；`database.py` 是 PostgreSQL 存储门面，`app/db/*` 只依赖 `app.config` 与标准库/psycopg，不反向导入 `app.database`/`app.services`/`app.modules`/`app.routes`。`psycopg`/`psycopg_pool`/`Jsonb` 只允许在 `app/db/connection.py` 导入。`AuthGate` 作为外层 ASGI 默认拒绝网关，在路由和请求体解析前按路径区分运维面（管理令牌）与会话面（登录会话 JWT）；`SecurityHeadersMiddleware` 最后注册为最外层，覆盖 401/503/429 与 CORS 预检。

| 模块 | 职责 | 依赖 | 对外提供 |
|---|---|---|---|
| `backend/app/main.py` | 创建 FastAPI 应用、CORS、`AuthGate` 门禁、统一异常响应（含可选响应头）、`SecurityHeadersMiddleware`、`lifespan`（`ensure_schema()` → `FLUXCV_SEED_DEMO_DATA` 为 true 时 `seed_demo_data()` → `ensure_demo_account()`，退出时依次 `suggestion_task_manager.shutdown()` 与 `close_database()`）、启动校验（用途表、标签词表、场景模板）、`/health`；`__main__` 仅 `settings.DEBUG` 时 `reload` | `config`、`app.db.*`、`routes`、`security`、`middleware`、`exceptions`、`utils`、`llm_purposes`、`tag_vocabulary`、`resume_structure` | ASGI 应用 `app.main:app` |
| `backend/app/config.py` | 加载 `.env`（默认 `backend/.env`，可用 `FLUXCV_ENV_FILE`；容器为 `/app/config/.env`）并强制写入 `os.environ`，提供 `settings` 单例（含 5 个登录/注册限流配置项、`FLUXCV_DATABASE_URL`、默认 false 的 `FLUXCV_SEED_DEMO_DATA`；Supabase 配置已移除） | `pydantic-settings`、`python-dotenv` | `settings`、`ENV_PATH` |
| `backend/app/security.py` | `AuthGate` 双层默认拒绝（运维面 `require_admin_token`、会话面 JWT 校验）、`require_current_user` 身份一致检查、开放请求清单与精确路径的 `OPS_REQUESTS` 运维面清单（11 条，含 6 条账号治理路由） | `config`、`exceptions`、`utils` | 依赖函数、ASGI 中间件、`PUBLIC_REQUESTS`、`OPS_REQUESTS` |
| `backend/app/middleware/security_headers.py` | 纯 ASGI 统一安全响应头（CSP、nosniff、X-Frame-Options、Referrer-Policy、Permissions-Policy；HTTPS 时 HSTS），不重复已有头 | — | `SecurityHeadersMiddleware`、CSP 常量 |
| `backend/app/services/rate_limit.py` | 进程内存滑动窗口限流器（可注入时钟、线程安全）：登录按 IP+用户名失败锁定并可成功重置，注册按 IP 尝试计数 | 标准库 | `LoginLockoutLimiter`、`SlidingWindowLimiter`、全局 `login_limiter`/`register_limiter`、`clear_limiters` |
| `backend/app/database.py` | PostgreSQL 存储门面：账号与会话、档案文档、点库/点库备份/简历快照 JSONB 行读写与删除、对话会话辅助、LLM 用量写入与统计；保留既有同步/异步方法签名；`delete_user` 删除档案/点库/简历行（不删账号与 `point_library_backups`）；显式传入非法 id 抛 `PointLibraryException` | `config`、`app.db.*`、`exceptions`、`utils` | `Database`、`validate_user_id`、`insert_llm_usage`、`summarize_llm_usage` |
| `backend/app/db/` | 存储分层：`connection.py`（唯一导入 psycopg/psycopg_pool/Jsonb；线程安全连接池 min 1/max 10、`row_factory=dict_row`、`connect_timeout=5`；`get_connection()` 事务上下文、`close_database()`、`jsonb()`、`unique_violation_constraint()`；缺 URL/不可连抛固定错误不含连接串）、`ids.py`（`validate_user_id`/备份编码前缀）、`documents.py`（档案额外字段与旧档案转换）、`migrations.py`（版本化 SQL + advisory lock + `schema_migrations`）、`migrate.py`/`seed.py`（CLI 与幂等白名单 seed） | `config`、psycopg、标准库 | 连接池、JSONB 封装、迁移、seed、文档转换 |
| `backend/app/services/accounts.py`（账号服务位于 `services/` 与 `database.py` 协作） | 注册/登录/登出/改密/演示账号：bcrypt 哈希、用户名小写唯一、会话记录写入 `active_sessions` JSONB、密码版本递增并清空旧会话；账号治理：凭据无关的账号/事件视图、列表排序、`FOR UPDATE` 单事务的停用/解封/撤销全部会话/删除（`changed=false` 不写事件、删除清理 4 张业务表与账号行并保留事件、演示账号禁删）；启动同步演示账号时不解封人工停用账号 | `database`、`config`、`exceptions` | 账号服务函数（含 `list_accounts`、`list_account_events`、`disable_account`、`enable_account`、`revoke_account_sessions`、`delete_account`） |
| `backend/app/routes/` | 按能力分组的 HTTP 路由；开放路由与受保护路由分开挂载；`data_entry` 子包提供档案与旧经历接口；`admin_accounts.py` 提供 6 个运维面账号治理路由（`/api/admin/accounts`、`/api/admin/account-events` 与四个账号动作） | `modules`、`models`、`services`、`security` | HTTP 接口 |
| `modules/data_entry` | `ProfileService`（只更新发来字段、容错读取）、`ExperienceService`（旧经历读写、`/api/experience/structure` 导入抽取与清洗） | `database`、`models`、`services/llm_gateway` | `ProfileService`、`ExperienceService` |
| `modules/point_library` | 项目与经历点的增删改查、状态转换、来源保护、版本与历史、回滚、旧经历迁移；写入时调用标签归一与待归位 | `database`、`models`、`tag_vocabulary`、`exceptions` | `PointLibraryService`、`migrate_experiences` |
| `modules/tag_vocabulary` | 内置词表加载与启动校验、归一、待归位清单、自定义标签、迁移计划指纹与备份确认 | `models`、`exceptions` | 词表查询、`normalize_tags`、pending 与 migration 函数 |
| `modules/resume_structure` | 场景模板加载校验、按场景从档案与点库组装简历模块、时间倒序排序、提示码 | `data_entry`、`point_library`、`models`、`exceptions` | `build_structure`、`get_templates` |
| `modules/resume_selection` | 提取 JD 要求并做两层选点（项目 → 点）、结果清洗与告警；只读 | `point_library`、`resume_structure`、`llm_gateway`、`models` | `select` |
| `modules/gap_fill` | 缺口追问、回答判断、补点清洗与数字防编造校验、写入 `suggested` 点 | `point_library`、`llm_gateway`、`models` | `ask`、`answer` |
| `modules/resume_snapshot` | 冻结所选内容为快照、草稿修改、投递、淘汰、同步点库、复制、删除 | `database`、`resume_structure`、`models` | `resume_snapshot.service` 函数 |
| `modules/resume_export` | 从快照渲染 `markup`/`text` 文本，不读点库和档案 | `models` | `render` |
| `services/llm_gateway.py` | 业务唯一 LLM 入口：`structured`、`text`、`text_sync`、`check_connection`；用途超时与重试、四类失败分类、调用脱敏与用量记录 | `llm_purposes`、`llm_service`、`llm_redact`、`llm_usage`、`config` | 网关函数与 `GatewayError` |
| `services/llm_purposes.py` | 用途表默认值与环境变量覆盖、启动校验、未知/退役用途拒绝 | `pydantic` | `get_purpose`、`structured` 等读取的用途配置 |
| `services/llm_service.py` | 按 `settings` 创建并缓存 OpenAI 兼容客户端、JSON 内容提取 | `openai`、`config` | 客户端获取与 `reset_clients` |
| `services/llm_redact.py`、`services/llm_usage.py` | 日志密钥脱敏；用量行写入 PostgreSQL `llm_usage_events` 与统计（`summarize` 结构不变） | `config`、`database` | `redact`、`record`、`summarize` |
| `services/model_config.py` | 校验后的模型配置原子写入 `.env`、同步 `settings` 与客户端；清除密钥 | `config`、`llm_service` | `save_config`、`clear_api_key` |
| `backend/app/models/` | 各能力的 Pydantic 请求、响应与存储模型 | `pydantic` | 数据类型 |
| `frontend/src/app/` | 页面：`/` 首页与模型配置弹窗（含进入账号管理页入口）；`/login`、`/register`；`/resumes` 我的简历管理页；`/workspace` 工作区（录入、手动选点、快照、导出与 AI 增强）；`/admin/accounts` 运维面账号管理页（不包 `SessionGate`） | `components`、`hooks`、`lib`、`types` | 用户界面 |
| `frontend/src/components/` | `AdminTokenGate`（401 输入令牌、503 提示）、`ModelConfigModal`、`admin-accounts-view`（账号列表/治理事件、停用/解封/撤销/删除对话框与内联错误、监听 `storage` 令牌变化重载）、`ui/` 下的 shadcn 组件 | Radix UI、lucide-react | React 组件 |
| `frontend/src/lib/` | `api-client`（统一请求、附带会话/管理令牌、`face="admin"` 运维面方法与 401/503/429 处理，含 6 个账号治理方法）、`api-base`（`NEXT_PUBLIC_API_URL` 未设置/空值解析）、`api-error`（错误提示与 429 等待秒数）、`admin-token`（localStorage `fluxcv_admin_token`）、`session`（登录会话）、`storage`（当前用户）、`resume-source`、`plain-text-to-source` 等 | `types` | 前端辅助函数 |
| `frontend/src/hooks/useModelConfig.ts` | 读取/保存/清除服务端模型配置；删除旧 `fluxcv_model_config` 本地副本 | `api-client`、`types` | React hook |
| `frontend/src/types/index.ts` | 前端数据类型，与后端模型手工对应 | — | TypeScript 类型 |

## 数据流

1. **身份与令牌**：用户通过 `/login` 或 `/register` 获取登录会话（JWT），保存在 `lib/session` 并在业务请求中作为 `Authorization: Bearer <token>` 发送；服务端 `AuthGate` 会话面校验后把 `user_id` 注入请求状态，写接口再检查路径/请求体 `user_id` 与会话身份一致；令牌校验同时检查账号 `status`，停用或删除账号的旧 JWT 立即 401。`lib/storage` 保留当前用户辅助读取；管理令牌存在 localStorage `fluxcv_admin_token`，由 `api-client` 仅附加到运维面请求（`face="admin"` 方法）；运维面 401 派发事件打开 `AdminTokenGate` 输入框，503 且错误码为 `ADMIN_TOKEN_NOT_CONFIGURED` 时显示配置提示；`/admin/accounts` 页面直接监听 `storage` 事件以在同标签或跨标签令牌保存/清除后重新加载并清理对话框状态，其 401/503 不清除业务登录会话、不跳业务登录页。`NEXT_PUBLIC_API_URL` 未设置时用 `http://localhost:8000`，显式空值用同源相对路径（生产 Caddy 同源）。模型配置由服务端 `.env` 管理，前端不保存 API 密钥，加载时删除旧键 `fluxcv_model_config`。
2. **档案与旧经历**：`Database` 读写 `user_profiles` 表（`user_id` 主键、`profile` JSONB 文档，导入模块不连库）；读取档案时与旧经历合并；写档案、写/删旧经历时 upsert 文档行。`seed_demo_data` 用 `legacy_profile_document` 转换白名单演示档案并按 `ON CONFLICT DO NOTHING` 写入。删除用户（`DELETE /api/profile/{user_id}`）会移除该用户的档案、点库和简历快照行（三项互不影响，任一项失败不跳过其余），不删除 `accounts` 账号行，也不删除 `point_library_backups`；运维面 `POST /api/admin/accounts/delete` 则在单事务中删除账号与四张业务表行（`user_profiles`、`point_libraries`、`point_library_backups`、`resume_snapshots`）并新增一条保留的治理事件。仅大小写不同的 `user_id` 是不同主键行。
3. **点库与标签**：点库存于 `point_libraries` 表（`user_id` 主键、`data` JSONB：`schema_version`、`projects`、`points`、`history`、`migrated_experience_ids` 及标签待归位状态）。每次写入同步完成读、改、写（门面以单条 `INSERT ... ON CONFLICT DO UPDATE` upsert）；JSONB 不保留对象键序，点库服务读取时按 `created_at` 恢复项目与点创建顺序，`_now()` 保证同进程时间戳递增。点标签在写入前经内置词表与自定义标签归一，未命中项记入待归位清单；标签迁移先 `INSERT` 一条 `point_library_backups` 备份行（同名冲突同事务尝试 `-2`..`-5`，耗尽抛 `OSError` 映射 500 `BACKUP_FAILED`，失败不落库）再按指纹确认写入。
4. **简历结构、选点与补点**：`resume_structure` 只读档案与点库生成有序模块；`resume_selection` 与 `gap_fill` 通过统一网关调用 LLM，选点只读返回，补点在 `proposed` 时向点库写入 `suggested`、来源 `ai` 的点；导入抽取只返回预览，用户保存时才按条创建 `draft` 点。
5. **简历快照与导出**：创建快照时把选中的项目/点副本和档案模块内容写入 `resume_snapshots` 表（`user_id` 主键、`data` JSONB），此后读取、同步、复制、投递、淘汰只操作该行；JSONB 不保留对象键序，快照列表按 `created_at` 倒序恢复“最新保存在前”。导出从快照内容纯函数渲染，不读点库和档案，不调用 LLM。
6. **LLM 调用链**：业务模块 → `llm_gateway`（读取 `llm_purposes` 用途配置）→ `llm_service` 客户端 → OpenAI 兼容接口；失败经脱敏日志记录并按四类错误抛出，每次调用向 `llm_usage_events` 插入一行结构化元数据（不记录提示词、回答和密钥；写入失败只记日志）。模型配置保存或清除后调用 `reset_clients` 使后续调用读取新值。

## 实体与关系

- 一位**求职者**以一个 `user_id` 标识，拥有一份**档案**、一个**点库**和若干份**简历快照**；**账号**保存在 `accounts` 表（`username_lower` 主键、`user_id` 唯一、`username`、bcrypt `password_hash`、`password_version`、`active_sessions` JSONB、`is_demo`、`created_at`、`status` 默认 `active`、`disabled_at`、`disabled_reason`），注册时生成 `user_` 前缀随机 `user_id`；演示账号的 `user_id` 固定为 `user_demo_showcase`。账号治理动作产生的**治理事件**保存在 `account_events` 表（`id` 自增、`user_id`、`username`、`action` = `disable`/`enable`/`revoke_sessions`/`delete`、`reason`、`created_at`），无外键，账号删除后事件保留。账号与用户数据通过 `user_id` 关联（应用层维护，不设外键级联；删除用户不删除账号与 `point_library_backups`）。完整持久化共 9 张表：`accounts`、`account_events`、`user_profiles`、`point_libraries`、`point_library_backups`、`resume_snapshots`、`chat_sessions`、`llm_usage_events`、`schema_migrations`；`chat_sessions.data` 保存旧辅助会话 JSON 文档。
- **档案**包含基本信息、教育经历、旧经历、技能、荣誉、求职意向、证书与语言、自我评价和默认场景；旧经历保留用于迁移，新流程以点库为主。
- **点库**包含多个**项目**，每个项目包含多个**经历点**；每个经历点属于一个项目，具有点状态、来源、版本和若干历史版本。项目的类型在场景模板中决定它归入哪个经历模块或被隐藏。
- 经历点的**标签**归一为内置词表的标准标签或该用户的自定义标签；未命中项进入该用户的待归位清单。**场景**（`internship`、`campus_recruit`、`social_recruit`）的模板定义模块顺序、项目类型映射与教育详情开关。
- **简历快照**保存所选项目与经历点的副本、档案模块、职位描述（可空）和场景；已投递时另有投递记录。快照状态为草稿、已投递或已淘汰；任何状态都可复制为新草稿，只有草稿可修改标题/JD 和同步点库。
- **JD 匹配选点**从职位描述提取 JD 要求并据此从点库选项目和点；未覆盖要求可交给**缺口追问补点**生成建议点；**导入抽取**从经历原文生成项目和点草稿；**AI 草稿审阅**把草稿或建议点确认后才能进入手动选点、简历结构和快照。
- 已退役的旧概念（JD 分析结果、匹配度/匹配结果、能力缺口、缺口补全、定制简历、简历评估、优化任务、优化会话）不再有对应模块、路由或 LLM 用途，见 `legacy-cleanup` 规格。

## 接口契约

后端只提供 HTTP JSON 接口，统一挂 `/api` 前缀（另有根路径 `/health`），没有版本前缀。错误格式：`FluxCVException` 子类返回各自状态码与 `{status: "error", code, message, details}`（可带额外响应头，如 429 的 `Retry-After`）；`HTTPException` 返回 `{status: "error", code: "HTTP_ERROR", message}`；未预期异常返回 500 `{status: "error", code: "INTERNAL_ERROR", message}`。配置接口使用自定义路由类把请求校验错误映射为固定中文 422 消息，不回显提交的密钥；其他接口的请求体校验使用 FastAPI 默认 422 格式。`POST /api/config` 等配置接口成功时返回 `success` 字段。所有响应带 `production-deployment` 规定的安全响应头。

**访问控制**：`PUBLIC_REQUESTS` 之外的请求由 `AuthGate` 按面区分：运维面路径（`GET/POST /api/config`、`DELETE /api/config/api-key`、`POST /api/test-connection`、`GET /api/profiles`、`GET /api/admin/accounts`、`GET /api/admin/account-events`、`POST /api/admin/accounts/{disable,enable,revoke-sessions,delete}`，共 11 条精确路径）要求管理令牌，未配置 `FLUXCV_ADMIN_TOKEN` 返回 503 `ADMIN_TOKEN_NOT_CONFIGURED`，缺失或不匹配返回 401 `UNAUTHORIZED`；其余 `/api` 业务路径要求有效登录会话，未配置 `FLUXCV_JWT_SECRET` 返回 503 `AUTH_NOT_CONFIGURED`，缺失/过期/不匹配返回 401 `UNAUTHORIZED`；未知路径默认拒绝。开放请求：`GET /health`、`GET /api/health`、`POST /api/auth/register`、`POST /api/auth/login`、`GET /api/tags/vocabulary`、`GET /api/scenarios`、`GET /uploads/logos/{filename}`、`GET /docs`、`GET /docs/oauth2-redirect`、`GET /redoc`、`GET /openapi.json`（OPTIONS 预检交给 CORS 中间件）。登录/注册在凭据校验前检查限流，超限返回 429 `RATE_LIMITED`、`Retry-After` 与 `details.retry_after`。

| 能力 | 接口 | 主要调用方与说明 |
|---|---|---|
| 账号与认证 | `POST /api/auth/register`、`POST /api/auth/login`（公开）；`POST /api/auth/logout`、`POST /api/auth/change-password`（会话） | 登录/注册页与会话门；注册即登录；统一 401 文案不泄露账号是否存在；停用账号登录按凭据错误 401 并计入限流；限流 429 见 `user-auth` 与 `production-deployment` 规格 |
| 账号治理（运维面） | `GET /api/admin/accounts`；`GET /api/admin/account-events?limit=`；`POST /api/admin/accounts/{disable,enable,revoke-sessions,delete}` | `frontend/src/components/admin-accounts-view`（`/admin/accounts`，管理令牌）；列表与事件只返回白名单字段；四动作单事务并写 `account_events`；演示账号禁删（409 `DEMO_ACCOUNT_PROTECTED`），账号不存在 404 `ACCOUNT_NOT_FOUND`；错误码与字段见 `account-governance` 规格与 `backend/API.md` 第 11 节 |
| 健康与配置 | `GET /api/health`（开放）；`POST /api/test-connection`；`GET /api/config`；`POST /api/config`；`DELETE /api/config/api-key` | 首页模型配置弹窗与 `ModelConfigModal`；`GET /api/config` 只返回 `has_api_key`，不回显密钥；连接测试可带临时 `api_key`/`base_url`/`model` 不落盘；`POST /api/config` 写 `.env`，省略或空白密钥不覆盖已有密钥 |
| 档案与旧经历 | `GET /api/profiles`；`GET/POST/DELETE /api/profile/{user_id}`；`POST /api/experience/structure`（静态路由）；`GET/POST /api/experience/{user_id}`；`DELETE /api/experience/{user_id}/{experience_id}` | 当前前端只调用 `POST /api/experience/structure`（导入抽取）；其余保留接口用于旧档案读写、删除级联、迁移来源与既有规格 |
| 点库 | `GET/POST /api/points/{user_id}/projects`；`PATCH/DELETE /api/points/{user_id}/projects/{project_id}`；`POST /api/points/{user_id}/migrate`；`GET/POST /api/points/{user_id}`；`GET/PATCH/DELETE /api/points/{user_id}/{point_id}`；`POST /api/points/{user_id}/{point_id}/status`；`GET /api/points/{user_id}/{point_id}/history`；`POST /api/points/{user_id}/{point_id}/rollback` | 工作区录入、选点、草稿审阅与迁移；项目路由先于 `/{point_id}` 注册；错误如 `INVALID_USER_ID`、`PROJECT_NOT_FOUND`、`POINT_NOT_FOUND`、`POINT_PROTECTED`、`INVALID_STATUS_TRANSITION`、`VERSION_CONFLICT`、`PROJECT_NOT_EMPTY` |
| 场景与简历结构 | `GET /api/scenarios`（开放）；`GET /api/resume-structure/{user_id}?scenario=` | 场景模板与只读简历模块组装；缺少场景返回 `SCENARIO_REQUIRED`，非法用户 id 返回 `INVALID_USER_ID` |
| 选点与补点 | `POST /api/resume-selection/{user_id}`；`POST /api/gap-fill/{user_id}/questions`；`POST /api/gap-fill/{user_id}/answer` | 工作区 AI 增强；选点只读；补点 `proposed` 时写入点库；LLM 未配置返回 503 `LLM_NOT_CONFIGURED`，失败返回 502 `LLM_FAILED` 且 `details.reason` 只给分类 |
| 简历快照 | `POST /api/resumes/{user_id}`；`GET /api/resumes/{user_id}`；`GET/PATCH/DELETE /api/resumes/{user_id}/{resume_id}`；`POST /api/resumes/{user_id}/{resume_id}/submit`、`/archive`、`/sync`、`/copy` | 工作区快照管理；错误如 `RESUME_NOT_FOUND`、`INVALID_SELECTION`、`RESUME_STATUS_CONFLICT`、`APPLICATION_INCOMPLETE` |
| 导出 | `GET /api/resumes/{user_id}/{resume_id}/export?format=markup\|text` | 工作区导出；`format` 缺失或非法返回 422；任何状态可导出；不调用 LLM |
| 标签 | `GET /api/tags/vocabulary`（开放）；`GET /api/tags/{user_id}`；`POST /api/tags/{user_id}/custom`；`POST /api/tags/{user_id}/pending/{raw:path}/resolve`；`POST /api/tags/{user_id}/migration/preview`；`POST /api/tags/{user_id}/migration/confirm` | 词表查询、自定义标签、待归位处理与现有点标签迁移；词表路由在受保护 `/{user_id}` 之前挂载，避免 `vocabulary` 被当作 user_id |

**数据格式**：接口请求/响应模型以 `backend/app/models/` 为准，字段长度、清洗规则与错误码以 `.viberigor/specs/` 对应能力为准；前端 `frontend/src/types/index.ts` 与 `api-client.ts` 手工对应这些契约。持久化：结构化表 `accounts`（用户名小写唯一、bcrypt 哈希、会话版本、`active_sessions` JSONB、`is_demo`、`status`、`disabled_at`、`disabled_reason`）、`account_events`（治理事件）与 `llm_usage_events`（用量元数据）；JSONB 文档表 `user_profiles.profile`、`point_libraries.data`、`point_library_backups.data`、`resume_snapshots.data`、`chat_sessions.data`；`schema_migrations` 保存已应用迁移版本（当前版本 2）。文件产物为 `DATA_DIR/uploads/logos/<random>.<ext>`，`DATA_DIR` 同时是演示 seed JSON 来源。已被依赖、不能随意改动的入口：前端 `api-client` 使用的接口路径与字段、后端测试锁定的响应与错误码、`.env` 变量名、localStorage 键名、同源相对 API 路径约定与 `/workspace` 的 `?tab=` 参数。

## 工程约定

- 后端分层为 `routes → modules → services / models / security / database`，`database.py` 内部委托 `app/db/*`（`connection`/`ids`/`documents`/`migrations`）；`app/db/*` 不导入 `app.database`/`app.services`/`app.modules`/`app.routes`；psycopg 只在 `app/db/connection.py` 导入。路由先注册静态路径再注册动态路径（如 `/api/experience/structure` 先于 `/api/experience/{user_id}`，`/api/resume-structure` 与 `/api/tags/vocabulary` 开放路由先于同前缀的受保护动态路由）。
- 点库和简历快照的写操作在一次同步读-改-写中完成，方法之间不插入 `await`，依赖单进程 asyncio 保证同一用户的写入不交错；存储层每次调用 `get_connection()` 在一个事务内执行单条 upsert/删除，异常回滚不覆盖旧行。JSONB 不保留对象键序，点库服务按 `created_at` 恢复项目/点创建顺序、快照服务按 `created_at` 倒序保持“最新保存的在前”，两服务 `_now()` 保证同进程时间戳严格递增。配置与 `.env` 写入仍用临时文件 + `fsync` + `os.replace` 原子替换。
- 数据库连接池进程内惰性创建（`min_size=1,max_size=10`、`row_factory=dict_row`、`connect_timeout=5`），模块导入不连库；`FLUXCV_DATABASE_URL` 缺失/空白/不可连快速失败，错误与日志只含固定文案，不泄露连接串或密码；应用关闭时 `close_database()` 关闭池。启动 `ensure_schema()` 在 advisory lock 下执行版本化 SQL 与 `schema_migrations` 记录，按开关执行幂等 seed，再同步演示账号。
- 后端启动时校验用途表环境变量、内置标签词表与场景模板配置，校验失败拒绝启动；`main.py` 导入时也会执行用途表与词表校验。
- 前端使用 Next.js 16 App Router、`src/components/ui/` 下的 shadcn 组件与 `@/*` 路径别名；根布局挂 `AdminTokenGate`；工作区四个核心 tab 通过 `?tab=` 保持当前入口，AI 增强区域只在本地有管理令牌且服务端 `GET /api/config` 返回 `has_api_key=true` 时显示，并随令牌变化事件重新判断。`/admin/accounts` 页面不包 `SessionGate`，使用管理令牌与 `AdminTokenGate` 的 401/503 提示，并监听 `storage` 事件处理跨标签令牌变化。登录/注册页对 429 内联显示统一消息与等待秒数并保留输入。
- 生产部署文件：`docker-compose.yml`（`postgres:18-alpine` 服务：`fluxcv` 用户/库、密码来自根 `.env` 的 `POSTGRES_PASSWORD`、命名卷 `postgres-data:/var/lib/postgresql`、healthcheck、不发布 5432、日志轮转；backend `depends_on` 等 postgres healthy、注入 `FLUXCV_DATABASE_URL` 与 `FLUXCV_SEED_DEMO_DATA=true`、仅 `expose`、单 worker、健康检查、日志轮转、`backend-data` 卷保存文件产物/seed 源与 `deploy/config` 绑定；caddy 等待 backend 健康）、`backend/Dockerfile`（非 root UID 10001、`uvicorn --workers 1 --proxy-headers --forwarded-allow-ips=*`、无 reload）、`deploy/caddy/Dockerfile`（Node 22 以空 `NEXT_PUBLIC_API_URL` 构建前端）、`deploy/caddy/Caddyfile`（自动 HTTPS、同源代理、安全头）；备份/恢复为数据库的 `tools/backup-db.sh`/`tools/restore-db.sh`（本地 URL 或 Compose postgres 模式；仅恢复空目标库；校验和与单事务）和文件产物的 `tools/backup-data.sh`/`tools/restore-data.sh`（只覆盖 `DATA_DIR`）；部署步骤、恢复演练与未验证项见 `README.md`。
- 前后端类型没有生成或自动校验机制，改一边时要核对另一边、`api-client` 和正式规格。
- 命令与检查入口见 `.viberigor/workflow/engineering.md` 的“项目命令与文档位置”和 `.viberigor/rules/project.md` 的验证矩阵；提交信息格式由 `tools/check-commit-msg.sh`、本地 `tools/git-hooks/commit-msg` 与 CI `commit-messages` job 约束。
- 密钥边界：API 密钥只在服务端 `.env`（生产 `deploy/config/.env`）或单次连接测试的临时参数中，不进入响应、错误详情、日志、用量记录或浏览器存储；管理令牌比较使用常量时间且不回显；`FLUXCV_DATABASE_URL` 与数据库密码不进入错误响应、日志或脚本输出；`backend/data/` 只放演示 JSON 供 seed；`deploy/config/`、`backups/`、`.env*` 与运行数据均被忽略。

## 测试策略

- **后端单元与接口测试**：`cd backend && ./venv/Scripts/python -m pytest -q tests`（需真实 PostgreSQL 测试库；conftest 只读取 `FLUXCV_TEST_DATABASE_URL`，未设置时默认 `postgresql://postgres@127.0.0.1:5432/fluxcv_test`，库名必须以 `_test` 结尾否则拒绝运行，绝不读取 `FLUXCV_DATABASE_URL`；会话开始应用迁移，每个测试前 `TRUNCATE` 8 张业务表（含 `account_events`）并保留 `schema_migrations`，会话结束关闭连接池）。`account-governance` 基线为 2026-12-29 1706 passed、1 skipped；更早基线与条件跳过项见 `../context/baseline.md` 与各变更 `verification.md`。覆盖特征测试、账号/登录会话/两层门、账号治理列表/事件/四动作/演示账号保护/停用登录拒绝与限流、登录注册限流、安全响应头、LLM 网关/用途/脱敏/用量/配置、点库与迁移/备份、标签词表/归一/迁移/路由、简历结构/选择/快照/导出、档案、缺口补点、导入抽取、工作区 AI 流程、旧接口删除面、PostgreSQL 迁移 v1→v2/CRUD/隔离/seed 与备份恢复脚本。LLM 调用全部打桩或走无 Key 路径；`DATA_DIR` 指向临时目录，不读写 `backend/data/`（seed 测试只读复制演示文件到临时目录）。
- **前端静态检查**：`npx tsc --noEmit`、`npm run lint`（ESLint 9 扁平配置，0 错误 0 警告）、`npm run build`，2026-12-28 在 Next.js 16 下均通过，静态导出包含 `/`、`/login`、`/register`、`/resumes`、`/workspace` 与 `/_not-found`；`frontend/dist` 为忽略产物，不再还原或入库。
- **浏览器 QA**：没有自动化 E2E 或前端测试框架（`workspace-ai` 设计 D8 明确不新增，`plain-text-to-source` 等纯函数用独立 Node 测试）；在临时 `FLUXCV_ENV_FILE`、临时 `DATA_DIR`、隔离测试 PostgreSQL 库、本地 OpenAI 兼容桩和隔离后端/静态前端/带 CSP 代理下人工或用临时 Playwright 脚本走验收路径，证据记在各归档变更的 `verification.md`。
- **流水线与提交检查**：`.github/workflows/ci.yml` 在 push/PR 运行 `backend`（`services.postgres` 使用 `postgres:18-alpine` 并带健康检查，job env 设置 `FLUXCV_TEST_DATABASE_URL=postgresql://fluxcv:fluxcv_ci_password@127.0.0.1:5432/fluxcv_test`、不设置 `FLUXCV_DATABASE_URL`；步骤为安装依赖、`pip-audit`、pytest）、`frontend`（`npm ci`、`tsc`、`lint`、`build`、`npm audit --omit=dev --audit-level=high`）与 `commit-messages`（`tools/check-commit-msg.sh --range`，push 新分支回退 `HEAD~1..HEAD`）；本地已启用 commit-msg hook。容器构建、Compose postgres 服务启动与 `postgres:18-alpine` digest 首次拉取、`caddy validate`、公网 ACME 与远端 CI 首跑在本机未验证（无 Docker/Caddy），以等价静态检查、本地 uvicorn 生产参数启动与本地 PostgreSQL 18.6 临时实例验证；`tests/test_backup_db_scripts.py` 的真实 PG 工具用例在缺 PostgreSQL 18 客户端时显式 skip。
- 已知失败、历史漏洞和覆盖缺口记录在 `../context/baseline.md`：Windows 跳过的 POSIX 权限用例、CI runner 缺 PG 18 客户端时条件跳过的备份恢复脚本真实工具用例、无前后端契约自动校验、无前端自动化测试；前端依赖审计为 0 vulnerabilities，后端 `pip-audit` 结果见 `baseline.md`。

## 兼容约束与已确认的决策

- 必须保持：`PUBLIC_REQUESTS` 之外的 `/api` 默认拒绝及两层门隔离（管理令牌不能访问业务路由、会话不能访问运维面）；前端与测试依赖的接口路径、请求/响应字段和错误码（新增仅 429 `RATE_LIMITED`）；场景模板与用途表的配置格式及启动校验；`.env` 变量名（`FLUXCV_API_KEY`、`FLUXCV_BASE_URL`、`DEFAULT_MODEL`、`INSTRUCTOR_MODEL`、`FLUXCV_ADMIN_TOKEN`、`FLUXCV_JWT_SECRET`、`FLUXCV_ACCESS_TOKEN_EXPIRE_DAYS`、`FLUXCV_DEMO_ACCOUNT_*`、`FLUXCV_LOGIN_MAX_FAILURES`、`FLUXCV_LOGIN_FAILURE_WINDOW_SECONDS`、`FLUXCV_LOGIN_LOCKOUT_SECONDS`、`FLUXCV_REGISTER_MAX_ATTEMPTS`、`FLUXCV_REGISTER_WINDOW_SECONDS`、`CORS_ORIGINS`、`FLUXCV_DATABASE_URL`、`FLUXCV_SEED_DEMO_DATA`、`DATA_DIR`、`FLUXCV_ENV_FILE`、`LLM_PURPOSE_*`；Supabase 配置变量已移除，不再被读取）；PostgreSQL 9 张表结构与 JSONB 文档语义（含账号状态列与 `account_events`、`schema_version` 与各 JSON 文档字段；JSONB 键序不保证，项目/点/快照顺序由 `created_at` 恢复）；既有 `DELETE /api/profile/{user_id}` 只删档案/点库/简历行且幂等的语义不变；`DATA_DIR` 仅沉淀文件产物（`uploads/logos` 随机文件名与扩展名规则）与演示 seed JSON 格式；localStorage 键 `fluxcv_admin_token`、`fluxcv_current_user`；`NEXT_PUBLIC_API_URL` 未设置回退本地地址、显式空值为同源相对路径；工作区四个核心入口在无 Key 时可用，AI 区域不得改变核心入口与 `?tab=` 行为；旧页面 `/chat`、`/onboarding`、`/resume`、`/warehouse` 和旧接口不得重新引入。
- 已确认的主要决策写入各归档变更的 `design.md` 与正式规格：LLM 统一网关与用途表（`llm-management`）、管理令牌/会话两层默认拒绝与 CORS 白名单（`api-access-control`）、核心工作区与快照冻结语义（`core-workspace`、`experience-point-library`、`resume-snapshot`、`account-governance`）、工作区 AI 增强入口与导入/审阅规则（`workspace-ai`）、旧接口与旧页面清理（`legacy-cleanup`）、生产发布底座（`production-deployment`：仓库卫生、Next 16、限流、安全头、Compose+Caddy、备份恢复、CI）、PostgreSQL 存储（`postgres-storage`：单实例 PostgreSQL 18、启动迁移与幂等 seed、psycopg 隔离在 `app/db/connection.py`、JSONB 顺序修复、Compose postgres 服务、数据库备份恢复脚本、测试库 `_test` 隔离、CI PostgreSQL service）。
- 项目目前没有单独的 ADR 目录（`.viberigor/artifacts/project/architecture/decisions/` 不存在），历史决策以归档变更的设计与正式规格为准；是否补录 ADR 待负责人决定。
- 已知限制与历史问题见 `.viberigor/issues.md`：I-014（`INVALID_USER_ID` 回显完整 id，详情截断到 64 字符）、I-016（前端 422 校验消息显示 `[object Object]`）、I-011（读取档案旧字段导致 500）已在执行段 27 修复，I-005/I-008 核实已失效；I-013/I-020 原为旧本地文件存储下大小写变体/`user_` 前缀别名共用文件名的问题，现存储按 `user_id` 精确主键区分不同用户，不再以文件名共享。`backend/API.md`/`README.md`/`项目说明文档.md` 与首页文案已在执行段 20 更新（I-017–I-019）。
