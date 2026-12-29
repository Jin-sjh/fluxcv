# fluxCV 后端 API 文档

## 服务信息

- **服务地址**: http://localhost:8000
- **API 文档**: http://localhost:8000/docs (Swagger UI)
- **健康检查**: http://localhost:8000/health

所有 HTTP 响应（含 401/503/429 与 CORS 预检）带统一安全响应头：`Content-Security-Policy`、`X-Content-Type-Options: nosniff`、`X-Frame-Options: DENY`、`Referrer-Policy: strict-origin-when-cross-origin`、`Permissions-Policy`；直接 HTTPS 或 `X-Forwarded-Proto: https` 时另带 `Strict-Transport-Security: max-age=31536000; includeSubDomains`。Caddy 部署时静态前端页面使用同一组头（见 `deploy/caddy/Caddyfile`）。

## 鉴权（两层门）

`/api` 路由由两层门保护（见 `app/security.py` 的 `AuthGate`），两层凭据相互独立：管理令牌不能访问业务路由，会话令牌也不能访问运维面端点。

| 门 | 保护范围 | 凭据 | 服务端未配置时 |
|---|---|---|---|
| 运维面（管理令牌） | 模型配置读写（GET/POST `/api/config`）、清除 API Key（DELETE `/api/config/api-key`）、连接测试（POST `/api/test-connection`）、用户列表（GET `/api/profiles`）、账号治理（GET `/api/admin/accounts`、GET `/api/admin/account-events`、POST `/api/admin/accounts/{disable,enable,revoke-sessions,delete}`）、积分运维（GET `/api/admin/credits`、GET `/api/admin/credit-transactions`、POST `/api/admin/credits/adjust`） | `X-Admin-Token: <管理令牌>` 或 `Authorization: Bearer <管理令牌>` | HTTP 503 `ADMIN_TOKEN_NOT_CONFIGURED` |
| 会话面（登录会话） | 其余全部 `/api` 业务路由（档案、经历、点库、选点、快照、导出、标签、AI 状态、当前会话积分余额等） | `Authorization: Bearer <会话令牌>`（见下文「登录会话」） | HTTP 503 `AUTH_NOT_CONFIGURED` |

### 管理令牌（运维面）

- 令牌由服务端环境变量 `FLUXCV_ADMIN_TOKEN` 设定（见 `.env.example`）。
- 缺失或错误的令牌：HTTP 401，错误码 `UNAUTHORIZED`。
- 服务端未设置（或只含空白）`FLUXCV_ADMIN_TOKEN`：运维面接口一律 HTTP 503，错误码 `ADMIN_TOKEN_NOT_CONFIGURED`，消息提示在服务端 `.env` 中配置后重启。服务启动时会输出一条警告。
- 鉴权失败只记为 WARNING 日志，日志和响应都不包含令牌。

### 登录会话（业务面）

会话为 JWT（HS256，由 `FLUXCV_JWT_SECRET` 签名），注册/登录成功后签发；此后所有业务请求带请求头 `Authorization: Bearer <token>`。令牌固定有效期（默认 7 天，`FLUXCV_ACCESS_TOKEN_EXPIRE_DAYS`），到期或登出后需重新登录，无刷新机制；修改密码成功后该账号**全部**旧会话立即失效。

认证接口：

| 方法 | 路径 | 说明 | 成功响应 |
|---|---|---|---|
| POST | `/api/auth/register` | 注册，即注册即登录（公开） | 201 `{token, user_id, username}` |
| POST | `/api/auth/login` | 登录（公开） | 200 `{token, user_id, username}` |
| POST | `/api/auth/logout` | 登出当前会话（需 Bearer） | 200 `{success: true}` |
| POST | `/api/auth/change-password` | 修改密码（需 Bearer），请求体 `{old_password, new_password}` | 200 `{success: true}`；该账号全部旧会话失效 |

- 用户名：3–32 个字符，仅字母、数字与下划线；用户 id 由服务端生成（`user_` 前缀随机串），数据记录不使用用户名。
- 密码：至少 8 个字符且不超过 72 字节（UTF-8）。
- 字段格式不合法：HTTP 422，错误码 `VALIDATION_ERROR`，`details.field` 指明字段。
- 登录/注册限流（进程内存滑动窗口，单 worker）：登录按客户端 IP + 用户名小写累计失败次数，窗口 `FLUXCV_LOGIN_FAILURE_WINDOW_SECONDS`（默认 900）内达到 `FLUXCV_LOGIN_MAX_FAILURES`（默认 5）后，后续请求（即使密码正确）在 `FLUXCV_LOGIN_LOCKOUT_SECONDS`（默认 900）内返回 429；达到阈值的那次失败仍返回 401 `INVALID_CREDENTIALS`；成功登录清空该键；不同 IP 或不同用户名互不影响，不存在的用户名同样计数并返回统一 401 文案。注册按客户端 IP 在 `FLUXCV_REGISTER_WINDOW_SECONDS`（默认 600）内累计每次尝试，达到 `FLUXCV_REGISTER_MAX_ATTEMPTS`（默认 10）后后续请求返回 429，成功注册不重置。重启清空计数；经 Caddy 反代时客户端 IP 由 `X-Forwarded-For` 还原。
- 429 响应契约：`{"status":"error","code":"RATE_LIMITED","message":"尝试过于频繁，请稍后再试","details":{"retry_after":<正整数秒>}}`，响应头 `Retry-After: <正整数秒>`。

认证与会话错误码：

| HTTP | 错误码 | 场景 |
|---|---|---|
| 400 | `INVALID_CREDENTIALS` | 修改密码时旧密码不正确（消息「原密码不正确」） |
| 401 | `INVALID_CREDENTIALS` | 登录用户名或密码错误；演示账号被停用后登录 |
| 401 | `UNAUTHORIZED` | 会话缺失、格式错误、已过期、已登出，或修改密码后的旧令牌 |
| 403 | `ACCESS_DENIED` | 持有效会话访问其他用户的数据（路径/请求体 `user_id` 与会话身份不一致） |
| 409 | `USERNAME_TAKEN` | 注册用户名已存在（大小写不敏感比对） |
| 429 | `RATE_LIMITED` | 登录失败次数达到阈值后的锁定期，或注册尝试次数达到窗口上限；带 `Retry-After` 头与 `details.retry_after` |
| 503 | `AUTH_NOT_CONFIGURED` | 服务端未设置（或空白）`FLUXCV_JWT_SECRET`，认证与会话面整体不可用 |

演示账号：`FLUXCV_DEMO_ACCOUNT_ENABLED=true` 且 `FLUXCV_DEMO_ACCOUNT_PASSWORD` 非空时，服务启动创建用户名 `demo` 的账号（数据键固定 `user_demo_showcase`）；账号已存在时只同步密码与演示标记，不影响其会话。登录时会再次检查运行时开关，停用后返回 401 `INVALID_CREDENTIALS`。

开放接口（无需任何凭据）：

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` | 根路径健康检查 |
| GET | `/api/health` | 健康检查 |
| POST | `/api/auth/register` | 注册（公开，成功即登录） |
| POST | `/api/auth/login` | 登录（公开） |
| GET | `/api/tags/vocabulary` | 内置标签词表 |
| GET | `/api/scenarios` | 简历场景模板 |
| GET | `/uploads/logos/{filename}` | 已上传的公司 Logo 图片（只放行随机文件名） |
| GET | `/docs`、`/redoc`、`/openapi.json` | 文档 |

**跨域（CORS）**：只允许 `CORS_ORIGINS` 中列出的来源，默认为本地开发来源（`localhost:3000` 至 `3005`、`127.0.0.1:3000`）。不返回 `Access-Control-Allow-Credentials`。**注意**：旧版本默认包含 `qoder.com` 和 `aicoding.aicoding-agent`，新默认值已移除；依赖它们的部署必须显式设置 `CORS_ORIGINS`。

## 用户 id 与数据记录

- 用户 id 只允许字母、数字、`_`、`-`，长度 1–64；服务端生成的 id 恒为合法格式。HTTP 面上路径/请求体的 `user_id` 先做会话身份一致性检查，与登录身份不一致（含格式不合法）一律返回 HTTP 403 `ACCESS_DENIED`，不读写任何数据；400 `INVALID_USER_ID` 仅存在于服务层数据键校验（`details.user_id` 截断到最多 64 个字符）。
- 仅大小写不同的用户 id（如 `Alice` 与 `alice`）视为不同用户，数据库按 `user_id` 精确区分记录，互不读取、互不覆盖、删除互不影响。
- 数据持久化在 PostgreSQL，表通过 `user_id` 关联用户。点库备份记录的 `name` 仍使用转义后的 id 前缀（大写字母转义为 `%XX`，`Alice` → `%41lice`，全小写 id 不变，如 `user_demo_001-<UTC微秒时间戳>.json`）；同一用户同微秒的备份冲突时依次尝试 `-2` 至 `-5` 后缀，全部冲突则备份失败。档案、点库、简历快照不再按文件路径存放。

## 核心 API 端点

### 1. 用户资料管理

#### GET /api/profile/{user_id}
获取用户资料。用户不存在时返回 200 和一份空档案。档案记录里缺少或不合法的新字段按空值返回，不会报错；旧字段（`basic_info`、`education`、`honors`、`skills`）缺失或类型不符合时同样按空值容错：`basic_info` 缺失或不是对象、`name`/`phone`/`email` 为 null 或非字符串时按空字符串返回，`skills`/`honors`/`education` 不是列表时按空列表返回，`skills`/`honors` 列表中的非字符串项被忽略。

**响应**:
```json
{
  "user_id": "user_123",
  "basic_info": {"name": "张三", "phone": "138****8888", "email": "zhangsan@email.com"},
  "education": [{
    "school": "某某大学", "major": "计算机科学与技术", "degree": "本科", "time": "2021.09-2025.06",
    "gpa": null, "courses": ["数据结构", "操作系统"], "ranking": "前 10%"
  }],
  "honors": ["国家奖学金"],
  "skills": ["数据分析", "SQL", "Excel"],
  "job_intention": {"positions": ["产品经理"], "cities": ["上海"]},
  "certificates": [{"name": "英语六级", "detail": "620"}],
  "self_evaluation": "……",
  "default_scenario": "campus_recruit",
  "created_at": null,
  "updated_at": null
}
```

- `default_scenario`：`internship`、`campus_recruit`、`social_recruit` 之一，或 `null`。
- `created_at`、`updated_at` 随档案文档持久化在 PostgreSQL 的 `user_profiles.profile` 中，服务重启后保留；从未写入过 `created_at` 时返回 `null`。

#### POST /api/profile/{user_id}
更新用户资料。请求体格式同 GET 的响应，响应为 `{"success": true, "user_id": "..."}`。

- **只更新请求体里出现的顶层字段**，没有出现的字段保留原值。比如只发 `{"user_id": "...", "default_scenario": "internship"}`，只会改默认场景。
- 要清空一个字段，就显式发送空值（`""`、`[]`、空对象）；`default_scenario` 发 `null` 表示清除。
- `default_scenario` 取值非法时返回 422。列表或对象类型的字段发 `null` 时，也返回 422。
- 教育条目没带 `courses` 或 `ranking` 时，会沿用原档案里 school、major、degree 都相同的条目的值，按顺序一对一匹配；三项都为空的条目不参与匹配。

### 2. 场景模板与简历结构

#### GET /api/scenarios
列出实习（`internship`）、校招（`campus_recruit`）、社招（`social_recruit`）三种场景模板。模板来自 `app/modules/resume_structure/scenarios.json`，服务启动时会校验，配置无效时服务不会启动。

**响应**（数组，每项）:
```json
{
  "key": "social_recruit",
  "name": "社招",
  "modules": [{"key": "basic_info", "title": "基本信息"}, {"key": "work_experience", "title": "工作经历"}],
  "type_mapping": {"internship": "work_experience", "work": "work_experience", "project": "project_experience",
                   "research": "project_experience", "campus": null, "other": "other_experience"},
  "education_detail": {"courses": false, "ranking": false},
  "guidance": {"work_experience": {"entries": "2-4", "bullets": "3-5", "focus": "业务结果、职责范围、量化指标"}}
}
```

#### GET /api/resume-structure/{user_id}?scenario=<场景键>
按场景把档案和点库组装成有序的简历模块。接口只读，不写任何数据，也不调用 LLM。

- 不传 `scenario` 时，使用档案里的 `default_scenario`。
- 模块按模板顺序排列，没有内容的模块不出现。
- 经历模块只取点库里状态为 `confirmed` 或 `locked` 的点；没有这样的点的项目不出现；项目按时间倒序排列。
- 点库里一个项目都没有时，`hints` 包含 `POINT_LIBRARY_EMPTY`，此时可以先在录入面板新建项目与经历点。

**响应**:
```json
{
  "user_id": "user_123",
  "scenario": "campus_recruit",
  "scenario_source": "request",
  "modules": [
    {"key": "basic_info", "title": "基本信息", "content": {"name": "张三", "phone": "", "email": ""}},
    {"key": "internship_experience", "title": "实习经历",
     "content": [{"project": {"id": "...", "name": "某公司", "type": "internship", "time": "2023.06-2023.09"},
                  "points": [{"id": "...", "line": "……", "status": "confirmed"}]}]}
  ],
  "hints": []
}
```

`scenario_source` 为 `request` 表示用的是请求里的场景，为 `default` 表示用的是档案的默认场景。

**错误**:

| 情况 | 状态码 | `code` |
|---|---|---|
| `user_id` 与登录会话身份不一致 | 403 | `ACCESS_DENIED` |
| 没传场景，档案也没有默认场景 | 400 | `SCENARIO_REQUIRED` |
| `scenario` 取值非法 | 422 | FastAPI 默认格式 |

### 3. 经历点库（摘要）

接口在 `/api/points/{user_id}/...` 下，完整行为以 `.viberigor/specs/experience-point-library/spec.md` 为准。项目的 `type` 取 `internship`、`work`、`project`、`campus`、`research`、`other` 之一，其他值返回 422；社会实践和志愿者归入 `campus`。

#### POST /api/experience/structure

把一段经历原文经 AI 整理成项目信息和若干条经历点草稿，供导入预览编辑后保存。**调用 LLM（按当前登录会话用户计费，成功扣积分）**，需要配置可用的 LLM（需要密钥的服务商需配置 `FLUXCV_API_KEY`；本地免 Key 服务商如 Ollama/vLLM 或回环地址无需密钥）；受登录会话保护（Bearer），只做整理，不写点库或档案。普通账号余额不足时在调用上游前返回 402 `INSUFFICIENT_CREDITS`（见第 12 节）。

**请求体**（JSON，不允许多余字段）:
```json
{
  "raw_input": "主导校园二手平台重构……"
}
```

- `raw_input` 必填，去掉首尾空白后非空，最长 10000 字；空白、超长、缺字段、多余字段或畸形 JSON 返回 422，且不会调用 LLM。

**响应 200**:
```json
{
  "project": {
    "name": "校园二手平台",
    "organization": "某大学",
    "role": "开发者",
    "time": "2024",
    "type": "project"
  },
  "points": [
    {"line": "主导平台重构", "tags": ["Python"], "metric": "性能提升 30%"},
    {"line": "设计推荐模块", "tags": ["推荐系统"], "metric": null}
  ]
}
```

- `project.name` 非空；`type` 取 `internship`、`work`、`project`、`campus`、`research`、`other` 之一，其他值归为 `other`。
- `points` 最多 10 条，`line` 非空且不超过 2000 字；`tags` 最多 5 个、每个最多 20 字；`metric` 为空或超过 100 字时为 `null`。空白、重复或格式不合格的单条点会被丢弃；没有有效项目或没有有效点按 `invalid_output` 失败。
- 文本中的换行和制表符折成空格，其他控制字符去掉。

**错误**:

| 情况 | 状态码 | `code` / 说明 |
|---|---|---|
| 未配置 `FLUXCV_JWT_SECRET` 或缺少/错误会话令牌 | 503 / 401 | `AUTH_NOT_CONFIGURED` / `UNAUTHORIZED` |
| 请求体校验失败 | 422 | FastAPI 默认格式，不调用 LLM |
| 未配置可用 LLM（需要密钥的服务商未配置密钥） | 503 | `LLM_NOT_CONFIGURED`，消息提示设置 `FLUXCV_API_KEY`；本地免 Key 服务商不返回 503 |
| LLM 超时、上游出错、输出格式不对或清洗后无有效内容 | 502 | `LLM_FAILED`，`details.reason` 为 `timeout`、`upstream_error` 或 `invalid_output` |

响应和错误详情不包含 API Key 或上游原始文字；用量记录的 purpose 为 `experience_structuring`。

### 4. 按 JD 选择（简历选择）

#### POST /api/resume-selection/{user_id}
按职位描述（JD）先选经历、再在入选经历里选描述，每一项都带命中理由，并列出没被覆盖的 JD 要求。候选只来自简历结构（点库里 `confirmed` 或 `locked` 的点，且场景没有隐藏它的项目类型）。接口只读，不保存结果，不改点库。

**会调用 LLM，产生费用**：每次请求约 3 次调用（提取要求、选经历、选描述），单次调用超时 45 秒，最多尝试 2 次。需要配置可用的 LLM（需要密钥的服务商需配置 `FLUXCV_API_KEY`；本地免 Key 服务商无需密钥）。每次内部成功调用按当前登录会话用户分别扣积分；普通账号余额小于 1（或多次内部调用中途余额不足）时返回 402 `INSUFFICIENT_CREDITS`，不返回部分结果且已成功的内部调用不退款（见第 12 节）。

**请求体**（不允许多余字段）:
```json
{"jd_text": "职位描述原文", "scenario": "campus_recruit"}
```
- `jd_text`：必填，去掉首尾空白后不能为空，最长 10000 字符。
- `scenario`：可选；不传时用档案的 `default_scenario`。

**响应**:
```json
{
  "user_id": "user_123",
  "scenario": "campus_recruit",
  "scenario_source": "request",
  "jd_requirements": [{"id": "R1", "text": "熟练使用 SQL 做数据分析"}],
  "modules": [
    {"key": "internship_experience", "title": "实习经历",
     "projects": [{
       "project": {"id": "...", "name": "某公司", "organization": "", "role": "", "time": "2023.06-2023.09", "type": "internship"},
       "reason": "选这段经历的理由",
       "points": [{"id": "...", "line": "……", "tags": [], "metric": null,
                   "reason": "选这条描述的理由", "matched_requirements": ["R1"]}]
     }]}
  ],
  "uncovered_requirements": [{"id": "R2", "text": "……"}],
  "hints": [],
  "warnings": [{"code": "UNKNOWN_PROJECT", "message": "……"}]
}
```
- `modules` 只含经历类模块，按模板顺序；模块里的项目按时间倒序；项目内的点按与 JD 的相关性从高到低（LLM 给出的顺序）。
- `line`、`tags`、`metric` 取自点库原文，不由 LLM 改写；`id` 是点库里的真实 id。
- `reason` 和 `jd_requirements[].text` 是 LLM 生成的纯文本，最长 300 字符的理由会被截断，前端按文本渲染，不要当 HTML 或 Markdown。
- `uncovered_requirements` 由后端按最终保留的点计算，没有任何点对应的要求都在这里；后端不追问用户。
- 结果以“宁少勿多”为准：可以为空，不会为了凑数补点。

**`hints`**（不影响结果可用）:

| 码 | 含义 |
|---|---|
| `LOW_POINT_COVERAGE` | 当前场景下候选点不超过 4 条，可先补充经历点 |
| `NOTHING_SELECTED` | 没有选中任何经历，`modules` 为空，所有要求都未覆盖 |

**`warnings`**（LLM 输出里被后端丢弃的项，其余结果照常返回）:

| 码 | 含义 |
|---|---|
| `UNKNOWN_PROJECT` | 引用了不存在或未入选的项目 |
| `DUPLICATE_PROJECT` | 项目重复，保留第一次 |
| `MALFORMED_ITEM` | 条目格式不对 |
| `UNKNOWN_POINT` | 引用了不存在的点 |
| `POINT_NOT_IN_PROJECT` | 点不属于所列项目 |
| `DUPLICATE_POINT` | 点重复，保留第一次 |
| `UNKNOWN_REQUIREMENT` | 点引用了不存在的要求编号，已忽略该编号 |
| `PROJECT_WITHOUT_POINTS` | 入选项目没有可用的点，已不出现 |
| `REQUIREMENTS_TRUNCATED` | 提取的要求超过 12 条，只保留前 12 条 |

**错误**:

| 情况 | 状态码 | `code` |
|---|---|---|
| `user_id` 与登录会话身份不一致 | 403 | `ACCESS_DENIED` |
| 没传场景，档案也没有默认场景 | 400 | `SCENARIO_REQUIRED` |
| 当前场景下没有可选的点（含点只在被场景隐藏的类型里） | 400 | `NO_CANDIDATE_POINTS` |
| `jd_text` 为空或过长、多余字段、`scenario` 取值非法 | 422 | FastAPI 默认格式 |
| 未配置可用 LLM（需要密钥的服务商未配置密钥） | 503 | `LLM_NOT_CONFIGURED`；本地免 Key 服务商不返回 503 |
| 普通账号余额不足（小于 1） | 402 | `INSUFFICIENT_CREDITS`，`details` 含 `balance` 与 `required: 1`，不调用上游、不返回部分结果 |
| LLM 调用失败 | 502 | `LLM_FAILED`，`details.reason` 为 `timeout`、`upstream_error` 或 `invalid_output` |

LLM 失败时没有降级结果，也不返回部分结果；上游的原始错误只写日志，不在响应里。

### 5. 简历快照与投递记录

把用户最终选定的点和档案模块冻结成一份简历；之后改点库或档案，不影响已保存的简历。**这组接口不调用 LLM**，也不读写点库和档案（只有"同步"会读取）。所有路径带 `user_id`，受登录会话保护：`user_id` 与登录身份不一致时返回 403 `ACCESS_DENIED`（见「鉴权」）。

状态：`draft`（草稿）→ `submitted`（已投递）；`draft` 或 `submitted` → `archived`（已淘汰/归档）。`archived` 是终点，要继续用就复制。

| 方法与路径 | 说明 | 成功状态码 |
|---|---|---|
| `POST /api/resumes/{user_id}` | 保存一份草稿 | **201** |
| `GET /api/resumes/{user_id}?status=` | 摘要列表（无 `modules`），最新保存的在前；`status` 取 `draft`/`submitted`/`archived` | 200 |
| `GET /api/resumes/{user_id}/{resume_id}` | 读取完整快照 | 200 |
| `GET /api/resumes/{user_id}/{resume_id}/source` | 读取简历源码（保存过则原样返回，否则由模块生成），只读；见第 6 节 | 200 |
| `PUT /api/resumes/{user_id}/{resume_id}/source` | 保存草稿源码到 `markup`，只限草稿；见第 6 节 | 200 |
| `PATCH /api/resumes/{user_id}/{resume_id}` | 只改 `title`、`jd` 和 `scenario`，只限草稿；只改给出的字段，不重算标题；不改 `markup` | 200 |
| `POST /api/resumes/{user_id}/{resume_id}/submit` | 标记已投递，只限草稿；请求体可省略 | 200 |
| `POST /api/resumes/{user_id}/{resume_id}/archive` | 标记已淘汰，草稿或已投递可用；保留投递记录 | 200 |
| `POST /api/resumes/{user_id}/{resume_id}/sync` | 把草稿里已选的点同步成点库最新，只限草稿 | 200 |
| `POST /api/resumes/{user_id}/{resume_id}/copy` | 复制成一份新草稿，任何状态都可以；标题加"（副本）"，总长不超过 100 | **201** |
| `DELETE /api/resumes/{user_id}/{resume_id}` | 删除，不可恢复；返回 `{"success": true, "id": ...}` | 200 |

保存和复制返回 201（现有接口大多返回 200，这里有意不同）。

**保存请求**（`extra` 不允许）：

```json
{
  "title": "可选，默认“公司 · 岗位”，都没有则为“未命名简历”",
  "scenario": "internship | campus_recruit | social_recruit，可省略，省略时取档案的默认场景",
  "jd": {"company": "可选", "position": "可选", "text": "提供 jd 时必填，去掉首尾空白后非空，最长 10000"},
  "selection": [{"project_id": "...", "point_ids": ["...", "..."]}]
}
```

`jd` 可省略；省略时快照的 `jd.company`、`jd.position`、`jd.text` 均为空字符串。

`selection` 是前端传来的最终选择（0–50 个项目，每个 1–200 个点），后端不再自己选；空数组表示空白草稿，快照里只有档案模块。`title`、`company`、`position`、`channel` 最长 100，各 id 最长 64。选中的点必须是已确认或已锁定、且属于所给项目、在该场景下可见。

**修改请求**（`extra` 不允许）：`title`、`jd`（`company`、`position`、`text` 各自可选）与 `scenario` 各自可选。`scenario` 只有空白草稿（`modules` 里没有任何经历模块）可以改：改后只更新 `scenario` 与 `updated_at`，不重算 `modules`、不清空 `markup`；与当前值相同时不写入数据库。`modules` 在下次同步点库（`POST /api/resumes/{user_id}/{resume_id}/sync`）之前仍按创建时的场景模板冻结，导出内容不变。

**快照**：`id`、`title`、`status`、`scenario`、`jd{company,position,text}`、`modules`、`markup`（用户保存的源码字符串，未保存过为 `null`）、`applied_to`（`{company, position, applied_at, channel}` 或 `null`）、`created_at`、`updated_at`。`modules` 的形状与简历结构接口一致：档案模块原样拷贝；经历模块里只有选中的项目和点，点只保留 `id`、`line`、`tags`、`metric`、`version`，项目只保留 `id`、`name`、`organization`、`role`、`time`、`type`。同一模块里项目和点按请求里的顺序，模块按场景模板的顺序，没有选中项目的经历模块不出现。列表摘要不含 `modules` 与 `markup`。

**标记已投递**请求体（都可省略）：`company`、`position`（默认取自 JD；两者合起来仍缺任何一个时返回 422 `APPLICATION_INCOMPLETE`）、`applied_at`（默认当前 UTC 时间；不带时区的时间按 UTC；不校验是否在未来）、`channel`。

**同步**响应：`{"resume": 快照, "unsynced_points": [...], "dropped_modules": [...]}`。只刷新已选的点：仍可用且仍属于同一项目的点，刷新 `line`、`tags`、`metric`、`version`；点被归档、删除或挪到别的项目时保留原文，列入 `unsynced_points`（`point_id`、`project_id`、`line`、`reason` 为 `moved` 或 `unavailable`）。项目的 `name`、`organization`、`role`、`time` 取最新，`type` 保持冻结。档案模块以当前档案为准，之前有、现在为空的列入 `dropped_modules`。选择、顺序和所在模块不变，点库里新增的点不会加进来。同步成功后清空已保存的源码（`markup` 为 `null`），源码重新由最新模块生成。复制快照保留原简历的 `markup`。

**错误**:

| 情况 | 状态码 | `code` |
|---|---|---|
| `user_id` 与登录会话身份不一致 | 403 | `ACCESS_DENIED` |
| 没传场景，档案也没有默认场景 | 400 | `SCENARIO_REQUIRED` |
| 选择不合法 | 400 | `INVALID_SELECTION`，`details.reason` 为 `duplicate_project`、`unknown_project`、`duplicate_point`、`unknown_point`、`point_not_in_project` |
| 简历不存在 | 404 | `RESUME_NOT_FOUND` |
| 当前状态不允许这个操作 | 409 | `RESUME_STATUS_CONFLICT`，`details` 含当前 `status` 和被拒绝的 `action` |
| 含经历模块的草稿改 `scenario` | 409 | `SCENARIO_NOT_CHANGEABLE`，`details` 含 `status`、`action` 为 `scenario`、`reason` 为 `has_selection`；同一次请求里的其他字段也不写入 |
| 标记已投递时公司或岗位缺失 | 422 | `APPLICATION_INCOMPLETE` |
| 请求体或 `status` 筛选取值非法、多余字段 | 422 | FastAPI 默认格式 |

错误里回显的 id 最多 64 个字符。简历快照保存在 PostgreSQL 的 `resume_snapshots` 表（`user_id` 主键、`data` JSONB 文档）；JSONB 不保留对象键序，列表按快照 `created_at` 倒序恢复“最新保存的在前”。**删除用户（`DELETE /api/profile/{user_id}`）会连带删除该用户的全部简历**，点库的删除失败不会跳过简历的删除。单进程部署的假设与点库相同；没有数量上限和分页。

### 6. 简历源码与导出

#### GET /api/resumes/{user_id}/{resume_id}/source

读取简历源码。**只读**，不写入数据库、不改变 `updated_at`，不读点库和档案，不调用 LLM、不需要 API Key。保存过源码（`markup` 非 `null`）时原样返回；否则由快照 `modules` 与 JD 岗位按下面语法生成。旧快照记录没有 `markup` 字段时按生成结果返回，不做回写。

**响应 200**: `{"resume_id": "...", "content": "..."}`

#### PUT /api/resumes/{user_id}/{resume_id}/source

保存草稿快照的源码。**只限 `draft`**；其他状态返回 409 `RESUME_STATUS_CONFLICT`，`details` 为 `{"status": 当前状态, "action": "source"}`。请求体 `{"content": "..."}`（不允许多余字段，`content` 为字符串，最长 100000 个字符，可为空字符串）。成功后写入快照的 `markup` 并更新 `updated_at`，返回 200 和 `{"resume_id": "...", "content": "..."}`；**不修改 `modules`、点库和档案**。

#### GET /api/resumes/{user_id}/{resume_id}/export?format=markup|text

导出一份文本。**只读，不存储，不调用 LLM，不需要 API Key**；只依据快照里保存的内容（`modules` 与 `markup`），不读点库和档案，所以同一份简历每次导出的结果逐字相同，点库和档案之后怎么改都不影响。任何状态（草稿、已投递、已淘汰）的简历都可以导出。

**响应**: `{"resume_id": "...", "format": "markup", "content": "..."}`

**源码（`format=markup`）**：`markup` 非 `null` 时原样返回保存的源码，否则由快照按下面语法生成。示例：

```text
@[name](姓名: 张明)
@[phone](电话: 13800138001)
@[email](邮箱: zhangming@pku.edu.cn)

# 数据分析实习生

::education 教育背景
@[school](北京大学) @[major](计算机科学与技术) @[degree](硕士) @[time](2021.09-2024.06)
- GPA：3.9/4.0

::internship_experience
@[organization](阿里巴巴) @[role](算法实习生) @[time](2023.06-2023.09)
- 负责用户行为数据的清洗和特征工程，处理日均千万级数据
- 参与推荐系统算法优化项目

::skills
- SQL
- Python
```

- 第一个 `::` 模块前：`@[key](标签: 值)` 是基本信息（标签可省，默认 `name→姓名`、`phone→电话`、`email→邮箱` 等），`# 文本` 是标题（JD 岗位），普通行是简介段落。
- `::key [标题]` 开启模块，标题与默认中文标题相同时省略；未知 key 按通用模块处理。模块内 `@[key](值)` 行是条目字段（可一行多个指令），`- ` 是要点（行首两个空格加 `- ` 为二级要点），其余行是段落。`**文字**` 为行内粗体；段落和要点开头不超过 8 个字符的 `标签：` 自动加粗。
- 指令值支持嵌套配对 ASCII 括号并用 `\` 转义 `\(`、`\)`、`\\`；普通行以 `@[`、`::`、`# `、`- ` 或 `\` 开头时行首加一个 `\`。格式错误或未闭合的指令降级为普通文本。
- 经历条目输出 `@[organization]`（组织为空时改写 `@[project]`，两者不同时都写）、`@[role]`、`@[time]` 与逐点 `- ` 要点，**不输出 `metric` 与标签**；教育输出 `@[school]`、`@[major]`、`@[degree]`、`@[time]` 与 `- GPA：…`、`- 排名：…`、`- 主修课程：a、b`；求职意向、自我评价、技能（每项一行 `- `）、证书、荣誉各有固定写法，空的模块不出现；形状不符或未知模块跳过。

**纯文本（`format=text`，便于机器解析）**：对同一份源码逐行剥离记号——`name` 输出值本身，其余基本信息输出 `标签：值`；`# 标题` 输出标题；`::key 标题` 输出标题（省略时取默认标题）；条目指令合并为一行标题（教育 `学校[标签] · 专业（学位）｜时间`：`tags` 字段非空时按 `、`、`,`、`/`、`;` 分隔并以 `/` 连接放入方括号，无 `tags` 或学校为空时不带方括号；经历 `组织 · 项目 · 角色｜时间`；其他字段 `标签：值` 用 ` · ` 连接）；要点保留 `- `（二级保留两个空格缩进）；成对 `**` 去除；`logo` 与教育条目的 `tags` 字段不写为「标签：值」；顶层、标题与每个模块各自成块、块间空一行。输出不含以 `#` 开头的行、`---` 行与 `<!--`/`-->`。

**用户内容的净化**：生成源码与纯文本前，来自快照的文字先净化：换行折成一个空格并去首尾空白；`<!--` 换成 `&lt;!--`，`-->` 换成 `--&gt;`；指令值里的 `\`、`(`、`)` 写成 `\\`、`\(`、`\)`；写为独立行的文字若以 `@[`、`::`、`# `、`- ` 或 `\` 开头，行首加一个 `\`；纯文本的非要点行以 `#`、`-`、`+`、`*`、`>`、`\` 开头或整行为 `---` 时也加一个 `\`。**这是净化，不是可逆编码**：极少见字符会被改动，不承诺字节还原。

**错误**:

| 情况 | 状态码 | `code` |
|---|---|---|
| `user_id` 与登录会话身份不一致 | 403 | `ACCESS_DENIED` |
| 简历不存在或不属于该用户 | 404 | `RESUME_NOT_FOUND` |
| 对非草稿保存源码 | 409 | `RESUME_STATUS_CONFLICT`，`details.action` 为 `source` |
| 没有 `format` 或取值不是 `markup`、`text`；`source` 请求体不合法或超过长度 | 422 | FastAPI 默认格式 |
| 未登录（缺少/错误会话令牌） | 401 | `UNAUTHORIZED` |

### 6.1 Logo 上传与读取

简历编辑页的公司 Logo 上传接口与公开读取地址（变更 resume-school-tags-company-logos）。上传文件是运行时数据，存放在 `DATA_DIR/uploads/logos/`（已加入 `.gitignore`）。

#### POST /api/uploads/logos

上传公司 Logo，需要登录会话（Bearer）。请求为 `multipart/form-data`，文件字段名 `file`。只接受 PNG、JPEG、WebP、GIF（按文件魔数校验，不信任 `Content-Type`；不接受 SVG），大小不超过 2MB。成功后返回 200 和 `{"url": "<BACKEND_URL>/uploads/logos/<32位随机名>.<ext>"}`，返回的绝对地址可直接写入源码的 `@[logo](url)` 供预览显示。

**错误**:

| 情况 | 状态码 | `code` |
|---|---|---|
| 缺少或错误的会话令牌 | 401 | `UNAUTHORIZED` |
| 空文件或不是 PNG/JPEG/WebP/GIF | 422 | `INVALID_IMAGE` |
| 文件超过 2MB | 413 | `LOGO_TOO_LARGE`，`details.max_bytes` 为 2097152 |
| 缺少 `file` 字段或 multipart 格式不对 | 422 | FastAPI 默认格式 |

#### GET /uploads/logos/{filename}

公开读取已上传的 Logo（无需令牌）。只放行 32 位十六进制随机名加 `.png`/`.jpg`/`.webp`/`.gif` 扩展名的路径；其他路径仍由网关默认拒绝返回 401。成功返回 200 和图片内容，`Content-Type` 按扩展名，带 `Cache-Control: public, max-age=31536000, immutable` 与 `X-Content-Type-Options: nosniff`；合法文件名但没有对应文件返回 404。

### 7. Gap 补点追问

对简历选点（第 4 节）返回的 `uncovered_requirements`（没被点库覆盖的 JD 要求），由 AI 追问用户，再把回答整理成补点草稿，**存进点库作为建议（`suggested`、来源 `ai`）**。两个接口都**调用 LLM（每次一次，按当前登录会话用户计费，成功扣积分）**，需要配置可用的 LLM（需要密钥的服务商需配置 `FLUXCV_API_KEY`；本地免 Key 服务商无需密钥）；**服务端不保存对话**，多轮由前端把之前的问答放进 `history` 再调。普通账号余额不足时在调用上游前返回 402 `INSUFFICIENT_CREDITS`（见第 12 节）。

#### POST /api/gap-fill/{user_id}/questions

针对一条要求，给出 2 到 3 个追问（AI 给得更多时取前 3 个；合格的不足 2 个，或 `answer` 里信息不够却没有追问，都返回 502 `LLM_FAILED`，`details.reason` 为 `invalid_output`）。只读，不写任何数据。

**请求**: `{"requirement": "有数据分析经验", "project_id": "...", "jd_text": "（可选）"}`

**响应 200**: `{"requirement": "...", "project_id": "...", "questions": ["...", "..."]}`

#### POST /api/gap-fill/{user_id}/answer

**请求**: `{"requirement", "project_id", "jd_text?", "answer": "我带了 3 个人，转化率提升 30%", "history": [{"question": "...", "answer": "..."}]}`，`history` 最多 6 轮，可省略。

**响应 200**，`status` 有两种：

- `proposed`：信息够了，`points` 是**刚存进点库**的 1 到 3 条点（`status` 为 `suggested`、`source` 为 `ai`、属于请求里的项目、`metric` 为空）。
- `need_more`：`follow_up` 是下一个追问，**什么都没存**。

两种都带 `warnings: [{"code", "message"}]`，说明哪些草稿被丢弃。

| `warnings.code` | 含义 |
|---|---|
| `UNGROUNDED_NUMBER` | 草稿里有你没说过的数字，整条丢弃 |
| `DUPLICATE_LINE` | 与前面的草稿，或与该项目已有的点（任何状态）重复，已跳过 |
| `EMPTY_LINE`、`LINE_TOO_LONG`、`MALFORMED_DRAFT` | 草稿是空的、超过 200 字、或不是预期的格式 |
| `TOO_MANY_DRAFTS` | 草稿多于 3 条，只保留前 3 条 |
| `NO_DRAFTS` | AI 说信息够了却没给草稿 |
| `MORE_WARNINGS` | 告警最多列 10 条，其余合并成这一条 |

草稿全部不合格时返回 `need_more`，`follow_up` 是后端固定的追问文字。

**建议点要用户确认才生效**：新点是 `suggested`，不参与简历结构、选点、快照和导出；用点库的确认接口（`POST /api/points/{user_id}/{point_id}/status`，`action: confirm`）确认后才会出现在简历里，不要的可以归档或删除。已有的点不会被修改。

**防编造规则**（后端检查，不依赖 AI 的自觉）：

- 草稿和标签里出现的每个数字，必须出现在你自己的话里——本轮的 `answer` 和 `history` 里的 `answer`；AI 的追问、要求、JD、项目信息里的数字不算。比较前会把全角数字转成半角、去掉零宽字符、去掉千分位逗号（`1,200` 等于 `1200`）、忽略前导零和小数末尾的零（`1.50` 等于 `1.5`）；`2024.06-2024.09` 这样的"年.月"写法，两段也各算一个数，普通小数（如 `12.5`）的小数部分不单独算。
- 草稿里的小数（如 `2024.06`）在你的话里没写成小数时会被丢弃；非 ASCII 的数字（如阿拉伯-印度数字）无法核对，也会被丢弃。
- 标签含不在你话里的数字时只丢该标签，草稿保留。
- **已知限制**：不检查中文数字（"三个人"，草稿写"3 人"会被当成编造，补一句阿拉伯数字即可），也检查不了非数字的编造（例如"主导了某某项目"）——这靠提示词和"建议点要你确认"兜底；单词里的数字（如 `B2B` 的 2）也算数字。

草稿的 `line` 换行和制表符折成空格、其他控制字符去掉，不超过 200 字；标签最多 5 个、每个最多 20 字；重复的比较时折叠空白、忽略大小写。

**请求校验**：`requirement` 不超过 200 字，`answer` 和 `history[].answer` 不超过 2000 字，`history[].question` 不超过 500 字，`jd_text` 不超过 10000 字；都不能是空白；`jd_text` 不传或为 `null` 表示没有，传空白字符串报错；多余字段报错。

**错误**（均在调用 LLM 之前，除 LLM 相关的）:

| 情况 | 状态码 | `code` |
|---|---|---|
| 请求体不合格（空白、超长、多余字段、`history` 超过 6 轮） | 422 | FastAPI 默认格式 |
| `user_id` 与登录会话身份不一致（请求体合法时） | 403 | `ACCESS_DENIED` |
| 项目不存在（包括 LLM 调用期间被删除） | 404 | `PROJECT_NOT_FOUND` |
| 未配置可用 LLM（需要密钥的服务商未配置密钥） | 503 | `LLM_NOT_CONFIGURED`；本地免 Key 服务商不返回 503 |
| 普通账号余额不足（小于 1） | 402 | `INSUFFICIENT_CREDITS`，`details` 含 `balance` 与 `required: 1`，不调用上游、不写点库 |
| LLM 超时、上游出错、输出格式不对 | 502 | `LLM_FAILED`（`details.reason` 是失败类别，不回显上游的原始文字） |

注意：请求体校验（422）在会话身份检查之前，所以请求体不合法时返回 422；请求体合法但 `user_id` 与会话身份不一致时返回 403。任何失败都不写点库。

## 8. 模型配置与大模型调用

所有大模型调用经过统一网关 `app/services/llm_gateway.py`。API 密钥和端点保存在服务端 `.env`（路径可用进程环境变量 `FLUXCV_ENV_FILE` 覆盖，默认 `backend/.env`），接口响应、错误详情、日志和用量记录不返回或记录密钥。

以下配置接口受管理令牌保护（见“鉴权（管理令牌）”）：未配置令牌返回 503 `ADMIN_TOKEN_NOT_CONFIGURED`，缺失或错误令牌返回 401 `UNAUTHORIZED`。

#### GET /api/config

返回 `{success, config: {base_url, default_model, instructor_model, has_api_key, provider, requires_api_key, llm_available}}`。`has_api_key` 只是布尔值，不返回密钥。

- `provider`：配置里的原始值（`auto` 或显式档案 id，不回传自动解析后的档案），空时按 `auto` 返回。
- `requires_api_key`：当前 `provider`/`base_url` 是否需要密钥。
- `llm_available`：当前是否有可用 LLM，即 `has_api_key` 为真或不需要密钥。

支持的服务提供商：`auto`、`openai`、`moonshot`、`deepseek`、`ollama`、`vllm`、`custom`（大小写不敏感，规范化后保存）。`auto` 按 Base URL 主机识别（`api.openai.com`、`api.moonshot.cn`、`api.deepseek.com`、回环 11434 等），未识别时为 `custom`。`ollama`、`vllm` 以及回环地址（`localhost`/`127.0.0.1`/`::1`）不要求密钥，客户端使用占位密钥 `not-needed`，本地模型无需保存密钥即可调用。

#### POST /api/config

保存模型配置，写入 `.env`（只更新对应变量行，其他行与注释保留）并同步运行时设置、重置已缓存的 LLM 客户端，立即生效，无需重启。

请求体字段：

| 字段 | 必填 | 说明 |
|---|---|---|
| `default_model` | 是 | 模型名，需匹配 `^[A-Za-z0-9._:/\-]{1,100}$` |
| `instructor_model` | 否 | 模型名，规则同上；省略或 `null` 时不改写 `.env` 的 `INSTRUCTOR_MODEL` 行，运行时回退 `default_model`；空串非法 |
| `api_key` | 否 | 去除首尾空白后保存；空白或 `null` 视为未提供，不覆盖也不清除已有密钥；仅允许单行、无内部空白、长度不超过 4096 |
| `base_url` | 否 | 省略或 `null` 保持原值；显式值须为 `http`/`https`、含主机、无用户名密码、无空白/控制字符、长度不超过 2048 |
| `provider` | 否 | 服务提供商，取值 `auto`/`openai`/`moonshot`/`deepseek`/`ollama`/`vllm`/`custom`；省略、`null` 或空白保持当前值；非法值返回 422 固定消息“服务提供商无效”且不落盘 |

成功响应：`{success: true, message: "配置已保存，立即生效", config: {...}}`（`config` 与 `GET /api/config` 同形）。
保存失败（如写盘错误）返回 HTTP 200 与 `{success: false, message: "保存配置失败"}`，不返回异常原文，原 `.env` 与运行时保持不变。

配置优先级与刷新：进程环境变量优先于 `.env`（`.env` 不再覆盖同名进程环境变量），`.env` 独有的键（含 `LLM_PURPOSE_*`）仍生效。保存/清除配置会更新 `.env` 文件签名快照；其他进程在下一次配置接口或 LLM 调用入口按文件签名（路径、`mtime_ns`、size）发现变更并刷新设置、重置客户端；`.env` 里删除的键恢复默认值，运行时写入的非法 `FLUXCV_PROVIDER` 被忽略并告警，`FLUXCV_SIGNUP_CREDITS` 非法值记录警告并保留上一有效值。

#### DELETE /api/config/api-key

无请求体，幂等清除已保存的密钥。有效（键名允许两侧空白、重复行全部处理）及注释的 `FLUXCV_API_KEY=` 行改写为空值（注释行保留 `#`）；不存在时追加 `FLUXCV_API_KEY=`。同时清空运行时 `settings` 与进程环境变量中的密钥并重置客户端缓存；`base_url`、模型名与其他 `.env` 行保留。

成功响应：`{success: true, message: "API 密钥已清除", config: {...}}`。清除失败返回 HTTP 200 与 `{success: false, message: "清除 API 密钥失败"}`，不返回异常原文。

#### POST /api/test-connection

请求体可省略（兼容旧的空请求体调用）；提供时接受以下可选字段：

| 字段 | 说明 |
|---|---|
| `api_key` | 可选；空白视为未提供；非空时去除首尾空白，校验规则同保存接口 |
| `base_url` | 可选；校验规则同保存接口；显式 `""` 或空白非法 |
| `model` | 可选；模型名规则同上；显式空串或空白非法（固定消息“模型名称格式无效”） |
| `provider` | 可选；取值与校验同保存接口的 `provider`，空白视为未提供，非法返回固定消息“服务提供商无效” |
| `instructor_model` | 可选；草稿中的结构化输出模型，模型名规则同上；空白、非法返回固定消息“模型名称格式无效” |

未提供或为 `null` 的字段回退服务器当前配置。目标模型规则：

- 未传 `model`：测试已保存的 `DEFAULT_MODEL`；若 `INSTRUCTOR_MODEL` 非空且与默认模型不同，同时测试结构化输出模型。
- 传了 `model` 且未传 `instructor_model`（或两者相同）：只测这一个模型（兼容旧调用方）。
- 同时传 `model` 与不同的 `instructor_model`：测试草稿中的两个模型，不修改 `.env`、`settings` 或客户端缓存。

只有请求显式提供 `api_key`、`base_url` 或 `provider`（非 None）时，本次才使用一次性客户端（不重试、30 秒超时、连接测试用途），不修改 `.env`、`settings` 或客户端缓存，测试后关闭；只覆盖 `model`/`instructor_model` 时仍使用缓存的服务器客户端。需要密钥的服务商未配置密钥时目标按 `not_configured` 失败且不创建客户端；本地免 Key 服务商无密钥时使用占位密钥 `not-needed`。多个目标并发测试（`asyncio.gather`），每个目标写一条 `connection_test` 用量行（双模型即两条）。临时密钥及非 `sk-` 形态的任意密钥不会出现在响应、错误详情、日志或用量记录中。

响应为 `{success, timestamp, config: {base_url, model}, error, response?, model_used?, error_type?, results}`。`config.model` 为主模型（请求的 `model` 或已保存的 `DEFAULT_MODEL`）；`results` 按目标顺序给出每项 `{role, model, success, response, error, error_type, latency_ms}`：`role` 为 `default`（默认模型）或 `instructor`（结构化输出模型）；`latency_ms` 为该目标墙钟耗时（整数毫秒，含重试与等待）；成功项 `response` 为“连接成功”、`error`/`error_type` 为 `null`，失败项 `response` 为 `null`、`error` 为固定中文文案、`error_type` 为公开类别（`not_configured`、`timeout`、`upstream_error`、`invalid_output`）。

全部目标成功时顶层 `success=true`、`response="连接成功"`、`model_used` 为主模型、`error=null`，不设置 `error_type`。存在失败时顶层 `success=false`、`error_type` 取首个失败项的类别；只测一个模型时 `error` 为该目标的固定文案，测两个模型时为 `"{默认模型|结构化输出模型}（{model}）：{固定文案}"`。模型调用完成即视为连接成功（推理模型在 `max_tokens` 较小时可能只返回推理内容、`content` 为空；空回复同样算成功）；若上游因 `temperature` 参数拒绝（如仅接受 `temperature=1` 的模型），适配器自动去掉 `temperature` 重试一次，不增加网关尝试次数。失败提示由适配器分类的失败原因映射为固定文案，路由不匹配上游文本、不回显密钥：

| 失败原因 | 固定文案 |
|---|---|
| `not_configured` | 未提供 API 密钥 |
| `timeout` | 连接超时，请检查 API 端点是否正确 |
| `auth_failed` | API 密钥无效或已过期 |
| `model_not_found` | 模型 '<model>' 不存在或不可用 |
| `temperature_rejected` | 模型不支持当前 temperature 参数 |
| `rate_limited` | 请求过于频繁或额度不足，请稍后重试 |
| `bad_request` | 请求参数被服务拒绝，请检查模型名称与配置 |
| `context_length` | 输入内容超出模型上下文长度限制 |
| `content_filter` | 模型返回内容被安全策略拦截 |
| `connection_error` | 无法连接到 API 端点，请检查网络或 URL 是否正确 |
| `upstream_error`（及其他未列原因） | 连接失败，请检查服务端配置或稍后重试 |

#### 请求校验错误

`POST /api/config` 与 `POST /api/test-connection` 的请求校验失败（包括畸形 JSON、缺少必填字段、非法字段）统一返回 422，响应体为：

```json
{"status": "error", "code": "HTTP_ERROR", "message": "..."}
```

`message` 为固定中文消息，不包含 `detail` 或提交的输入值：密钥非法为“API 密钥格式无效”，Base URL 非法为“API 端点格式无效”，模型名非法或缺少 `default_model` 为“模型名称格式无效”，`provider` 非法为“服务提供商无效”，其余校验错误为“请求参数无效”。

#### 用途表与用量

每次调用声明一个用途，超时、最多尝试次数和温度取自用途表。可用环境变量覆盖：`LLM_PURPOSE_<用途>_TIMEOUT`、`LLM_PURPOSE_<用途>_MAX_ATTEMPTS`、`LLM_PURPOSE_<用途>_TEMPERATURE`（用途名大写，如 `LLM_PURPOSE_RESUME_SELECTION_TIMEOUT`）。非法值启动时拒绝。若模型以包含 `temperature` 的错误拒绝请求，网关在该次尝试内去掉 `temperature` 重试一次，使用服务商默认温度。

| 用途 | 模型 | 超时 | 最多尝试 | 温度 | 计费 |
|---|---|---|---|---|---|
| resume_selection | INSTRUCTOR_MODEL | 45 秒 | 2 | 0.2 | 计费 |
| gap_fill | INSTRUCTOR_MODEL | 45 秒 | 2 | 0.2 | 计费 |
| point_tagging | INSTRUCTOR_MODEL | 120 秒 | 2 | 0.2 | 不计费（当前无业务调用方） |
| experience_structuring | INSTRUCTOR_MODEL | 120 秒 | 3 | 0.2 | 计费（`POST /api/experience/structure`） |
| resume_import | INSTRUCTOR_MODEL | 240 秒 | 3 | 0.2 | 计费 |
| resume_import_suggestions | INSTRUCTOR_MODEL | 600 秒 | 3 | 0.2 | 计费 |
| connection_test | DEFAULT_MODEL | 30 秒 | 1 | 0 | 不计费 |

计费规则、准入与扣费事务见第 12 节。成功计费的业务调用在写入用量行的同一 PostgreSQL 事务中扣减余额并写一条 `action=usage` 的积分流水；失败、超时或取消不写积分流水、不扣余额。演示账号免扣（不创建钱包，只写用量行）。`point_tagging` 与 `connection_test` 不计费。

每次调用向 PostgreSQL 的 `llm_usage_events` 表插入一行（按自增 `id` 升序即调用顺序）：

- 字段：时间（`time`）、用途（`purpose`）、模型（`model`）、尝试次数（`attempts`）、结果（`outcome`：`ok`、`timeout`、`cancelled`、`upstream_error`、`invalid_output`、`not_configured`）、`prompt_tokens`、`completion_tokens`、`tokens_estimated`（token 数是否为估算）、`total_tokens`（未提供时用最终 `prompt_tokens + completion_tokens`，含估算值）、`reasoning_tokens`、`cached_tokens`、`latency_ms`（整数墙钟毫秒，含重试与等待）、`provider`（解析后的档案 id）、`outcome_reason`（失败 cause，成功为 `null`）、`cost`、`currency`。

`summarize` 返回结构不变（`calls`、`prompt_tokens`、`completion_tokens`，从 `llm_usage_events` 聚合，可按用途过滤）。用量表只存元数据，不含提示词、回答或密钥；没有新增生产用量查询 API；用量写入失败只记日志，不影响业务返回（成功计费调用若合并事务失败则同时回滚余额与积分流水，不留下部分状态，业务结果仍正常返回）。

**本地价格表与费用估算（可选）**：价格表路径优先取环境变量 `FLUXCV_PRICING_FILE`（非空时），否则为 `.env` 同目录的 `llm-pricing.json`（`ENV_PATH` 所在目录）。读取结果按 `(path, mtime_ns, size)` 缓存；按解析后的 `provider` id 与模型名精确匹配。格式示例：

```json
{
  "openai": {
    "gpt-4o-mini": {"input_per_1m": 0.15, "output_per_1m": 0.6, "currency": "USD"}
  },
  "moonshot": {
    "kimi-k2.6": {"input_per_1m": 2, "output_per_1m": 10, "currency": "CNY"}
  }
}
```

费用公式：`(prompt_tokens * input_per_1m + completion_tokens * output_per_1m) / 1_000_000`，保留 6 位小数。文件缺失、非法 JSON、项缺失或费率非数字时 `cost` 和 `currency` 为 `null`，不抛错、不影响调用。

## 9. 标签词表

标签词表是随代码发布的产品数据：能力域按企业招聘的职能大类划分（11 类），每个标签（技能或工具）挂在一个能力域下，并可有别名。点库的标签写入经过归一：别名和大小写、空白变体归为标准标签；词表外的标签不保存到点上，记入该用户的**待归位**清单，由用户处理。

所有接口在 `/api/tags` 下。`user_id` 与登录身份不一致时返回 403 `ACCESS_DENIED`（见「鉴权」）。

### 9.1 查询内置词表

`GET /api/tags/vocabulary`

```json
{
  "version": 2,
  "domains": [{"id": "tech", "name": "技术研发"}],
  "tags": [{"name": "数据分析", "domain": "data", "kind": "skill", "aliases": ["数据驱动"]}]
}
```

`kind` 为 `skill`（技能）或 `tool`（工具）。

### 9.2 查询用户的自定义标签与待归位清单

`GET /api/tags/{user_id}`

```json
{
  "custom": [{"name": "内部工具", "domain": "tech"}],
  "pending": [{"raw": "区块链", "point_count": 2}]
}
```

`pending.point_count` 为仍关联该原始标签的点数。用户从未写入过点库时返回空列表（200）。

### 9.3 新增自定义标签

`POST /api/tags/{user_id}/custom`，请求体 `{"name": "内部工具", "domain": "tech"}`

- `domain` 必须是内置能力域 id，否则 422 `UNKNOWN_DOMAIN`。
- `name` 归一后与标准标签或别名相同，409 `TAG_CONFLICT`。
- 同名、同能力域的重复提交返回 200（幂等）；同名、不同能力域返回 409 `TAG_CONFLICT`。

响应：`{"name": "内部工具", "domain": "tech"}`。自定义标签参与归一和检索，不进入内置词表。

### 9.4 处理待归位标签

`POST /api/tags/{user_id}/pending/{raw}/resolve`，请求体 `{"target": "Python"}`

`raw` 可以含斜杠（如 `CI/CD`），调用时需要做 URL 编码，斜杠编码为 `%2F`。

- `target` 必须是标准标签、别名（解析为标准标签）或该用户的自定义标签，否则 422 `UNKNOWN_TAG`。
- `raw` 不在待归位清单中：404 `PENDING_NOT_FOUND`。
- 对关联的每个点：加入 `target`（去重），版本号加 1，历史操作为 `tag_resolve`。已归档的点跳过。之后该原始标签从清单中移除。

响应：`{"success": true}`

### 9.5 标签迁移：预览

`POST /api/tags/{user_id}/migration/preview`

只计算计划，不写任何数据。归档点不参与迁移。

```json
{
  "fingerprint": "sha256 十六进制串",
  "tags": [
    {"raw": "数据驱动", "result": "mapped", "to": "数据分析", "point_count": 1},
    {"raw": "Python", "result": "standard", "to": "Python", "point_count": 9},
    {"raw": "区块链", "result": "pending", "to": null, "point_count": 1}
  ],
  "mapped": [{"point_id": "…", "from": ["数据驱动", "区块链"], "to": ["数据分析"]}],
  "pending": [{"raw": "区块链", "point_ids": ["…"]}],
  "unchanged": 9
}
```

`tags` 按原始标签给出结果：`standard`（已是标准标签或自定义标签）、`mapped`（映射到标准标签）、`pending`（进入待归位），并统计受影响的点数。`mapped` 列出标签有变化的点（包括因未知标签被移走的点）；`pending` 按原始标签汇总。`fingerprint` 由点的内容、自定义标签和待归位清单计算，不含时间戳和历史。

### 9.6 标签迁移：确认

`POST /api/tags/{user_id}/migration/confirm`，请求体 `{"fingerprint": "…"}`

- 指纹与当前数据不一致：409 `STALE_PLAN`，不写入，需重新预览。
- 没有需要迁移的内容：返回 `{"migrated_points": 0, "pending_tags": 0, "backup": null}`，不写入。
- 有内容需要迁移：先把点库文档复制到 PostgreSQL 的 `point_library_backups` 表（`user_id`、唯一 `name`、`data` JSONB、`created_at`）。`name` 格式为 `{文件名编码后的 user_id}-{UTC 微秒时间戳}.json`（全小写 id 与 `{user_id}` 相同；大写字母按规则转义；同微秒冲突时同事务依次尝试 `-2` 至 `-5` 后缀，全部冲突则失败）。备份失败返回 500 `BACKUP_FAILED`，不写入任何内容。备份成功后，被映射的点版本号加 1，历史操作为 `tag_migration`，历史保留迁移前的标签；待归位写入清单。

响应：`{"migrated_points": 1, "pending_tags": 1, "backup": "user_demo_001-20261215T024459701964Z.json"}`

回滚某个用户的迁移：把 `point_library_backups` 中对应 `name` 的 `data` 文档覆盖回该用户的 `point_libraries.data`（并刷新 `updated_at`）。

### 有意的行为变化（相对点库接口）

- 点库写入（新建、修改、AI 建议、回滚）时，词表外的标签不再保存在点的 `tags` 中，而是进入待归位清单。接口的请求和响应结构不变。
- 点库的标签过滤（`tag` 参数）先经过归一，别名可以命中标准标签。
- 旧数据文档不会被改动，直到用户确认迁移。

### 错误码汇总

| 错误码 | HTTP | 场景 |
|---|---|---|
| `ACCESS_DENIED` | 403 | 访问其他用户的 user_id（与会话身份不一致） |
| `UNKNOWN_DOMAIN` | 422 | 自定义标签的能力域不存在 |
| `UNKNOWN_TAG` | 422 | 待归位处理的目标不是已知标签 |
| `TAG_CONFLICT` | 409 | 自定义标签与标准标签、别名或其他能力域的自定义标签冲突 |
| `PENDING_NOT_FOUND` | 404 | 原始标签不在待归位清单中 |
| `STALE_PLAN` | 409 | 迁移指纹与当前数据不一致 |
| `BACKUP_FAILED` | 500 | 迁移前备份失败 |

## 10. 完整简历导入

支持粘贴或上传 `.md`/`.txt`/`.pdf`/`.docx` 简历（单文件 ≤ 5 MB），先提取纯文本、再逐字保存为草稿快照的源码（`markup`，不依赖 AI），AI 可用时主抽取一次调用只带简历原文把经历类段落抽取为项目/点候选并给出确定性去重标注，同时抽取六类档案字段候选（基本信息、教育、技能、荣誉、证书、自我评价）；现有点改写建议由独立的后台任务（`resume_import_suggestions` 用途，600 秒预算）异步分析、轮询取回，不阻塞主抽取与保存；经历逐项确认后写入点库，档案候选在导入预览中逐子字段/逐条目勾选后由独立「应用到档案」经 `POST /api/profile/{user_id}` 写入（不静默回填、不标记来源）。全部端点均为会话接口（`require_current_user` + `ensure_own_identity`），未登录 401、跨用户 403 `ACCESS_DENIED`；上传的原始文件不落盘、无公开访问地址，日志只记录 `user_id`、文件名 basename、大小与错误类别，不含原文或文件内容。单条经历导入（`POST /api/experience/structure`）保留不变。

错误码（均为固定中文，不回显输入值或上游原文）：`UNSUPPORTED_FILE_TYPE`(422)、`IMPORT_FILE_TOO_LARGE`(413)、`EMPTY_FILE`(422)、`PARSE_FAILED`(422)、`NO_TEXT_EXTRACTED`(422，含扫描件说明)、`TEXT_TOO_LONG`(422，>30000 字，提示仍可保存快照)、`INVALID_IMPORT_INPUT`(422，结构校验失败)、`SCENARIO_REQUIRED`(400)、`RESUME_NOT_FOUND`(404)、`SUGGESTION_TASK_NOT_FOUND`(404，建议分析任务不存在或已过期)、`LLM_NOT_CONFIGURED`(503)、`LLM_FAILED`(502，`details.reason` 为 `timeout`/`upstream_error`/`invalid_output` 之一)、`INSUFFICIENT_CREDITS`(402，普通账号余额不足，`details` 含 `balance` 与 `required: 1`，不调用上游)。沿用 `ACCESS_DENIED`(403)、`PROJECT_NOT_FOUND`(404)、`POINT_NOT_FOUND`(404)。抽取与建议任务按当前登录会话用户计费，规则见第 12 节。

### 10.1 提取文件文本

#### POST /api/import/{user_id}/extract

上传简历文件并提取纯文本，不创建快照、不写点库、不调用 LLM。支持 `.md`/`.txt`（先 `utf-8-sig` 后 `gb18030`）、`.pdf`（`pypdf` 逐页提取）、`.docx`（标准库解析 `word/document.xml`）；校验顺序为扩展名 → 大小（读 5 MB+1 字节）→ 空文件 → 魔数/结构 → 提取 → 无文本层。不支持扫描 PDF OCR、加密 PDF、`.doc`/图片。

请求：`multipart/form-data`，字段 `file`。

**响应 200**: `{"filename": "resume.pdf", "text": "..."}`（`filename` 仅返回去路径后的 basename）。

### 10.2 保存原文为快照

#### POST /api/import/{user_id}/source

把文本逐字保存为新草稿快照的 `markup`（不 trim、不转换换行），仅用 `strip()` 判空/长度校验；`markup` 与 `GET /api/resumes/{user_id}/{resume_id}/source`、`GET .../export?format=markup` 逐字一致。标题缺省时由后端生成默认标题（前端按文件名去扩展名或「导入的简历」传入）；`scenario` 未传时沿用档案默认场景，档案无默认且未传返回 400 `SCENARIO_REQUIRED`。

请求：`{"text": "...", "title": "...", "scenario": "internship|campus_recruit|social_recruit"}`（`title`、`scenario` 可选；`text` 非空且 ≤ 100000 字；`title` 去空白后 ≤ 100 字；`extra` 字段禁止）。

**响应 200**: `ResumeSnapshot`（新建 `draft`，`markup` 已写入）。

### 10.3 抽取经历候选（只读）

#### POST /api/import/{user_id}/extract-experience

只抽取经历类段落（实习/工作/项目/校园/科研/志愿）及六类档案字段候选（基本信息、教育、技能、荣誉、证书、自我评价；不抽求职意向/默认场景/主修课程），不编造；返回项目/点候选、与现有点库的确定性去重标注与档案候选。主抽取发给 `resume_import` 用途模型的用户消息只含简历原文（`{"text": ...}`），**不发送现有点库**；服务端仍读取本人点库快照仅用于确定性去重与已有项目匹配标注。一次主抽取只调用一次 `resume_import`，响应固定返回 `suggested_updates: []`（不再同步产出建议更新，模型额外返回的该字段被忽略），现有点建议改由 10.4 后台任务获取。只读：抽取前后快照、点库与档案均不变；档案写入只能由用户确认后经 `POST /api/profile/{user_id}` 显式执行。文本去首尾空白 > 30000 字返回 422 `TEXT_TOO_LONG`；空白返回 422 `INVALID_IMPORT_INPUT`，均不调用模型。

请求：`{"text": "..."}`。

**响应 200**: `{"projects": [ImportProjectCandidate...], "suggested_updates": [], "profile_candidates"?: ImportProfileCandidates}`；`ImportProjectCandidate` 含 `client_key`/项目字段/`match`（`kind` 为 `new`/`possible_duplicate`/`existing`，附最多 3 个 `candidates` 与 `reasons`；`existing` 原因 `same_name`/`same_org_role_time`，`possible_duplicate` 原因 `similar_name`/`name_contains`/`name_prefix`/`same_org_time`，其中名称包含与前缀要求至少 4 个归一字符，`same_org_time` 要求组织与时间非空相同且角色不同；候选按 `existing` 优先、再加权匹配分降序）/`points`（每条含 `duplicate`：`none`/`possible_duplicate`/`existing` 与 `existing_point_id`）；`SuggestedUpdate` 含 `point_id`/`project_id`/`project_name`/`old`/`new`（仅变化字段）/`expected_version`（建议任务成功结果使用同一结构）；`ImportProfileCandidates` 含 `basic_info`（`name`/`phone`/`email`）、`education`（`school`/`major`/`degree`/`time`/`gpa`/`ranking`，不含 `courses`）、`skills`、`honors`、`certificates`（`name`/`detail`）、`self_evaluation`，经服务端宽松清洗并按唯一归一键去重，**无有效档案候选时不输出该键**。未识别到经历段返回 `{"projects": [], "suggested_updates": []}`。

### 10.4 现有点建议后台任务

主抽取成功后由前端自动创建并轮询；也可显式重试创建。任务状态只保存在**当前后端进程内存**中：按 `task_id` 与 `user_id` 双键匹配，终态记录保留 30 分钟后过期清理；**部署约束：后端必须以单 worker/单进程运行**（当前 `uvicorn.run("app.main:app")` 即单进程）；多 worker 或多副本会让 POST 与 GET 落到不同进程而返回 404。进程重启后旧任务查询返回 404（前端按「建议分析已中断」处理并允许重试）。任务运行按网关规则追加一条 `purpose=resume_import_suggestions` 的用量行，普通账号成功时同时扣积分并写 `usage` 流水（余额不足时终态 `failed`、`reason=insufficient_credits`，见第 12 节）；不写快照、点库或档案；没有可提建议的现有点（`source=ai` 且状态为 `draft`/`suggested`/`confirmed`）时直接成功返回空列表且不调用模型、不扣费。

#### POST /api/import/{user_id}/suggestion-tasks

请求体与主抽取同形：`{"text": "..."}`（`extra` 禁止）；复用同一文本校验（空白 422 `INVALID_IMPORT_INPUT`、去首尾空白后 > 30000 字 422 `TEXT_TOO_LONG`），校验失败不创建任务、不调用模型。

**响应 202**: `{"task_id": "...", "status": "pending"}`；不等待模型、不创建快照。

#### GET /api/import/{user_id}/suggestion-tasks/{task_id}

按状态只输出已设置键（`response_model_exclude_unset=true`）；状态固定 `pending → running → succeeded | failed`，终态不可变：

- `pending` / `running`：`{"task_id": "...", "status": "pending"|"running"}`
- `succeeded`：`{"task_id": "...", "status": "succeeded", "suggested_updates": [SuggestedUpdate...]}`（可为空列表）
- `failed`：`{"task_id": "...", "status": "failed", "reason": "not_configured"|"timeout"|"upstream_error"|"invalid_output"|"insufficient_credits"}`

创建任务前检查余额：普通账号余额小于 1 时返回 402 `INSUFFICIENT_CREDITS` 且不创建任务、不调用模型；执行期余额不足（如并发调用后）任务终态为 `failed`、`reason` 为 `insufficient_credits`，不扣费。建议模型只收到简历原文与精简后的可建议现有点（每条仅 `point_id`/`line`/`tags`/`metric`），只输出 `suggested_updates`；模型返回后按最新点库快照逐条做资格、变化与版本校验，不符合的丢弃。未登录 401；路径 `user_id` 非本人 403 `ACCESS_DENIED`；本人路径查询他人、不存在或已过期任务统一 404 `SUGGESTION_TASK_NOT_FOUND`（固定中文「建议分析任务不存在或已过期」）。失败原因只返回固定分类，不含上游原文、密钥、模型名或简历原文。

### 10.5 确认保存

#### POST /api/import/{user_id}/commit

唯一写点库的入口，只写用户明确确认的项。请求结构非法（`action`/`type` 枚举、字段缺失/多余、类型错误）返回 422 `INVALID_IMPORT_INPUT` 且整体不执行；逐项业务不合法进入 `failed_items`，不阻塞其它项；整体返回 200。新建项目/点产生 `status=draft`、`source=ai`、`version=1`、`updated_by=human`、历史 `actor=human`/`action=import` 的点，重复描述（含归档点与同提交重复）进入 `skipped_points`；重试时按名称/组织/角色/时间归一全等复用已建项目（`reused_existing=true`），不重复建。建议更新仅 `confirm=true` 且通过资格与版本校验时写入，复用 `update_point`（`actor=human`），版本冲突为 `conflict`、目标不可更新为 `ineligible`。不自动重放。

请求：`{"resume_id": "...", "projects": [ImportProjectDecision...], "updates": [ImportUpdateDecision...]}`（`projects`/`updates` 可省略或空）；`ImportProjectDecision` 含 `client_key`、`action`（`skip`/`new`/`merge`）、可选 `existing_project_id`、`project`（`name`/`organization`/`role`/`time`/`type`）、`points`（每条含 `client_key`、`action`（`skip`/`import`）、`line`/`tags`/`metric`）；`ImportUpdateDecision` 含 `point_id`、`expected_version`、`confirm`、`line?`/`tags?`/`metric?`。

**响应 200**: `{"resume_id": "...", "created_projects": [{client_key, project_id, reused_existing}], "created_points": [ExperiencePoint], "skipped_points": [{client_key?, project_id, line, reason}], "updated_points": [ExperiencePoint], "failed_items": [{client_key?, point_id?, reason, message}]}`（`reason` 为 `conflict`/`ineligible`/`not_found`/`invalid_input`/`write_failed`）。

已知限制：对导入快照执行 `sync` 会清空逐字原文（`markup = None`），当前前端无触发该操作的路径。

## 11. 账号治理（运维面）

以下 6 个接口全部属于运维面（管理令牌保护，见前文“鉴权（两层门）”）：未配置 `FLUXCV_ADMIN_TOKEN` 返回 503 `ADMIN_TOKEN_NOT_CONFIGURED`，缺失或不匹配返回 401 `UNAUTHORIZED`；鉴权发生在请求体解析之前。响应均不包含 `password_hash`、`password_version`、会话令牌、管理令牌或数据库连接串。治理动作在单个事务中执行并写审计事件，任一失败整体回滚，无变化时不写重复事件。

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/admin/accounts` | 列出全部账号的公开元数据，按 `created_at` 倒序、`user_id` 升序；响应 `{"accounts": [...], "total": N}` |
| GET | `/api/admin/account-events` | 最近治理事件，按 `created_at` 倒序、`id` 倒序；查询参数 `limit` 默认 50、范围 1–200，越界或非整数返回 422；响应 `{"events": [...], "count": N}` |
| POST | `/api/admin/accounts/disable` | 停用账号：置为 `disabled`、记录停用时间与原因、递增 `password_version`、清空活跃会话并写 `disable` 事件 |
| POST | `/api/admin/accounts/enable` | 解封账号：恢复 `active` 并清空停用信息，不修改密码哈希与 `password_version`、不恢复旧会话；写 `enable` 事件 |
| POST | `/api/admin/accounts/revoke-sessions` | 撤销全部会话：递增 `password_version` 并清空活跃会话，保留密码与账号状态；写 `revoke_sessions` 事件 |
| POST | `/api/admin/accounts/delete` | 删除账号及 `user_profiles`、`point_libraries`、`point_library_backups`、`resume_snapshots`、`credit_wallets`、`credit_transactions` 中该用户的全部行；治理事件保留；演示账号禁止删除 |

- 账号视图字段：`user_id`、`username`、`status`（`active`/`disabled`）、`is_demo`、`created_at`、`disabled_at`、`disabled_reason`、`active_session_count`。
- 治理事件字段：`id`、`user_id`、`username`、`action`（`disable`/`enable`/`revoke_sessions`/`delete`）、`reason`、`created_at`。
- 四个动作的请求体相同：`{"user_id": "<1-64 位字母/数字/下划线/连字符>", "reason": "<可选，去掉首尾空白后不超过 200 字符>"}`。成功响应 `{"success": true, "changed": true|false, "account": {...}|null}`（删除成功时 `account` 为 `null`；`changed: false` 表示账号已处于目标状态或无活跃会话可撤销，未修改任何字段且不写事件）。
- 停用或删除后，该账号此前签发的所有 JWT 访问业务接口立即返回 401 `UNAUTHORIZED`；停用账号用正确密码登录返回 401 `INVALID_CREDENTIALS` 并计入登录失败限流；停用账号仍占用用户名（注册返回 409 `USERNAME_TAKEN`），删除后用户名可重新注册。解封不恢复旧会话，需重新登录。启动时 `ensure_demo_account` 不会把人工停用的演示账号重新置为 `active`。
- 错误：账号不存在返回 404 `ACCOUNT_NOT_FOUND`；删除演示账号返回 409 `DEMO_ACCOUNT_PROTECTED`；`user_id` 格式非法或 `reason` 非字符串/超过 200 字符返回 422 `VALIDATION_ERROR`（`details.field` 标明字段）；请求体缺字段、类型错误等模型校验错误按 FastAPI 422 校验响应返回。
- 前端管理页位于 `/admin/accounts`（从首页模型配置弹窗进入），使用同一管理令牌；页面同时展示账号积分余额、调整积分与积分流水（见第 12 节与 `README.md`）。

## 12. 积分计费与余额

普通账号使用积分账本：`credit_wallets` 保存每个用户一个整数余额，`credit_transactions` 记录每一笔余额变化。积分 SHALL 为整数（不存小数），1 积分 = 1,000 总 token。

- **扣费规则**：业务 LLM 调用成功后按 `max(1, ceil(total_tokens / 1000))` 扣积分（`total_tokens` 取用量行的归一化总 token，响应无 usage 时按字数估算并标记）。只有成功调用扣费；失败、超时、取消不扣费、不写 `usage` 流水；不预扣。单次成功扣费后余额可以为负（最多扣至负数），后续调用需余额 ≥ 1。
- **准入**：计费用途（`resume_selection`、`gap_fill`、`experience_structuring`、`resume_import`、`resume_import_suggestions`）在每次调用上游前检查当前登录会话用户余额；普通账号余额小于 1 时返回 402 `INSUFFICIENT_CREDITS`，固定消息「积分不足，请联系管理员调整后再试」，`details` 为 `{"balance": 当前余额, "required": 1}`，不调用上游。`point_tagging`（当前无业务调用方）与 `connection_test` 不计费。
- **初始积分**：`FLUXCV_SIGNUP_CREDITS` 控制普通账号首次开立钱包时的初始积分：默认 100，整数范围 0..1,000,000。启动时非法值（负数、非整数、超上限或非法文本）拒绝启动；运行中 `.env` 热更新非法值记录警告并保留上一有效值，删除配置恢复默认 100。普通账号首次需要时（读余额、准入、运维列表、扣费或调整）幂等开立钱包：初始值大于 0 时写一条 `action=signup`、`delta=初始值`、`balance_after=初始值` 的流水；配置为 0 时只建余额 0 钱包、不写 `signup` 流水。钱包开立后不受配置变更影响，不追发或追扣；注册本身不自动开立钱包。演示账号免扣（不创建钱包、不写积分流水，`balance` 为 `null`、`exempt` 为 `true`），不可调整积分。
- **原子与并发**：成功计费调用把用量行、余额扣减与 `action=usage` 流水写入同一 PostgreSQL 事务，任一步失败整体回滚（用量行也不写入），业务结果仍正常返回；并发扣费以账号→钱包行锁保证余额与流水 `balance_after` 一致。

#### GET /api/credits/balance

会话面接口（`Authorization: Bearer <会话令牌>`，只按当前会话身份，不接受客户端 `user_id`；仅管理令牌访问返回 401，未登录 401）。普通账号首次调用会开立钱包并按配置发放初始积分。

**响应 200**:

- 普通账号：`{"balance": 100, "exempt": false}`
- 演示账号：`{"balance": null, "exempt": true}`（不创建钱包）

#### GET /api/admin/credits

运维面积分账号列表（管理令牌保护：未配置 `FLUXCV_ADMIN_TOKEN` 返回 503 `ADMIN_TOKEN_NOT_CONFIGURED`，缺失或错误令牌返回 401 `UNAUTHORIZED`，鉴权在请求体解析之前）。按 `created_at` 倒序、`user_id` 升序；首次为普通账号开立钱包（按初始积分配置写 `signup` 流水），演示账号不开钱包。

**响应 200**: `{"accounts": [{"user_id", "username", "status", "is_demo", "exempt", "balance", "created_at"}], "total": N}`；演示账号 `exempt=true`、`balance=null`。不返回密码哈希、会话令牌或管理令牌。

#### GET /api/admin/credit-transactions?user_id=&limit=

运维面积分流水查询（管理令牌保护）。按 `created_at` 倒序、`id` 倒序；`limit` 默认 50、范围 1–200（越界或非整数返回 422）；`user_id` 可选过滤，格式非法返回 422 `VALIDATION_ERROR`（`details.field` 为 `user_id`）。

**响应 200**: `{"transactions": [{"id", "user_id", "action", "delta", "balance_after", "reason", "purpose", "model", "total_tokens", "usage_event_id", "created_at"}], "count": N}`；`action` 取 `signup`/`usage`/`admin_adjust`。不包含提示词、回答或密钥。

#### POST /api/admin/credits/adjust

运维面积分调整（管理令牌保护）。请求体（不允许额外字段）：`{"user_id": "...", "delta": 50, "reason": "人工补偿"}`。`delta` 为非零严格整数且绝对值 ≤ 1,000,000（布尔、小数、字符串、0 均非法）；`reason` 去首尾空白后 1–200 字符。在单事务中锁定账号并更新余额、写一条 `action=admin_adjust` 流水。

**响应 200**: `{"success": true, "balance": 新余额, "transaction": 流水对象}`。

**错误**:

| 情况 | 状态码 | `code` |
|---|---|---|
| 未配置管理令牌 / 令牌缺失或错误 | 503 / 401 | `ADMIN_TOKEN_NOT_CONFIGURED` / `UNAUTHORIZED`（鉴权先于请求体解析） |
| 账号不存在 | 404 | `ACCOUNT_NOT_FOUND` |
| 演示账号调整积分 | 409 | `DEMO_ACCOUNT_PROTECTED` |
| `user_id` / `delta` / `reason` 非法或调减后余额为负 | 422 | `VALIDATION_ERROR`，`details.field` 指明字段 |

`GET /api/admin/credits` 与 `GET /api/admin/credit-transactions` 的 `user_id`/`limit` 非法同样返回 422。演示账号余额与调整限制同样适用；前端工作区头部展示当前账号余额并在成功调用或 402 后刷新，402 统一显示「积分不足，请联系管理员调整后再试」；`/admin/accounts` 页面展示积分并支持调整与流水查看。

## 环境变量配置

创建 `.env` 文件（模板见 `backend/.env.example`，可用 `FLUXCV_ENV_FILE` 指定其他路径）；同名进程环境变量优先于 `.env`。PostgreSQL 为必需存储：`FLUXCV_DATABASE_URL` 必填（缺失、空白或不可连时启动、迁移与存储路由快速失败，错误与日志不输出连接串/密码）；`python -m app.db.migrate` 执行版本化迁移，`python -m app.db.seed` 或 `FLUXCV_SEED_DEMO_DATA=true` 从 `DATA_DIR` 白名单幂等导入演示数据：

```env
# LLM API Configuration
FLUXCV_API_KEY=your_api_key_here
FLUXCV_BASE_URL=https://api.openai.com/v1
# auto | openai | moonshot | deepseek | ollama | vllm | custom
FLUXCV_PROVIDER=auto
DEFAULT_MODEL=gpt-4o-mini
INSTRUCTOR_MODEL=gpt-4o-mini

# Local providers (no API key needed for ollama/vllm or loopback endpoints)
# FLUXCV_PROVIDER=ollama
# FLUXCV_BASE_URL=http://localhost:11434/v1
# DEFAULT_MODEL=qwen2.5:7b
# FLUXCV_PROVIDER=vllm
# FLUXCV_BASE_URL=http://localhost:8000/v1

# Optional per-purpose overrides (see API.md section 8)
# LLM_PURPOSE_RESUME_SELECTION_TIMEOUT=60
# LLM_PURPOSE_RESUME_SELECTION_MAX_ATTEMPTS=2

# Optional: local pricing table for usage cost estimates
# Default: llm-pricing.json next to .env
# FLUXCV_PRICING_FILE=C:/path/to/llm-pricing.json

# Optional: override the .env path loaded at startup (default: backend/.env)
# FLUXCV_ENV_FILE=C:/path/to/your/.env

# Admin token for the operations surface only (model config read/write,
# clear API key, connection test, user list, account governance, credit ops).
# Business /api routes use Bearer login sessions instead (see the
# "鉴权（两层门）" section).
# Unset = operations routes return 503.
FLUXCV_ADMIN_TOKEN=

# Initial credits for a regular account's wallet when first needed (integer
# 0..1000000, default 100). 0 opens a zero-balance wallet without a signup
# transaction; invalid startup values are rejected; invalid hot updates are
# ignored with a warning. Existing wallets are unaffected.
# FLUXCV_SIGNUP_CREDITS=100

# Login sessions (business API): JWT HS256 secret. Blank/unset = auth and
# business endpoints return 503 AUTH_NOT_CONFIGURED. Generate a long random
# value, e.g.: python -c "import secrets; print(secrets.token_urlsafe(48))"
FLUXCV_JWT_SECRET=
# Access token lifetime in days (fixed; tokens expire, no refresh).
# FLUXCV_ACCESS_TOKEN_EXPIRE_DAYS=7

# Demo account (username `demo`, data key `user_demo_showcase`): created on
# startup only when enabled AND the password is non-blank; login re-checks
# the switch at request time.
# FLUXCV_DEMO_ACCOUNT_ENABLED=false
# FLUXCV_DEMO_ACCOUNT_PASSWORD=

# Auth rate limiting (in-process sliding window, single worker)
# FLUXCV_LOGIN_MAX_FAILURES=5
# FLUXCV_LOGIN_FAILURE_WINDOW_SECONDS=900
# FLUXCV_LOGIN_LOCKOUT_SECONDS=900
# FLUXCV_REGISTER_MAX_ATTEMPTS=10
# FLUXCV_REGISTER_WINDOW_SECONDS=600

# Comma-separated browser origins allowed by CORS
CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000

# Application Settings
DEBUG=true

# PostgreSQL connection string (required at runtime; missing, blank or
# unreachable fails fast; errors and logs never print the URL or password).
# Compose injects its own URL for the backend; never commit a real password.
FLUXCV_DATABASE_URL=postgresql://fluxcv:replace_me@127.0.0.1:5432/fluxcv

# Seed tracked demo JSON from DATA_DIR after migrations at startup (default: false).
# FLUXCV_SEED_DEMO_DATA=false

# File artifacts (uploaded logos) and demo seed source only (default: backend/data)
# DATA_DIR=C:/path/to/data
```

## 启动服务

```bash
cd backend

# Windows 虚拟环境
./venv/Scripts/python -m app.main

# 或系统 Python
python -m app.main
```

服务监听 8000 端口。模型密钥与地址也可以通过受管理令牌保护的配置接口写入 `.env`（见第 8 节）。

## 技术栈

- **框架**: FastAPI + Pydantic 2（Python 3.12）
- **AI**: OpenAI 兼容接口（`openai` SDK ≥1.3），经统一 LLM 网关与用途表调用，不使用 Instructor
- **存储**: PostgreSQL 18（`psycopg[binary,pool]` 连接池，`FLUXCV_DATABASE_URL` 必填）；JSONB 保存档案、点库、点库备份、简历快照与会话文档，结构化表保存账号、账号治理事件、积分钱包与流水、LLM 用量；启动时版本化迁移（advisory lock + `schema_migrations`，当前版本 3）；`DATA_DIR` 仅保存上传 Logo 等文件产物与演示 seed 来源
- **导出**: 从简历快照渲染 Markdown 协议文本与纯文本，不生成 PDF（`playwright` 等依赖未在业务代码中使用）
- **鉴权**: 两层门：业务面登录会话 JWT + 运维面管理令牌（见前文“鉴权（两层门）”一节）

## 数据模型

各接口请求与响应模型定义在 `backend/app/models/`；持久化在 PostgreSQL（表 `accounts`、`account_events`、`credit_wallets`、`credit_transactions`、`user_profiles`、`point_libraries`、`point_library_backups`、`resume_snapshots`、`chat_sessions`、`llm_usage_events`、`schema_migrations`，共 11 张），字段以对应模型和 `.viberigor/specs/` 为准；`DATA_DIR` 只保存文件产物与演示 seed 源。

### 档案
- 表：`user_profiles`（`user_id` 主键、`profile` JSONB 文档、`updated_at`），字段见第 1 节 `/api/profile/{user_id}` 响应。

### 点库
- 表：`point_libraries`（`user_id` 主键、`data` JSONB 文档，含 `schema_version`、`projects`、`points`、`history` 等）。点库备份存 `point_library_backups`（`id` 自增、`user_id`、唯一 `name`、`data` JSONB、`created_at`）。JSONB 不保留对象键序，服务层读取时按 `created_at` 恢复项目与点的创建顺序。
- `Project` 包含名称、组织、角色、时间与类型（`internship/work/project/campus/research/other`）。
- `ExperiencePoint` 是原子经历点，包含 `line`、`tags`、可选 `metric`、状态（`draft/suggested/confirmed/locked/archived`）、来源、版本与更新时间；`PointVersion` 保存每次修改的历史快照。完整字段见 `backend/app/models/point.py`。

### 简历快照
- 表：`resume_snapshots`（`user_id` 主键、`data` JSONB 文档），列表按快照 `created_at` 倒序保证最新保存的在前。
- 保存时冻结所选项目与经历点副本、档案模块、标题、场景、职位描述、状态（`draft/submitted/archived`）和投递记录；之后点库和档案变化不影响已保存的快照。完整字段见 `backend/app/models/resume_snapshot.py`。

### 账号、标签词表与运行记录
- 账号：`accounts`（`username_lower` 主键、`user_id` 唯一、`username`、bcrypt `password_hash`、`password_version`、`active_sessions` JSONB、`is_demo`、`created_at`、`status` 默认 `active`、`disabled_at`、`disabled_reason`）；账号与用户数据按 `user_id` 关联，`DELETE /api/profile/{user_id}` 只删档案/点库/简历快照，不删除账号、点库备份与积分数据；运维面删除账号会清理该账号与 6 张业务表行（`user_profiles`、`point_libraries`、`point_library_backups`、`resume_snapshots`、`credit_wallets`、`credit_transactions`）并保留治理事件。
- 账号治理事件：`account_events`（`id` 自增主键、`user_id`、`username`、`action`、`reason`、`created_at`），无外键，账号删除后事件保留供追溯。
- 积分：`credit_wallets`（`user_id` 主键、整数 `balance` 默认 0、`created_at`、`updated_at`）；`credit_transactions`（`id` 自增主键、`user_id`、`action` 取 `signup`/`usage`/`admin_adjust`、`delta` 非零整数、`balance_after` 整数、`reason`、`purpose`、`model`、`total_tokens`、`usage_event_id`（部分唯一索引，非空时唯一）、`created_at`）。余额与流水一致性由 `services/credits.py` 在单事务中维护（见第 12 节）。
- 内置词表：`backend/app/modules/tag_vocabulary/vocabulary.json`，能力域、标准标签与别名随代码发布。
- LLM 用量：`llm_usage_events`（结构化列）；标签迁移备份：`point_library_backups`；旧辅助会话：`chat_sessions`（`session_id` 主键、`data` JSONB）；迁移状态：`schema_migrations`。
