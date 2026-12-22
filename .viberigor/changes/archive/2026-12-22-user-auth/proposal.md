# Proposal

## Why

现状没有账号体系：后端不存用户，身份是前端自报的 `user_id` 字符串，唯一的门禁是全局管理令牌。后果：

- 多人使用时，任何拿到管理令牌的人可以读写任意 `user_id` 的档案、点库和简历——数据隔离完全靠"别人不知道你的 id"；
- 无法切换身份：换身份要手改浏览器 localStorage（`fluxcv_current_user`），没有任何界面；
- 未来公网开放（已确认的方向）在现状下等于把所有用户数据暴露给任何访客，必须先有登录体系。

## Classification

- **Type**: feature
- **Level**: L3（复杂度 C3：后端新增账号存储与会话层、全部业务路由的鉴权与身份来源变更、前端新增登录注册与门禁改造；风险 R3：变更公共契约——业务接口鉴权方式，且涉及权限。不升 L4：本地工具、无生产环境，旧数据明确不迁移，无数据迁移窗口问题。）

## What Changes

1. 后端新增账号存储与账号接口：注册（用户名+密码）、登录、登出、修改密码。密码按公网标准哈希存储；用户名唯一性不区分大小写；账号带不可变的内部 `user_id`（沿用现有生成格式）作为数据键，用户名只是登录凭据。
2. **BREAKING** 业务接口（档案、点库、简历、快照、导出、录入、AI 等）的鉴权从"管理令牌"改为"登录会话"：身份从会话解析，只能访问自己的数据；请求中自报的 `user_id` 与会话身份不一致时拒绝。
3. 管理令牌收窄到运维面：模型配置（`/api/config`）、连接测试等部署级接口仍按现有 `FLUXCV_ADMIN_TOKEN` 机制（含 503 未配置语义）。
4. 公开接口白名单在现有基础上增加注册与登录接口；现有白名单（health、词表、场景、文档、logo 图片）保持不变。
5. 前端新增注册页与登录页；工作区入口的管理令牌门改为登录门：未登录访问 `/workspace`、`/resumes` 跳登录，登录后进入；会话凭据持久保存、刷新不丢；提供登出。
6. 前端在设置区提供修改密码入口。
7. 预置演示账号：由 `.env` 控制启用与密码（变量命名阶段 2 定），启用时可登录，数据键固定为 `user_demo_showcase`，登录后看到现有展示数据；未启用时该账号不存在。
8. 旧数据不迁移：现有 `user_*.json` 原地保留不删（仓库演示资产不动）；未跟踪的 `backend/data/user_demo_showcase.json` 是否入库为演示资产在阶段 2 决定。
9. 会话机制（Bearer 令牌 vs cookie）与是否放开 CORS credentials 为阶段 2 比较项；现有规格"CORS 不返回 credentials"是 cookie 方案的改约约束。
10. 认证相关错误码按需新增（未认证、凭据错误等），阶段 3 在 `frontend-api-errors` 与相关能力落规格。

范围外：邮箱绑定、找回密码、账号注销、公网验证码/限流、多管理员角色制。

## Existing Behavior To Preserve

对照 `api-access-control` 正式规格与 `backend/app/security.py` 核实：

1. 公开接口白名单行为：`GET /health`、`GET /api/health`、`GET /api/tags/vocabulary`、`GET /api/scenarios`、`/docs`、`/redoc`、`/openapi.json`、logo 图片正则，均无需任何凭据可访问。
2. 运维面管理令牌行为：`X-Admin-Token` / `Authorization: Bearer` 任一匹配；缺失或错误 401 `UNAUTHORIZED`；未配置 503 `ADMIN_TOKEN_NOT_CONFIGURED`；令牌不进响应与日志；鉴权失败记 warning。此机制在运维接口上原样保留。
3. 业务功能行为本身（档案读写、点库、录入、快照、导出、AI 抽取与确认、标签词表）不变，只换身份来源与鉴权方式。
4. 前端 `NEXT_PUBLIC_API_URL` 统一后端地址的机制不变。
5. 仓库现有演示数据资产（`backend/data/` 下已跟踪文件）不动。
6. CORS 白名单机制（`CORS_ORIGINS` 配置、默认仅本地来源）不变，除非阶段 2 决定为 cookie 会话放开 credentials。

## Acceptance Criteria

1. 未携带有效会话访问任意业务接口：返回 401（认证错误码），不执行业务逻辑，响应不含任何用户数据。
2. 注册：合法用户名+密码创建账号并可登录；重名（不区分大小写）被拒绝并提示；用户名长度/字符不合法被拒绝；密码强度下限按阶段 2 设计执行。
3. 登录：正确用户名+密码获得会话；凭据错误返回统一的错误提示（不区分"用户不存在"与"密码错误"）。
4. 身份隔离：会话内创建档案、录入经历点、创建/编辑/快照/导出/删除简历，全部落在登录账号自己的数据键上；带他人 `user_id` 的请求被拒绝且不泄露他人数据。
5. 登出后，原会话凭据再访问业务接口返回 401。
6. 修改密码：验证旧密码后修改成功；旧密码立即失效，新密码可登录；已发会话的失效策略按阶段 2 设计执行。
7. 运维接口仍需管理令牌：无令牌/错令牌 401、未配置 503，与现状一致；业务接口不再接受管理令牌。
8. 演示账号：`.env` 启用时演示账号可登录，登录后档案/点库/简历即 `user_demo_showcase` 现有数据；未启用时无法登录。
9. 公开白名单接口无需登录可访问（回归现有场景）。
10. 前端：未登录打开 `/workspace` 与 `/resumes` 跳登录页；登录成功进入目标页；刷新页面保持登录；登出回到登录页；业务请求收到认证错误统一引导重新登录。
11. 任何响应体与日志不出现明文密码；密码仅以哈希存储。
12. 后端全量 `pytest -q tests` 通过（含按新鉴权重写的既有测试）；前端 `npm run lint`、`npx tsc --noEmit` 0 错误，`npm run build` 通过并还原 `frontend/dist`。

## Capabilities

### New Capabilities
- `user-auth`: 账号注册/登录/登出/修改密码、会话鉴权、预置演示账号。

### Modified Capabilities
- `api-access-control`: "受保护接口需要管理令牌""未配置令牌时拒绝访问""公开接口保持开放""前端保存并附带令牌""前端在 401 时请求输入令牌""前端在 503 时显示配置提示""前端可以清除令牌"按业务/运维两层与登录语义重写；"跨域来源由配置决定"视会话方案可能修改。
- `workspace-ai`: AI 增强入口与"保存管理令牌"场景改为会话语义。
- `core-workspace`: 工作区可用性与"保存管理令牌"相关场景改为会话语义。
- `resume-management`: "无管理令牌时提示并重试"场景改为登录语义。
- `resume-editor`: source 接口描述中的"缺少管理令牌返回 401 `UNAUTHORIZED`"改为会话语义。
- `frontend-api-errors`: 新增认证相关错误码。
- 其余业务能力（`user-profile`、`experience-point-library`、`resume-snapshot`、`resume-export`、`resume-selection`、`gap-fill`、`resume-structure`、`resume-library`、`tag-vocabulary`）中涉及身份来源与鉴权的需求，阶段 3 逐份核对后列出具体改动。

## Impact

- 后端：`app/security.py`（门禁按业务/运维拆分）、`app/main.py`（中间件与路由装配）、`app/config.py`（会话、账号、演示账号配置）、新增账号模块与路由；全部 `app/routes/*` 的鉴权依赖与身份来源；`tests/` 中既有鉴权与业务测试需按新语义调整。
- 前端：`lib/admin-token.ts` 与 `components/admin-token-gate.tsx`（改造为登录门）、`lib/api-client.ts`（凭据附加与认证错误处理）、新增登录/注册页、`/workspace` 与 `/resumes` 入口、设置区改密入口、`lib/storage.ts`（本地 `user_id` 键改由会话提供）。
- 数据：新增账号存储（`DATA_DIR` 下）；既有数据文件格式不变。
- 配置与文档：`backend/.env.example` 新增演示账号开关与密码占位；`README.md`、`项目说明文档.md`、`backend/API.md` 同步。
- 已知问题关联：I-013（大小写文件名）——用户名唯一性不区分大小写 + 内部 `user_id` 作数据键，不扩大该暴露面。
