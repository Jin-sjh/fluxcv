# 项目概况

每条信息标明来源；没有验证过的放进最后一节，不混在前面。扫描基于提交 0416738（2026-12-11）。仓库只有两个提交，没有可用的 Git 历史。

## 项目是什么

fluxCV（千面CV）：面向应届生的 AI 简历助手。用户录入个人档案和经历，粘贴目标 JD 后由 LLM 分析 JD、筛选经历、生成针对该 JD 的简历，并给出评估和逐项优化对话。来源：`README.md`、`项目说明文档.md`，以及下文核实过的代码链路。

## 技术栈

| 类别 | 使用的技术与版本 | 依据（文件或命令） |
|---|---|---|
| 前端框架 | Next.js 14.2.35（App Router）、React 18、TypeScript 5 | `frontend/package.json` |
| 前端 UI | Tailwind CSS 3.4、shadcn/ui（new-york）、Radix UI、lucide-react、framer-motion | `frontend/package.json`、`frontend/components.json`、页面导入 |
| 前端未使用的依赖 | antd 6、zustand 5 在 `package.json` 里，`src` 中无导入 | 子 agent 检索 `src` 导入，未逐文件复核 |
| 前端构建配置 | `output: 'export'`、`distDir: 'dist'`；构建时忽略 ESLint 和类型错误 | `frontend/next.config.mjs` |
| 前端检查 | ESLint 8 + `next/core-web-vitals`、`next/typescript` | `frontend/.eslintrc.json` |
| 后端框架 | Python（本机 3.12.10）、FastAPI ≥0.109、Pydantic 2、pydantic-settings、uvicorn | `backend/requirements.txt`、`python --version` |
| LLM | `openai` SDK ≥1.3，OpenAI 兼容接口（Key、Base URL、模型名可配置） | `backend/app/services/llm_service.py`、`backend/app/config.py` |
| 存储 | 进程内字典 + `backend/data/*.json` 文件；Supabase 客户端会在配置齐全时创建，但没有任何读写使用它 | `backend/app/database.py:17-30`、`grep supabase.` 无调用 |
| 后端检查与测试 | 无（没有 Lint、类型检查、测试配置或测试文件） | 文件树检索 |
| CI | 无 | 仓库无 `.github/`、`.gitlab/` |

## 目录与代码地图

| 路径 | 职责 | 入口或关键文件 |
|---|---|---|
| `backend/app/main.py` | FastAPI 应用、CORS、全局异常处理、`/health` | `app = FastAPI(...)`；`python -m app.main` 时用 uvicorn 起在 8000 端口 |
| `backend/app/config.py` | 从 `backend/.env` 读配置（并强制写进 `os.environ`），导出 `settings` | `Settings` |
| `backend/app/routes/` | HTTP 路由，统一挂 `/api` 前缀 | `routes/__init__.py`；子包 `data_entry/`（`/profile`、`/experience`）、`resume_gen/`（`/jd`、`/match`、`/resume`、`/gap`），以及 `chat.py`、`config.py`、`optimization.py` |
| `backend/app/modules/data_entry/` | 档案、经历的增删改查；经历 STAR 结构化；打标签 | `profile_service.py`、`experience_service.py`、`tagging_service.py` |
| `backend/app/modules/resume_gen/` | JD 解析、经历与技能匹配、缺口补全、简历生成 | `jd_parser.py`、`matcher.py`、`enhanced_matcher.py`、`gap_filler.py`、`generator.py` |
| `backend/app/services/` | LLM 客户端（全局缓存）与 JSON 结构化输出；缓存服务 | `llm_service.py`、`cache_service.py` |
| `backend/app/models/` | Pydantic 数据模型（档案、JD、简历、优化会话） | `base.py`、`jd.py`、`resume.py`、`optimization.py`、`schemas.py` |
| `backend/app/database.py` | 启动时把 `data/user_*.json`、`chat_sessions.json` 读进内存，写操作回写文件 | `Database` 静态方法 |
| `backend/data/` | 开发期数据：5 个演示用户档案、`chat_sessions.json`，提交在仓库里 | `user_*.json` |
| `backend/scripts/migrate_data.py` | 旧数据格式迁移到统一结构的一次性脚本 | — |
| `frontend/src/app/` | 页面：`/` 首页与模型配置、`/onboarding` 档案录入、`/warehouse` 档案仓库、`/resume` JD 分析与简历生成评估、`/chat` 优化对话 | 各目录 `page.tsx` |
| `frontend/src/components/` | 业务组件与 `ui/` 下的 shadcn 组件；`profile-panel-old/-backup/-test.tsx`、`step-indicator.tsx`、`ui/select.tsx` 未被引用 | `profile-panel.tsx`、`model-config-modal.tsx`、`user-selector.tsx` |
| `frontend/src/hooks/useModelConfig.ts` | 模型配置的读取、保存（localStorage 键 `fluxcv_model_config` + 后端 `/api/config`） | — |
| `frontend/src/lib/` | 仓库里只有 `utils.ts`；被导入的 `api-client.ts`、`storage.ts`、`crypto.ts` 因根 `.gitignore` 的 `lib/` 规则未入库，见 `.viberigor/issues.md` I-001 | — |
| `frontend/src/types/` | 前端数据类型，`index.ts` 为主；`api.ts`、`models.ts` 只做再导出且未被引用 | `index.ts` |
| `frontend/dist/` | 提交在仓库里的前端构建产物（用途见“未验证事项”） | — |

## 运行、构建与测试

| 目的 | 命令 | 实际运行结果 |
|---|---|---|
| 前端安装依赖 | `cd frontend && npm install` | 未运行：本阶段只扫描；本机无 `frontend/node_modules` |
| 前端开发服务 | `cd frontend && npm run dev`（3000 端口） | 未运行 |
| 前端构建 | `cd frontend && npm run build` | 未运行。本工作区和干净检出都缺 `src/lib` 三个文件，`tsconfig.json` 只有 `@/*` → `./src/*` 一个别名，webpack 无法解析时构建会失败（I-001；反方检查确认） |
| 前端 Lint | `cd frontend && npm run lint` | 未运行 |
| 前端类型检查 | `cd frontend && npx tsc --noEmit` | 未运行 |
| 后端安装依赖 | `cd backend && pip install -r requirements.txt` | 未运行；本机 Python 3.12.10 未装 `fastapi` |
| 后端启动 | `cd backend && python -m app.main`（8000 端口，热重载）；或 `uvicorn app.main:app` | 未运行。`README.md` 写的 `python main.py` 与实际入口 `backend/app/main.py` 不符 |
| 后端测试 | 无测试 | — |
| 提交信息检查 | `sh tools/check-commit-msg.sh --range <起点>..HEAD` | 已运行（接入时），通过 |

所有构建、检查命令的实际结果留到阶段 3 测试基线执行并记录。

## 核心业务链路

以下链路按代码阅读得出，未实际运行。

1. **档案与经历录入**：`/onboarding` 页 → `apiClient.updateProfile` / `addExperience`（`frontend/src/app/onboarding/page.tsx:140`、`:154`）→ `POST /api/profile/{user_id}`、`POST /api/experience/{user_id}`（`backend/app/routes/data_entry/`）→ `ProfileService` / `ExperienceService` → `Database` 写内存并回写 `backend/data/user_<id>.json`。前端同时通过 `lib/storage` 的 `saveUserData` 在浏览器本地保存一份（`onboarding/page.tsx:208`；`/warehouse` 页只读写本地存储，不调后端）。
2. **经历 STAR 结构化**：`POST /api/experience/structure` → `ExperienceService.structure_experience` → `create_instructor_response_async`（LLM 返回 JSON 再按 Pydantic 模型解析）。
3. **JD 分析**：`/resume` 页 `analyzeJd` → `POST /api/jd/analyze`（`routes/resume_gen/jd.py`）→ `JDParser.parse_async` 用 LLM 抽取技能和关键词 → 取用户档案做对比后返回。
4. **简历生成**：`/resume` 页 `generateResume`（`resume/page.tsx:336`）→ `POST /api/resume/generate`（`routes/resume_gen/resume.py:17`）→ 使用请求里的 `profile`，否则从 `ProfileService` 读取 → `JDParser.parse_async` → `ResumeGenerator.generate`（`modules/resume_gen/generator.py:65`）：先用 `EnhancedMatcher.match_experiences` 选经历，再调用 LLM（`DEFAULT_MODEL`，`response_format=json_object`）生成；LLM 调用失败（含未配置 Key）时静默改用基于规则的兜底简历，默认匹配分 70。
5. **简历评估与优化会话**：`/resume` 页 `evaluateResume` → `POST /api/resume/evaluate`（`routes/optimization.py:241`，直接调 LLM）；`createOptimizationSession` → `POST /api/optimization/session/create`；`/chat` 页 → `/api/optimization/session/message`、`/{id}/skip`、`/complete`。会话存在 `routes/optimization.py:21` 的模块级字典 `optimization_sessions` 里，后端重启即丢失。
6. **模型配置**：首页 `ModelConfigModal` → `POST /api/test-connection` 用请求里的 Key 实测调用；`POST /api/config` 把 Key、Base URL、模型名写进 `backend/.env` 并改进程内 `settings`。前端把配置存在 localStorage `fluxcv_model_config`，`apiKey` 经 `lib/crypto` 加密（该文件不在仓库，见 I-001）。

占位实现（只返回固定内容）：`POST /api/chat`、`/api/chat/extract-star`、`/api/optimization/start`、`/chat`、`/generate`、`GET /api/optimization/{session_id}`。

## 外部依赖

- **LLM 服务**：任意 OpenAI 兼容接口。环境变量 `FLUXCV_API_KEY`、`FLUXCV_BASE_URL`、`DEFAULT_MODEL`、`INSTRUCTOR_MODEL`，读自 `backend/.env`（模板 `backend/.env.example`）。
- **Supabase**：`SUPABASE_URL`、`SUPABASE_KEY` 齐全时创建客户端，但业务代码不使用。
- **本地文件**：`backend/data/`（可由 `DATA_DIR` 改位置）；`backend/.env` 会被 `POST /api/config` 改写。
- **其他后端变量**：`DEBUG`、`CORS_ORIGINS`（定义了但 `main.py` 未使用）、`BACKEND_URL`、`LOG_LEVEL`。
- **前端变量**：`NEXT_PUBLIC_API_BASE_URL`（`.env.example` 和 `resume/page.tsx:251`）；api-client 实际读 `NEXT_PUBLIC_API_URL`，默认 `http://localhost:8000`（I-007）。
- **浏览器存储**：localStorage `fluxcv_model_config`，以及 `lib/storage` 管理的当前用户和用户数据（键名未核实）。
- `requirements.txt` 里的 `playwright`（PDF 生成）、`numpy`、`websockets`、`aiohttp` 在 `backend/app` 中的使用情况未核实。

## 未验证事项

- **`frontend/dist` 的部署方式**（内容是 `next dev` 输出这一点已经反方检查确认：有 `static/development/_buildManifest.js`、`react-refresh.js`、`trace` 以 `hot-reloader` 开头，没有 `BUILD_ID`）：目录里有 `static/webpack/*.hot-update.js`、没有任何 HTML 文件，`server/app` 下只有首页和 onboarding，看起来是 `next dev` 的输出，而不是 `next build` 静态导出的结果。`.gitignore` 注释说 dist 用于 ModelScope 部署，`API_ENCRYPTION_DEPLOYMENT_FIX.md` 提到的部署代码在仓库外（`modelscope_repo/`），后端也没有挂载静态文件。实际怎么部署、dist 是否仍被使用，需要问用户。
- **`src/lib` 三个文件的去向**：已确认从未入库（`git log --all --stat` 中没有任何提交涉及它们），本机磁盘上也没有；`frontend/dist` 的开发构建里有它们编译前的源码文本，可能可以恢复。需要用户确认手里是否有原文件。
- **前端接口路径**：因 api-client 源码缺失，前端调用的接口路径取自 `frontend/dist` 的开发构建，可能与原开发者本机的最新源码不一致。其中 `/api/profiles`、`/api/resume/export`、`/api/resume/export-pdf` 后端没有（I-005）。
- **数据双写**：档案同时写后端 JSON 和浏览器本地存储，两边以哪边为准、何时同步，未核实。
- **用户与鉴权**：没有登录或鉴权，用户靠前端选择的 `user_id` 区分；这是有意的单机演示设计还是待做功能，需要用户确认（`README.md` 的开发计划里“用户认证系统”未勾选）。
- **历史文档的可信度**：`README.md`（提到不存在的 `docs/` 目录和 `backend/main.py`）、`项目说明文档.md`、`PROJECT_AUDIT_REPORT.md`、`.trae/documents/` 与代码有不一致之处，本文以代码为准，没有逐条核对这些文档。
- **前端未使用依赖与组件**：antd、zustand 及几个 `profile-panel-*` 文件未被引用，是子 agent 按导入检索得出，未逐个复核。
- 所有构建、检查、运行命令均未执行，见上表。
- 已记入 `.viberigor/issues.md` 的缺陷：I-001 至 I-008。
