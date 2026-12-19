# 项目概况

每条信息标明来源；没有验证过的放进最后一节，不混在前面。本文按当前 main 分支代码与 `.viberigor/specs/` 的正式规格核对（2026-12-16），构建、检查和测试的实际结果以 `.viberigor/artifacts/project/context/baseline.md` 为准。

## 项目是什么

fluxCV（千面CV）：面向求职者（主要是应届生）的 AI 简历助手。当前版本围绕核心工作区：把经历录入点库（项目 + 原子经历点），按实习、校招、社招场景模板组装简历模块，手动或按 JD 匹配选点，保存为不可变的简历快照并导出 Markdown 或纯文本；服务端配置 LLM 后提供 AI 增强（导入抽取、JD 匹配选点、缺口追问补点、AI 草稿审阅）。来源：`frontend/src/app/workspace/page.tsx`、`.viberigor/specs/` 下的 `core-workspace`、`experience-point-library`、`resume-snapshot`、`workspace-ai` 等规格与下文核实过的代码链路。

## 技术栈

| 类别 | 使用的技术与版本 | 依据（文件或命令） |
|---|---|---|
| 前端框架 | Next.js 14.2.35（App Router）、React 18、TypeScript 5 | `frontend/package.json` |
| 前端 UI | Tailwind CSS 3.4、shadcn/ui（new-york）、Radix UI、lucide-react、framer-motion | `frontend/package.json`、`frontend/components.json`、页面导入 |
| 前端构建配置 | `output: 'export'`、`distDir: 'dist'`；构建时忽略 ESLint 和类型错误 | `frontend/next.config.mjs` |
| 前端检查 | ESLint 8 + `next/core-web-vitals`、`next/typescript`；无前端单元或 E2E 测试框架 | `frontend/.eslintrc.json`、`baseline.md` |
| 后端框架 | Python 3.12.10（`backend/venv`）、FastAPI ≥0.109、Pydantic 2、pydantic-settings、uvicorn | `backend/requirements.txt`、`baseline.md` |
| LLM | `openai` SDK ≥1.3，OpenAI 兼容接口；所有业务调用经统一网关与用途表 | `backend/app/services/llm_gateway.py`、`backend/app/services/llm_purposes.py`、`backend/app/config.py` |
| 存储 | `DATA_DIR`（默认 `backend/data`）下的本地 JSON 文件：档案 `user_<id>.json`、点库 `point_library/<id>.json`、简历快照 `resumes/<id>.json`、用量日志 `llm_usage.jsonl`；Supabase 客户端仅在配置齐全时创建，业务代码不使用 | `backend/app/database.py`、`backend/app/services/llm_usage.py`、`backend/app/database.py:21-36` 与 `backend/app` 的 supabase 检索无业务调用 |
| 鉴权 | `/api` 默认要求管理令牌（`X-Admin-Token` 或 `Authorization: Bearer`）；未配置 `FLUXCV_ADMIN_TOKEN` 时受保护接口返回 503；开放接口仅 `PUBLIC_REQUESTS` | `backend/app/security.py` |
| 测试 | 后端 pytest（`backend/tests/`，30 个测试文件）；后端无 Lint 和类型检查配置；项目无 CI | `backend/tests/`、`baseline.md` |

## 目录与代码地图

| 路径 | 职责 | 入口或关键文件 |
|---|---|---|
| `backend/app/main.py` | FastAPI 应用、CORS、管理令牌外层检查、统一异常处理、启动校验（用途表、标签词表、场景模板）、`/health` | `app = FastAPI(...)`；`python -m app.main` 用 uvicorn 起在 8000 端口 |
| `backend/app/config.py` | 读 `backend/.env`（可用 `FLUXCV_ENV_FILE` 覆盖路径）并写入 `os.environ`，导出 `settings` | `Settings` |
| `backend/app/security.py` | `AdminTokenGate` 默认拒绝除 `PUBLIC_REQUESTS` 外的所有请求，校验管理令牌，比较使用常量时间 | `require_admin_token`、`PUBLIC_REQUESTS` |
| `backend/app/database.py` | 档案与旧经历的进程内存储与文件回写；点库与简历快照的原子文件读写、备份；删除用户时级联删除点库和简历；保留 `chat_sessions` 读写辅助函数（当前路由未调用） | `Database`、`validate_user_id` |
| `backend/app/routes/` | HTTP 路由，统一挂 `/api`：`config.py`、`data_entry/{profile,experience}.py`、`point_library.py`、`resume_structure.py`、`resume_selection.py`、`resume_snapshot.py`、`resume_export.py`、`gap_fill.py`、`tags.py` | `routes/__init__.py` 先挂开放路由，再挂受保护路由 |
| `backend/app/modules/data_entry/` | 档案读写（只更新发来字段、容错读取）、旧经历读写与导入抽取（`/api/experience/structure`，LLM 输出清洗） | `profile_service.py`、`experience_service.py` |
| `backend/app/modules/point_library/` | 项目与经历点的增删改查、状态转换、历史版本与回滚；把旧经历复制进点库 | `service.py`、`migration.py` |
| `backend/app/modules/tag_vocabulary/` | 内置标签词表加载与启动校验、标签归一、待归位清单、自定义标签、迁移预览与确认 | `vocabulary.json`、`vocabulary.py`、`normalize.py`、`pending.py`、`migration.py` |
| `backend/app/modules/resume_structure/` | 三种场景模板与按场景组装简历模块（只读，不调 LLM） | `scenarios.json`、`templates.py`、`service.py`、`timeline.py` |
| `backend/app/modules/resume_selection/` | 按 JD 的两层选点（先选项目再选点）、要求提取与校验告警；只读 | `service.py`、`llm.py`、`candidates.py`、`validation.py`、`prompts.py` |
| `backend/app/modules/gap_fill/` | 缺口追问、回答判断、数字防编造校验、把补点写为 `suggested` 点 | `service.py`、`validation.py`、`prompts.py` |
| `backend/app/modules/resume_snapshot/` | 快照冻结、草稿修改、投递、淘汰、同步点库、复制、删除 | `service.py`、`freeze.py` |
| `backend/app/modules/resume_export/` | 从快照渲染协议文本（`markup`）或纯文本（`text`） | `render.py` |
| `backend/app/services/` | LLM 统一网关、用途表、密钥脱敏、客户端管理、用量记录、模型配置写 `.env` | `llm_gateway.py`、`llm_purposes.py`、`llm_redact.py`、`llm_service.py`、`llm_usage.py`、`model_config.py` |
| `backend/app/models/` | 各能力的 Pydantic 请求、响应与存储模型 | `base.py`、`point.py`、`resume_structure.py`、`resume_snapshot.py`、`resume_selection.py`、`gap_fill.py`、`experience_structure.py`、`tag_vocabulary.py`、`model_config.py` 等 |
| `backend/tests/` | 后端 pytest 测试（特征测试、各能力接口与规则、LLM 网关与配置、旧接口删除面） | `conftest.py` 与 29 个 `test_*.py` |
| `backend/data/` | 开发期演示档案（`user_*.json`）与 `chat_sessions.json`；运行时点库、简历、用量文件默认也写在这里 | `user_demo_001.json` 等 |
| `frontend/src/app/page.tsx` | 首页（产品介绍与模型配置入口，链接都指向 `/workspace`） | 页面组件 |
| `frontend/src/app/workspace/` | 核心工作区：录入、手动选点、快照、导出四个 tab，以及可展开的 AI 增强区域 | `page.tsx`、`point-entry.tsx`、`point-selector.tsx`、`snapshot-panel.tsx`、`export-panel.tsx`、`ai-panel.tsx`、`jd-match-panel.tsx`、`gap-fill-panel.tsx`、`import-panel.tsx`、`draft-review-panel.tsx` |
| `frontend/src/components/` | 管理令牌输入与提示、模型配置弹窗、shadcn 基础组件 | `admin-token-gate.tsx`、`model-config-modal.tsx`、`ui/` |
| `frontend/src/hooks/useModelConfig.ts` | 模型配置读取、保存、清除；服务端为唯一来源，加载时删除旧 localStorage 副本 | — |
| `frontend/src/lib/` | `api-client.ts`（HTTP 封装、附带管理令牌、401/503 事件）、`admin-token.ts`、`storage.ts`（当前用户 id）、`experience-type.ts`、`utils.ts` | — |
| `frontend/src/types/index.ts` | 前端类型，与后端模型手工同步 | — |
| `frontend/dist/` | 入库的前端构建产物；运行 `npm run build` 会改写，验证后需按规则还原 | — |

## 运行、构建与测试

以下实际结果记录于 `.viberigor/artifacts/project/context/baseline.md`（2026-12-16），本次刷新文档未重跑。

| 目的 | 命令 | 实际运行结果 |
|---|---|---|
| 前端安装依赖 | `cd frontend && npm ci` | 基线环境已安装依赖 |
| 前端开发服务 | `cd frontend && npm run dev`（3000 端口） | 基线未记录运行 |
| 前端构建 | `cd frontend && npm run build` | 通过（2026-12-16），只生成 `/`、`/_not-found`、`/workspace` 三个静态路由；会改写 `frontend/dist`，复测后需还原 |
| 前端类型检查 | `cd frontend && npx tsc --noEmit` | 通过，退出码 0、0 错误（2026-12-16） |
| 前端 Lint | `cd frontend && npm run lint` | 通过，退出码 0、0 错误、0 警告（2026-12-16） |
| 依赖安全审计 | `cd frontend && npm audit --omit=dev` | 未重跑；2026-12-12 记录 5 个漏洞（1 严重、3 高、1 中）；后端未做依赖审计 |
| 后端安装依赖 | `cd backend && python -m venv venv && ./venv/Scripts/python -m pip install -r requirements.txt pytest` | 基线环境已配置 |
| 后端启动 | `cd backend && ./venv/Scripts/python -m app.main`（8000 端口，热重载） | 基线未记录运行 |
| 后端测试 | `cd backend && ./venv/Scripts/python -m pytest -q tests` | 通过，977 passed、1 skipped（2026-12-16；跳过项为 Windows 不适用的 POSIX 文件权限位用例） |
| 后端 Lint 与类型检查 | 不适用 | 项目没有配置 |
| 提交信息检查 | `sh tools/check-commit-msg.sh --range <任务起点>..HEAD` | 通过（2026-12-16，`--range de98522..HEAD`）；本克隆已启用本地 commit-msg hook（`core.hooksPath=tools/git-hooks`） |
| CI | 不适用 | 项目没有配置 CI |

## 核心业务链路

1. **访问控制与模型配置**：首页 `ModelConfigModal` → `useModelConfig` → `api-client`（自动附带 localStorage `fluxcv_admin_token` 的 `X-Admin-Token`）→ `GET/POST /api/config`、`DELETE /api/config/api-key`、`POST /api/test-connection`（`routes/config.py`）→ `services/model_config.py` 原子改写 `backend/.env` 并更新运行时 `settings`、重置 LLM 客户端。`AdminTokenGate` 在路由与请求体解析前默认拒绝：未配置 `FLUXCV_ADMIN_TOKEN` 返回 503 `ADMIN_TOKEN_NOT_CONFIGURED`，令牌缺失或错误返回 401 `UNAUTHORIZED`；开放接口只有 `GET /health`、`/api/health`、`/api/tags/vocabulary`、`/api/scenarios` 及文档路径。前端收到 401 打开令牌输入框，收到 503 配置提示。
2. **工作区身份**：打开 `/workspace` 时前端读取或生成 `fluxcv_current_user` 作为 `user_id`（无登录、无后端账号表），用于所有点库、快照接口；`AdminTokenGate` 挂在根布局。
3. **点库录入与项目**：`PointEntry` → `POST /api/points/{user_id}/projects`、`POST /api/points/{user_id}` → `PointLibraryService`（`modules/point_library/service.py`）→ 标签归一后经 `Database.save_point_library` 原子写入 `DATA_DIR/point_library/{文件名编码后的 user_id}.json`（全小写 id 文件名不变）。人工来源默认状态为 `confirmed`，AI 新建固定为 `suggested`；每次修改递增版本并写入历史。
4. **旧档案读取、保存与迁移**：保留的 `/api/profiles`、`/api/profile/{user_id}`、`/api/experience/{user_id}` 经 `modules/data_entry/` 读写档案和旧经历，回写 `DATA_DIR/user_<文件名编码后的 id>.json`（全小写 id 文件名不变）；`DELETE /api/profile/{user_id}` 同时删除点库与简历快照（各自独立容错）。`POST /api/points/{user_id}/migrate` 由用户在工作区显式触发，把旧经历复制为项目与点，不删除旧数据。当前前端除导入抽取外不调用这些旧档案接口。
5. **导入抽取**：`ImportPanel` → `POST /api/experience/structure`（JSON `{raw_input}`）→ `ExperienceService.structure_experience` → `llm_gateway.structured("experience_structuring", ...)` 宽松清洗，返回项目信息与多条点草稿，不写库；用户在预览中编辑后逐条 `POST /api/points/{user_id}` 保存为 `draft` 点，部分失败重试按 `line_key` 对账跳过已保存行。
6. **标签词表与待归位**：`modules/tag_vocabulary/` 加载并校验内置 `vocabulary.json`；点写入或修改时经 `normalize_tags` 归一，未命中的标签记入用户待归位清单；`/api/tags/{user_id}` 查询状态，`/custom` 新增自定义标签，`/pending/{raw}/resolve` 归位，`/migration/preview` 与 `/migration/confirm` 按指纹预览和确认现有标签迁移（迁移前备份到 `point_library/backups/`）。
7. **手动选点与简历结构**：`PointSelector` 按项目列出并勾选 `confirmed` 或 `locked` 点；`GET /api/resume-structure/{user_id}?scenario=` → `resume_structure/service.py` 按 `templates.py` 与 `scenarios.json` 的场景模板组装档案模块与经历模块，经历只取点库的 `confirmed`/`locked` 点并按时间倒序；场景取请求或档案默认场景，都没有时返回 400 `SCENARIO_REQUIRED`。
8. **JD 匹配选点**：`JdMatchPanel` → `POST /api/resume-selection/{user_id}` → `resume_selection/service.py` 经 LLM 提取 JD 要求（最多 12 条，编号 `R1`…）再做两层选择（项目 → 点），校验并返回命中理由、未覆盖要求、提示与告警；只读不写库。前端点击带入时重新拉取点库，只合并仍为 `confirmed`/`locked` 的推荐点并切到手动选点。
9. **缺口追问补点**：`GapFillPanel` → `POST /api/gap-fill/{user_id}/questions` 生成 2–3 个追问 → `POST /api/gap-fill/{user_id}/answer` 由 LLM 判断信息是否足够：`need_more` 返回追问且不写库；`proposed` 把 1–3 条建议点写入点库（`suggested`、来源 `ai`），并通过数字防编造校验；多轮历史由前端携带，服务端不保存对话。
10. **AI 草稿审阅**：`DraftReviewPanel` 列出 `draft` 与 `suggested` 点；编辑后 `PATCH /api/points/{user_id}/{point_id}` 只提交变化字段并携带 `expected_version`；确认调用 `POST /api/points/{user_id}/{point_id}/status`（`confirm`、`actor=human`），有未保存修改时先保存再用新版本确认。
11. **简历快照**：`SnapshotPanel` → `POST /api/resumes/{user_id}` → `resume_snapshot/service.py` 先经 `build_structure` 校验场景与可选点，再由 `freeze.py` 把所选项目/点副本和档案模块冻进 `DATA_DIR/resumes/{文件名编码后的 user_id}.json`（全小写 id 文件名不变）；列表、读取、草稿改标题/JD、`submit` 投递、`archive` 淘汰、`sync` 同步点库最新内容、`copy` 复制为新草稿、删除都在该模块；读取快照只读快照文件，不再访问点库和档案。
12. **导出**：`ExportPanel` → `GET /api/resumes/{user_id}/{resume_id}/export?format=markup|text` → `resume_export/render.py` 纯函数渲染，前端保存为 `.md` 或 `.txt`，内容与响应 `content` 一致。
13. **LLM 统一网关**：所有业务 LLM 调用经 `llm_gateway`（`structured`、`text`、`text_sync`、`check_connection`），用途表仅含 `resume_selection`、`gap_fill`、`point_tagging`、`experience_structuring`、`connection_test`；网关统一处理总超时与重试、四类失败分类、日志脱敏，并把每次调用元数据追加到 `DATA_DIR/llm_usage.jsonl`；API 密钥只保存在服务端 `.env`，响应、错误详情与日志不回显密钥。

## 外部依赖

- **LLM 服务**：任意 OpenAI 兼容接口。配置项 `FLUXCV_API_KEY`、`FLUXCV_BASE_URL`、`DEFAULT_MODEL`、`INSTRUCTOR_MODEL`，以及按用途覆盖的 `LLM_PURPOSE_<NAME>_TIMEOUT`、`LLM_PURPOSE_<NAME>_MAX_ATTEMPTS`、`LLM_PURPOSE_<NAME>_TEMPERATURE`；读取自 `backend/.env`（或 `FLUXCV_ENV_FILE` 指定的文件），模板见 `backend/.env.example`。
- **管理令牌**：`FLUXCV_ADMIN_TOKEN`；受 `POST /api/config` 保护的密钥/地址配置和所有受保护接口都依赖它；未设置时受保护接口返回 503。
- **跨域**：`CORS_ORIGINS`（逗号分隔来源，默认只含本地开发来源），不返回 `Access-Control-Allow-Credentials`。
- **本地文件**：`DATA_DIR` 下的 `user_<文件名编码后的 id>.json`、`point_library/<文件名编码后的 id>.json`（及 `point_library/backups/`）、`resumes/<文件名编码后的 id>.json`、`llm_usage.jsonl`（全小写 id 文件名不变，大写字母转义为 `%XX`，见执行段 27）；`backend/.env` 会被 `POST /api/config` 与清除接口原子改写。
- **Supabase**：`SUPABASE_URL`、`SUPABASE_KEY` 齐全时在 `database.py` 导入时创建客户端，但当前业务代码没有使用它。
- **其他环境变量**：`DEBUG`、`CORS_ORIGINS`、`BACKEND_URL`、`LOG_LEVEL`；前端 `NEXT_PUBLIC_API_URL`（构建时写入静态产物，默认 `http://localhost:8000`）。
- **浏览器存储**：localStorage 键 `fluxcv_admin_token`（管理令牌）、`fluxcv_current_user`（用户标识）；旧键 `fluxcv_model_config` 会在加载时删除。
- `requirements.txt` 仍列 `supabase`、`playwright`、`numpy`、`websockets`、`aiohttp`；检索 `backend/app` 除 `supabase` 的客户端初始化外没有对后四者的导入。

## 未验证事项

- **生产部署方式**：`frontend/dist` 是入库的静态导出产物，但部署脚本、托管方式与线上 `NEXT_PUBLIC_API_URL` 配置不在仓库中（`.gitignore` 历史注释提到 ModelScope），是否仍使用 `frontend/dist` 需负责人确认。
- **历史文档**：`backend/API.md`、`README.md`、`项目说明文档.md` 与首页文案已在 2026-12-16 执行段 20 按当前实现更新并推送 main（I-017–I-019 已修复，GitHub Issue #23–#25 已关闭）；文档仍以代码与 `.viberigor/specs/` 为准。
- **已知限制**：I-011（读取档案旧字段导致 500）、I-013（大小写不敏感文件系统上不同大小写 `user_id` 共用文件）、I-014（`INVALID_USER_ID` 回显完整 id）、I-016（前端 422 校验消息显示 `[object Object]`）已在 2026-12-18 执行段 27 修复，I-005/I-008 核实已失效；当前待修复条目见 `.viberigor/issues.md`（含 I-020 旧档案 `user_` 前缀别名共用文件）。
- **依赖审计**：`npm audit --omit=dev` 的 5 个漏洞为 2026-12-12 记录且未重跑；后端无依赖审计工具配置。
- **依赖清理**：`frontend/package.json` 仍列 antd、zustand 等依赖，`frontend/src` 中未检索到导入（未逐个复核，也未清理）；`backend/app/database.py` 保留 `chat_sessions` 读写辅助函数，当前路由未调用（检索仅出现在该文件）。
- **测试覆盖**：前端没有自动化测试框架和 E2E；浏览器验证通过临时 `FLUXCV_ENV_FILE`、临时 `DATA_DIR` 副本与本地 OpenAI 兼容桩人工执行并记录在各归档变更的 `verification.md` 中；没有前后端契约自动校验，也没有 CI。
- **账号体系**：当前没有登录和多用户账号，用户标识由浏览器生成并经管理令牌统一保护 `/api`；是否引入真实账号体系未见正式规划（待确认）。
- 除基线记录外，本次刷新文档没有重新执行构建、检查和测试命令。
