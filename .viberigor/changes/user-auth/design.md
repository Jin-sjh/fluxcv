# Design

## Context

- 提案 `.viberigor/changes/user-auth/proposal.md` 已确认（阶段 1 门禁）。部署形态：本地前后端分离——前端 Next.js 静态导出（`NEXT_PUBLIC_API_URL` 构建期固化到产物），后端 FastAPI 8000；架构按未来公网开放设计，安全按公网标准。
- 归档经验（`changes/archive/2026-12-15-api-access-control/knowledge.md`，modules：backend/security、frontend/api-client 等）：
  - 鉴权必须在请求体解析之前完成，FastAPI 路由依赖做不到（畸形 JSON 会先返回 422）；ASGI 外层网关默认拒绝的 `AdminTokenGate` 模式要保留，路由依赖只作显式声明。
  - 令牌比较先转 UTF-8 字节再 `hmac.compare_digest`；空白 `X-Admin-Token` 回退 Bearer 头。
  - 前端请求头经 `Headers` 合并且认证头最后放；所有请求路径（含导出 blob）走同一错误处理，认证事件派发才完整。
  - CORS 中间件最后注册（后加的先执行），401 响应才带 CORS 头。
  - 鉴权测试必须覆盖"畸形请求体"与"未知路径"两种无凭据请求；路由覆盖检查遍历 `app.router.routes`，不用 `app.openapi()`。
  - 测试里改 `CORS_ORIGINS` 无效（中间件导入时已读取），依赖默认值验证。
- 归档经验（`changes/archive/2026-12-21-resume-library/knowledge.md`）：`NEXT_PUBLIC_*` 构建期固化；浏览器 QA 用隔离端口、全新临时数据目录并在单次编排内完成。
- 现状事实（已核对代码）：
  - `backend/app/security.py`：`AdminTokenGate` 默认拒绝，`PUBLIC_REQUESTS`（health/vocabulary/scenarios/docs）+ `PUBLIC_GET_PATTERNS`（logo 图片）；`require_admin_token` 每请求直读 settings；错误 `UNAUTHORIZED`(401)、`ADMIN_TOKEN_NOT_CONFIGURED`(503)，`log_level="warning"`，令牌不进日志。
  - `backend/app/routes/__init__.py`：业务路由统一挂 `Depends(require_admin_token)`；运维面为 config 路由的 `GET/POST /api/config`、`DELETE /api/config/api-key`、`POST /api/test-connection`。
  - `backend/app/main.py`：CORS `allow_credentials=False`，白名单 `CORS_ORIGINS` 默认仅本地。
  - `frontend/src/lib/api-client.ts`：单一 `send()` 出口，`adminHeaders()` 附 `X-Admin-Token` 且最后合并；`notifyAuthFailure` 派发 401/503 窗口事件。
  - `frontend/src/lib/storage.ts`：`fluxcv_current_user` 本地自报 `user_id`，格式 `user_<epoch_ms>_<rand>`。
  - 测试基线 1296 passed（`context/baseline.md`），大量用例依赖管理令牌请求头，阶段 4 需按新语义改造。

## Goals / Non-Goals

**Goals:**

- 业务接口凭据从管理令牌切换为登录会话（Bearer JWT），身份由会话解析，并做请求 `user_id` 与会话身份的一致性检查。
- 账号存储与注册/登录/登出/修改密码接口、预置演示账号机制按提案落地。
- 管理令牌收窄到运维面，401/503 语义与现状逐字一致。
- 保持既有安全姿态：默认拒绝网关、"先鉴权后解析请求体"、未配置即拒绝（JWT 密钥未配置 → 拒绝并警告）、密码只存哈希。

**Non-Goals:**

- refresh token / 会话滑动续期（JWT 固定有效期，过期重新登录）。
- 邮箱绑定、找回密码、账号注销、验证码、限流、多管理员角色（公网开放阶段的后续迭代）。
- 密码泄露库检查。
- 旧数据迁移与前端 `fluxcv_current_user` 旧值的迁移。

## Impact Analysis

- **Direct changes**:
  - 后端新增：`app/modules/accounts/`（存储、账号服务、签发/校验 token）、`app/routes/auth.py`、`app/models/auth.py`。
  - 后端修改：`app/security.py`（网关双层门与会话校验）、`app/routes/__init__.py`（依赖换装）、`app/main.py`（演示账号 ensure、启动警告）、`app/exceptions.py`（新错误码）、`app/config.py`（`FLUXCV_JWT_SECRET`、`FLUXCV_DEMO_ACCOUNT_ENABLED`、`FLUXCV_DEMO_ACCOUNT_PASSWORD`）、`requirements.txt`（新增 `PyJWT`、`bcrypt`）。
  - 全部业务路由 `app/routes/{data_entry,point_library,resume_structure,resume_selection,resume_snapshot,resume_export,gap_fill,tags,uploads}.py`：鉴权依赖从 `require_admin_token` 换为 `require_current_user`；业务函数内的身份来源从路径参数直信改为会话身份核对。运维面 `routes/config.py` 的 `GET/POST /api/config`、`DELETE /api/config/api-key`、`POST /api/test-connection` 不换装（Decisions 7）。
  - 前端新增：`/login`、`/register` 页面、`lib/session.ts`、设置区改密入口。前端修改：`lib/api-client.ts`（凭据分流）、`lib/admin-token.ts`（收窄为运维面令牌存取）、`components/admin-token-gate.tsx`（改造为登录门 + 运维面提示）、`lib/storage.ts`（身份改由会话提供）、`/workspace` 与 `/resumes` 入口守卫、`app/workspace/page.tsx` 的 AI 增强入口可用性探测改为会话语义（Decisions 11）。
  - 数据：新增 `DATA_DIR/accounts.json`（运行时文件，不入库）；`backend/data/user_demo_showcase.json` 入库为演示资产。
  - 配置与文档：`backend/.env.example`、`README.md`、`项目说明文档.md`、`backend/API.md`。
- **Upstream / downstream and interfaces**:
  - 公共契约 BREAKING（提案第 2 条已确认）：全部业务 `/api` 路由凭据从 `X-Admin-Token` / `Bearer <管理令牌>` 改为 `Authorization: Bearer <JWT>`；请求中（路径或请求体）的 `user_id` 必须等于会话身份，不等返回 403。
  - 新增公开端点 `POST /api/auth/register`、`POST /api/auth/login`；新增会话端点 `POST /api/auth/logout`、`POST /api/auth/change-password`；新增会话鉴权探测端点 `GET /api/ai/status`（AI 入口可用性，Decisions 11）。
  - `api-access-control` 正式规格按"业务面会话 / 运维面令牌"两层重写（阶段 3）；"跨域不返回 credentials"条款不变（Bearer 方案不需要 credentials）。
  - 错误码新增：`INVALID_CREDENTIALS`(401)、`ACCESS_DENIED`(403)、`USERNAME_TAKEN`(409)、`AUTH_NOT_CONFIGURED`(503)；`UNAUTHORIZED`(401)、`ADMIN_TOKEN_NOT_CONFIGURED`(503) 沿用。`frontend-api-errors` 阶段 3 落这些码。
  - 业务响应结构与各业务能力行为本身不变（提案"需保留的现有行为"第 3 条）。
- **Existing data and state**:
  - 既有 `user_*.json`、`resumes/`、`point_library/` 的格式、位置、内容全部不动。
  - `accounts.json` 为全新文件，账号删除或文件删除即回到无账号状态。
  - 前端 localStorage：`fluxcv_admin_token` 保留（运维面专用）；`fluxcv_current_user` 废弃，登录/注册成功后清一次，防止旧值干扰。

## Decisions

1. **会话机制 = Bearer JWT**（用户拍板）。放弃 HttpOnly cookie：需改 CORS 规格（正式规格明确不返回 credentials）、全量前端请求加 `credentials`、SameSite/CSRF 评估并新增服务端会话存储，改动面更大；Bearer JWT 换来的是不碰 CORS 约束、跨源部署天然可用、签发与校验用成熟库（PyJWT）。放弃不透明随机会话令牌（`Bearer <random>`，过期时间存 `active_sessions` 条目内）：换来零新依赖、免去 `FLUXCV_JWT_SECRET` 配置与 503 `AUTH_NOT_CONFIGURED` 语义，但会话生命周期（过期判定、清理）全要自写，且用户已在方案门禁拍板 JWT（对比材料明列 PyJWT/bcrypt/secret 代价）。注：会话校验要对照账号记录（Decisions 2、4），校验并非无状态，每请求读 `accounts.json`（见 Risks 第 1 条）。参数（执行者定）：HS256；密钥 `FLUXCV_JWT_SECRET`（`.env`；空白或未配置 → 需要签发/校验的认证端点返回 503 `AUTH_NOT_CONFIGURED` + 启动警告，沿用"未配置即拒绝"原则）；有效期 7 天固定；payload `{sub: user_id, ver: password_version, sid: session_id, exp}`；`sid` 为登录时生成的随机串。
2. **登出做服务端失效**（验收 5 要求登出后原凭据访问返回 401，纯前端清凭据不满足）：账号记录带 `active_sessions`（有效 sid 列表）。登录追加 sid，登出移除请求方 sid，会话校验要求 sid 在列表内。放弃 token 黑名单：黑名单要处理"条目保留到 token 过期"的清理逻辑，有效会话列表天然只存有效项，更简单。
3. **密码策略 = 仅长度 ≥8，上限 72 字节**（用户拍板；NIST 800-63B 不建议组合规则——会诱发可预测变换；72 为 bcrypt 输入上限）。允许 ASCII 可见字符与空格；哈希用 bcrypt（新增 `bcrypt` 依赖，不引 passlib）。泄露库检查不做（Non-Goal）。
4. **改密后已发会话全部立即失效**（用户拍板）：验证旧密码 → 更新哈希、`password_version += 1`、清空 `active_sessions`；所有旧 JWT（含当前设备）下一次请求 401；前端改密成功后清凭据回登录页。放弃"仅踢其他设备"：需要当前会话豁免逻辑，JWT 方案下复杂度明显上升，用户未要求保留当前登录。
5. **账号存储 = `DATA_DIR/accounts.json` 单文件**（执行者定；本地账号量小，与现有文件存储模式一致，写入沿用现有原子写模式）。条目字段：`username`（原始大小写）、`username_lower`（唯一键）、`user_id`（不可变，沿用 `user_<epoch_ms>_<rand>` 格式，作为全部业务数据键）、`password_hash`、`password_version`、`active_sessions`、`is_demo`、`created_at`。唯一性按小写折叠（提案第 1 条）。文件不入库。
6. **用户名规则**（执行者定）：3–32 字符，仅 `[A-Za-z0-9_]`；格式校验由 Pydantic 模型约束（422 通道，与现有校验响应格式一致）。登录失败统一提示"用户名或密码不正确"（`INVALID_CREDENTIALS`），不区分账号不存在与密码错误（验收 3）。
7. **网关双层门**：`AdminTokenGate` 按路径分流——运维面（`/api/config`、`/api/config/api-key`、`/api/test-connection`）原样执行管理令牌检查（401/503 语义逐字保留）；其余 `/api` 业务路径改会话校验：网关层完成 JWT 验签、exp、ver 对照账号 `password_version`、sid 对照 `active_sessions`，失败 401 `UNAUTHORIZED`，通过则把身份挂 `request.state`。路由依赖 `require_current_user` 只作声明 + 一致性检查：路径/请求体 `user_id` ≠ 会话身份 → 403 `ACCESS_DENIED`（不泄露该 user_id 是否存在）。公开清单 = 现有清单 + `POST /api/auth/register` + `POST /api/auth/login`；logo 图片正则保持；非 `/api` 未知路径维持默认拒绝 401，不落任何分支。放弃"只改路由依赖不动网关"：违反"先鉴权后解析请求体"的既有行为与知识库教训。
8. **演示账号**：`.env` 新增 `FLUXCV_DEMO_ACCOUNT_ENABLED`（默认 false）、`FLUXCV_DEMO_ACCOUNT_PASSWORD`（无默认）。启动时 enabled 且密码非空 → ensure 账号：用户名 `demo`（执行者定），`user_id` 固定 `user_demo_showcase`，`is_demo: true`，密码哈希按 `.env` 当前值同步；enabled 但密码空白 → 视为未启用并启动警告。登录时对 `is_demo` 账号再查运行时开关，未启用按凭据错误拒绝（防"账号文件残留即可登录"）。放弃"仅首次创建"：`.env` 改密后账号文件会滞后。
9. **前端会话承载**：`lib/session.ts` 管 localStorage `fluxcv_session`（token、userId、username）；`api-client` 按路径分流凭据——业务请求附 `Authorization: Bearer <JWT>`，运维面请求（`/api/config*`、`/api/test-connection`）保留 `X-Admin-Token`（模型配置页现有体验不变）；认证头最后合并、全部请求路径共用同一错误处理（knowledge.md 教训）。认证失败事件按来源分流：业务接口 401（会话缺失/失效）→ 清会话并跳登录页；运维面接口 401 → 保持现有弹令牌输入框行为（正式规格"前端在 401 时请求输入令牌"在运维面继续成立）；`/api/auth/register`、`/api/auth/login` 自身的错误（401 `INVALID_CREDENTIALS`、400/409/422 校验错误、503 `AUTH_NOT_CONFIGURED`）→ 登录/注册页内联展示，不走全局认证事件（防跳转循环与提示语义错位）；面向运维面的 503 `ADMIN_TOKEN_NOT_CONFIGURED` 全局提示保持现有行为。
10. **CORS 与规格口径**：`allow_credentials=False` 不变；`api-access-control` 中"前端保存并附带令牌""401 弹窗输令牌"等需求按两层语义重写属阶段 3 规格工作，本设计不改正式规格。proposal「Modified Capabilities」列出的其余能力（workspace-ai、core-workspace、resume-management、resume-editor、frontend-api-errors 及阶段 3 逐份核对的业务能力）同样在阶段 3 改写，鉴权语义以本设计 Decisions 7、9、11 为基准。
11. **AI 增强入口探测改会话语义**：现状 workspace 页 AI 可用性 = 本地存有管理令牌且运维面 `GET /api/config` 返回 `has_api_key`（`app/workspace/page.tsx` 209–231），改版后普通用户无运维令牌，原判定恒假。改为：有登录会话且新增的会话鉴权探测接口 `GET /api/ai/status`（业务面，读同一模型配置返回 `{has_api_key}`）为真时显示 AI 入口；对 `ADMIN_TOKEN_CHANGED_EVENT` 的监听相应移除。运维面 `GET /api/config` 及其 `has_api_key` 字段不动。探测端点的落点文件阶段 3 拆任务时定（独立小路由或现有 AI 业务路由文件）。能力行为在阶段 3 落 `workspace-ai` 规格变更。

## Compatibility

- 运维面行为（`X-Admin-Token`/Bearer 任一匹配、401 `UNAUTHORIZED`、503 `ADMIN_TOKEN_NOT_CONFIGURED`、令牌不进日志、鉴权失败 warning）逐字保留。
- 公开白名单接口（health、词表、场景、docs、logo 图片）行为不变，仅清单新增两个 auth 端点。
- BREAKING（提案已确认）：业务接口不再接受管理令牌；旧的自报 `user_id` 客户端请求全部 401。本地单实例工具，无兼容窗口；旧数据不迁移、原地保留。
- 前端静态导出与 `NEXT_PUBLIC_API_URL` 构建期固化机制不变。
- `fluxcv_current_user` 旧键在登录/注册成功时清除，不做数据迁移。

## Regression Scope

- 后端全量 `./venv/Scripts/python -m pytest -q tests`：既有用例按新鉴权改造（conftest 统一提供"注册并登录取得 JWT"的 fixture；运维面用例保持管理令牌）；基线已知失败单独比对，不算本任务失败。
- 网关回归（沿 knowledge.md 清单）：无凭据 401、畸形 JSON 401（非 422）、未知路径 401、OPTIONS 预检放行、401 响应带 CORS 头、运维面 503 语义、令牌与密码不进任何响应与日志。
- 前端 `npm run lint`、`npx tsc --noEmit` 0 错误，`npm run build` 通过并还原 `frontend/dist`。
- 浏览器真实路径（阶段 5 QA）：注册→登录→档案→录点→建简历→快照→导出→改密→登出→重登；演示账号启用可登录/禁用不可登录；未登录访问 `/workspace`、`/resumes` 跳登录、刷新保持、登出回登录页；AI 增强入口按新探测语义显隐（有会话且服务端已配 API key 时可见，未配时隐藏）；运维面前端走查——模型配置弹窗输令牌、连接测试。

## Rollback

- 全部改动在当前分支连续提交，`git revert` 到任务起点 `352c860` 即整体回退到管理令牌版本；前端静态产物按惯例构建后还原。
- 运行时状态：删除 `DATA_DIR/accounts.json` 即清除全部账号与会话；既有业务数据文件结构未动，文件本身无需恢复。前端旧键：登录/注册成功时会清除 `fluxcv_current_user`，回退到旧版前端后该键缺失会导致 `ensureCurrentUserId` 生成新 id、既有 `user_*.json` 在界面上不可达（文件无损）。恢复办法：把 localStorage `fluxcv_current_user` 设为 `DATA_DIR` 下本人数据文件名对应的 id（`user_<时间戳>_<随机>.json` 去掉扩展名）。无外部系统、无生产数据、无迁移窗口。
- 回退验证：回退后运行既有令牌鉴权测试组（改造前的用例随 revert 恢复）。

## Checkpoints

L3 分三段确认，每段结束停下等用户确认，提交作为恢复点：

1. **后端会话切换**：账号模块 + auth 路由 + 网关双层门 + 运维面收窄 + 演示账号机制 + 既有测试改造，全量 pytest 绿。确认后才动前端。
2. **前端会话切换**：登录/注册页、会话门与入口守卫、api-client 凭据分流、改密入口；lint/tsc/build 绿。
3. **收尾**：演示数据入库、`.env.example` 与文档同步、端到端走查。

## Risks / Trade-offs

- 每请求读 `accounts.json` 做会话校验（无缓存，沿 `require_admin_token` 每请求读 settings 的先例）→ 本地文件小可接受；公网阶段若成为瓶颈再引入缓存，属演进注意项。
- `FLUXCV_JWT_SECRET` 未配置时登录返回 503，部署者可能困惑 → `.env.example` 占位与说明、启动警告、README 说明。
- 既有测试改造量大（1296 个中大量依赖令牌头）→ conftest 集中提供登录 fixture，按文件逐个切换、分段运行验证。
- JWT 固定 7 天无续期，过期需重新登录 → 本地工具可接受；公网阶段视反馈再引入 refresh（Non-Goal 已声明）。
- JWT 存 localStorage，受 XSS 影响（HttpOnly cookie 可防脚本窃取令牌，本方案不能）→ 简历内容已有净化转义特征测试守护（基线 `test_resume_source`）；公网开放阶段补 CSP 并重估承载方式。
- `active_sessions` 随多次登录增长 → 登录与会话校验时清理已过期条目。
- I-013（大小写文件名）关联：`username_lower` 唯一键 + 内部 `user_id` 作数据键，不新增大小写歧义暴露面；数据文件名仍由 `user_id` 生成。
- 公网演进预留（本次不做）：注册/登录的验证码与限流、密码泄露库检查、refresh 机制——接口与模块边界已按可加性设计（auth 路由独立、网关分流清晰）。

## Open Questions

（无——4 个未决项已经用户拍板；其余参数（JWT 参数、用户名规则、演示账号用户名、错误码命名）为执行者取舍，已在 Decisions 各条标注，阶段小结列出供复看。）
