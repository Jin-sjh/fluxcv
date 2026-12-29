# data-storage Specification

## Purpose

定义后端 PostgreSQL 持久化基线：唯一运行时存储、连接与迁移、演示数据 seed、测试数据库隔离以及数据库备份恢复脚本，确保账号与业务数据可持久、可升级、可安全测试和恢复。本能力面向系统运维与测试验证者，不改变既有 HTTP API 语义。

## Requirements

### Requirement: PostgreSQL 唯一运行时存储
账号、账号治理事件、积分钱包与积分流水、用户档案、点库及点库备份、简历快照、聊天会话与 LLM 用量事件 SHALL 持久化在 PostgreSQL；运行时写入 MUST NOT 创建或修改 `accounts.json`、`user_*.json`、`point_library/`、`resumes/`、`llm_usage.jsonl` 等 JSON 数据文件。旧本地运行数据 MUST NOT 被自动读取或迁移；`DATA_DIR` 只用于上传文件等文件产物与演示 seed 源文件。

#### Scenario: 数据在服务重启后仍存在
- **WHEN** 通过 API 创建账号、保存档案与点库、创建简历快照和聊天会话，然后关闭并重新打开数据库连接池后再读取
- **THEN** 这些数据从 PostgreSQL 中按原值读回

#### Scenario: 账号治理数据在服务重启后仍存在
- **WHEN** 执行账号停用或删除等治理动作后，关闭并重新打开数据库连接池后再读取账号与治理事件
- **THEN** 账号状态、停用信息与治理事件从 PostgreSQL 中按原值读回

#### Scenario: 积分数据在服务重启后仍存在
- **WHEN** 普通账号开立钱包并产生积分流水后，关闭并重新打开数据库连接池后再读取余额与流水
- **THEN** 余额、流水字段与关联用量事件标识从 PostgreSQL 中按原值读回

#### Scenario: 运行时写入不生成数据文件
- **WHEN** 在隔离的空 `DATA_DIR` 下通过 API 执行账号、档案、点库、标签迁移、简历快照、聊天会话、LLM 用量与积分数据写入
- **THEN** `DATA_DIR` 中不出现 `accounts.json`、`user_*.json`、`point_library/`、`resumes/` 或 `llm_usage.jsonl`

#### Scenario: 旧本地运行数据不被导入
- **WHEN** `DATA_DIR` 预先放置旧 `accounts.json`、随机 `user_extra.json`、点库/简历快照文件与 `llm_usage.jsonl`，再运行迁移与 seed
- **THEN** 数据库没有这些本地运行数据对应的行，且这些旧文件未被修改或删除

### Requirement: 数据库连接配置与快速失败
后端 SHALL 从环境变量 `FLUXCV_DATABASE_URL` 读取连接串（去首尾空白）。该变量缺失、为空或数据库不可达时，首次数据库操作 MUST 快速失败并返回固定错误，错误与日志 MUST NOT 包含完整连接串或密码。导入 `app.config`、`app.database` 与 `app.db` 模块本身 MUST NOT 建立数据库连接。

#### Scenario: 缺失或空白连接串失败
- **WHEN** 未设置或把 `FLUXCV_DATABASE_URL` 设为空白后访问数据库或运行迁移
- **THEN** 操作失败且错误信息包含 `FLUXCV_DATABASE_URL` 未设置提示，不包含密码或连接串值

#### Scenario: 数据库不可达失败且不泄露连接串
- **WHEN** `FLUXCV_DATABASE_URL` 指向不可达地址（含测试密码）并访问数据库或运行迁移
- **THEN** 操作失败，错误与日志不含该连接串、用户名密码或密码片段

#### Scenario: 导入模块不连接数据库
- **WHEN** 在未设置 `FLUXCV_DATABASE_URL` 的子进程中导入 `app.config`、`app.database` 和 `app.db` 模块
- **THEN** 导入成功且不发起数据库连接

### Requirement: 数据库表与写入原子性
数据库 SHALL 包含 `accounts`、`account_events`、`credit_wallets`、`credit_transactions`、`user_profiles`、`point_libraries`、`point_library_backups`、`resume_snapshots`、`chat_sessions`、`llm_usage_events` 与 `schema_migrations` 共 11 张表；`accounts` 含 `status`（`active`/`disabled`，默认 `active`）、`disabled_at` 与 `disabled_reason` 列，并按键 `username_lower` 主键与 `user_id` 唯一约束存储；`account_events` 逐条保存治理事件且不随账号删除级联删除；`credit_wallets` 每个普通账号至多一行余额，`credit_transactions` 只追加积分流水（`action` 限于 `signup`/`usage`/`admin_adjust`，`delta` 非零，`usage_event_id` 非空时唯一，按时间和按用户+时间索引）；用户文档以 JSONB 按 `user_id`/`session_id` 分键保存，点库备份单独成行，用量事件逐条成行。每次写入 MUST 为原子单语句或单事务：失败时不得留下部分写入，已有数据保持原值；账号治理动作与事件写入、积分钱包开立/扣费/调整、成功计费用量行与积分流水写入 MUST 在同一事务内提交或回滚。

#### Scenario: 唯一约束阻止重复账号键
- **WHEN** 直接插入与已有账号相同 `username_lower` 或相同 `user_id` 的行
- **THEN** 数据库拒绝插入并报对应唯一约束，不产生重复行

#### Scenario: 账号治理列与事件表存在
- **WHEN** 检查迁移后 `accounts` 列与 `account_events` 表定义
- **THEN** `accounts` 含 `status`（默认 `active` 且仅允许 `active`/`disabled`）、`disabled_at`、`disabled_reason`，`account_events` 含 `id`、`user_id`、`username`、`action`、`reason`、`created_at`；事件表无指向账号的外键

#### Scenario: 积分钱包与流水表存在及约束
- **WHEN** 检查迁移后 `credit_wallets` 与 `credit_transactions` 表、约束和索引定义
- **THEN** `credit_wallets` 以 `user_id` 为主键且含 `balance`（整数、默认 0）与时间戳；`credit_transactions` 含 `id`、`user_id`、`action`（仅允许三个动作值）、`delta`（检查非零）、`balance_after`、`reason`、`purpose`、`model`、`total_tokens`、`usage_event_id`、`created_at`，并存在时间索引、用户+时间索引及 `usage_event_id` 非空时唯一的部分唯一索引；无指向 `accounts` 或 `llm_usage_events` 的外键

#### Scenario: 积分约束拒绝违规流水
- **WHEN** 直接插入 `delta=0` 的流水、动作不在白名单的流水，或对同一 `usage_event_id` 插入两条 `usage` 流水
- **THEN** 数据库拒绝插入并报对应检查约束或唯一约束

#### Scenario: 写入失败保留旧文档
- **WHEN** 已有点库或简历快照后，用无法写入的 JSON 值或失败注入执行保存
- **THEN** 保存失败或回滚，原 `point_libraries`/`resume_snapshots` 行内容保持不变

#### Scenario: 账号治理事务失败整体回滚
- **WHEN** 账号治理动作的事务中任一步（业务表删除、积分表删除、账号删除或事件写入）失败
- **THEN** 本次事务的全部修改回滚，账号、业务数据、积分数据与账号事件均保持动作前状态

#### Scenario: 积分扣费事务失败整体回滚
- **WHEN** 成功计费调用的用量插入、余额更新或流水插入任一步失败
- **THEN** 该事务全部修改回滚：余额保持调用前值、无 `usage` 流水、该用量行不存在

#### Scenario: 积分调整失败整体回滚
- **WHEN** 运维积分调整因调减致负校验失败或事务中任一步失败
- **THEN** 余额、积分流水与可能发生的首次钱包开立/`signup` 均保持动作前状态

#### Scenario: JSONB 文档往返
- **WHEN** 保存含嵌套对象、数组、布尔与数字的档案、点库或简历快照文档并重新读取
- **THEN** 读回的 Python 结构与被保存文档完全相等

### Requirement: 数据库迁移与版本记录
系统 SHALL 通过幂等迁移把空库升级到最新 schema（版本 3），并在 `schema_migrations` 表记录已应用版本。版本 2 以增量 DDL 为 `accounts` 增加 `status`/`disabled_at`/`disabled_reason` 并创建 `account_events` 表与索引；版本 3 MUST 以增量 DDL 新建 `credit_wallets` 与 `credit_transactions` 表及索引，不得修改版本 1/2 已发布 DDL。版本 1/2 存量账号、治理数据与业务数据升级后 MUST 全部保留、新表初始为空。应用启动时 MUST 自动执行迁移；重复启动或重复执行不得重复应用 DDL 或改变已记录版本；任一迁移语句失败 MUST 回滚该次迁移且不留下半建表状态。`python -m app.db.migrate` 成功时 MUST 在 stdout 输出 `schema version: N` 并退出 0；失败时输出以 `migrate failed:` 开头的固定错误到 stderr、退出 1，且不输出连接串或密码。

#### Scenario: 空库自动迁移到版本 3
- **WHEN** 对没有业务表的空测试库运行应用迁移或 `python -m app.db.migrate`
- **THEN** 11 张表创建完成，`schema_migrations` 有版本 1、2、3，stdout 为 `schema version: 3`，退出码为 0

#### Scenario: 版本 1 数据库原地升级到版本 3
- **GIVEN** 数据库只有版本 1 表结构且已有带密码哈希、密码版本、活跃会话与演示标识的账号行及业务数据
- **WHEN** 运行迁移升级到版本 3
- **THEN** 返回版本 3，`accounts` 新增治理列存在且全部存量账号 `status` 为 `active`、停用列为空，原有字段值不变，`account_events` 存在且为空；版本 3 新表存在且为空；存量账号可直接登录；重复执行不报错、不新增版本记录、不改写数据

#### Scenario: 版本 2 数据库原地升级到版本 3
- **GIVEN** 数据库为版本 2 且已有账号（含停用状态与治理事件）、JSONB 档案/点库/快照/会话与 `llm_usage_events` 行
- **WHEN** 运行迁移升级到版本 3
- **THEN** 返回版本 3，`credit_wallets` 与 `credit_transactions` 存在且为空，全部存量账号、治理事件、JSONB 文档与用量行内容保持原值，重复迁移幂等

#### Scenario: 重复迁移幂等
- **WHEN** 连续执行两次迁移
- **THEN** 第二次不执行建表语句、不新增版本记录，已存业务数据保持不变

#### Scenario: 迁移失败回滚且错误脱敏
- **WHEN** 在空库或版本 2 库上执行含失败语句的迁移，或在缺失连接串时运行迁移 CLI
- **THEN** 失败语句不留下已执行的表、列或新版本，版本保持迁移前状态，CLI 退出码为 1，stderr 以 `migrate failed:` 开头且不含连接串或密码

### Requirement: 演示数据 seed 白名单与幂等
系统 SHALL 提供 `FLUXCV_SEED_DEMO_DATA` 开关（默认 false）与 `python -m app.db.seed`。开关为 true 时应用启动 MUST 从 `DATA_DIR` 只导入白名单演示文件（`user_demo_*.json`、`user_fullstack_001.json`、`user_foauujth.json` 的档案与 `chat_sessions.json` 的会话）；全部 6 个演示档案与 4 条会话 SHALL 被导入，`user_id` 按顶层 `user_id`、`user_profile.user_id`、文件名主干的顺序解析。导入 MUST NOT 覆盖已有档案或会话；随机 `user_*.json`、`accounts.json`、点库、简历快照与用量文件 MUST 被忽略。单文件缺失或非法只记日志跳过；源目录不存在或数据库错误时 CLI MUST 退出 1，错误含 `seed failed:` 且不输出凭据。

#### Scenario: 空库 seed 导入演示数据
- **WHEN** 把仓库演示 JSON 只读复制到临时 `DATA_DIR` 并运行 `python -m app.db.seed`
- **THEN** stdout 为 `profiles inserted=6 skipped=0 chat_sessions inserted=4`，退出码 0，数据库有 6 个演示档案与 4 条会话

#### Scenario: 重复 seed 不覆盖已有数据
- **WHEN** 已修改数据库中的某演示档案后再次运行 seed
- **THEN** stdout 中插入数为 0、跳过数符合已有行数，已有档案内容不被覆盖

#### Scenario: 随机用户与旧运行数据被忽略
- **WHEN** 临时 `DATA_DIR` 同时含白名单文件、随机 `user_extra.json`、`accounts.json`、`point_library/`、`resumes/` 与 `llm_usage.jsonl` 后运行 seed
- **THEN** 只导入白名单的 6 个档案与 `chat_sessions.json` 会话，其余数据不进入数据库

#### Scenario: 默认不自动 seed
- **WHEN** 未设置或设置 `FLUXCV_SEED_DEMO_DATA=false` 时启动应用
- **THEN** 启动只应用迁移，不向 `user_profiles` 与 `chat_sessions` 插入演示数据

#### Scenario: seed 源缺失失败脱敏
- **WHEN** `DATA_DIR` 不存在或缺失连接串时运行 seed CLI
- **THEN** 退出码为 1，stderr 以 `seed failed:` 开头且不含连接串或密码

### Requirement: 测试数据库隔离
后端测试 MUST 只连接 `FLUXCV_TEST_DATABASE_URL`（未设置时默认本机 `fluxcv_test`），其数据库名 MUST 以 `_test` 结尾，MUST NOT 读取或回退到 `FLUXCV_DATABASE_URL`；库名不符合时 MUST 拒绝运行。每个测试开始前 MUST 清空全部业务表（含 `account_events`、`credit_wallets`、`credit_transactions`，保留 `schema_migrations`），使前一个测试写入的数据对后一个测试不可见；测试会话开始前 MUST 应用迁移，结束时关闭连接池。测试默认 `FLUXCV_SEED_DEMO_DATA=false`，不带 lifespan 与带 lifespan 的客户端在默认配置下看到相同的空库状态。

#### Scenario: 拒绝非测试库名
- **WHEN** 把 `FLUXCV_TEST_DATABASE_URL` 设为库名不以 `_test` 结尾的数据库（如 `fluxcv`）
- **THEN** 测试夹具在运行任何测试前以不含完整 URL 或密码的错误中止

#### Scenario: 逐测试清库
- **WHEN** 同一测试文件的前一个测试插入账号、治理事件、积分钱包/流水与点库数据，后一个测试查询全部业务表
- **THEN** 后一个测试看到所有业务表（含 `account_events`、`credit_wallets`、`credit_transactions`）为空，`schema_migrations` 仍有版本记录

#### Scenario: 不读取生产连接串
- **WHEN** 只设置 `FLUXCV_DATABASE_URL` 指向生产库而不设置 `FLUXCV_TEST_DATABASE_URL`
- **THEN** 测试使用默认本机 `_test` 数据库地址，不清空 `FLUXCV_DATABASE_URL` 指向的数据库

### Requirement: 数据库备份脚本
系统 SHALL 提供 `tools/backup-db.sh [BACKUP_DIR]`（默认 `<repo>/backups`）。`FLUXCV_DATABASE_URL` 非空时 SHALL 使用 custom 格式 `pg_dump --no-owner --no-privileges` 生成带 UTC 时间戳的 `fluxcv-db-<时间戳>.dump` 与同名 `.sha256` 校验文件；URL 为空时 SHALL 在仓库根通过 `docker compose exec -T postgres` 从容器内导出（命令行不得出现密码）。备份 SHALL 包含当前全部运行时表（含版本 3 的 `credit_wallets` 与 `credit_transactions`）。脚本 MUST 拒绝覆盖已存在的 dump 或校验文件，成对发布且失败时清理临时文件、不留下半成品；成功时 stdout 输出两份文件路径并退出 0，失败时 stderr 以 `backup-db:` 开头、退出 1 且不含连接串或密码，参数过多退出 2。

#### Scenario: URL 模式生成 dump 与校验文件
- **WHEN** 在具备 `pg_dump` 与 SHA-256 工具的环境中设有效 `FLUXCV_DATABASE_URL` 并运行 `tools/backup-db.sh <临时目录>`
- **THEN** 生成自定义 dump 与 `<dump>.sha256`，校验和校验通过，stdout 列出归档与校验文件路径，退出码 0，归档可用于恢复全部 11 张表（含积分两表）

#### Scenario: 拒绝覆盖已有归档
- **WHEN** 目标目录已存在同时间戳的预设 dump 或 `.sha256` 文件后运行备份
- **THEN** 脚本不覆盖任何文件，stderr 含 `archive already exists`，退出码非 0 且无残留临时文件

#### Scenario: 无 URL 时走 Compose 模式且不泄露密码
- **WHEN** 未设置 `FLUXCV_DATABASE_URL` 且路径中存在可调用的 `docker` 时运行备份脚本
- **THEN** 脚本通过 `docker compose exec -T postgres` 调用容器内 `pg_dump`，命令行不含数据库密码；失败时 stderr 以 `backup-db:` 开头且退出非 0

### Requirement: 数据库恢复脚本
系统 SHALL 提供 `tools/restore-db.sh <DUMP> <TARGET_URL>`。脚本 MUST 要求 `<DUMP>.sha256` 存在且与 dump 校验匹配，否则非 0 退出且不访问目标库；MUST 要求 `psql` 与 `pg_restore` 可用；恢复前 MUST 用 `psql` 确认目标库 `public` schema 表数为 0，非空目标 MUST 拒绝且不修改；恢复 MUST 使用 `--no-owner --no-privileges --exit-on-error --single-transaction`，失败时目标库不留半恢复状态。成功时 stdout 输出 `restored <DUMP 文件名>` 并退出 0；失败时 stderr 以 `restore-db:` 开头、退出 1 且不含连接串或密码，参数个数不为 2 退出 2。

#### Scenario: 恢复到空库
- **WHEN** 将有效 dump 与匹配的 `.sha256` 通过 `tools/restore-db.sh` 恢复到全新的空数据库
- **THEN** 脚本退出 0，stdout 为 `restored <dump 文件名>`，11 张表行数与抽样 JSON（含 `accounts` 治理列、`account_events` 与 `credit_wallets`/`credit_transactions` 的余额和流水字段）和备份源库一致

#### Scenario: 积分表随备份恢复一致
- **GIVEN** 源库含普通账号钱包、演示账号无钱包、`signup`/`usage`/`admin_adjust` 流水与关联 `usage_event_id`
- **WHEN** 备份后恢复到空库
- **THEN** 恢复库中钱包余额、流水行数、`delta`/`balance_after`/`usage_event_id`/原因与源库逐行一致，演示账号仍无钱包行

#### Scenario: 校验和缺失或被篡改
- **WHEN** 删除 `<DUMP>.sha256` 或修改其中校验值后运行恢复脚本
- **THEN** 脚本退出非 0，stderr 以 `restore-db:` 开头，不连接或修改目标库

#### Scenario: 拒绝非空目标库
- **WHEN** 目标数据库任一 `public` schema 表已有数据时运行恢复脚本
- **THEN** 脚本退出非 0，目标库任何表与数据不被删除或改写

#### Scenario: 损坏 dump 不留下半恢复
- **WHEN** 对校验和匹配但内容损坏的 dump 执行恢复
- **THEN** 脚本退出非 0，目标库在恢复后仍没有部分创建的业务表或数据（事务回滚）