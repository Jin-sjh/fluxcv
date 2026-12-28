# Proposal

## Why

变更 A、B 已完成发布底座和 PostgreSQL 存储，但账号目前仍只有“认证”能力，没有面向运营的治理能力，公网上线后遇到下面这些情况无法处理：

- 账号被刷、被盗用或需要主动封禁时，没有停用账号的入口；已签发的 7 天会话也不会因此全部失效；
- 需要让某个用户强制重新登录时，只能改密码，没有“撤销全部会话但保留密码”的动作；
- 需要删除账号或响应删号要求时，没有安全的删除流程：现有 `Database.delete_user` 只删除档案、点库、简历快照，不删除账号和点库备份，且不是单个事务；
- 运维面只有 `GET /api/profiles`，仅返回 `user_id` 列表；看不到账号状态、是否演示账号、活跃会话数等信息，也没有浏览器端的用户管理入口；
- 治理动作没有留痕，无法确认谁在何时对哪个账号做过停用、解封、撤销会话或删除。

这一步是 To C 小规模公网首发前的账号管理治理层：在保留现有用户名 + 密码认证体系与 JWT 契约的前提下，让运营能查看账号、停用/解封、强制下线、删除账号及数据，并留下治理记录。

## Classification

- **Type**: feature（账号生命周期与治理能力）
- **Level**: L3（C3 跨模块：数据库迁移 v2、账号服务、会话校验、登录路由、运维面 API、前端管理页与文档；R3 涉及权限与用户数据：改变登录/会话拒绝语义，账号删除不可恢复，新增运维面接口。取较高者为 L3。阶段 2 需独立工程评审，阶段 4 按检查点分段确认。）

## What Changes

1. **账号治理模型与迁移 v2**
   - 在 `accounts` 表增加账号状态字段（`active` / `disabled`，默认 `active`）、停用时间与停用原因；迁移前已存在的账号全部视为 `active`，凭据、`password_version`、活跃会话与 `is_demo` 不变。
   - 新增治理事件表（迁移版本 2），记录每次治理操作的目标账号、动作、时间、可选原因与操作结果摘要；账号删除后事件仍保留，用于追溯。
   - 迁移沿用现有版本化 runner 和 advisory lock，支持从版本 1 数据库原地升级且重复执行幂等。

2. **账号治理动作**
   - **账号列表**：返回全部账号的公开元数据（用户名、`user_id`、状态、是否演示账号、创建时间、停用时间/原因、活跃会话数），按创建时间倒序、`user_id` 升序稳定排序；不返回密码哈希或会话令牌。
   - **停用账号**：可选填写原因；在单个事务中把账号置为 `disabled`、写入停用时间/原因、递增 `password_version` 并清空 `active_sessions`，同时记录治理事件。重复停用幂等（保持停用状态，不重复写事件）。
   - **解封账号**：把账号恢复为 `active` 并清空停用时间/原因，记录治理事件；不修改密码，不恢复旧会话，用户必须重新登录；重复解封幂等。
   - **撤销全部会话**：递增 `password_version` 并清空 `active_sessions`，记录治理事件；不改密码，账号仍可用原密码重新登录；对启用和停用账号均可用。
   - **删除账号**：在单个事务中删除账号行及按 `user_id` 关联的当前业务数据（`user_profiles`、`point_libraries`、`point_library_backups`、`resume_snapshots`），记录删除事件；任一步失败整体回滚。删除后旧会话立即失效，原用户名可重新注册并获得新的 `user_id`，不会恢复旧数据。演示账号禁止删除。

3. **认证与会话语义**
   - 停用账号登录（即使密码正确）返回与凭据错误相同的 HTTP 401 `INVALID_CREDENTIALS` 与统一提示，不签发会话，并按既有登录失败计数参与限流，避免暴露账号是否存在。
   - `verify_token` 增加账号状态检查；停用、撤销会话、删除账号后，既有 JWT 在业务接口立即返回 HTTP 401 `UNAUTHORIZED`。
   - 注册仍按大小写折叠占用用户名：停用账号仍占用用户名（注册返回 409 `USERNAME_TAKEN`），只有删除账号后才释放。
   - 演示账号可被停用、解封、撤销会话，但不可删除；`ensure_demo_account` 保留既有 `user_id`/`password_version`/`active_sessions` 同步语义，且不得在启动时把人工停用的演示账号重新启用。

4. **运维面账号治理接口**
   - 新增仅管理令牌可访问的接口：
     - `GET /api/admin/accounts`：账号列表；
     - `GET /api/admin/account-events`：治理事件（按时间倒序，支持条数上限）；
     - `POST /api/admin/accounts/disable`、`POST /api/admin/accounts/enable`、`POST /api/admin/accounts/revoke-sessions`、`POST /api/admin/accounts/delete`：请求体携带 `user_id` 与可选 `reason`。
   - 新接口登记进网关运维面清单，沿用现有管理令牌鉴权：缺失/错误令牌 401 `UNAUTHORIZED`，未配置管理令牌 503 `ADMIN_TOKEN_NOT_CONFIGURED`；仅带登录会话不能访问，管理令牌仍不能访问业务接口。请求体在鉴权之后解析，响应与日志不包含密码哈希、会话令牌、管理令牌或数据库连接串。
   - 不存在的账号返回 404 `ACCOUNT_NOT_FOUND`；删除演示账号返回 409 `DEMO_ACCOUNT_PROTECTED`；非法 `user_id`/原因为 422。既有 `GET /api/profiles` 路径与响应保持不变。

5. **前端账号管理页**
   - 新增 `/admin/accounts` 页面，并从首页既有的运维入口（模型配置弹窗/齿轮）提供「账号管理」链接；页面通过运维面凭据调用上述接口，401 沿用现有管理令牌输入框，503 沿用未配置令牌提示，不触发业务会话失效跳转。
   - 页面展示账号列表与状态（启用/停用、演示账号标识、创建时间、停用原因、活跃会话数），提供停用（可填原因）、解封、撤销全部会话、删除（需二次确认）操作，以及最近治理事件；演示账号的删除入口禁用并说明原因。
   - 覆盖加载、空列表、错误/重试、提交中禁用与操作成功后刷新；失败信息内联展示，不静默失败。

6. **文档与规格**
   - 更新 `backend/API.md`、`README.md`、架构/领域术语文档、`backend/.env.example` 与 `deploy/config.env.example` 中运维面说明；不新增环境变量或第三方依赖。
   - 新增正式规格 `account-governance`；同步 `user-auth`、`api-access-control`、`data-storage` 的受影响需求。

## Existing Behavior To Preserve

- 现有用户名 + 密码认证体系、注册/登录/登出/改密接口的路径、请求/响应结构、状态码与错误码不变；`POST /api/auth/register` 201、登录成功返回 `token/user_id/username`、凭据错误 401 `INVALID_CREDENTIALS` 统一提示、`FLUXCV_JWT_SECRET` 缺失 503 `AUTH_NOT_CONFIGURED` 不变。
- JWT 格式、7 天有效期、`{sub, ver, sid, exp}` payload、`password_version` + `active_sessions` 校验、改密使全部旧会话失效的既有语义不变；用户名规则、大小写折叠唯一、bcrypt 存储与日志/响应不泄露凭据不变。
- 演示账号开关与密码配置行为不变：`FLUXCV_DEMO_ACCOUNT_ENABLED=false` 时登录返回 401 `INVALID_CREDENTIALS`；`ensure_demo_account` 幂等且保留既有 `user_id: user_demo_showcase`、密码版本与活跃会话同步行为不变（仅新增“不自动解封”约束）。
- `GET /api/profiles` 仍归运维面且返回原 `{"users": [{"user_id": ...}]}`；既有 5 个运维面接口与两层门隔离、`PUBLIC_REQUESTS`、鉴权先于请求体解析、管理令牌缺失 503 与启动告警不变。
- `DELETE /api/profile/{user_id}` 的既有行为不变：仍只删除档案、点库、简历快照，不删除账号、点库备份，也不改动会话。
- `accounts` 既有列、主键与唯一约束不变；迁移 v1 不改；现有账号数据升级后可直接登录。登录/注册内存限流与单 worker 前提不变。
- 前端登录、注册、首页、工作区与「我的简历」页面的现有行为不变；新页面仅新增，不改普通用户导航主流程。
- `backend/data/` 7 个演示 JSON 不修改、不删除；不提交运行数据与 `.env`；现有备份/恢复脚本继续覆盖新表与新列。

## Acceptance Criteria

1. **迁移与存量兼容**：在已有版本 1 数据库和账号行上执行迁移后版本为 2，账号状态字段存在且既有账号全部为 `active`，原有 `password_hash`、`password_version`、`active_sessions`、`is_demo`、`created_at` 保持原值；治理事件表存在且为空。重复执行迁移不重复记录、不报错；新库直接迁移到版本 2；迁移语句失败时整体回滚。
2. **账号列表与运维面隔离**：带有效管理令牌请求 `GET /api/admin/accounts` 返回全部账号及状态、演示标识、创建时间、停用信息、活跃会话数，且响应不含 `password_hash` 或任何令牌；无令牌/错误令牌 401、仅登录会话 401、未配置管理令牌 503，鉴权先于请求体解析；既有 `GET /api/profiles` 行为不变。
3. **停用与解封**：停用账号后状态为 `disabled`、记录停用时间/原因、`password_version` 递增、`active_sessions` 清空；该账号此前签发的所有 JWT 访问业务接口立即 401 `UNAUTHORIZED`，用正确密码登录也返回 401 `INVALID_CREDENTIALS` 且不签发令牌，并计入登录失败限流；同用户名注册仍返回 409 `USERNAME_TAKEN`。解封后不恢复旧会话、原密码可重新登录并访问业务接口；重复停用/解封幂等。
4. **撤销全部会话**：对拥有多个活跃会话的账号执行撤销后，所有旧会话在业务接口立即 401，`password_version` 递增且 `active_sessions` 为空；`password_hash` 不变，可用原密码重新登录；对停用账号执行同样成功且不改变停用状态。成功动作写入治理事件。
5. **删除账号与数据**：删除账号后 `accounts` 及 `user_profiles`、`point_libraries`、`point_library_backups`、`resume_snapshots` 中该 `user_id` 的行全部消失，治理事件保留；旧 JWT 401、登录 401；原用户名可重新注册并得到新的 `user_id`，旧业务数据不可访问。模拟其中一步失败时全部删除与事件写入回滚（事务原子性）；不存在的账号 404 `ACCOUNT_NOT_FOUND`；删除演示账号返回 409 `DEMO_ACCOUNT_PROTECTED` 且账号与业务数据不变。
6. **演示账号治理**：演示账号可被停用/解封/撤销会话；停用后在 `FLUXCV_DEMO_ACCOUNT_ENABLED=true` 下启动服务不会自动解封，登录仍失败；解封且开关启用时可正常登录；删除被拒绝。
7. **治理事件**：停用、解封、撤销会话、删除各成功动作各写入一条事件（含目标 `user_id`、用户名、动作、时间、原因），重复无变化动作不新增重复事件；`GET /api/admin/account-events` 按时间倒序返回并需要管理令牌，条数上限有校验，响应不含密码哈希、令牌或连接串。
8. **前端管理页**：`/admin/accounts` 可展示账号列表与状态、停用对话框（可填原因）、解封、撤销会话、删除二次确认及禁用演示账号删除；加载中、空列表、请求失败与重试、提交中禁用、操作后刷新与内联错误均可见；401 打开管理令牌输入框、503 显示未配置提示，不跳转业务登录页；键盘可完成主要操作。`cd frontend && npm run lint`（0 警告 0 错误）、`npx tsc --noEmit`（0 错误）与 `npm run build` 成功。
9. **后端回归与安全**：全量 `cd backend && ./venv/Scripts/python -m pytest -q tests` 在真实 PostgreSQL 测试库全部通过（现存条件 skip 如实记录），新增测试覆盖验收 1–7；既有认证、会话、演示账号、管理令牌/两层门、路由无凭据 401 扫描全部保持通过；`pip-audit` 无已知漏洞且不新增依赖；服务日志和响应不泄露密码、密码哈希、JWT、管理令牌与数据库连接串。
10. **真实服务 QA 与文档**：在真实 PostgreSQL 18（从 v1 升级到 v2）和单 worker uvicorn 上完成注册/登录、停用→旧令牌失效→登录拒绝→解封、撤销会话、删除数据清理、演示账号保护与治理事件的 API 验证，并用真实浏览器走通 `/admin/accounts` 的列表、停用、解封、撤销会话、删除与错误状态；`backend/API.md`、`README.md`、架构/术语文档与规格（新增 `account-governance`，同步 `user-auth`、`api-access-control`、`data-storage`）已按实际行为更新；工作区不提交运行数据、`.env` 或构建产物，现存未验证的 Docker/Caddy/远端 CI 项仍如实记录。

## Capabilities

### New Capabilities

- `account-governance`: 运维面账号治理——账号状态（启用/停用）、账号列表与治理事件查询、停用/解封/撤销全部会话/删除账号及数据、前端 `/admin/accounts` 管理页。

### Modified Capabilities

- `user-auth`: `accounts` 表增加状态与停用字段；停用账号登录返回统一 401 `INVALID_CREDENTIALS` 并参与限流；会话校验增加停用/删除状态拒绝；`ensure_demo_account` 保留停用状态不自动解封；注册唯一性覆盖停用账号；新增删除后用户名释放与旧会话失效语义。
- `api-access-control`: 运维面接口清单增加账号列表、治理事件与停用/解封/撤销会话/删除四个动作接口；新接口归入 `OPS_REQUESTS` 且保持两层门隔离与管理令牌 401/503 契约；前端管理页使用运维面凭据与既有 401/503 事件。
- `data-storage`: 迁移版本 2 增加账号治理列与治理事件表（数据库共 9 张业务/元数据表）；账号删除在单个事务中清理 `accounts`、`user_profiles`、`point_libraries`、`point_library_backups`、`resume_snapshots`；备份恢复覆盖新列与新表。

## Impact

- 后端：`backend/app/db/migrations.py`（迁移版本 2）；`backend/app/services/accounts.py`（状态字段、列表、停用/解封/撤销/删除/事件、`ensure_demo_account` 不自动解封）；`backend/app/services/tokens.py`（状态校验）；`backend/app/routes/auth.py`（停用登录拒绝与限流）；`backend/app/security.py`（`OPS_REQUESTS` 登记新运维面路由）；`backend/app/routes/__init__.py` 与新增账号治理路由模块；`backend/app/models/` 新请求/响应模型；`backend/app/exceptions.py` 新错误码；相关测试（账号、认证 API、会话门、管理令牌路由扫描、迁移、数据库治理/事务回滚）。
- 前端：新增 `/admin/accounts` 页面与组件；`frontend/src/lib/api-client.ts` 增加运维面账号治理方法与类型；`frontend/src/types/` 新类型；首页模型配置弹窗增加「账号管理」链接；可能新增管理页的纯函数/组件测试。
- 文档与规格：`backend/API.md`、`README.md`、`.viberigor/artifacts/project/architecture/architecture.md`、`domain-model.md`、`backend/.env.example`、`deploy/config.env.example`；新增规格 `account-governance`，同步 `user-auth`、`api-access-control`、`data-storage`。
- 数据库与运维：已有数据库启动时自动迁移到版本 2（仅新增列/表，可回滚到旧应用但新列保留）；备份脚本通过 `pg_dump` 自动包含新表与新列；无需新增外部服务、环境变量或依赖；生产仍为单 worker。
- 不在本变更范围：面向普通用户的自助注销账号页面、邮箱/短信绑定与找回密码、多管理员角色/管理员账号体系、查询或修改用户简历/点库/档案内容、最后登录时间追踪、治理列表搜索/分页、重开注册开关；也不处理未按 `user_id` 关联的既有 `chat_sessions` 与上传 Logo 文件清理（二者当前没有账号关联索引，保持现状；后续引入用户归属时再处理）。
