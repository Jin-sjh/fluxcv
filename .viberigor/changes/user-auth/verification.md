# 验证记录：用户管理与登录体系

任务起点提交：`df48503`

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | Verify：`./venv/Scripts/python -c "from app.config import settings; print(settings.fluxcv_jwt_secret)"`（输出 None）＋`./venv/Scripts/python -c "import jwt, bcrypt"`（无错）；项目规则检查：`./venv/Scripts/python -m pytest -q tests` | 通过；全量 1296 passed, 1 skipped，与基线一致 | 实现前已见预期失败：`No module named 'bcrypt'`、`Settings` 无 `fluxcv_jwt_secret`。PyJWT 2.15.1 原已是 supabase 传递依赖，本次在 requirements.txt 显式声明（>=2.8.0）；新装 bcrypt 5.1.0。四个配置项的行为断言由 1.2/1.3/1.7 的测试承接；`.env.example` 管理令牌注释保持原文（运维面语义收窄的描述属 3.2 文档同步）。提交 `2e4201a` |
| 1.2 | `./venv/Scripts/python -m pytest -q tests/test_accounts.py`（20 passed）；项目规则检查：`./venv/Scripts/python -m pytest -q tests` | 通过；全量 1316 passed, 1 skipped（基线 1296 + 新增 20） | 实现前已见失败：`ImportError: cannot import name 'UsernameTaken'`。`exceptions.py` 增加 `UsernameTaken`(409)——tasks.md 1.2 Files 漏列该文件，服务契约需要类型化领域异常（沿 `PointLibraryException` 模式），1.4 再补其余三个异常。`find_account_by_user_id`、`record_session`/`remove_session` 是 1.3 会话服务必需的存储原语，一并实现并测试。首跑 7 个失败源于测试间 `accounts.json` 未隔离（conftest 的会话级 DATA_DIR），加 `_clean_accounts` 夹具修复（测试自身问题，非实现缺陷）。提交 `69e8935` |
| 1.3 | `./venv/Scripts/python -m pytest -q tests/test_token_service.py`（14 passed）；项目规则检查：`./venv/Scripts/python -m pytest -q tests` | 通过；全量 1330 passed, 1 skipped（1316 + 新增 14） | 实现前已见失败：collection 报 `AuthNotConfigured` 不存在。`tokens.py` 提供 `issue_token`/`verify_token`/`revoke_session`（payload 恰为 `{sub, ver, sid, exp}`；401 走模块内 `InvalidSession`，沿 security.py 的 `AdminTokenInvalid` 模式带 `log_level="warning"`）；`exceptions.py` 漏列增补 `AuthNotConfigured`(503)，`InvalidCredentials`/`AccessDenied` 仍留给 1.4。tasks.md 所列"改密服务函数"即 1.2 已交付的 `accounts.set_password`（password_version+1 并清空 active_sessions），未在 tokens.py 重复封装，旧密码校验与 400 语义由 1.4 路由组装。首跑 19 条 InsecureKeyLengthWarning 为测试密钥短于 32 字节，加长测试密钥后消除（实现无警告）。提交 `7e5c810` |
| 1.4 | `./venv/Scripts/python -m pytest -q tests/test_auth_api.py`（20 passed）；项目规则检查：`./venv/Scripts/python -m pytest -q tests` | 通过；全量 1350 passed, 1 skipped（1330 + 新增 20） | 实现前已见失败：auth 端点 404（18 failed）。新增 `models/auth.py`（纯 str 请求模型，格式校验留在账号服务）、`routes/auth.py`（register 201/login 公开、logout/change-password 挂自带 Bearer 会话依赖 `require_session`；演示账号停用时登录 401）、挂载进 `routes/__init__.py`；`exceptions.py` 补 `InvalidCredentials`(401，可传 status_code=400 供改密旧密码错)与 `AccessDenied`(403)。规划产物冲突裁决：spec.md 注册场景写「返回 200」而 tasks.md 写「201」，按执行卡 201 实现并同步修正 spec.md 场景文字。范围备注：tasks.md 1.7 Files 未列 `routes/auth.py`，但「is_demo 登录再查开关」属登录路由逻辑，已随 1.4 实现（含停用登录 401 用例），1.7 只补启动 ensure 测试；tasks.md 所列 exceptions 四项中 `UsernameTaken`/`AuthNotConfigured` 已在 1.2/1.3 提前补齐。登出后旧令牌 401 的业务接口全路径验证留待 1.5 网关测试（本任务经令牌服务直接断言）。提交 `9f39c14` |
| 1.5 | Verify：`pytest -q tests/test_session_gate.py tests/test_admin_auth.py`（41 passed）；运维面：`pytest -q tests/test_llm_config_routes.py tests/test_config_loading.py`（73 passed）；项目规则检查：全量 `pytest -q tests` | 预期中间态：全量 306 failed, 1059 passed, 1 skipped——全部失败为既有业务测试以管理令牌打新会话面收到 401，属任务 1.8 统一改造范围；auth/运维/公开套件全绿 | 实现前已见失败：test_session_gate 6 failed（`register` 401≠201——ASGI 管理门拦截公开注册；管理令牌可开业务面；secret 未配置业务面 401≠503）。`security.py` 重构为双门 `AuthGate`：运维面（GET/POST `/api/config`、DELETE `/api/config/api-key`、POST `/api/test-connection`、GET `/api/profiles`）走管理令牌，其余 /api 走 Bearer 会话并把身份挂 `scope["state"]["identity"]`；新增 `require_current_user`；公开清单增补 register/login。范围备注：①`GET /api/profiles`（获取所有用户列表，前端零调用）归运维面，由 `data_entry/__init__.py` 拆出 `data_entry_ops_router` 挂载；②`test_admin_auth.py` 仅增补 OPEN_ROUTES 两个公开 auth 端点（扫描用例的开放清单按其自身设计扩容），其余用例零改动；③`conftest.py` `_admin_token`→`_auth_secrets` 增加会话级 `TEST_JWT_SECRET` 默认值，使既有 admin 用例在双门下原样通过（Files 漏列）；④`main.py` 更名 `AdminTokenGate`→`AuthGate`（Files 漏列）；⑤`test_llm_config_routes.py` 仅一个打业务 LLM 路由的用例改用 Bearer（其余不动）。登出后旧令牌业务接口 401 已在 test_session_gate 全路径验证。提交 `bdb99f5` |
| 1.6 | Verify：`pytest -q tests/test_ai_status.py`（4 passed）；相邻套件 `pytest -q tests/test_ai_status.py tests/test_admin_auth.py tests/test_session_gate.py`（45 passed） | 实现前已见失败：3 failed（`GET /api/ai/status` 404 路由缺失；无会话 401 用例由网关默认拒绝先行通过）。实现 `app/routes/ai.py`：会话依赖 + 读 `resolve_profile`/`resolve_requires_api_key` 同一套 provider 配置，返回 `{has_api_key, llm_available}`（A1 口径，同 `_config_payload`），不做模型调用（测试以 monkeypatch `check_connection` 抛错守护）；`ollama` 免 Key 场景 `{false, true}`；挂载 `prefix=/api/ai` + `_session`。该端点为非公开路由，已被 test_admin_auth 路由扫描覆盖（401 期望通过）。提交 `4009b91` |
| 1.7 | Verify：`pytest -q tests/test_demo_account.py`（5 passed）；相关套件 `pytest -q tests/test_demo_account.py tests/test_auth_api.py tests/test_accounts.py tests/test_session_gate.py tests/test_admin_auth.py tests/test_ai_status.py tests/test_token_service.py`（104 passed） | 实现前已见失败：收集错误 ImportError（`DEMO_USER_ID` 未定义）。实现：`accounts.py` 新增 `DEMO_USERNAME`/`DEMO_USER_ID` 常量与 `ensure_demo_account()`（开关+密码齐备才创建/同步；已存在只同步哈希与 `is_demo`，不动 `password_version`/`active_sessions`；空白密码视为未启用 + 警告），`main.py` lifespan 启动段调用。测试经真实 `TestClient(app)` 上下文触发 lifespan。登录侧 `is_demo` 再查运行时开关已随 1.4 实现，本任务补用例（关 401 / 开 200）。范围备注：ensure 逻辑落在服务层 `accounts.py`（任务卡 Files 仅列 `main.py`——启动调用点在 main.py，哈希与存储操作归账号服务）。提交 `9e41ffe` |
| 1.8 | 实现前证据：全量 `pytest -q tests` 306 failed（全部为既有业务测试持管理令牌打会话面收 401）；18 个测试文件逐个转换、每个单跑全绿；项目规则检查：`./venv/Scripts/python -m pytest -q tests` | 通过；全量 1373 passed, 1 skipped（较 1.5 中间态 1059 passed + 306 failed 全部转绿，1.6/1.7 新增用例含内） | `security.py` 新增 `ensure_own_identity`（共享身份检查助手），9 个业务路由（`data_entry/experience.py`、`data_entry/profile.py`、`gap_fill.py`、`point_library.py`、`resume_export.py`、`resume_selection.py`、`resume_snapshot.py`、`resume_structure.py`、`tags.py`）共 36 个 handler 加身份一致性检查：路径/请求体 `user_id` 与会话身份不一致 403 `ACCESS_DENIED`，其余错误码（404 PROJECT_NOT_FOUND、422、快照 SCENARIO_REQUIRED 等）不变。`conftest.py`：`client` 改带管理令牌头（过网关但 handler 身份检查拒绝，用于运维面与 401/404 断言），新增 `auth_client`（真实 `POST /api/auth/register` 得 Bearer 会话）、`uid`（会话用户 id）、`make_user`（多账号工厂）。既有测试改造 18 个文件（任务卡 Files 列 13 个，实际另涉夹具签名连锁的 test_tag_routes/test_tag_migration/test_tag_library_writes/test_point_migration/test_characterization/test_known_issue_fixes/test_experience_structure/test_logo_upload/test_resume_profile）：`X-Admin-Token` 换会话 Bearer；`INVALID_USER_ID` 400 用例改 403 ACCESS_DENIED；伪造/外来 uid 用例改 403 或 `make_user` 双账号互访；I-013 大小写隔离 2 个 HTTP 用例转服务层断言（会话面大小写异体 uid 先被身份检查 403 拦截，HTTP 面不可达）、`test_case_variant_point_library_api_isolated` 删除（同理由，文件级隔离已有 files_are_separate 用例覆盖）；I-014 截断用例改服务层 `database.validate_user_id` 直接断言 details 截 64；`test_admin_token_still_required_for_write` 改名 `test_legacy_admin_token_cannot_write`（管理令牌打业务面 401 UNAUTHORIZED）；legacy 不存在路径+会话令牌保持 404；422 用例保持（请求体校验先于 handler 身份检查）。运维面用例（test_admin_auth/test_llm_config_routes/test_config_loading）零改动。提交 `81d20b5` |
| 2.1 | Verify：`npx tsc --noEmit` 0 错误（无新增）、`npm run lint` 无警告无错误 | 通过；前端无单测设施（Verify 即任务卡的两项静态检查） | 新增 `lib/session.ts`：`getSession`/`setSession`/`clearSession`/`getUser`/`sessionHeaders`/`notifySessionExpired`，键 `fluxcv_session` 存 `{token,userId,username}` JSON，SSR 无 `window` 返回 null，字段缺失/坏 JSON 返回 null；`SESSION_EXPIRED_EVENT = "fluxcv:session-expired"`（常量随会话领域放 session.ts，供 2.3 SessionGate 监听；api-client 不 re-export），`notifySessionExpired` 内置「同一会话周期只派发一次」标志、`setSession` 复位。`api-client.ts` 重构：`send`/`request`/`toAPIError` 增 `face: "business"|"admin"|"auth"` 参数（默认 business）；头合并顺序＝默认头 → 调用方头 → 认证头最后 set（不可覆盖）；admin 面（getModelConfig/updateModelConfig/clearApiKey/testConnection 四方法显式标记）附 `X-Admin-Token`，business/auth 面有会话附 Bearer；401 分流：auth 面或 `/api/auth/` 前缀不派发任何事件、admin 面派发 ADMIN_TOKEN_REQUIRED_EVENT（保持）、business 面有会话时 `notifySessionExpired()`（清会话+派发）；503 `AUTH_NOT_CONFIGURED` 不匹配 admin 事件条件自然走普通 APIError；503 `ADMIN_TOKEN_NOT_CONFIGURED` 仅 admin 面派发（保持）；`uploadLogo`（FormData 不可走 send 的固定 JSON 头）直接 fetch 改 `sessionHeaders()`（业务路由已在后端 1.8 加身份检查）。`admin-token.ts` 仅更新文件头注释为运维面语义（行为零改动）。范围备注：任务卡 Steps 提及 `requestBlob` 同出口——代码中无该方法，语义由 `send` 统一出口覆盖（后续 blob 需求应走 `send`）。提交 `0fb1f2f` |
| 2.2 | Verify：`npx tsc --noEmit` 0 错误、`npm run lint` 无警告无错误、`npm run build` 成功（`/login`、`/register` 均静态导出；构建后 `git checkout` + `git clean` 还原 `frontend/dist`） | 通过 | 新增 `app/login/page.tsx` 与 `app/register/page.tsx`（客户端组件，结构对称）：用户名+密码表单调 `apiClient.authLogin`/`authRegister`（2.1 的 face "auth" 通道）；成功 `setSession({token, userId: res.user_id, username})` 并 `removeItem("fluxcv_current_user")` 清旧键（design Compatibility），`router.replace` 跳 `?next=` 目标或 `/workspace`；`?next=` 经 `safeNext` 只接受站内绝对路径（拒 `//` 与外域），在 `useEffect` 里经 `window.location.search` 读取一次（避开 `useSearchParams` 的 Suspense/CSR-bailout 构建限制）；错误经 `APIError.message` 内联显示在表单上方（`role="alert"`），不弹全局提示；auth 面 401/503 `AUTH_NOT_CONFIGURED` 不派发任何事件（2.1 分流保证，令牌框不弹）；已登录访问时 `useEffect` 重定向目标页；两页互跳链接透传 `next`。`api-client.ts` 增 `AuthSessionResponse`（`{token, user_id, username}`，对齐后端 auth 路由响应）与 `authLogin`/`authRegister` 两方法。范围备注：注册页未加确认密码字段（任务卡 Steps 只列用户名+密码；后端 422 校验消息已内联显示）。提交 `28157fe` |
| 2.3 | Verify：`npx tsc --noEmit` 0 错误、`npm run lint` 无警告无错误、`npm run build` 成功（构建后 `git checkout` + `git clean` 还原 `frontend/dist`） | 通过 | 新增 `components/session-gate.tsx`：`SessionGate` 客户端组件——挂载时无会话即 `router.replace("/login?next=<pathname+search>")`；监听 `SESSION_EXPIRED_EVENT` 清会话并跳登录页，`redirecting` 标志保证并发过期只跳一次；children 原样渲染（SSR 预渲染期 useEffect 不执行，window 访问安全）。`LogoutButton` 同文件导出：`apiClient.authLogout()`（新增 face "auth" 方法，401 不派发事件避免登出死循环）无论服务端结果如何都 `clearSession()` 跳 `/login`。包装：`workspace/page.tsx` 默认导出改 `SessionGate` 包原 `Suspense+WorkspaceContent`（gate 不依赖 searchParams，放 Suspense 外），`headerActions` 插槽增登出按钮（resume-editor.tsx 零改动）；`resumes/page.tsx` 默认导出改 `SessionGate` 包新命名的 `ResumesContent`，header 右侧按钮组（登出+新建简历）。范围备注：任务卡 Files 未列 `api-client.ts`，`authLogout` 方法是 Steps「调 POST /api/auth/logout」的必要载体。提交 `e5ea821` |
| 2.4 | Verify：`npx tsc --noEmit` 0 错误、`npm run lint` 无警告无错误、`npm run build` 成功（构建后还原 `frontend/dist`） | 通过 | 新增 `components/change-password.tsx`：`ChangePasswordButton`——受控 Dialog（关闭即重置表单与错误），旧密码+新密码+确认新密码表单；提交前先本地校验两次新密码一致（「两次输入的新密码不一致」内联），再调 `apiClient.authChangePassword`（新增 face "auth" 方法，请求体 `{old_password, new_password}` 对齐后端 1.4 路由）；成功 `clearSession()` 跳 `/login`（服务端已使全部会话失效，不setBusy 直接跳转）；400 `INVALID_CREDENTIALS`（原密码不正确）与 422 校验消息经 `APIError.message` 内联 `role="alert"` 显示；auth 面 401/400 不触发会话失效跳转（2.1 分流保证）。`workspace/page.tsx` headerActions 插槽在登出按钮旁加「修改密码」入口。提交 `9232987` |
| 2.5 | Verify：`npx tsc --noEmit` 0 错误、`npm run lint` 无警告无错误、`npm run build` 成功（构建后 `git checkout` + `git clean` 还原 `frontend/dist`） | 通过 | `api-client.ts` 增 `getAiStatus()`（`GET /api/ai/status`，face "business"＝登录会话凭据；响应 `{has_api_key, llm_available}` 对齐后端 1.6/A1 口径）。`workspace/page.tsx` AI 探测 effect 重写：`getAdminToken()`+`getModelConfig()`（运维面）→ `getSession()`+`getAiStatus()`（业务面），`llm_available === true` 决定「AI 增强」入口显示；未登录（`getSession() === null`）直接置 false 不发起探测；探测失败 catch 静默置 false（不显示 AI 报错）；登录状态变化后重新探测的路径＝重新登录/登出走页面重新挂载（自动探测）+ 新增监听 `SESSION_EXPIRED_EVENT` 会话过期时立即收起 AI 入口（SessionGate 同时跳登录）；删除 `ADMIN_TOKEN_CHANGED_EVENT` 监听与 admin-token import（AI 探测不再依赖管理令牌）。范围备注：运维面令牌读写与连接测试行为不变——`getModelConfig`/`testConnection` 等四方法保留（仍被配置页/连接测试使用），仅工作区打开时的 AI 探测不再调用它们。提交 `ee02691` |
| 3.1 | Verify：No test needed（由 1.7 测试与 3.3 手工走查覆盖）；人工核对三件套格式与内容 | 通过 | 演示数据三件套本地齐备并核对：档案 `backend/data/user_demo_showcase.json`（user_profile：基本信息/教育/技能/荣誉/求职意向/证书/自我评价/default_scenario，格式与现有单用户文件一致）、点库 `point_library/user_demo_showcase.json`（6 个项目）、快照 `resumes/user_demo_showcase.json`（3 份：draft×2 + submitted×1，满足至少两份且 draft/submitted 各一）；内容均为演示假数据（张明/13800138001 示例号段/示例邮箱），无真实个人信息。按 design.md L45 决策仅档案文件入库为演示资产：点库目录本就被 .gitignore 排除（本地运行生成），快照目录为运行时数据不入库；克隆仓库后 demo 登录空点库/空简历属设计接受形态（spec「现有数据」语义）。提交 `8842096` |
| 3.2 | Verify：`grep -n "FLUXCV_JWT_SECRET"` 三文件均有匹配（backend/.env.example L55/L63、API.md L27/L51/L767、README.md L25/L105/L112）；No test needed | 通过 | `API.md` 鉴权章节改写为「鉴权（两层门）」：两层门对照表（运维面四端点走管理令牌 / 其余业务路由走 Bearer 会话，凭据互不通用）+ 管理令牌小节（401 UNAUTHORIZED / 503 ADMIN_TOKEN_NOT_CONFIGURED 语义不变）+ 新增「登录会话（业务面）」小节（JWT HS256、Bearer 用法、固定有效期无刷新、改密全失效）+ 四个 auth 接口表（201/200 响应结构对齐路由实现）+ 认证错误码表（400/401/403/409/503 六行，错误码常量逐一对照 exceptions.py/tokens.py 核实）+ 演示账号段落；开放接口表增补 register/login 两行。`API.md` 环境变量区与 `backend/.env.example` 的过时 admin token 注释（「every /api route except…」）同步改为运维面语义并补 JWT/demo 变量；`frontend/.env.example` admin token 注释补两层门与登录会话说明；`README.md` 技术栈鉴权行改两层门描述，环境变量节补 `FLUXCV_JWT_SECRET` 与演示账号两开关及三条说明。范围备注：核心端点各小节无逐端点鉴权说明（唯一说明处即鉴权章节），故无逐节改动。提交 `e49a406` |
| 3.3 | Verify：全量 `./venv/Scripts/python -m pytest -q tests`（1373 passed, 1 skipped，339s）；前端 `npm run lint`（0 警告 0 错误）＋`npx tsc --noEmit`（0 错误）＋`npm run build`（成功，9 页静态导出，构建后 `git checkout`+`git clean` 还原 `frontend/dist`）；真实浏览器走查（路径与结果见 QA 节）＋curl API 层补充验证 | 通过 | 走查通过：未登录直访重定向 `/login?next=…`、注册自动登录、刷新会话保持、登出（后端 200＋会话键清除）、AI 入口按会话探测、header 登出/改密入口。走查发现并修复 1 个阻断缺陷：workspace/resumes/resume-editor 三页沿用旧 `storage.ts` 的 `ensureCurrentUserId()` 随机生成 uid，与 JWT `sub` 不一致，新注册用户被 1.8 `ensure_own_identity` 全量 403；修复为三页统一 `getUser()?.userId` 取会话身份并整体删除 `storage.ts`，复验新用户 17 请求 200＋1 创建 201 零 403、存量会话恢复。curl API 层：demo 登录 200 且三件套（profile/3 快照/16 点）200、坏 token 401、改密 200→旧 token 401→新密码登录 200、demo 停用登录 401 INVALID_CREDENTIALS（与 auth.py「停用统一按 401」一致）；运维面令牌流程由全量 pytest 运维面套件覆盖全绿。未逐项项：会话过期自动跳登录（`SESSION_EXPIRED_EVENT`→SessionGate）未单独触发 401 过期场景（机制由 2.1 分流＋2.3 SessionGate 交付）；录入→选点→快照→导出全手动操作链未逐项走查（各环节后端行为由全量 pytest 覆盖）。走查产物已清理：3 个测试账号及其数据文件删除、dist 还原。提交 `201e516` |

## 规格一致性

检查时间：2026-12-22　轮次：第 1 轮
改动范围：`df48503..9ae8461`，共 68 个文件
检查方式：按规格一致性检查逐条对照（只读，未运行测试）

### 对照汇总

| 承诺来源 | 行数 | 符合 | 有问题 | 不适用 | 未核实 |
|---|---|---|---|---|---|
| 任务 | 16 | 16 | 0 | — | 0 |
| 需求（新增、修改） | 32 | 31 | 1 | — | 0 |
| 需求（删除） | 0 | — | — | 无删除类需求 | — |
| 需求（改名） | 0 | — | — | 无改名类需求 | — |
| 场景 | 110 | 104 | 6 | — | 0 |
| 设计决定 | 17 | 17 | 0 | — | 0 |
| 规格外行为 | — | — | 1（即 W1） | — | — |

场景 6 个问题 = W2、W4 各 1 个场景，W3 涉及 4 个前端场景；均为下文同编号问题，不另立条目。

### CRITICAL

无

### WARNING

- **W1** ADDED 需求「业务接口需要登录会话」（api-access-control）：`GET /api/profiles` 被列入运维面走管理令牌——它既不在规格运维面清单（仅 4 个端点）也不在公开清单，按该需求应要求登录会话；同时构成规格外的管理令牌保护行为
  - 位置：`backend/app/security.py`（OPS_REQUESTS 含 `/api/profiles`）＋ `backend/app/routes/data_entry/__init__.py`（拆出 `data_entry_ops_router` 挂载）；`backend/tests/test_session_gate.py` 已按运维面语义断言该端点
  - 说明：实现期的有意识决策（本文件「任务验证」1.5 范围备注①：该端点返回全部用户列表且前端零调用，收归会话面会让任意登录用户枚举用户身份），但规格变更与 tasks.md 1.5 均未同步
  - 归因：规格 → 阶段 3（待用户裁决的另一读法：改实现把该端点收归会话面 → 阶段 4；按信息暴露面判断运维面更合理，建议改规格）
  - 修法：在 `specs/api-access-control/spec.md` 的「受保护接口需要管理令牌」需求正文运维面清单补列 `GET /api/profiles`（获取所有用户列表，前端零调用），并补对应场景行；不改代码
  - 处理：已裁决（2026-12-22 阶段小结 CP 用户确认）——按修法改规格，`GET /api/profiles` 补列 `api-access-control` 运维面清单（规格同步在阶段 6 执行）；代码未动
- **W2** 场景「大小写不同的用户点库隔离」（experience-point-library）无按场景条件断言的测试
  - 位置：`backend/tests/test_point_api.py` 仅 `test_api_invalid_user_id`（`bad.id`）覆盖身份不一致；搜过 `backend/tests/` 全部文件的 `Alice|case|大小写`，改动前后均无大小写专项用例（属既有缺口，但 tasks.md 1.8 步骤明示「含仅大小写不同的用户隔离用例改 403」）
  - 归因：实现 → 阶段 4
  - 修法：`test_point_api.py` 增 1 条用例：会话身份 `alice` 请求 `Alice` 的点库 → 403，且不产生 `Alice.json` 文件
  - 处理：已补——`test_api_case_variant_user_id_is_isolated`（auth_client 建 project+point 后对 `uid.swapcase()` 断言 GET 点库/GET projects/POST projects 均 403，再以 `os.listdir(point_library)` 精确名断言不产生变体文件——Windows `Path.exists()` 对路径大小写不敏感，exists() 会命中自身小写文件，故用目录列表比对，该环境特性已注记入测试注释）；目标套件 43 passed、全量 1375 passed；提交 `79681dc`
- **W3** 4 个前端场景缺真实浏览器证据：「登录页错误内联展示」「修改密码成功回到登录页」（user-auth；后者 UI 跳转部分，API 流已由 curl 验证）、「会话失效后跳转登录页」「并发 401 只处理一次」（api-access-control）
  - 位置：`frontend/src/app/login/page.tsx`（内联错误）、`frontend/src/components/change-password.tsx`、`frontend/src/components/session-gate.tsx`（过期跳转与 redirecting 标志）；机制均已实现并经代码核对，3.3 走查未触发这些分支（QA 节已披露）；前端无自动化测试基建（基线）
  - 归因：实现（验证证据缺口，非行为错误）→ 阶段 5 补验
  - 修法：补一轮定向浏览器走查：错误密码登录看内联 401、改密成功回登录页、把 localStorage 会话 token 改为垃圾值后请求业务接口（401 → 清会话跳登录页）
  - 处理：已补——2026-12-22 Playwright（Edge headless）定向走查 3 条路径＋旧/新密码复登，共 11 项断言全部通过，「并发 401 只处理一次」由垃圾令牌路径并发 401 单次跳转覆盖（详见 QA 节「定向走查」）
- **W4** 场景「启动时警告」（api-access-control：未配置 `FLUXCV_JWT_SECRET`）无断言测试
  - 位置：`backend/app/main.py`（lifespan 内 warning 日志，代码已实现）；`backend/tests/` 搜 `caplog|lifespan|warning` 无启动警告断言；管理令牌侧同名场景为既有缺口，随本条一并说明
  - 归因：实现 → 阶段 4
  - 修法：新增 1 条 caplog 用例：未配置 `FLUXCV_JWT_SECRET` 时启动输出警告
  - 处理：已补——核查发现警告实现缺失（前轮「代码已实现」判断有误：main.py lifespan 原仅含管理令牌警告，JWT 警告从未落地），故升级为补实现＋测试：lifespan 增 `FLUXCV_JWT_SECRET is not set` 警告（对齐管理令牌警告的两行注释风格、不含密钥值）＋caplog 用例 `test_startup_warns_when_jwt_secret_unset`（TestClient 触发 lifespan，断言记录含该文案且均不含 `SECRET` 值）；全量 1375 passed；提交 `79681dc`

### SUGGESTION

无

### 未核实

无

### 结论

没有 CRITICAL；WARNING 4 个（W1 归因规格、待用户裁决；W2/W4 为补测试；W3 为补一轮定向走查）。本检查未运行测试，验收证据见本文件后续各节。

## 回归验证

证据来源说明：阶段 5 在 HEAD `79681dc`（含 W2/W4 修复后的最后一次代码改动）实跑后端全量 pytest 与提交信息检查；前端 lint/tsc/build 取自 3.3 实跑（`201e516` 之后前端代码未再改动，`79681dc` 仅涉后端实现/测试与文档）。定向浏览器走查见 QA 节。

失败项逐个对照测试基线，标明是新增还是历史遗留。

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|
| 静态检查 | 前端 `npm run lint`、`npx tsc --noEmit`（3.3 实跑） | 0 警告 0 错误；tsc 0 错误 | 无 | 无 |
| 单元 | 后端全量 `./venv/Scripts/python -m pytest -q tests`（阶段 5 在 `79681dc` 实跑，389.8s） | 1375 passed, 1 skipped（基线 1373 全绿＋W2/W4 新增 2 条） | 无 | 无 |
| 集成 | 全量套件中的网关/双门/各能力 API 用例＋3.3 curl API 层（demo 三件套、坏 token 401、改密链路、demo 停用 401） | 通过 | 无 | 无 |
| 兼容性回归 | 全量套件内运维面用例（test_admin_auth、test_llm_config_routes 等）＋公开清单路由扫描＋`npm run build`（9 页静态导出，构建后 dist 已还原核对） | 运维面 401/503 语义逐字保留；BREAKING（业务接口不再接受管理令牌）为提案已确认的变更目标 | 无 | 无 |
| 端到端 | 真实浏览器走查 6 路径（3.3 实测）＋定向走查 3 路径（阶段 5 实测，见 QA 节）＋curl API 层补充 | 通过 | 无 | 无 |
| 性能与安全 | 性能：未运行。原因：本地单实例工具、基线无性能基准、本变更无性能验收线；每请求读一次 accounts.json 属 design.md Risks 已记录的设计代价。安全：由各套件断言（凭据不进响应/日志、401 统一提示不泄露账号存在性、403 先于任何读写、bcrypt 哈希、payload 恰四键）＋网关用例（畸形体 401 非 422、OPTIONS 放行、未知路径 401） | 安全项通过；性能未测（原因如上） | 无 | 无 |
| 提交信息 | `bash tools/check-commit-msg.sh --range df48503..HEAD`（阶段 5 于 HEAD `79681dc` 复跑；WSL bash 环境；`79681dc` 提交时亦过本地 commit-msg hook） | 退出码 0，全部合格 | 无 | 无 |

项目无 CI，Hook 等价命令即提交信息检查（已运行）；CI 实际结果一栏不适用。

## 审查

独立代码审查（阶段 5，只读子代理，范围 `df48503..79681dc` 前的全部代码改动；令牌链路、`?next=` 开放重定向、凭据处理、401 去重均核查无问题）。无 CRITICAL。

| 意见 | 来源 | 处理 |
|---|---|---|
| W-R1 `accounts.json` 读改写无锁且临时文件名固定（`accounts.json.tmp`）：单进程 async 内安全，多 worker／多实例部署会互丢更新 | 代码审查 WARNING | 记录不修——属文件存储层既有属性（点库/档案同构），非本变更引入；design.md Risks 已记「每请求读一次 accounts.json」的设计代价；当前部署形态为本地单进程。2026-12-22 阶段小结 CP 用户确认不立项 |
| W-R2 文档未跟上双门改造：`API.md` 多处错误表仍写 400 `INVALID_USER_ID`／「管理令牌」鉴权语义，`uploads.py` L4 docstring 仍写「需管理令牌」 | 代码审查 WARNING | 已修复——`API.md` 15 处（错误表 400 行改 403 `ACCESS_DENIED`、会话门 503/401 语义、经历整理/快照/Logo 上传的鉴权描述、错误码汇总表）＋`uploads.py` docstring 改「需登录会话（Bearer）」；提交 `79681dc` |
| S-1 `active_sessions` 只增不减（无后台清扫，仅登出/改密/停用移除），过期会话条目长期留存 | 代码审查 SUGGESTION | 记录不修——校验时 exp/ver/sid 不匹配即拒，过期条目仅占存储，不影响鉴权正确性 |
| S-2 跨 tab 会话过期成僵尸态：另一 tab 不监听过期事件，停留旧页面直到下次请求 401 自愈 | 代码审查 SUGGESTION | 记录不修——本地单用户工具影响有限；自愈路径已由定向走查 P3 验证 |
| S-3 demo 开关关闭时启动不清理 demo 残留会话 | 代码审查 SUGGESTION | 记录不修——残留 sid 校验不过即 401，无安全影响 |
| S-4 HEAD 请求被会话门 401（`PUBLIC_REQUESTS` 按方法精确匹配，`HEAD /api/scenarios` 不在白名单） | 代码审查 SUGGESTION | 记录不修——前端不以 HEAD 打业务接口；浏览器预检 OPTIONS 已放行 |
| S-5 登录无速率限制，可被暴力试密码 | 代码审查 SUGGESTION | 记录不修——本地单实例、无公网暴露形态；如后续公网部署需连同 W-R1、HTTPS 一起另立任务 |

## QA

真实浏览器走查（2026-12-22，后端 uvicorn :8000＋前端 Next dev :3000；走查用临时 JWT secret／管理令牌／demo 密码经环境变量注入，结束后已停服务并清理测试账号与数据文件）：

| 路径 | 结果 |
|---|---|
| 未登录直访 `/workspace`、`/resumes` → 重定向 `/login?next=%2Fworkspace` | 通过 |
| 注册 → 201 自动登录进入工作台（localStorage userId = JWT sub = 页面请求身份，三元一致） | 通过 |
| 刷新页面会话保持，空态展示正常 | 通过 |
| 新注册用户工作台／resumes 全量接口 17×200＋1×201，无 403（缺陷修复后复验） | 通过 |
| 登出 → `POST /api/auth/logout` 200、会话键清除、回登录页 | 通过 |
| header 登出／修改密码入口可见，AI 入口按会话探测显示 | 通过 |

curl API 层补充（dev server 曾出现一次 RSC 请求挂起、判定本地环境问题后，受影响条件改在 API 层验证）：demo 登录 200 且三件套 200（3 快照 16 点）；坏 token 401；改密 200→旧 token 401→新密码登录 200；demo 停用后登录 401。

### 定向走查（W3 补验，2026-12-22）

同一环境（uvicorn :8000＋Next dev :3000，临时密钥经环境变量注入）。Playwright（Edge headless）对规定 3 条路径及旧/新密码复登共 11 项断言全部通过；截图 4 张存于走查临时目录（未入库）。

| 路径 | 断言 | 结果 |
|---|---|---|
| 错误密码登录 | 表单内联 `role=alert`（「用户名或密码不正确」）、停留 `/login` 无跳转、URL 无 `next=` | 通过 |
| 正确登录 | 进入 `/workspace` | 通过 |
| 修改密码成功 | 回 `/login`，localStorage `fluxcv_session` 已清除 | 通过 |
| 旧密码复登 | 401 内联提示（服务端日志 `FluxCVException: 用户名或密码不正确`） | 通过 |
| 新密码复登 | 登录成功进 `/workspace`（`password_version` 已 +1） | 通过 |
| token 改垃圾值访问业务面 | 踢回 `/login?next=%2Fworkspace`，本地会话已清除 | 通过 |
| 并发 401 只处理一次 | 垃圾令牌下工作台 8 个业务请求并发 401（服务端日志逐条 `登录会话缺失、无效或已过期`），前端仅单次跳转、无循环；`GET /api/scenarios`（公开）全程保持 200 | 通过 |

走查后清理：测试账号 `wtuser0112` 从 `accounts.json` 移除、`resumes/user_1797905635171_tju6t4.json` 删除、双服务停止、`frontend/dist` 经 `git checkout`＋`git clean` 还原（dev 输出不入库）。

## 验收条件

对应 `proposal.md` 的验收条件，逐条给出证据。

| 验收条件 | 证据（测试名、命令输出或可观察结果） | 结论 |
|---|---|---|
| 1. 无有效会话访问业务接口 401、不执行业务、不含用户数据 | test_session_gate（默认拒绝、无请求体/畸形体/未知路径先拒绝）；QA 未登录直访重定向 | 通过 |
| 2. 注册：创建并可登录；大小写折叠重名 409；用户名/密码不合法被拒；密码下限 ≥8 ≤72 字节（design 决定 3） | test_auth_api（201/409/422）、test_accounts；QA 注册自动登录 | 通过 |
| 3. 登录：正确凭据获会话；凭据错误统一 INVALID_CREDENTIALS 提示 | test_auth_api；curl demo 停用登录 401 同消息 | 通过 |
| 4. 身份隔离：全部落自己的数据键；他人 user_id 被拒且不泄露 | 各能力套件 403 用例（test_gap_fill:745、test_resume_selection:962、test_resume_snapshot:963、test_resume_structure:321、test_resume_source_api:85/89、test_resume_export:200、test_tag_routes:556、test_point_api:33）；QA 新用户 17×200+1×201 零 403 | 通过 |
| 5. 登出后原凭据访问返回 401 | test_session_gate 全路径（登出→旧令牌 401）、test_auth_api | 通过 |
| 6. 修改密码：旧密码错 400；成功后旧密码失效、新密码可登录；已发会话全失效（design 决定 4） | test_auth_api（400/版本+1/全失效）、test_accounts.set_password；curl 改密 200→旧 token 401→新密码登录 200 | 通过 |
| 7. 运维接口仍需管理令牌（无/错令牌 401、未配置 503）；业务接口不再接受管理令牌 | test_admin_auth、test_llm_config_routes（随全量绿）、test_session_gate（X-Admin-Token 打业务路径 401） | 通过 |
| 8. 演示账号：启用可登录且数据为 user_demo_showcase；未启用无法登录 | test_demo_account（5 用例）；curl demo 登录 200＋三件套 200、停用 401；3.1 三件套入库 | 通过 |
| 9. 公开白名单无需登录可访问 | test_admin_auth 开放清单路由扫描（含新增 register/login）；全量套件公开端点用例 | 通过 |
| 10. 前端：未登录跳登录、登录进目标页、刷新保持、登出回登录页、认证错误统一引导重登 | QA 走查 6 路径＋W3 定向走查（错误内联、改密回登录页、垃圾令牌并发 401 单次跳转，见 QA 节定向走查） | 通过 |
| 11. 响应体与日志无明文密码；密码仅哈希存储 | test_auth_api/test_accounts 响应与日志断言；accounts.py bcrypt；test_token_service payload 恰四键 | 通过 |
| 12. 后端全量 pytest 通过（含重写的既有测试）；前端 lint、tsc 0 错误，build 通过并还原 dist | 3.3 实跑：1373 passed, 1 skipped；lint/tsc 0 错误；build 成功且 `git checkout`+`git clean` 还原后核对 | 通过 |

## 未覆盖的范围

- **性能**：未运行基准。本地单实例工具、测试基线无性能基准、本变更无性能验收线；「每请求读一次 accounts.json」属 design.md Risks 已记录的设计代价。
- **多 worker／多实例部署形态**：未验证。`accounts.json` 读改写无锁（审查 W-R1）在该形态下会互丢更新，当前本地单进程运行不触发；公网部署所需的 HTTPS、反向代理、登录速率限制（审查 S-5）亦不在本变更规格内。
- **会话 24h TTL 自然过期**：未做真实时钟等待。`exp/ver/sid` 校验由 test_token_service 单元覆盖，前端过期跳转由垃圾令牌路径等价覆盖（令牌无效与过期走同一 401 分支）。
- **浏览器兼容性**：走查仅 Chromium（Edge headless）；Firefox/Safari 未测。移动端／窄屏布局未走查。
- **运维面四端点的浏览器走查**：未做（配置页令牌流程与 3.3 之前行为一致，回归由 test_admin_auth/test_llm_config_routes 全量覆盖）。

## 交付

变更说明（2026-12-22）：

- **新增账号与会话体系**：`POST /api/auth/register`（注册即登录）、`POST /api/auth/login`、`POST /api/auth/logout`、`POST /api/auth/change-password`。会话为 HS256 JWT（7 天，payload 含 `sub`/`ver`/`sid`/`exp`）；改密后全部旧会话立即失效。前端新增 `/login`、`/register` 页面与会话门：未登录访问 `/workspace`、`/resumes` 跳登录页，登录成功回原目标页；设置区提供修改密码，工作区提供登出。
- **鉴权模型改为两层**：`/api` 业务接口从「管理令牌」改为「登录会话 + 请求身份与会话一致」（不一致返回 403 `ACCESS_DENIED`）；管理令牌收窄到运维面接口（`GET/POST /api/config`、`DELETE /api/config/api-key`、`POST /api/test-connection`、`GET /api/profiles`）。公开接口新增注册与登录。
- **数据与配置**：账号存 `backend/data/accounts.json`（bcrypt，原子写；删除该文件即回到无账号状态，业务数据不受影响）。升级注意：**必须配置 `FLUXCV_JWT_SECRET`**（未设置时注册/登录/会话校验返回 503 `AUTH_NOT_CONFIGURED` 并有启动警告）；可选 `FLUXCV_DEMO_ACCOUNT_ENABLED` + `FLUXCV_DEMO_ACCOUNT_PASSWORD` 预置演示账号（数据键固定 `user_demo_showcase`）；运维令牌仍用 `FLUXCV_ADMIN_TOKEN`（未配置时运维面接口 503，行为不变）。
- **前端行为**：会话存 localStorage `fluxcv_session`（并清除废弃的 `fluxcv_current_user`）；业务请求自动附带 `Authorization: Bearer`，业务 401 清会话跳登录页（并发合并一次）；运维面请求附带 `X-Admin-Token`，401 仍走令牌输入框、503 仍走配置提示。接口文档（API.md）的两层鉴权说明已随 79681dc 同步。

| 步骤 | 状态 | 链接或说明 |
|---|---|---|
| 正式规格已同步 | 完成 | 2026-12-22，14 份规格变更全部合入 `.viberigor/specs/`：13 个既有能力合并（api-access-control、core-workspace、experience-point-library、frontend-api-errors、gap-fill、legacy-cleanup、resume-editor、resume-export、resume-management、resume-selection、resume-snapshot、resume-structure、workspace-ai），user-auth 新建；无阻塞，自检通过（无变更标题残留、无重名、未涉及需求一字未动） |
| PR | 未做 | 仓库无 PR 流程（单人本地仓库，直接提交 main）；本次同步与后续提交的推送待用户当次同意 |
| 合并 | 不适用 | 无独立分支，工作直接在 main |
| 发布 | 未做 | 本地单机工具，无发布流水线；交付形态为提交进入 main |
| 发布后验证 | 不适用 | 未发布；等效验证为阶段 5 全量回归（1375 passed + 1 skipped）与 W3 定向浏览器走查（11/11 通过） |

本任务记下的范围外问题：无新增——审查发现的 W-R1 与 S-1..S-5 处理意见见「审查」表（均记录不修或已修），W-R1（accounts.json 并发写无锁）已经阶段 5 小结 CP 用户确认**不立项**（属文件存储层既有属性，多 worker 部署形态整体不在本变更范围，另见「未覆盖的范围」）；既有清单见 `.viberigor/issues.md`（I-001..I-020）。
