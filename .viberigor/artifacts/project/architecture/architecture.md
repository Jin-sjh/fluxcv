# 架构

按 2026-12-16 main 分支的代码与 `.viberigor/specs/` 正式规格还原现状，不是目标设计。代码概况、运行命令与未验证事项见 `../context/overview.md`；术语见 `domain-model.md`；测试与已知失败见 `../context/baseline.md`；已知缺陷见 `.viberigor/issues.md`。历史项目只写现状和能确认的理由，缺少依据的标“待确认”。

## 技术栈与选型

| 选择 | 理由 | 考虑过的其他方案 |
|---|---|---|
| 前后端分离：Next.js 14 前端 + FastAPI 后端 | 现状；原始选型理由待确认（`项目说明文档.md` 有描述，未核实） | 待确认 |
| 前端静态导出，`output: 'export'`、产物目录 `frontend/dist` 入库 | 现状；`.gitignore` 历史注释称供 ModelScope 部署，当前部署方式待确认 | 待确认 |
| 存储：本地 JSON 文件（`DATA_DIR`），点库与快照用临时文件 + `os.replace` 原子写 | 现状；无需外部数据库即可单机运行，代码按用户分文件 | Supabase（`database.py` 仍会在环境变量齐全时创建客户端，业务代码未使用；是否计划切换待确认） |
| LLM：OpenAI 兼容接口，所有业务调用经过统一网关和用途表 | 统一超时、重试、错误分类、用量记录与脱敏，避免各模块直连客户端；依据 `llm-management` 规格 | 待确认 |
| 鉴权：管理令牌默认拒绝，无登录账号 | 单用户/自部署场景下保护 `/api` 与 `.env` 中的密钥；依据 `api-access-control` 规格 | 用户账号体系（未见规划，待确认） |
| 场景模板使用仓库内 JSON 配置并在启动时校验 | 模板配置错误在启动时暴露；依据 `resume-structure` 规格 | 待确认 |
| 前后端类型分别手写，无共享生成机制 | 现状；`backend/app/models/` 与 `frontend/src/types/index.ts` 由人工同步 | 待确认 |

## 模块

后端依赖方向为 `routes → modules → services / models / database / security`，没有反向导入。管理令牌既作为外层 ASGI 中间件（`AdminTokenGate`）在路由和请求体解析前拦截，也作为受保护路由的依赖挂载。

| 模块 | 职责 | 依赖 | 对外提供 |
|---|---|---|---|
| `backend/app/main.py` | 创建 FastAPI 应用、CORS、管理令牌门禁、统一异常响应、启动校验（用途表、标签词表、场景模板）、`/health` | `config`、`routes`、`security`、`exceptions`、`utils`、`llm_purposes`、`tag_vocabulary`、`resume_structure` | ASGI 应用 `app.main:app` |
| `backend/app/config.py` | 加载 `backend/.env`（或 `FLUXCV_ENV_FILE`）并强制写入 `os.environ`，提供 `settings` 单例 | `pydantic-settings`、`python-dotenv` | `settings`、`ENV_PATH` |
| `backend/app/security.py` | `AdminTokenGate` 默认拒绝、`require_admin_token` 校验、开放请求清单 | `config`、`exceptions`、`utils` | 依赖函数、ASGI 中间件、`PUBLIC_REQUESTS` |
| `backend/app/database.py` | 档案与旧经历的内存字典与文件回写；点库/简历快照文件读写、原子写、备份与删除；用户删除级联删除点库和简历；保留 `chat_sessions` 辅助函数 | `config`、`exceptions`、`utils` | `Database`、`validate_user_id` |
| `backend/app/routes/` | 按能力分组的 HTTP 路由；开放路由与受保护路由分开挂载；`data_entry` 子包提供档案与旧经历接口 | `modules`、`models`、`security` | HTTP 接口 |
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
| `services/llm_redact.py`、`services/llm_usage.py` | 日志密钥脱敏；用量 JSONL 追加与统计 | `config` | `redact`、`record`、`summarize` |
| `services/model_config.py` | 校验后的模型配置原子写入 `.env`、同步 `settings` 与客户端；清除密钥 | `config`、`llm_service` | `save_config`、`clear_api_key` |
| `backend/app/models/` | 各能力的 Pydantic 请求、响应与存储模型 | `pydantic` | 数据类型 |
| `frontend/src/app/` | 页面：`/` 首页与模型配置弹窗；`/workspace` 工作区（录入、手动选点、快照、导出与 AI 增强） | `components`、`hooks`、`lib`、`types` | 用户界面 |
| `frontend/src/components/` | `AdminTokenGate`（401 输入令牌、503 提示）、`ModelConfigModal`、`ui/` 下的 shadcn 组件 | Radix UI、lucide-react | React 组件 |
| `frontend/src/lib/` | `api-client`（统一请求、附带管理令牌、401/503 事件）、`admin-token`（localStorage `fluxcv_admin_token`）、`storage`（当前用户）、`experience-type`、`utils` | `types` | 前端辅助函数 |
| `frontend/src/hooks/useModelConfig.ts` | 读取/保存/清除服务端模型配置；删除旧 `fluxcv_model_config` 本地副本 | `api-client`、`types` | React hook |
| `frontend/src/types/index.ts` | 前端数据类型，与后端模型手工对应 | — | TypeScript 类型 |

## 数据流

1. **身份与令牌**：`/workspace` 首次打开时由 `lib/storage` 在 localStorage `fluxcv_current_user` 读取或生成 `user_id`，此后所有点库和快照请求都带它。管理令牌存在 localStorage `fluxcv_admin_token`，由 `api-client` 附加到请求头；收到 401 派发事件打开 `AdminTokenGate` 输入框，收到 503 且错误码为 `ADMIN_TOKEN_NOT_CONFIGURED` 时显示配置提示。模型配置由服务端 `.env` 管理，前端不保存 API 密钥，加载时删除旧键 `fluxcv_model_config`。
2. **档案与旧经历**：`Database` 启动时把 `DATA_DIR/user_*.json` 载入内存，读取档案时与旧经历合并；写档案、写/删旧经历时更新内存并回写 `user_<文件名编码后的 id>.json`（全小写 id 文件名不变；仅大小写不同的 id 用 `%XX` 转义大写字母，见执行段 27）。删除用户会移除档案和旧经历、删除用户文件，并按同样的用户 id 校验分别删除点库和简历快照（两项互不影响）。
3. **点库与标签**：点库存于 `DATA_DIR/point_library/<文件名编码后的 user_id>.json`（全小写 id 文件名不变；`schema_version`、`projects`、`points`、`history`、`migrated_experience_ids` 及标签待归位状态）。每次写入同步完成读、改、写，使用临时文件加 `os.replace` 原子替换；点标签在写入前经内置词表与自定义标签归一，未命中项记入待归位清单；标签迁移先写备份到 `point_library/backups/` 再按指纹确认写入。
4. **简历结构、选点与补点**：`resume_structure` 只读档案与点库生成有序模块；`resume_selection` 与 `gap_fill` 通过统一网关调用 LLM，选点只读返回，补点在 `proposed` 时向点库写入 `suggested`、来源 `ai` 的点；导入抽取只返回预览，用户保存时才按条创建 `draft` 点。
5. **简历快照与导出**：创建快照时把选中的项目/点副本和档案模块内容写入 `DATA_DIR/resumes/<文件名编码后的 user_id>.json`（全小写 id 文件名不变），此后读取、同步、复制、投递、淘汰只操作快照文件；导出从快照内容纯函数渲染，不读点库和档案，不调用 LLM。
6. **LLM 调用链**：业务模块 → `llm_gateway`（读取 `llm_purposes` 用途配置）→ `llm_service` 客户端 → OpenAI 兼容接口；失败经脱敏日志记录并按四类错误抛出，每次调用追加一条元数据行到 `DATA_DIR/llm_usage.jsonl`（不记录提示词、回答和密钥）。模型配置保存或清除后调用 `reset_clients` 使后续调用读取新值。

## 实体与关系

- 一位**求职者**以一个 `user_id` 标识，拥有一份**档案**、一个**点库**和若干份**简历快照**；后端没有独立的账号或用户表。
- **档案**包含基本信息、教育经历、旧经历、技能、荣誉、求职意向、证书与语言、自我评价和默认场景；旧经历保留用于迁移，新流程以点库为主。
- **点库**包含多个**项目**，每个项目包含多个**经历点**；每个经历点属于一个项目，具有点状态、来源、版本和若干历史版本。项目的类型在场景模板中决定它归入哪个经历模块或被隐藏。
- 经历点的**标签**归一为内置词表的标准标签或该用户的自定义标签；未命中项进入该用户的待归位清单。**场景**（`internship`、`campus_recruit`、`social_recruit`）的模板定义模块顺序、项目类型映射与教育详情开关。
- **简历快照**保存所选项目与经历点的副本、档案模块、职位描述（可空）和场景；已投递时另有投递记录。快照状态为草稿、已投递或已淘汰；任何状态都可复制为新草稿，只有草稿可修改标题/JD 和同步点库。
- **JD 匹配选点**从职位描述提取 JD 要求并据此从点库选项目和点；未覆盖要求可交给**缺口追问补点**生成建议点；**导入抽取**从经历原文生成项目和点草稿；**AI 草稿审阅**把草稿或建议点确认后才能进入手动选点、简历结构和快照。
- 已退役的旧概念（JD 分析结果、匹配度/匹配结果、能力缺口、缺口补全、定制简历、简历评估、优化任务、优化会话）不再有对应模块、路由或 LLM 用途，见 `legacy-cleanup` 规格。

## 接口契约

后端只提供 HTTP JSON 接口，统一挂 `/api` 前缀（另有根路径 `/health`），没有版本前缀。错误格式：`FluxCVException` 子类返回各自状态码与 `{status: "error", code, message, details}`；`HTTPException` 返回 `{status: "error", code: "HTTP_ERROR", message}`；未预期异常返回 500 `{status: "error", code: "INTERNAL_ERROR", message}`。配置接口使用自定义路由类把请求校验错误映射为固定中文 422 消息，不回显提交的密钥；其他接口的请求体校验使用 FastAPI 默认 422 格式。`POST /api/config` 等配置接口成功时返回 `success` 字段。

**访问控制**：所有请求除 `PUBLIC_REQUESTS` 外都需要有效管理令牌；未配置 `FLUXCV_ADMIN_TOKEN` 返回 503 `ADMIN_TOKEN_NOT_CONFIGURED`，缺失或不匹配返回 401 `UNAUTHORIZED`，未知路径同样默认拒绝。开放请求：`GET /health`、`GET /api/health`、`GET /api/tags/vocabulary`、`GET /api/scenarios`、`GET /docs`、`GET /docs/oauth2-redirect`、`GET /redoc`、`GET /openapi.json`（OPTIONS 预检交给 CORS 中间件）。

| 能力 | 接口 | 主要调用方与说明 |
|---|---|---|
| 健康与配置 | `GET /api/health`（开放）；`POST /api/test-connection`；`GET /api/config`；`POST /api/config`；`DELETE /api/config/api-key` | 首页模型配置弹窗与 `ModelConfigModal`；`GET /api/config` 只返回 `has_api_key`，不回显密钥；连接测试可带临时 `api_key`/`base_url`/`model` 不落盘；`POST /api/config` 写 `.env`，省略或空白密钥不覆盖已有密钥 |
| 档案与旧经历 | `GET /api/profiles`；`GET/POST/DELETE /api/profile/{user_id}`；`POST /api/experience/structure`（静态路由）；`GET/POST /api/experience/{user_id}`；`DELETE /api/experience/{user_id}/{experience_id}` | 当前前端只调用 `POST /api/experience/structure`（导入抽取）；其余保留接口用于旧档案读写、删除级联、迁移来源与既有规格 |
| 点库 | `GET/POST /api/points/{user_id}/projects`；`PATCH/DELETE /api/points/{user_id}/projects/{project_id}`；`POST /api/points/{user_id}/migrate`；`GET/POST /api/points/{user_id}`；`GET/PATCH/DELETE /api/points/{user_id}/{point_id}`；`POST /api/points/{user_id}/{point_id}/status`；`GET /api/points/{user_id}/{point_id}/history`；`POST /api/points/{user_id}/{point_id}/rollback` | 工作区录入、选点、草稿审阅与迁移；项目路由先于 `/{point_id}` 注册；错误如 `INVALID_USER_ID`、`PROJECT_NOT_FOUND`、`POINT_NOT_FOUND`、`POINT_PROTECTED`、`INVALID_STATUS_TRANSITION`、`VERSION_CONFLICT`、`PROJECT_NOT_EMPTY` |
| 场景与简历结构 | `GET /api/scenarios`（开放）；`GET /api/resume-structure/{user_id}?scenario=` | 场景模板与只读简历模块组装；缺少场景返回 `SCENARIO_REQUIRED`，非法用户 id 返回 `INVALID_USER_ID` |
| 选点与补点 | `POST /api/resume-selection/{user_id}`；`POST /api/gap-fill/{user_id}/questions`；`POST /api/gap-fill/{user_id}/answer` | 工作区 AI 增强；选点只读；补点 `proposed` 时写入点库；LLM 未配置返回 503 `LLM_NOT_CONFIGURED`，失败返回 502 `LLM_FAILED` 且 `details.reason` 只给分类 |
| 简历快照 | `POST /api/resumes/{user_id}`；`GET /api/resumes/{user_id}`；`GET/PATCH/DELETE /api/resumes/{user_id}/{resume_id}`；`POST /api/resumes/{user_id}/{resume_id}/submit`、`/archive`、`/sync`、`/copy` | 工作区快照管理；错误如 `RESUME_NOT_FOUND`、`INVALID_SELECTION`、`RESUME_STATUS_CONFLICT`、`APPLICATION_INCOMPLETE` |
| 导出 | `GET /api/resumes/{user_id}/{resume_id}/export?format=markup\|text` | 工作区导出；`format` 缺失或非法返回 422；任何状态可导出；不调用 LLM |
| 标签 | `GET /api/tags/vocabulary`（开放）；`GET /api/tags/{user_id}`；`POST /api/tags/{user_id}/custom`；`POST /api/tags/{user_id}/pending/{raw:path}/resolve`；`POST /api/tags/{user_id}/migration/preview`；`POST /api/tags/{user_id}/migration/confirm` | 词表查询、自定义标签、待归位处理与现有点标签迁移；词表路由在受保护 `/{user_id}` 之前挂载，避免 `vocabulary` 被当作 user_id |

**数据格式**：接口请求/响应模型以 `backend/app/models/` 为准，字段长度、清洗规则与错误码以 `.viberigor/specs/` 对应能力为准；前端 `frontend/src/types/index.ts` 与 `api-client.ts` 手工对应这些契约。存储文件为 `DATA_DIR/user_<id>.json`、`DATA_DIR/point_library/<id>.json`、`DATA_DIR/resumes/<id>.json` 与 `DATA_DIR/llm_usage.jsonl`。已被依赖、不能随意改动的入口：前端 `api-client` 使用的接口路径与字段、后端测试锁定的响应与错误码、`.env` 变量名、localStorage 键名、`frontend/dist` 静态产物与 `/workspace` 的 `?tab=` 参数。

## 工程约定

- 后端分层为 `routes → modules → services / models / security / database`；路由先注册静态路径再注册动态路径（如 `/api/experience/structure` 先于 `/api/experience/{user_id}`，`/api/resume-structure` 与 `/api/tags/vocabulary` 开放路由先于同前缀的受保护动态路由）。
- 点库和简历快照的写操作在一次同步读-改-写中完成，方法之间不插入 `await`，依赖单进程 asyncio 保证同一用户的写入不交错；文件写入使用临时文件 + `fsync` + `os.replace`。配置与 `.env` 写入同样使用原子替换。
- 后端启动时校验用途表环境变量、内置标签词表与场景模板配置，校验失败拒绝启动；`main.py` 导入时也会执行用途表与词表校验。
- 前端使用 Next.js App Router、`src/components/ui/` 下的 shadcn 组件与 `@/*` 路径别名；根布局挂 `AdminTokenGate`；工作区四个核心 tab 通过 `?tab=` 保持当前入口，AI 增强区域只在本地有管理令牌且服务端 `GET /api/config` 返回 `has_api_key=true` 时显示，并随令牌变化事件重新判断。
- 前后端类型没有生成或自动校验机制，改一边时要核对另一边、`api-client` 和正式规格。
- 命令与检查入口见 `.viberigor/workflow/engineering.md` 的“项目命令与文档位置”和 `.viberigor/rules/project.md` 的验证矩阵；提交信息格式由 `tools/check-commit-msg.sh` 与本地 `tools/git-hooks/commit-msg` 约束。
- 密钥边界：API 密钥只在服务端 `.env` 或单次连接测试的临时参数中，不进入响应、错误详情、日志、用量记录或浏览器存储；管理令牌比较使用常量时间且不回显；`backend/data/` 只放演示数据。

## 测试策略

- **后端单元与接口测试**：`cd backend && ./venv/Scripts/python -m pytest -q tests`，2026-12-16 为 977 passed、1 skipped。30 个测试模块覆盖特征测试、管理令牌、LLM 网关/用途/脱敏/用量/配置、点库与迁移、标签词表/归一/迁移/路由、简历结构/选择/快照/导出、档案、缺口补点、导入抽取、工作区 AI 流程与旧接口删除面。LLM 调用全部打桩或走无 Key 路径，`DATA_DIR` 指向临时目录，不读写 `backend/data/`。
- **前端静态检查**：`npm run lint`、`npx tsc --noEmit`、`npm run build`，2026-12-16 均通过且构建只生成 `/`、`/_not-found`、`/workspace`；构建会改写 `frontend/dist`，验证后还原。
- **浏览器 QA**：没有自动化 E2E 或前端测试框架（`workspace-ai` 设计 D8 明确不新增）；在临时 `FLUXCV_ENV_FILE`、临时 `DATA_DIR` 副本、本地 OpenAI 兼容桩和隔离后端/静态前端下人工走验收路径，证据记在各归档变更的 `verification.md`。
- **流水线与提交检查**：项目没有 CI；提交信息可用 `sh tools/check-commit-msg.sh --range <起点>..HEAD` 手工检查，当前克隆已启用本地 commit-msg hook。
- 已知失败、历史漏洞和覆盖缺口记录在 `../context/baseline.md`：Windows 跳过的 POSIX 权限用例、2026-12-12 记录的 5 个前端依赖漏洞、无前后端契约自动校验、无前端自动化测试。

## 兼容约束与已确认的决策

- 必须保持：`PUBLIC_REQUESTS` 之外的 `/api` 默认拒绝；前端与测试依赖的接口路径、请求/响应字段和错误码；场景模板与用途表的配置格式及启动校验；`.env` 变量名（`FLUXCV_API_KEY`、`FLUXCV_BASE_URL`、`DEFAULT_MODEL`、`INSTRUCTOR_MODEL`、`FLUXCV_ADMIN_TOKEN`、`CORS_ORIGINS`、`DATA_DIR`、`FLUXCV_ENV_FILE`、`LLM_PURPOSE_*`）；`DATA_DIR` 下各 JSON 文件的结构与 `schema_version`；localStorage 键 `fluxcv_admin_token`、`fluxcv_current_user`；工作区四个核心入口在无 Key 时可用，AI 区域不得改变核心入口与 `?tab=` 行为；旧页面 `/chat`、`/onboarding`、`/resume`、`/warehouse` 和旧接口不得重新引入。
- 已确认的主要决策写入各归档变更的 `design.md` 与正式规格：LLM 统一网关与用途表（`llm-management`）、管理令牌默认拒绝与 CORS 白名单（`api-access-control`）、核心工作区与快照冻结语义（`core-workspace`、`experience-point-library`、`resume-snapshot`）、工作区 AI 增强入口与导入/审阅规则（`workspace-ai`）、旧接口与旧页面清理（`legacy-cleanup`）。
- 项目目前没有单独的 ADR 目录（`.viberigor/artifacts/project/architecture/decisions/` 不存在），历史决策以归档变更的设计与正式规格为准；是否补录 ADR 待负责人决定。
- 已知限制与历史问题见 `.viberigor/issues.md`：I-013（大小写不敏感文件系统上不同大小写 `user_id` 共用文件）、I-014（`INVALID_USER_ID` 回显完整 id）、I-016（前端 422 校验消息显示 `[object Object]`）、I-011（读取档案旧字段导致 500）已在执行段 27 修复，I-005/I-008 核实已失效；当前已知限制为 I-020（旧档案 `user_` 前缀别名共用文件）。`backend/API.md`/`README.md`/`项目说明文档.md` 与首页文案已在执行段 20 更新（I-017–I-019）。
