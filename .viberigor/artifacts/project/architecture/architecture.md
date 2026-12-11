# 架构

按提交 052aab3 的代码还原现状，不是目标设计。代码概况与链路细节见 `.viberigor/artifacts/project/context/overview.md`；术语见 `domain-model.md`；已知缺陷见 `.viberigor/issues.md`。标“待确认”的地方缺少依据，需要项目负责人回答。

## 技术栈与选型

| 选择 | 理由 | 考虑过的其他方案 |
|---|---|---|
| 前后端分离：Next.js 14 前端 + FastAPI 后端 | 待确认（`项目说明文档.md` 的技术方案有描述，未核实是否是当时的决策依据） | 待确认 |
| 前端 `output: 'export'` 静态导出，产物 `frontend/dist` 入库 | `.gitignore` 注释：供 ModelScope 部署。但入库的 dist 实为 `next dev` 输出，部署方式待确认 | 待确认 |
| 存储：进程内字典 + `backend/data/*.json`，Supabase 预留 | 代码只实现了文件存储；Supabase 客户端会创建但未使用。是否计划切换待确认 | Supabase（`README.md` 开发计划中未完成） |
| LLM：OpenAI 兼容接口，Key、Base URL、模型名运行时可配置 | 支持多家模型服务（`backend/.env.example` 列出 gpt-4o、MiniMax、qwen 等） | 待确认 |
| LLM 结构化输出：让模型返回 JSON 后用 Pydantic 解析（`create_instructor_response*`） | 依赖里没有 `instructor` 库，函数名沿用了 Instructor 的叫法；为何不用该库待确认 | Instructor 库（`README.md` 技术栈提到） |
| 无用户登录，前端选择 `user_id` 区分用户 | 待确认（单机演示的有意设计，还是未完成的功能） | 用户认证（`README.md` 开发计划中未完成） |

## 模块

后端依赖方向是 `routes → modules → services / models / database`，没有反向导入（按 `from app.` 导入关系核对）。例外：`routes/optimization.py` 不经 `modules`，直接调用 `services` 的 LLM 客户端，并在文件内自带一套模型定义和会话存储。

| 模块 | 职责 | 依赖 | 对外提供 |
|---|---|---|---|
| `backend/app/main.py` | 创建应用、CORS、统一错误响应、`/health` | `config`、`routes`、`exceptions`、`utils` | ASGI 应用 `app.main:app` |
| `backend/app/config.py` | 读 `backend/.env` 并覆盖进程环境变量，提供 `settings` 单例 | `pydantic-settings`、`python-dotenv` | `settings` |
| `routes/data_entry`（`/api/profile`、`/api/experience`） | 档案与经历的读写、经历结构化 | `modules/data_entry`、`models` | HTTP 接口 |
| `routes/resume_gen`（`/api/jd`、`/api/match`、`/api/resume`、`/api/gap`） | JD 分析、匹配、简历生成、缺口补全 | `modules/resume_gen`、`modules/data_entry`、`models`、`database` | HTTP 接口 |
| `routes/optimization.py`（`/api/resume/evaluate`、`/api/optimization/...`） | 简历评估、优化会话（建会话、对话、跳过、完成） | `services`（LLM）、`config`；会话存于模块级字典 | HTTP 接口 |
| `routes/config.py`（`/api/health`、`/api/test-connection`、`/api/config`） | 模型连接测试、读写模型配置（改写 `backend/.env`） | `config`、`openai` | HTTP 接口 |
| `routes/chat.py`（`/api/chat`、`/api/chat/extract-star`） | 占位，返回固定内容 | 无 | HTTP 接口 |
| `modules/data_entry` | `ProfileService`、`ExperienceService`（含 LLM 结构化为 STAR）、`TaggingService` | `database`、`models`、`services` | Python 类 |
| `modules/resume_gen` | `JDParser`、`Matcher`、`EnhancedMatcher`（关键词 + 语义加权打分）、`GapFiller`、`ResumeGenerator`（LLM 生成，失败时规则兜底） | `services`、`models` | Python 类 |
| `services/llm_service.py` | OpenAI 兼容客户端（首次使用时按 `settings` 创建并全局缓存）、JSON 提取与结构化输出 | `openai`、`config` | `get_llm_client` 等函数 |
| `services/cache_service.py` | 匹配结果缓存 `match_cache` | — | 被 `EnhancedMatcher` 使用 |
| `backend/app/database.py` | 启动时把 `data/user_*.json`、`chat_sessions.json` 载入内存；写操作改内存并回写文件 | `config`、可选 `supabase` | `Database` 静态方法 |
| `backend/app/models` | 档案、JD、简历、优化相关的 Pydantic 模型 | `pydantic` | 数据类型 |
| `frontend/src/app` | 五个页面：`/`、`/onboarding`、`/warehouse`、`/resume`、`/chat` | `components`、`hooks`、`lib`、`types` | 用户界面 |
| `frontend/src/lib` | `api-client`（HTTP 封装）、`storage`（浏览器端用户数据）、`crypto`（Key 加密）、`utils` | — | 三个文件不在仓库（I-001），职责按导入处推断 |
| `frontend/src/hooks/useModelConfig.ts` | 模型配置的加载、保存，前后端同步 | `lib/api-client`、`lib/crypto` | React hook |
| `frontend/src/components` | 业务组件（档案面板、模型配置弹窗、用户选择器等）与 `ui/` 下的 shadcn 组件 | Radix UI、framer-motion | React 组件 |
| `frontend/src/types` | 前端数据类型；与后端模型手工保持一致，没有生成或校验机制 | — | TypeScript 类型 |

## 数据流

1. **用户与档案**：浏览器端由 `lib/storage` 维护当前用户和用户数据（localStorage，键名待确认）。`/onboarding` 保存时既写浏览器本地，又调用后端 `POST /api/profile/{user_id}`、`POST /api/experience/{user_id}`；`/warehouse` 只读写浏览器本地。后端把档案写进内存并回写 `backend/data/user_<id>.json`。两份数据以谁为准、是否同步：待确认。
2. **JD 到简历**：用户在 `/resume` 粘贴 JD → `POST /api/jd/analyze`（LLM 抽取关键词和技能，再与档案对比）→ `POST /api/resume/generate`：请求可直接带档案，否则后端从 `ProfileService` 读取 → `EnhancedMatcher` 选经历 → LLM 生成 JSON 简历；LLM 失败时规则兜底。结果返回前端，由前端保存（`generated_resume`，经 `lib/storage`）。后端不保存生成的简历。
3. **评估与优化**：`POST /api/resume/evaluate`（LLM 打分和建议）→ `POST /api/optimization/session/create` 生成优化任务，会话存在后端进程内存 → `/chat` 页逐个任务对话（`message`、`skip`）→ `complete` 汇总。后端重启后会话丢失。
4. **模型配置**：前端 localStorage `fluxcv_model_config` ↔ 后端 `GET/POST /api/config`；后端把配置写进 `backend/.env`，各模块调用 LLM 时取缓存的客户端（I-004）。

## 实体与关系

- 一个**用户**（`user_id`）有一份**档案**（`UserProfile`）：基本信息、多段**教育经历**、多段**经历**（`Experience`）、技能、荣誉。
- 一段**经历**有原始输入，经结构化后得到一个 **STAR 内容**（`StarExperience`）和技能标签。
- 一份 **JD** 是一段文本，分析后得到 **JD 分析结果**（`JDAnalysisResult`：关键词、硬技能、软素质、核心职责）。JD 本身不在后端保存，前端有 `jd_list`。
- **档案**与 **JD 分析结果**对比得到**匹配结果**（匹配技能、**能力缺口**、分数）；**定制简历**（`ResumeContent`）由档案和 JD 生成，一份 JD 一份。
- 对一份定制简历做**简历评估**，产生若干**优化任务**；一次**优化会话**围绕一份简历和 JD，包含优化任务和每个任务的对话。
- 后端存储里的档案是扁平结构（`name`、`phone`、`email` 与 `education` 等并列），文件里是嵌套的 `user_profile.basic_info`，接口上是 `UserProfile`；三种形状由 `database.py` 和 `ProfileService` 互相转换。

## 接口契约

后端只提供 HTTP JSON 接口，统一挂 `/api` 前缀（另有根路径 `/health`）。没有版本号，没有鉴权。完整列表见 `backend/app/routes/`。人工文档 `backend/API.md` 已过时：其中的 `/api/resume/export/pdf`、`/api/optimize`、`/api/profile/{user_id}/experiences` 等路径在代码里不存在，以代码为准。

| 接口 | 被谁依赖 | 说明 |
|---|---|---|
| `GET/POST /api/profile/{user_id}`、`DELETE` 同路径 | 前端 onboarding、resume | 档案读写。`GET` 对不存在的用户返回空档案而不是 404 |
| `GET/POST /api/experience/{user_id}`、`DELETE /api/experience/{user_id}/{experience_id}`、`POST /api/experience/structure` | 前端 onboarding | `structure` 的 `raw_input` 是查询参数 |
| `POST /api/jd/analyze` | 前端 resume | 请求 `{jd_text, user_id}`，响应 `JDAnalysisResponse` |
| `POST /api/match/experiences`、`/skills`、`/comprehensive` | 前端 api-client（按 dist 中的路径） | `comprehensive` 的参数是查询参数 + 请求体混合 |
| `POST /api/gap/identify`、`/questions`、`/fill` | 前端 api-client（按 dist 中的路径） | |
| `POST /api/resume/generate` | 前端 resume | 请求 `{user_id, jd_text, profile?, template?}`，响应 `{resume: ResumeContent, suggestions}` |
| `POST /api/resume/evaluate`、`/api/optimization/session/create`、`/message`、`/complete`、`/{id}/skip`、`GET /api/optimization/session/{id}` | 前端 resume、chat | 请求和响应模型定义在 `routes/optimization.py` 内，与 `models/optimization.py` 的同名模型是两套 |
| `POST /api/test-connection`、`GET/POST /api/config`、`GET /api/health` | 前端首页的模型配置弹窗 | `POST /api/config` 会改写服务器上的 `backend/.env`（I-003） |
| 前端调用但后端没有：`/api/profiles`、`/api/resume/export`、`/api/resume/export-pdf` | 前端 resume | I-005 |

错误格式：`FluxCVException` → HTTP 400 `{status: "error", code, message, details}`；`HTTPException` → `{status: "error", code: "HTTP_ERROR", message}`；其他异常 → 500 `{status: "error", code: "INTERNAL_ERROR", message}`（`backend/app/main.py`）。部分接口失败时不抛错，而是返回 200 加 `success: false`（如 `POST /api/config`）。

数据格式：`backend/data/user_<id>.json` 为 `{user_id, user_profile: {user_id, basic_info, education, experiences, honors, skills}}`；`backend/data/chat_sessions.json` 为以会话 ID 为键的对象。`backend/scripts/migrate_data.py` 用于把旧格式迁移到这一结构。

### 与接口设计原则不一致之处

对照 `vr-api-and-interface-design` 的原则检查现有接口，只记录，不在前置阶段修改：

- **契约先行**：前后端类型各自手写（`backend/app/models/`、`frontend/src/types/`），没有共享或生成；`routes/optimization.py` 自带一套与 `models/optimization.py` 同名但不同的模型；`backend/API.md` 与代码不符。
- **错误语义一致**：同时存在三种失败表达：HTTP 4xx/5xx + `{status: "error", ...}`、HTTP 200 + `success: false`（`POST /api/config`）、成功响应里静默降级（LLM 失败时返回兜底简历，语义打分失败时返回 0，见 I-002）。
- **在边界校验**：`POST /api/experience/structure` 的 `raw_input`、`POST /api/match/comprehensive` 的 `user_id`、`jd_text` 走查询参数，长文本放在 URL 上；`GET /api/profile/{user_id}` 对不存在的用户返回空档案而不是 404，`resume/generate` 里的 404 分支因此永远不会触发。
- **命名可预测**：同一资源有 `/api/profile/{id}`（单数）和前端调用的 `/api/profiles`（复数，后端没有）；旧接口 `/api/optimization/start|chat|generate` 与新接口 `/api/optimization/session/...` 并存，旧的是占位实现。
- **一个版本**：接口没有版本前缀，已入库的 `frontend/dist` 是一份独立的调用方，后端改路径或字段会同时影响它。

已被外部依赖、不能随意改的：前端（含已入库的 `frontend/dist`）调用的全部 `/api` 路径和字段；`backend/data/` 的文件格式；`backend/.env` 的变量名（`POST /api/config` 按名字改写）；localStorage `fluxcv_model_config` 的结构。仓库外的 ModelScope 部署是否另有依赖：待确认。

## 工程约定

- 目录：后端按 `routes / modules / services / models` 分层，路由子包与模块子包按业务域（`data_entry`、`resume_gen`）对应；前端按 Next.js App Router，基础组件放 `src/components/ui/`（shadcn），别名 `@/*` → `src/*`。
- 命令：见 `.viberigor/workflow/engineering.md` 的“项目命令与文档位置”，实际结果待阶段 3。
- 代码风格：前端 ESLint（`next/core-web-vitals`、`next/typescript`）；后端没有格式化或 Lint 配置。后端日志混用 `logger`（`app/utils/logger.py`）和 `print`。
- 规则正文：`.viberigor/rules/project.md` 及目录规则。

## 测试策略

现状：没有任何自动化测试，没有 CI。前端构建关闭了 ESLint 和类型检查。现有行为只能靠人工在浏览器里走流程验证，而且前端在当前仓库里无法构建（I-001）。

阶段 3 测试基线要决定的：后端用 pytest + FastAPI `TestClient` 给主链路补特征测试，LLM 调用打桩；前端以 `npm run lint`、`npx tsc --noEmit`、`npm run build` 作为静态检查，前提是先恢复 `src/lib`。

## 兼容约束与已确认的决策

- 必须保持：上节列出的接口路径与字段、`backend/data/` 文件格式、`.env` 变量名、localStorage 结构。
- 生成简历在 LLM 不可用时返回规则兜底结果而不是报错（`generator.py`）。这是有意的降级还是临时做法：待确认。
- 没有 ADR。代码和现有文档里找不到同时写明备选方案和取舍理由的决策；上表的“待确认”项由负责人回答后，再判断哪些值得补 ADR。

## 待确认问题汇总

1. `frontend/src/lib` 的 `api-client.ts`、`storage.ts`、`crypto.ts` 原件是否还在。
2. 实际部署方式：ModelScope 仓库在哪里，`frontend/dist` 是否仍被使用。
3. 无登录、靠前端选 `user_id` 是有意设计还是待做功能。
4. 档案在浏览器本地和后端 JSON 各存一份，以哪边为准。
5. Supabase 是否仍计划使用。
6. LLM 不可用时返回兜底简历是否是期望行为。
