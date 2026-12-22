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

<`vr-spec-verify` 的汇总表、问题清单和结论。CRITICAL 写明如何修复；WARNING 写明已修复或留待用户确认的理由。检查不可用而改为手工检查时在这里注明。>

## 回归验证

失败项逐个对照测试基线，标明是新增还是历史遗留。

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|
| 静态检查 | | | | |
| 单元 | | | | |
| 集成 | | | | |
| 兼容性回归 | | | | |
| 端到端 | | | | |
| 性能与安全 | | | | |
| 提交信息 | | | | |

没有运行的类别写明原因。

## 审查

| 意见 | 来源 | 处理 |
|---|---|---|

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

## 验收条件

对应 `proposal.md` 的验收条件，逐条给出证据。

| 验收条件 | 证据（测试名、命令输出或可观察结果） | 结论 |
|---|---|---|

## 未覆盖的范围

<没有验证到的行为、环境或数据，以及原因。>

## 交付

变更说明：<项目没有 CHANGELOG 时写在这里；有的话写“见 CHANGELOG”。>

| 步骤 | 状态 | 链接或说明 |
|---|---|---|
| 正式规格已同步 | | |
| PR | | |
| 合并 | | |
| 发布 | | |
| 发布后验证 | | |

本任务记下的范围外问题：<问题清单里的编号和当前状态；没有时写“无”。>
