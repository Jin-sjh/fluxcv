# Spec Delta

## MODIFIED Requirements

### Requirement: PostgreSQL 唯一运行时存储
账号、账号治理事件、用户档案、点库及点库备份、简历快照、聊天会话与 LLM 用量事件 SHALL 持久化在 PostgreSQL；运行时写入 MUST NOT 创建或修改 `accounts.json`、`user_*.json`、`point_library/`、`resumes/`、`llm_usage.jsonl` 等 JSON 数据文件。旧本地运行数据 MUST NOT 被自动读取或迁移；`DATA_DIR` 只用于上传文件等文件产物与演示 seed 源文件。

#### Scenario: 数据在服务重启后仍存在
- **WHEN** 通过 API 创建账号、保存档案与点库、创建简历快照和聊天会话，然后关闭并重新打开数据库连接池后再读取
- **THEN** 这些数据从 PostgreSQL 中按原值读回

#### Scenario: 账号治理数据在服务重启后仍存在
- **WHEN** 执行账号停用或删除等治理动作后，关闭并重新打开数据库连接池后再读取账号与治理事件
- **THEN** 账号状态、停用信息与治理事件从 PostgreSQL 中按原值读回

#### Scenario: 运行时写入不生成数据文件
- **WHEN** 在隔离的空 `DATA_DIR` 下通过 API 执行账号、档案、点库、标签迁移、简历快照、聊天会话和 LLM 用量写入
- **THEN** `DATA_DIR` 中不出现 `accounts.json`、`user_*.json`、`point_library/`、`resumes/` 或 `llm_usage.jsonl`

#### Scenario: 旧本地运行数据不被导入
- **WHEN** `DATA_DIR` 预先放置旧 `accounts.json`、随机 `user_extra.json`、点库/简历快照文件与 `llm_usage.jsonl`，再运行迁移与 seed
- **THEN** 数据库没有这些本地运行数据对应的行，且这些旧文件未被修改或删除

### Requirement: 数据库表与写入原子性
数据库 SHALL 包含 `accounts`、`account_events`、`user_profiles`、`point_libraries`、`point_library_backups`、`resume_snapshots`、`chat_sessions`、`llm_usage_events` 与 `schema_migrations` 共 9 张表；`accounts` 含 `status`（`active`/`disabled`，默认 `active`）、`disabled_at` 与 `disabled_reason` 列，并按键 `username_lower` 主键与 `user_id` 唯一约束存储；`account_events` 逐条保存治理事件且不随账号删除级联删除；用户文档以 JSONB 按 `user_id`/`session_id` 分键保存，点库备份单独成行，用量事件逐条成行。每次写入 MUST 为原子单语句或单事务：失败时不得留下部分写入，已有数据保持原值；账号治理动作与事件写入 MUST 在同一事务内提交或回滚。

#### Scenario: 唯一约束阻止重复账号键
- **WHEN** 直接插入与已有账号相同 `username_lower` 或相同 `user_id` 的行
- **THEN** 数据库拒绝插入并报对应唯一约束，不产生重复行

#### Scenario: 账号治理列与事件表存在
- **WHEN** 检查迁移后 `accounts` 列与 `account_events` 表定义
- **THEN** `accounts` 含 `status`（默认 `active` 且仅允许 `active`/`disabled`）、`disabled_at`、`disabled_reason`，`account_events` 含 `id`、`user_id`、`username`、`action`、`reason`、`created_at`；事件表无指向账号的外键

#### Scenario: 写入失败保留旧文档
- **WHEN** 已有点库或简历快照后，用无法写入的 JSON 值或失败注入执行保存
- **THEN** 保存失败或回滚，原 `point_libraries`/`resume_snapshots` 行内容保持不变

#### Scenario: 账号治理事务失败整体回滚
- **WHEN** 账号治理动作的事务中任一步（业务表删除、账号删除或事件写入）失败
- **THEN** 本次事务的全部修改回滚，账号、业务数据与账号事件均保持动作前状态

#### Scenario: JSONB 文档往返
- **WHEN** 保存含嵌套对象、数组、布尔与数字的档案、点库或简历快照文档并重新读取
- **THEN** 读回的 Python 结构与被保存文档完全相等

### Requirement: 数据库迁移与版本记录
系统 SHALL 通过幂等迁移把空库升级到最新 schema（版本 2），并在 `schema_migrations` 表记录已应用版本。版本 2 MUST 以增量 DDL 为 `accounts` 增加 `status`/`disabled_at`/`disabled_reason` 并创建 `account_events` 表与索引，不得修改版本 1 已发布 DDL；版本 1 存量账号升级后 MUST 全部为 `active` 且原有字段值不变。应用启动时 MUST 自动执行迁移；重复启动或重复执行不得重复应用 DDL 或改变已记录版本；任一迁移语句失败 MUST 回滚该次迁移且不留下半建表状态。`python -m app.db.migrate` 成功时 MUST 在 stdout 输出 `schema version: N` 并退出 0；失败时输出以 `migrate failed:` 开头的固定错误到 stderr、退出 1，且不输出连接串或密码。

#### Scenario: 空库自动迁移到版本 2
- **WHEN** 对没有业务表的空测试库运行应用迁移或 `python -m app.db.migrate`
- **THEN** 9 张表创建完成，`schema_migrations` 有版本 1 与版本 2，stdout 为 `schema version: 2`，退出码为 0

#### Scenario: 版本 1 数据库原地升级到版本 2
- **GIVEN** 数据库只有版本 1 表结构且已有带密码哈希、密码版本、活跃会话与演示标识的账号行及业务数据
- **WHEN** 运行迁移升级到版本 2
- **THEN** 返回版本 2，`accounts` 新增列存在且全部存量账号 `status` 为 `active`、停用列为空，原有字段值不变，`account_events` 存在且为空，存量账号可直接登录；重复执行不报错、不新增版本记录、不改写数据

#### Scenario: 重复迁移幂等
- **WHEN** 连续执行两次迁移
- **THEN** 第二次不执行建表语句、不新增版本记录，已存业务数据保持不变

#### Scenario: 迁移失败回滚且错误脱敏
- **WHEN** 在空库上执行含失败语句的迁移，或在缺失连接串时运行迁移 CLI
- **THEN** 失败语句不留下已执行的部分表或新增列，CLI 退出码为 1，stderr 以 `migrate failed:` 开头且不含连接串或密码

### Requirement: 测试数据库隔离
后端测试 MUST 只连接 `FLUXCV_TEST_DATABASE_URL`（未设置时默认本机 `fluxcv_test`），其数据库名 MUST 以 `_test` 结尾，MUST NOT 读取或回退到 `FLUXCV_DATABASE_URL`；库名不符合时 MUST 拒绝运行。每个测试开始前 MUST 清空全部业务表（含 `account_events`，保留 `schema_migrations`），使前一个测试写入的数据对后一个测试不可见；测试会话开始前 MUST 应用迁移，结束时关闭连接池。测试默认 `FLUXCV_SEED_DEMO_DATA=false`，不带 lifespan 与带 lifespan 的客户端在默认配置下看到相同的空库状态。

#### Scenario: 拒绝非测试库名
- **WHEN** 把 `FLUXCV_TEST_DATABASE_URL` 设为库名不以 `_test` 结尾的数据库（如 `fluxcv`）
- **THEN** 测试夹具在运行任何测试前以不含完整 URL 或密码的错误中止

#### Scenario: 逐测试清库
- **WHEN** 同一测试文件的前一个测试插入账号、治理事件与点库数据，后一个测试查询全部业务表
- **THEN** 后一个测试看到所有业务表（含 `account_events`）为空，`schema_migrations` 仍有版本记录

#### Scenario: 不读取生产连接串
- **WHEN** 只设置 `FLUXCV_DATABASE_URL` 指向生产库而不设置 `FLUXCV_TEST_DATABASE_URL`
- **THEN** 测试使用默认本机 `_test` 数据库地址，不清空 `FLUXCV_DATABASE_URL` 指向的数据库

### Requirement: 数据库恢复脚本
系统 SHALL 提供 `tools/restore-db.sh <DUMP> <TARGET_URL>`。脚本 MUST 要求 `<DUMP>.sha256` 存在且与 dump 校验匹配，否则非 0 退出且不访问目标库；MUST 要求 `psql` 与 `pg_restore` 可用；恢复前 MUST 用 `psql` 确认目标库 `public` schema 表数为 0，非空目标 MUST 拒绝且不修改；恢复 MUST 使用 `--no-owner --no-privileges --exit-on-error --single-transaction`，失败时目标库不留半恢复状态。成功时 stdout 输出 `restored <DUMP 文件名>` 并退出 0；失败时 stderr 以 `restore-db:` 开头、退出 1 且不含连接串或密码，参数个数不为 2 退出 2。

#### Scenario: 恢复到空库
- **WHEN** 将有效 dump 与匹配的 `.sha256` 通过 `tools/restore-db.sh` 恢复到全新的空数据库
- **THEN** 脚本退出 0，stdout 为 `restored <dump 文件名>`，9 张表行数与抽样 JSON（含 `accounts` 治理列与 `account_events`）和备份源库一致

#### Scenario: 校验和缺失或被篡改
- **WHEN** 删除 `<DUMP>.sha256` 或修改其中校验值后运行恢复脚本
- **THEN** 脚本退出非 0，stderr 以 `restore-db:` 开头，不连接或修改目标库

#### Scenario: 拒绝非空目标库
- **WHEN** 目标数据库任一 `public` schema 表已有数据时运行恢复脚本
- **THEN** 脚本退出非 0，目标库任何表与数据不被删除或改写

#### Scenario: 损坏 dump 不留下半恢复
- **WHEN** 对校验和匹配但内容损坏的 dump 执行恢复
- **THEN** 脚本退出非 0，目标库在恢复后仍没有部分创建的业务表或数据（事务回滚）
