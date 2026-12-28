# Proposal

## Why

变更 A 已交付 To C 小规模公网首发的发布底座，但业务数据仍全部落在本地 JSON 文件（`DATA_DIR`）：

- `accounts.json` 每次全量读改写、用户档案散落为 `user_*.json`、点库/简历快照各自一个文件、用量为追加 JSONL；并发写入只能依赖单进程事件循环内“无 await”的约定，跨文件（如删除用户）无法保证一致性，也没有数据库级唯一约束和事务；
- 备份脚本只能整目录打包，无法得到事务一致的数据库快照，后续账号治理（C）、积分计费（D）、Demo（E）、投递管理（F）都需要按用户/时间查询与约束；
- 旧本地 JSON 运行数据与仓库内演示数据混在同一目录，容易把本地试运行数据带到线上。

不做这一步，后续所有依赖数据库查询、约束、事务和计费的变更都没有可靠存储基础。

## Classification

- **Type**: refactor（存储层迁移：本地 JSON/内存存储 → PostgreSQL）
- **Level**: L4（C4 系统级：跨账号、档案、点库、简历快照、用量与部署/备份/CI；R3 涉及持久化数据结构与已有数据/行为兼容）。设计必须包含迁移顺序、兼容窗口、停止条件与回退路径。

## What Changes

1. **PostgreSQL 接入与连接管理**
   - 新增 `FLUXCV_DATABASE_URL`（进程环境或 `FLUXCV_ENV_FILE` 提供，不在日志中输出凭据）；后端启动时校验连接并执行迁移，连接不可用或未配置时快速失败（给出可诊断错误，不泄露连接串）。
   - 使用 `psycopg` v3 + 连接池（`psycopg[binary,pool]`）；`psycopg` 只在 `app/db/` 封装（`app/db/__init__.py` 留空、依赖方向 `routes → modules → services / database → app.db.*`），业务模块仍经 `app/database.py` / `app/services/accounts.py` / `app/services/llm_usage.py` 访问数据。
   - 移除未使用的 Supabase 客户端、配置字段与依赖（`supabase` 依赖、`SUPABASE_URL/KEY`、`has_supabase`），避免两套存储入口；`DATA_DIR` 保留为文件产物目录（`uploads/logos`、演示数据种子来源）。
2. **表结构与迁移机制**
   - 初始迁移（版本 1）创建：`schema_migrations`、`accounts`（`username_lower` 主键、`user_id` 唯一）、`user_profiles`（每用户 JSONB 档案）、`point_libraries`（每用户 JSONB 点库）、`point_library_backups`（标签迁移前备份行）、`resume_snapshots`（每用户 JSONB 快照）、`chat_sessions`（JSONB）、`llm_usage_events`（结构化列 + 索引）。
   - 迁移 runner：事务内对全部迁移加 PostgreSQL advisory lock，按版本号记录 `schema_migrations`，已应用的跳过；每个迁移与版本记录同一事务提交，失败整体回滚。启动（lifespan）自动执行；另提供 `python -m app.db.migrate` 供运维手动执行。
3. **各业务存储迁移到 PostgreSQL**
   - 账号：`username_lower` 主键 + `user_id` 唯一约束保证大小写折叠唯一性；`active_sessions` 为 JSONB 数组，`record_session`/`remove_session`/`set_password`/`ensure_demo_account` 使用原子 SQL / 事务，保留 bcrypt、`password_version`、改密清空会话、演示账号幂等同步等既有行为；重复注册由数据库唯一约束兜底返回 `USERNAME_TAKEN`。
   - 用户档案、点库、简历快照、聊天会话：每用户一行 JSONB 文档，保持现有读写语义与同步/异步签名（点库与快照的同步读-改-写仍在单事件循环调用间原子完成；JSONB 单行 upsert 原子替换，失败保留旧值）。
   - 点库备份：`backup_point_library` 把当前点库文档写入 `point_library_backups`（保留返回名称与“失败抛 `OSError`、调用方不得写入”的语义），不再写 `point_library/backups/` 文件。
   - 用量：`llm_usage.record` 改为写 `llm_usage_events` 行（失败只记 warning、不抛给调用方）；`summarize` 改为 SQL 聚合且返回字段形状不变（`calls`/`prompt_tokens`/`completion_tokens`）。
   - `delete_user` 保留既有对外行为：非法 user_id 记 warning 返回 True 且不触碰数据；档案、点库、快照删除相互隔离；不删除账号记录（账号治理留待变更 C）。`get_all_profiles` 从数据库按 `user_id` 排序返回。
4. **演示数据重新导入**
   - 生产不迁移本地 JSON 运行数据（`accounts.json`、运行用户档案、点库、简历快照、`llm_usage.jsonl` 均不进入数据库）；从空库 + 仓库跟踪的演示数据开始。
   - 新增 `app/db/seed.py` 与 `python -m app.db.seed`：只读取白名单演示文件（`user_demo_*.json`、`user_fullstack_001.json`、`user_foauujth.json` 与 `chat_sessions.json`），`user_id` 依次取顶层 `user_id`、`user_profile.user_id` 或文件名主干（现有 6 个演示文件顶层 `user_id` 均合法且与文件名一致，全部可导入；解析顺序保留作健壮性），转换为现有档案文档结构；幂等插入（`ON CONFLICT DO NOTHING`，重复执行不改已有数据）。
   - `FLUXCV_SEED_DEMO_DATA`（默认 false）开启时在启动阶段迁移之后执行 seed；Compose 生产配置开启；`ensure_demo_account` 仍按既有开关创建演示账号。
5. **测试基线与测试改造**
   - `tests/conftest.py` 改为连接测试 PostgreSQL：读取 `FLUXCV_TEST_DATABASE_URL`（未设置时默认本机 `postgresql://postgres@127.0.0.1:5432/fluxcv_test`，绝不回退到 `FLUXCV_DATABASE_URL`），强制库名以 `_test` 结尾以防误清业务库；会话开始时执行迁移，每个测试前 `TRUNCATE` 全部业务表隔离；禁用真实网络与真实 LLM 的既有约束保持。
   - 把直接读写 JSON 文件布局的测试改为等价数据库断言/夹具（通过生产存储接口或测试 SQL 助手验证数据库行），保留既有行为断言；新增迁移幂等、表结构约束、数据库失败保留旧值、演示数据 seed 幂等与白名单、启动缺配置/不可连接失败、备份恢复（真实 `pg_dump`/`pg_restore`）测试。
6. **部署、备份恢复与 CI**
   - `docker-compose.yml` 新增 `postgres` 服务（postgres 18 镜像、named volume、`pg_isready` 健康检查、仅 Compose 内网、不发布宿主端口），backend 依赖其健康，注入 `FLUXCV_DATABASE_URL` 与 `FLUXCV_SEED_DEMO_DATA=true`；`deploy/config.env.example`、`backend/.env.example`、README 补数据库配置与本地初始化步骤。
   - 备份恢复：保留 `tools/backup-data.sh` / `tools/restore-data.sh` 处理 `DATA_DIR` 文件产物（uploads 等）；新增 `tools/backup-db.sh [BACKUP_DIR]`（`pg_dump --format=custom` + SHA-256 成对原子落盘并拒绝覆盖，`FLUXCV_DATABASE_URL` 非空走本地 `pg_dump`，否则在仓库根走 `docker compose exec postgres`）与 `tools/restore-db.sh <DUMP> <TARGET_URL>`（单一 URL 模式；强制要求 `<DUMP>.sha256` 存在且匹配、用 `psql` 检查目标库 public 表数为 0、`pg_restore --no-owner --no-privileges --exit-on-error --single-transaction` 恢复到空库，不覆盖已有对象，失败不留半恢复状态），README 更新 Compose 备份/恢复步骤（含 `docker compose exec` 等价恢复流程）并记录真实恢复演练结果。
   - CI 后端 job 增加 PostgreSQL service（`postgres:18-alpine`，健康检查），设置 `FLUXCV_TEST_DATABASE_URL`；`pip-audit` 覆盖 `psycopg`。
7. **文档与规格同步**
   - 更新 README、`backend/API.md`、`backend/.env.example`、`deploy/config.env.example`、架构/规则/基线文档；新增正式规格 `data-storage`（PostgreSQL 持久化、迁移、演示 seed、备份恢复）；同步 `production-deployment` 中与存储/备份/Compose/CI 相关的场景；并把 14 个现存正式规格中与本地 JSON 文件布局绑定的表述改为 PostgreSQL 存储语义（清单见 Capabilities Modified Capabilities）。

## Existing Behavior To Preserve

- 所有现有 HTTP API 的路径、请求/响应结构、状态码与错误码不变；认证与鉴权契约（用户名大小写折叠注册唯一性、409 `USERNAME_TAKEN`、401 `INVALID_CREDENTIALS`、503 `AUTH_NOT_CONFIGURED`、JWT 会话与 `active_sessions`/`password_version`、改密使旧会话失效、演示账号开关与幂等同步、两层门与 429 限流）不变。
- 档案读取对缺失/非法字段的宽容行为（如缺失 `basic_info` 读为空字符串、非法 `education`/附加字段回退）、按请求体字段部分更新与 `education` 合并、点库同步读-改-写语义与 `INVALID_USER_ID`（400）、标签迁移前备份失败返回 `BACKUP_FAILED` 且不写入、简历快照读写/删除与 `delete_user` 级联清理语义、用量 `record` 永不向调用方抛错与 `summarize` 返回形状均保持不变。
- `backend/data/` 现有 7 个跟踪的演示 JSON 文件不修改、不删除；本地运行数据（`backend/data/accounts.json`、`resumes/`、`point_library/`、`uploads/`、`llm_usage.jsonl` 等）不触碰、不提交。
- 前端代码、页面与接口地址约定不变；安全响应头、同源部署、Caddy 配置与现有备份/恢复脚本对 `DATA_DIR` 的安全规则不变。
- 后端全量基线测试（1549 passed, 1 skipped）全部保持通过（按新存储改造断言方式，行为覆盖不减少），新增测试覆盖数据库层。

## Acceptance Criteria

1. 连接与启动：配置有效 `FLUXCV_DATABASE_URL` 时，后端启动自动应用迁移并可通过 `/api/health`；缺失 URL 或数据库不可连接时启动失败且错误信息不包含密码/完整连接串；`python -m app.db.migrate`、`python -m app.db.seed` 可独立运行且重复执行幂等。
2. 表结构与约束：空库执行迁移后存在全部表与 `schema_migrations` 版本 1；重复迁移不重复记录、不报错；`accounts.username_lower` 主键与 `user_id` 唯一约束生效，仅大小写不同的用户名注册返回 409 `USERNAME_TAKEN` 且不产生第二行。
3. 业务数据入库：账号、档案、点库（含备份）、简历快照、聊天会话、用量事件写入后可在 PostgreSQL 对应表查到；写入后 `DATA_DIR` 下不再产生 `accounts.json`、`user_*.json`、`point_library/`、`resumes/`、`llm_usage.jsonl`；重启后端后数据仍可读。
4. 既有行为保持：后端全量测试通过（含认证/会话/改密/演示账号、档案部分更新与容错、点库标签迁移与备份、简历快照/源码/导出/导入、用量记录与统计、管理诊断用户列表），无回归失败；新增用例覆盖数据库失败保留旧值、并发唯一性、`delete_user` 非法 id 与级联语义。
5. 演示数据 seed：在空库上 seed 导入 6 个跟踪演示档案（全部含合法顶层 `user_id`，包括 `user_demo_showcase`）与 `chat_sessions.json` 的 4 条会话；重复 seed 不新增/不覆盖已有变化；只导入白名单文件，忽略 `DATA_DIR` 中随机 `user_*.json`；生产不导入本地运行数据。
6. 用量与权限边界：`llm_usage.record` 在数据库写入失败时不向调用方抛错（仅日志 warning），`summarize`（含按 purpose 过滤）结果与既有形状一致；管理诊断 `/api/profiles` 仅运维面可访问且返回数据库中的用户列表。
7. 部署与备份恢复：Compose 含 postgres 服务（健康检查、named volume、不发布宿主端口），backend 依赖其健康并注入数据库连接与 seed 开关；在真实 PostgreSQL 实例上执行 `tools/backup-db.sh` 生成带 SHA-256 的 dump，`tools/restore-db.sh` 校验并恢复到新库后业务表行数与抽样内容一致，篡改校验和/非空目标被拒绝；`tools/backup-data.sh`/`restore-data.sh` 对文件产物回归通过。
8. CI 与依赖：`.github/workflows/ci.yml` 后端 job 含 PostgreSQL service 与测试数据库环境变量；`requirements.txt` 含 `psycopg[binary,pool]` 且移除 `supabase`；`pip-audit` 无已知漏洞。
9. 真实服务 QA：在隔离 `DATA_DIR`/临时 ENV + 真实 PostgreSQL 上以单 worker uvicorn 启动新后端，走通健康检查、注册/登录、改密、档案、点库、标签迁移备份、简历快照、用量记录、管理用户列表、演示账号与 seed 数据读取，并在进程重启后验证持久化与迁移幂等。
10. 文档与回归：README、API 文档、env 示例、架构/规则/基线已更新为 PostgreSQL 事实；正式规格新增 `data-storage`，同步 `production-deployment` 以及下列 14 个受影响能力（`user-auth`、`llm-management`、`user-profile`、`experience-point-library`、`tag-vocabulary`、`resume-snapshot`、`resume-editor`、`resume-selection`、`resume-structure`、`gap-fill`、`resume-import`、`resume-export`、`core-workspace`、`workspace-ai`）中与 JSON 文件/目录绑定冲突的表述；不包含 Docker/Caddy/远端 CI 的未验证项如实记录；工作区仅提交源码/测试/文档/迁移/脚本，运行数据与 `.env` 不入库。

## Capabilities

### New Capabilities

- `data-storage`: PostgreSQL 持久化（账号、档案、点库及备份、简历快照、聊天会话、LLM 用量）、schema 迁移与 advisory lock、演示数据 seed、数据库备份与恢复。

### Modified Capabilities

- `production-deployment`: 单机部署增加 PostgreSQL 服务（健康检查、命名卷、不发布宿主端口）与连接配置；备份恢复从单目录归档扩展为数据库 dump + 文件产物归档；CI 后端 job 增加 PostgreSQL service。
- `user-auth`: 账号存储由 `accounts.json` 原子写文件改为 PostgreSQL `accounts` 表与唯一约束/事务；“删除 `accounts.json` 回到无账号状态”场景同步为删除账号行。
- `llm-management`: 用量记录由追加 `llm_usage.jsonl` 改为写入 `llm_usage_events` 表与 SQL 聚合；写入失败场景改为数据库写入失败。
- `user-profile`: 档案读取/保存/删除的“用户数据文件、文件名编码加载、旧文件名并存、文件系统错误”表述改为 `user_profiles` 表行、JSONB 文档容错与数据库/行级异常隔离。
- `experience-point-library`: 点库持久化改为 `point_libraries` 表行事务写入，保留重启后存在、写入原子、不修改档案数据语义。
- `tag-vocabulary`: 标签迁移前备份由备份目录文件改为 `point_library_backups` 表行；预览/失败时“点库文件不变”改为点库数据不变，备份失败判定为数据库写入失败。
- `resume-snapshot`: 简历持久化与写入安全改为 `resume_snapshots` 表按 `user_id` 分键、单事务原子替换、不触及其他表。
- `resume-editor`: 源码读取/保存的“不写文件、数据文件/点库和档案文件不变、文件哈希”改为不改数据库行、不触及其他表。
- `resume-selection`: 选择只读的“不写任何文件、数据目录哈希不变”改为不写数据库业务表、业务表行摘要不变。
- `resume-structure`: 简历结构只读的“不写入/创建/删除文件、点库目录无新增文件”改为不写数据库业务表、点库无行/无变化。
- `gap-fill`: 追问/回答/写入点库的“不写任何文件、点库文件不变、一次读一次写点库文件、不碰档案和简历快照文件”改为不写业务存储、草稿写入单事务、不触及其他表。
- `resume-import`: 提取/抽取/保存/后台建议任务的“`DATA_DIR` 无新增文件、不写任何文件、不读写任何文件、`llm_usage.jsonl` 追加、档案文件不变”改为无业务表写入、仅追加 `llm_usage_events` 行、其他表不变。
- `resume-export`: 只读导出的“不写任何文件、数据目录哈希一致”改为不写数据库业务表、业务表行摘要不变。
- `core-workspace`: “旧的档案文件不变”场景改为旧的档案数据不变。
- `workspace-ai`: “点库文件保持不变”场景改为点库数据保持不变。

## Impact

- 后端：`backend/app/database.py`（重写为 PostgreSQL 存储）、`backend/app/db/`（新增连接、迁移、seed）、`backend/app/services/accounts.py`、`backend/app/services/llm_usage.py`、`backend/app/config.py`、`backend/app/main.py`（lifespan 迁移/seed/关闭连接池）、`backend/requirements.txt`、`backend/.env.example`、`backend/tests/conftest.py` 与约 25 个依赖文件布局的测试文件、新增数据库/迁移/seed/备份测试。
- 部署与工程：`docker-compose.yml`、`deploy/config.env.example`、`tools/backup-db.sh`、`tools/restore-db.sh`、`.github/workflows/ci.yml`、`README.md`、`backend/API.md`、架构与规则文档。
- 外部依赖与运维：PostgreSQL 18（Compose 内或外部实例）；`psycopg[binary,pool]` 从 PyPI 安装；CI 使用 `postgres:18-alpine` service；本地开发与测试需要可连接的 PostgreSQL 测试库。
- 规格：新增 `data-storage`；修改 `production-deployment` 与 `user-auth`、`llm-management`、`user-profile`、`experience-point-library`、`tag-vocabulary`、`resume-snapshot`、`resume-editor`、`resume-selection`、`resume-structure`、`gap-fill`、`resume-import`、`resume-export`、`core-workspace`、`workspace-ai`。
- 不在本变更范围：用户管理后台/账号删除治理、积分/套餐/计费、Demo 模式、投递管理、在线支付、多实例共享限流、旧本地运行 JSON 的数据迁移工具。
