# 验证记录：legacy-cleanup

任务起点提交：de98522

## 任务验证

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | 先运行 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_legacy_cleanup.py` 确认 23 项失败；实现后运行 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_legacy_cleanup.py tests/test_characterization.py tests/test_fixes_batch.py tests/test_llm_call_sites.py tests/test_llm_config_routes.py` → 71 passed；`cd backend && ./venv/Scripts/python -m pytest -q tests` → 950 passed, 1 skipped | 通过 | 删除旧路由/模块/缓存/模型，`test_legacy_cleanup.py` 覆盖 20 个旧路径 404、路由表无旧路径、旧模块不可导入；迁移 4 个指定测试；因旧路由删除导致 `test_admin_auth.py` 路由数阈值与 `test_resume_snapshot.py` 旧路由存在断言失败，同步改为 47 条路由阈值（`>=47`）与断言旧 `/api/resume/` 不存在（Files 外必要文件，已有说明） |
| 1.2 | 先运行 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_llm_purposes.py tests/test_legacy_cleanup.py` 确认 21 项失败；实现后运行 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_llm_purposes.py tests/test_llm_gateway.py tests/test_legacy_cleanup.py` → 86 passed；`cd backend && ./venv/Scripts/python -m pytest -q tests` → 970 passed, 1 skipped | 通过 | `llm_purposes.py` 仅保留 5 个用途；用途表测试参数化断言 5 个退役用途抛 `UnknownPurposeError`；`test_legacy_cleanup.py` 覆盖退役用途经 `structured`/`text`/`text_sync` 均拒绝、不建客户端且无用量记录；`test_llm_gateway.py` 旧用途样本迁移到 `connection_test`（同步温度 0、超时上限 30、退避环境变量改用连接测试用途） |
| 1.3 | 删除 `backend/API.md` 旧第 1–5 节，将剩余 6–14 节重编号为 1–9（含 14.1–14.6→9.1–9.6），用途表删除 5 个退役用途，交叉引用“第 9 节”改为“第 4 节”；人工核对章节编号与交叉引用；运行 `grep -nE "/api/(chat|jd/analyze|match/|resume/(generate|evaluate|export))|/api/optimization|/api/gap/(identify|questions|fill)|jd_analysis|gap_star|semantic_match|resume_tailor|optimization" backend/API.md` 无结果；补充检查旧路径/旧模块名/`Agent A`/`Agent B` 无结果 | 通过 | `No test needed`（仅文档更新，删除面行为由 1.1–1.2 测试覆盖）；章节标题为 1–7 与 8–9（9.1–9.6），仅剩保留用途 5 行 |
| 2.1 | 全仓检索确认待删 UI 基础组件仅被旧页面/旧组件引用后，删除旧页面目录、4 个旧专用组件与 6 个 UI 基础组件，首页 5 处链接改为 `/workspace`；运行 `cd frontend && npx tsc --noEmit` 与 `cd frontend && npm run lint` 均通过；检索 `frontend/src` 无 `/chat`、`/onboarding`、`/resume`、`/warehouse`、`/jd-input` 链接或 `router.push` 目标；清理 Lint 生成的 `frontend/dist` 缓存并核对 `git status --short -- frontend/dist` 为空 | 通过 | Files 外必要修改：`frontend/tsconfig.json` 初版排除 `.next`、`dist`，以避免已入库旧页面类型导致 `tsc` 失败；阶段 5 审查 W1 后改为保留 Next 必需 `include`、仅排除 `dist/types/app/onboarding`（见“审查”W1）；首页保留原内容、按钮文案与 `ModelConfigModal`，工作区“返回首页”链接未改 |
| 2.2 | 精简 `api-client.ts` 删除旧方法及 `requestBlob`，保留健康检查、配置、`structureExperience`、点库、选点、新 `/api/gap-fill/*`、标签迁移、快照与 `exportResumeSnapshot`；重写 `storage.ts` 仅保留当前用户读写（`fluxcv_current_user` 与 `hasStorage`）；精简 `types/index.ts` 删除旧档案/聊天/JD/匹配/旧简历/优化类型并删除无引用 `types/api.ts`、`types/models.ts`；`experience-type.ts` 改引用 `ProjectType`；检索源码无旧 `apiClient` 方法、旧接口路径与旧类型垫片引用；运行 `npx tsc --noEmit`、`npm run lint`、`npm run build`（路由仅 `/`、`/_not-found`、`/workspace`），随后 `git restore --source=HEAD --worktree -- frontend/dist && git clean -fd -- frontend/dist`，`git status --short -- frontend/dist` 为空 | 通过 | 类型检查、Lint 与构建均通过；`storage.ts` 仅保留 `getCurrentUserId`/`setCurrentUserId`，不迁移或删除已有 localStorage 数据；`experience-type.ts` 的 `ExperienceType`、`EXPERIENCE_TYPE_OPTIONS`、`normalizeExperienceType` 导出与行为保持不变 |
| 3.1 | 使用临时 `FLUXCV_ENV_FILE`、临时 `DATA_DIR` 副本与本地 OpenAI 兼容桩（127.0.0.1:9100）启动隔离后端；前端以当前源码执行 `cd frontend && npm run build` 生成静态导出并由本地静态服务器托管于 localhost:3000（缺失路径回退 `404.html` 并返回 404）。用 Playwright 驱动本机 Chrome 运行 QA 脚本，57 项检查全部通过（`CHECKS_OK True`）：管理令牌门禁、首页与模型配置弹窗、旧链接/旧字符串审计、5 个旧 URL 404、无 Key 核心流程（录入/选点/无 JD 快照/Markdown 与 txt 导出）、配置 Key 后免刷新显示 AI 并执行 JD 匹配选点与带入、缺口追问补点、导入抽取、AI 草稿审阅、清除 Key 后 AI 隐藏；收尾清除密钥、停止临时服务并删除临时目录；运行 `git status --short -- backend/.env backend/.env.local backend/data frontend/dist` 无输出 | 通过 | 详见“QA”节；home/no-key/with-key/cleanup 阶段均 0 console error、0 pageerror、0 API 失败；仅首次无令牌 `GET /api/config` 401 与旧 URL 导航 5 次 404 为预期；with-key 阶段桩收到 6 次带鉴权的 `chat/completions` 调用；下载 `2026-12-16 #1.md`（88 字节）与 `2026-12-16 #1.txt`（41 字节）均包含所录点；`frontend/dist` 已还原清理无改动 |
| 3.2 | 后端 `cd backend && ./venv/Scripts/python -m pytest -q tests` → 970 passed, 1 skipped；`cd backend && ./venv/Scripts/python -m pytest -q tests/test_legacy_cleanup.py tests/test_llm_purposes.py` → 51 passed；前端 `cd frontend && npx tsc --noEmit`（退出码 0）→ `npm run lint`（No ESLint warnings or errors）→ `npm run build`（路由仅 `/`、`/_not-found`、`/workspace`）→ `git restore --source=HEAD --worktree -- frontend/dist && git clean -fd -- frontend/dist`，`git status --short -- frontend/dist` 为空；残留检索：旧页面目录/组件/类型文件均不存在，`frontend/src` 无旧链接与旧 `apiClient` 方法，后端源码（排除 `__pycache__`）无旧模块/路由/用途引用，`backend/API.md` 无旧接口/旧用途；`git status --short -- backend/.env backend/.env.local backend/data frontend/dist` 无输出；真实 `backend/.env`、`backend/.env.local` 不存在；另用 `git diff --name-status de98522..HEAD` 核对无受保护路径文件 | 通过 | 验收条件 1–10 映射见“验收条件”节（第 9 条正式规格同步属阶段 6 待办）；阶段 4 代码恢复点 `75ff94c`；工作区既有无关改动（`.claude/`、`.trae/` 删除、`skills-lock.json` 改动、未跟踪 `.qoder/`）未暂存、未处理 |

## 规格一致性

检查时间：2026-12-16　轮次：第 1 轮
改动范围：`de98522..af4613d`，共 61 个文件（+661/−8847）
检查方式：按 `vr-spec-verify` 逐条对照（只读阅读与搜索，未运行测试）

### 对照汇总

| 承诺来源 | 行数 | 符合 | 有问题 | 不适用 | 未核实 |
|---|---|---|---|---|---|
| 任务 | 7 | 7 | 0 | 0 | 0 |
| 需求（新增、修改） | 7 | 7 | 0 | 0 | 0 |
| 需求（删除） | 0 | 0 | 0 | 不适用：本变更无删除类需求 | 0 |
| 需求（改名） | 0 | 0 | 0 | 不适用：本变更无改名类需求 | 0 |
| 场景 | 20 | 15 | 5 | 0 | 0 |
| 设计决定 | 8 | 8 | 0 | 0 | 0 |
| 规格外行为 | — | — | 0 | — | — |

逐类说明：
- 任务：`tasks.md` 7/7 已勾选，1.1–3.2 在“任务验证”均有通过记录；`Files` 外的 `frontend/tsconfig.json`（任务 2.1，阶段 5 审查 W1 后保留 Next 必需 `include`、仅排除已删除路由的过期生成类型 `dist/types/app/onboarding`）与 `test_admin_auth.py`、`test_resume_snapshot.py`（任务 1.1，旧路由删除后的路由数阈值与旧路径断言）已在任务备注说明，属同一行为的必要文件。
- 需求：新增 `legacy-cleanup` 4 条需求均有实现——旧路由/模块/模型/缓存删除见 `backend/app/routes/__init__.py`、`backend/app/models/__init__.py` 与删除文件，固定测试见 `backend/tests/test_legacy_cleanup.py:15-80`；用途表仅 5 个用途见 `backend/app/services/llm_purposes.py:33-41`，退役用途拒绝见 `test_legacy_cleanup.py:83-112`；前端旧页面/组件/类型删除与首页链接改 `/workspace` 见 `frontend/src/app/page.tsx` 以及删除目录，工作区返回首页见 `frontend/src/app/workspace/page.tsx:201`；旧调用与死代码移除见 `frontend/src/lib/api-client.ts`、`storage.ts`、`types/index.ts`、`experience-type.ts`。修改 `llm-management` 3 条需求均有实现：统一入口无业务模块直连客户端（`grep` 无 `OpenAI(`/`AsyncOpenAI(`/`chat.completions` 命中）、用途表与默认值见 `llm_purposes.py:33-41`、保留接口行为由全量既有测试覆盖。
- 场景：后端 15 个场景有仓库内自动化断言（旧接口 404、路由表无旧路径、旧模块不可导入、退役用途经 `structured`/`text`/`text_sync` 拒绝且不调用模型/不写用量、用途表与默认值/覆盖/非法值/未知用途、同步路径、保留接口 503 等）；前端 5 个场景（旧页面 URL 404、首页保留并指向工作区、工作区返回首页、前端检查通过且无旧路由、保留功能仍可用）无仓库内自动化断言，由任务 3.1 临时环境浏览器 QA 覆盖，见 W1。
- 设计决定：D1–D8 均按 `design.md` 写明的做法落地——直接删除旧路由/模块/模型/缓存（无 410/兼容开关）、删除旧页面与仅其使用的组件并只改首页链接、保留后端 `/api/profile`/`/api/experience`/`/api/profiles`、精简前端调用/类型/存储、迁移测试并新增删除面断言、阶段化更新 `backend/API.md` 与规格、沿用临时环境与 `frontend/dist` 还原清理；未采用任何“放弃”选项。
- 规格外行为：反向核对未发现新增的对外接口、字段或页面行为；`tsconfig.json` 的 `exclude` 调整仅为类型检查范围，不改变运行时行为。

### CRITICAL

无

### WARNING

- **W1（归因：实现/设计 D8 已知取舍）** `frontend/src/app/page.tsx`、删除后的旧页面目录、`frontend/src/lib/api-client.ts` 等涉及的 5 个前端场景（旧页面 URL 返回 404、首页保留并指向工作区、工作区可返回首页、前端检查通过且无旧路由、保留功能仍可用）没有仓库内自动化断言，仅有任务 3.1 的临时环境浏览器 QA 证据（57 项检查全部通过）。`design.md` D8 已明确本项目不新增前端测试框架、界面行为由 `tsc`/`lint`/`build` 与临时环境浏览器 QA 证明；新增前端测试框架超出本变更范围。处理：记为未解决 WARNING，由用户在阶段 5 门禁确认接受“浏览器 QA 证据 + 无自动化断言”的取舍。

### SUGGESTION

无

### 未核实

无

### 结论

没有 CRITICAL；1 个 WARNING（前端 5 个场景无仓库内自动化断言，按 D8 取舍待用户确认）；无未核实项。本检查未运行测试，验收证据见本文件后续各节。

## 回归验证

失败项逐个对照测试基线，标明是新增还是历史遗留。

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|
| 静态检查 | `cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint`；`git diff --check de98522..af4613d` | tsc 退出码 0、0 错误；lint 输出 `No ESLint warnings or errors`；阶段 5 修复后 `npx tsc --noEmit` 仍为 0，`npm run lint` 连续两次均无警告且不再改写 `frontend/tsconfig.json`；`git diff --check` 退出码 0；后端无 lint/类型检查配置 | 无 | 无（旧页面既有警告随文件删除消失） |
| 单元 | `cd backend && ./venv/Scripts/python -m pytest -q tests` | 977 passed, 1 skipped（31.08s，阶段 5 修复后复跑；修复前 970 passed） | 无 | 1 skipped 为既有 Windows 不适用的 POSIX 文件权限位用例，非失败 |
| 集成 | `cd backend && ./venv/Scripts/python -m pytest -q tests`（含 `test_legacy_cleanup.py`、`test_llm_purposes.py`、`test_llm_gateway.py`、`test_llm_call_sites.py`、`test_characterization.py`、`test_admin_auth.py`、`test_resume_snapshot.py` 等） | 977 passed, 1 skipped（阶段 5 修复后复跑）；删除面 20 个旧路径 404、路由表无旧路径、9 个已删模块不可导入、5 个退役用途 × 3 种调用均被拒且不写用量，保留用途配置/网关/选点/缺口/快照/导出/工作区 AI 测试全部通过 | 无 | 无 |
| 兼容性回归 | 全量 `pytest -q tests`；`cd frontend && npm run build` 后 `git restore --source=HEAD --worktree -- frontend/dist && git clean -fd -- frontend/dist`；`git status --short -- frontend/dist backend/.env backend/.env.local backend/data` | 全量测试通过；build 退出码 0，路由仅 `/`（11 kB / 130 kB）、`/_not-found`、`/workspace`（39.1 kB / 155 kB），不再生成旧页面路由；还原清理后受保护路径无输出；真实 `backend/.env`、`backend/.env.local` 不存在 | 无 | 无 |
| 端到端 | 任务 3.1 临时环境浏览器 QA（`FLUXCV_ENV_FILE`、临时 `DATA_DIR` 副本、本地 OpenAI 兼容桩与静态前端，见“QA”节） | 57 项检查全部通过：首页/模型配置、首页指向 `/workspace`、5 个旧 URL 404、无 Key 核心流程与双格式导出、配置 Key 后免刷新 AI 与 JD 匹配/缺口追问/导入抽取/草稿审阅、清除 Key 后 AI 隐藏；核心阶段 0 控制台错误、0 页面异常、0 失败请求 | 无 | 无（gate 首次 401 与旧 URL 404 为预期） |
| 性能与安全 | `git diff --stat de98522..af4613d -- backend/requirements.txt backend/pyproject.toml frontend/package.json frontend/package-lock.json`；全量测试中的 401/404/503、令牌门禁与脱敏断言；受保护路径状态检查 | 依赖清单无改动；旧接口带合法管理令牌返回 404、无令牌仍由鉴权拦截；退役用途不创建模型客户端且不生成用量记录；密钥仍只在服务端配置与脱敏路径中处理；真实 `backend/.env`、`backend/data/`、`frontend/dist` 无改动；本变更无新增性能目标 | 无 | 无 |
| 提交信息 | `sh tools/check-commit-msg.sh --range de98522..af4613d`；`git diff --check de98522..af4613d` | 提交信息检查退出码 0、无错误输出；空白错误检查退出码 0 | 无 | 无 |

没有运行的类别写明原因。

- CI：项目没有配置 CI（无 `.github/workflows`），不适用。
- Git hook：本克隆 `core.hooksPath` 未设置（未修改 git 配置），已运行等效的提交信息检查命令并记录在上表。

## 审查

检查范围：`de98522..af4613d`（审查者只读核对提交，未建 worktree）；审查者：全新上下文的子 agent。

| 编号 | 级别 | 引入/存量 | 位置与问题 | 处理 |
|---|---|---|---|---|
| W1 | WARNING | 引入 | `frontend/tsconfig.json` 的 `include` 含 `.next/types/**/*.ts`、`dist/types/**/*.ts`，`exclude` 同时含 `.next`、`dist`，类型检查范围自相矛盾；`next lint` 还会重写 `include`，修复不稳定 | 已修复：保留 Next 必需 `include`，`exclude` 只保留 `node_modules` 与已删除路由的过期生成类型 `dist/types/app/onboarding`；连续两次 `npm run lint` 后配置不变，`npx tsc --noEmit` 0 错误 |
| W2 | WARNING | 引入 | `.viberigor/rules/scopes/backend.md`、`frontend.md` 仍引用已删除的 `resume_gen`、`optimization`、`test_resume_generate_maps_llm_json`、旧页面等 | 已修复：删除旧业务域示例与旧测试引用，改写 `storage.ts`/`api-client.ts`/`types` 说明和验证判定 |
| S1 | SUGGESTION | 引入 | `backend/tests/test_admin_auth.py` 路由数阈值写成 `>=40`，实际 47，路由丢失时有 7 条余量不被发现 | 已修复：改为 `>=47` |
| S2 | SUGGESTION | 引入 | `backend/tests/test_legacy_cleanup.py` 只断言 2 个已删模块不可导入，其余 7 个删除模块未验证 | 已修复：参数化断言 9 个已删模块不可导入 |
| S3 | SUGGESTION | 引入 | `design.md` 称 `point_tagging` 仍有调用方，实际源码无调用 | 已修复：改为“保留用途但当前无调用方”，保留该用途的决定不变 |
| S4 | SUGGESTION | 存量 | `backend/API.md` 技术栈与数据模型段落仍写 Instructor、Supabase、GPT-4o、Playwright、STAR 旧结构 | 不处理：改动前已过时，与本次删除面无关；记为 I-017 |
| S5 | SUGGESTION | 存量 | `README.md:96-98` 与 `项目说明文档.md:227,273,278-282` 仍列旧页面与旧接口 | 不处理：改动前已过时，超出本变更范围；记为 I-018 |
| S6 | SUGGESTION | 存量 | `frontend/src/app/page.tsx:225,428,432` 仍写“自然对话式交互”“AI对话优化细节”“一键导出PDF/Word”，与当前能力不符 | 不处理：D4 明确本变更只改首页链接、不改文案；记为 I-019 |
| R2 | SUGGESTION | 存量 | `.viberigor/rules/scopes/backend.md` 模块示例只列 `data_entry`（实际 8 个），`services` 仍写“缓存”（`cache_service.py` 已删） | 已修复：补 `point_library`、`resume_snapshot` 示例，改为 LLM 网关/模型配置/用量记录 |
| R7 | SUGGESTION | 引入 | `.viberigor/rules/scopes/frontend.md` 验证判定“应 0 错误；如出现错误比较改动前后”，给 0 错误开了口子 | 已修复：改为“有错误即不通过” |
| R8 | SUGGESTION | 存量 | `.viberigor/artifacts/project/context/baseline.md` 仍记已删除页面的 2 条警告与后端 933 passed | 不处理：测试基线按流程在阶段 7 交付后刷新 |

第一轮结论：0 CRITICAL、2 WARNING、6 SUGGESTION；W1/W2 与 S1–S3 已修复，S4–S6 转为范围外问题，无阻塞。

第二轮（复核 `af4613d..085865e`，同一审查者新上下文）：0 CRITICAL、0 WARNING、3 SUGGESTION；R2/R7 已修复，R8 留待阶段 7 刷新测试基线。无必须修复项，阶段 5 门禁仍待用户确认 W1（前端 5 个场景仅有浏览器 QA 证据）。

## QA

### 阶段 4 任务 3.1 临时环境浏览器 QA

环境：临时 `FLUXCV_ENV_FILE`（初始空 Key、Base URL 指向本地桩 `http://127.0.0.1:9100/v1`、管理员令牌独立）、临时 `DATA_DIR` 副本、本地 OpenAI 兼容桩与隔离后端 `127.0.0.1:8000`；前端由当前源码 `npm run build` 静态导出（路由仅 `/`、`/_not-found`、`/workspace`）并由本地静态服务器托管 `localhost:3000`（未知路径返回 404 状态与 `404.html`）；未读写真实 `backend/.env`、`backend/data/`。

操作与可见结果：
- 管理令牌：首次打开 `/` 弹出“请输入管理令牌”，保存令牌后刷新，`GET /api/config` 由预期 401 变为 200。
- 首页与模型配置：`/` 显示“千面千变/信息录入”，5 个链接指向 `/workspace`，0 个指向 `/chat`、`/onboarding`、`/resume`、`/warehouse`、`/jd-input`，页面文本无旧路径；打开“模型配置”弹窗显示“服务器未配置”，Base URL 为 `http://127.0.0.1:9100/v1`，默认/教练模型为 `qa-default`/`qa-instructor`，API 密钥输入为空。
- 旧 URL：访问 `/chat`、`/onboarding`、`/resume`、`/warehouse`、`/jd-input` 均返回 HTTP 404 且页面显示 404；控制台 5 条资源 404 为预期。
- 无 Key 分支：点击“信息录入”无整页刷新进入 `/workspace`，“返回首页”链接为 `/` 且点击回到 `/`；不显示“AI 增强”；完成创建项目“QA核心项目”、提交点“负责用户行为数据分析，产出周报并推动转化率提升 8%”、手动选点 1 个、创建无 JD 快照（显示“无 JD / 岗位”）、导出 Markdown 与纯文本（下载 `2026-12-16 #1.md` 88 字节、`2026-12-16 #1.txt` 41 字节，均含该点文本）。
- 有 Key 分支：在模型配置弹窗填入测试 Key 并保存，弹窗关闭后临时 env 写入 Key；点击“信息录入”无整页刷新进入工作区并立即可见“AI 增强”及 JD 匹配选点、缺口追问补点、导入抽取、AI 草稿审阅四个入口。执行 JD 匹配（选择“校招”）显示“匹配结果”、JD 要求、推荐项目与点“QA核心项目”，点击“带入选点”提示“已带入 1 个点”并切到 `tab=select`；执行缺口追问补点（选项目、填要求“具备后端性能优化经验”、获取追问、提交回答）显示追问问题、“已生成建议点（可在 AI 草稿审阅中确认）”及建议点；执行导入抽取显示“抽取预览/点草稿（2）/项目 QA导入项目”，保存提示“已保存 2 条草稿点，可在 AI 草稿审阅中确认。”；打开 AI 草稿审阅可见导入草稿点与建议点；页面 DOM 始终不含测试 Key。
- 清除 Key：首页模型配置弹窗显示“服务器已配置”，点击“清除 API 密钥”并“确认清除”后恢复“服务器未配置”，临时 env 的 `FLUXCV_API_KEY` 为空；再次进入 `/workspace` 时“AI 增强”重新隐藏。

网络请求摘要：
- gate：`GET /api/config` 401 x1（无令牌门禁预期）。
- home：`GET /api/config` 200 x1。
- no-key：`GET /api/config` 200 x2；点库/项目/快照读取 200；`POST /api/points/user_qa_cleanup/projects` 200、`POST /api/points/user_qa_cleanup` 200、`POST /api/resumes/user_qa_cleanup` 201、两次导出 `GET .../export?format=markup|text` 200。
- with-key：`POST /api/config` 200；`POST /api/resume-selection/user_qa_cleanup` 200；`POST /api/gap-fill/user_qa_cleanup/questions` 200、`POST /api/gap-fill/user_qa_cleanup/answer` 200；`POST /api/experience/structure` 200；项目/点写入 200；其余读取与配置探测 200。桩日志记录 6 次 `POST /v1/chat/completions`（均带 Authorization、模型 `qa-instructor`，对应 JD 要求拆解、两层选点、缺口追问、缺口回答、导入抽取）。
- cleanup：`DELETE /api/config/api-key` 200，其余读取 200。
- 各核心阶段（home、no-key、with-key、cleanup）控制台错误 0、警告 0、页面异常 0、失败请求 0；仅 gate 的 2 条 401 控制台报错与 old-urls 的 5 条 404 控制台报错为预期。

受保护路径核对：QA 后停止临时后端、桩与静态服务并删除临时目录；`git status --short -- backend/.env backend/.env.local backend/data frontend/dist` 无输出，`frontend/dist` 已执行 `git restore --source=HEAD --worktree -- frontend/dist && git clean -fd -- frontend/dist` 还原清理。

### 阶段 5 复核

任务 3.1 之后至 `af4613d` 的提交只修改流程文档与 `backend/API.md`，未改变运行时代码、前端构建产物或测试；阶段 5 回归再次通过后端全量 970 passed/1 skipped、`npx tsc --noEmit` 0 错误、`npm run lint` 0 错误 0 警告、`npm run build`（仅 `/`、`/_not-found`、`/workspace`）并还原清理 `frontend/dist`。阶段 5 审查修复只改 `frontend/tsconfig.json`（类型检查范围）、后端测试断言与流程/规则文档，未改变运行时代码或用户可见行为；修复后全量 977 passed/1 skipped、`tsc` 0 错误、lint 0 错误 0 警告、build 路由不变并再次还原清理 `frontend/dist`。因此上述浏览器 QA 结论对当前交付代码（代码恢复点 `75ff94c`）仍然有效，阶段 5 未重复执行浏览器走查。

## 验收条件

对照 `proposal.md` Acceptance Criteria 1–10：

| # | 验收条件摘要 | 验证方式与证据 | 结论 |
|---|---|---|---|
| 1 | 合法管理令牌请求已删除后端接口路径均返回 404 | `backend/tests/test_legacy_cleanup.py:62-68` 的 `test_legacy_endpoint_returns_404` 参数化 20 个请求路径（`/api/chat`、`/api/chat/extract-star`、`/api/jd/analyze`、`/api/match/{experiences,skills,comprehensive}`、`/api/resume/{generate,evaluate}`、`/api/optimization/*`、旧 `/api/gap/{identify,questions,fill}`）断言 404；任务 1.1 已确认该组测试在清理前失败，任务 3.2 运行 `tests/test_legacy_cleanup.py tests/test_llm_purposes.py` → 51 passed（阶段 5 扩充删除模块断言后 58 passed），全量 977 passed/1 skipped | 通过 |
| 2 | 后端不再导入/注册旧路由、旧 `modules/resume_gen` 与仅其使用的模型/缓存；用途表无 5 个旧用途，调用按未知用途拒绝 | `test_route_table_has_no_legacy_paths`（OpenAPI 路径集合与旧路径集合不相交）、`test_legacy_module_is_not_importable`（9 个已删模块抛 `ModuleNotFoundError`，含 `app.modules.resume_gen`、`app.services.cache_service`、旧路由与旧模型模块）、`test_retired_purpose_is_rejected_without_model_call_or_usage`（5 个退役用途 × `structured`/`text`/`text_sync` 抛 `UnknownPurposeError`，不创建客户端且不生成用量记录）、`tests/test_llm_purposes.py`；源码残留检索（排除 `__pycache__`）无旧引用 | 通过 |
| 3 | 保留接口行为不变；后端全量 `pytest -q tests` 通过；新增/改写测试证明删除面与原核心行为 | 任务 3.2 全量 `cd backend && ./venv/Scripts/python -m pytest -q tests` → 970 passed, 1 skipped（阶段 5 修复后复跑 977 passed, 1 skipped）；删除面测试 `test_legacy_cleanup.py` 与用途表测试 `test_llm_purposes.py` 51 passed（阶段 5 后 58 passed）；配置、档案/经历、点库、标签、结构、选点、缺口追问、快照、导出与工作区 AI 的既有测试均随全量通过 | 通过 |
| 4 | 前端无旧页面目录、静态构建不生成旧路由、现有页面无旧链接或死链 | 检查 `frontend/src/app/{chat,onboarding,resume,warehouse}` 与旧组件/类型文件均不存在；`grep -rnE "(/chat\|/onboarding\|/resume\|/warehouse\|/jd-input)([\"'/?)#]\|$)" frontend/src` 无结果；`npm run build` 路由表仅 `/`、`/_not-found`、`/workspace` | 通过 |
| 5 | 首页 `/` 与模型配置弹窗可用、链接指向 `/workspace` 且可进入、工作区返回首页回 `/`、旧页面 URL 显示 404 | 任务 3.1 浏览器 QA：首页加载并打开“模型配置”弹窗显示“服务器未配置”与桩 Base URL/模型；首页 5 个链接指向 `/workspace`、0 个旧链接；点击进入工作区，工作区“返回首页”`href="/"` 且点击回到 `/`；`/chat`、`/onboarding`、`/resume`、`/warehouse`、`/jd-input` 均返回 HTTP 404 且页面显示 404 | 通过 |
| 6 | `apiClient` 旧调用、旧类型/组件/死链已删除；`tsc` 与 `lint` 通过且无新增警告 | 前端源码检索无旧 `apiClient` 方法（`extractStar`、`analyzeJd`、`match*`、`generateResume`、`evaluateResume`、旧 gap 方法、优化/导出/档案/经历旧方法、`requestBlob`）；旧组件与 `types/api.ts`、`types/models.ts` 不存在；`cd frontend && npx tsc --noEmit` 退出码 0；`npm run lint` 输出 `No ESLint warnings or errors` | 通过 |
| 7 | 后端全量测试通过；前端 `tsc`/`lint`/`build` 通过；构建后 `frontend/dist` 还原清理且受保护路径无改动 | 任务 3.2 后端 970 passed/1 skipped（阶段 5 修复后复跑 977 passed/1 skipped）；`npx tsc --noEmit` 退出码 0；`npm run lint` 0 错误 0 警告；`npm run build` 成功（3 个静态路由）后执行 `git restore --source=HEAD --worktree -- frontend/dist && git clean -fd -- frontend/dist`；`git status --short -- backend/.env backend/.env.local backend/data frontend/dist` 无输出 | 通过 |
| 8 | 临时 `FLUXCV_ENV_FILE`/临时 `DATA_DIR` 副本/本地桩下浏览器 QA：首页与模型配置可用、无 Key 核心流程可用、配置 Key 后 AI 与既有流程不受影响、旧 URL 404、无控制台报错与失败请求 | 任务 3.1 浏览器 QA 57 项检查全部通过（`CHECKS_OK True`）：无 Key 录入/选点/无 JD 快照/Markdown 与 txt 导出；配置 Key 后免刷新显示“AI 增强”并完成 JD 匹配选点与带入、缺口追问补点、导入抽取、AI 草稿审阅；home/no-key/with-key/cleanup 阶段 0 console error、0 warning、0 pageerror、0 API 失败（gate 401 与 old-urls 404 为预期）；详见“QA”节 | 通过 |
| 9 | `backend/API.md` 不再描述旧接口；正式规格同步后 `llm-management` 不承诺旧接口并列出保留用途；新增清理能力规格记录旧入口移除 | `grep -nE "/api/(chat\|jd/analyze\|match/\|resume/(generate\|evaluate\|export))\|/api/optimization\|/api/gap/(identify\|questions\|fill)\|jd_analysis\|gap_star\|semantic_match\|resume_tailor\|optimization" backend/API.md` 无结果，章节重编号 1–9、用途表仅 5 个保留用途（任务 1.3）；需求目录已含 `specs/legacy-cleanup/spec.md` 与 `specs/llm-management/spec.md`；阶段 6 已同步正式规格 `.viberigor/specs/legacy-cleanup/spec.md`（新建）与 `.viberigor/specs/llm-management/spec.md`（修改 3 条需求） | 通过 |
| 10 | 不提交 `.env`、真实密钥、`backend/data/` 或 `frontend/dist` 变更；不暂存无关既有改动 | `git diff --name-status de98522..HEAD` 无 `.env`、`backend/data/`、`frontend/dist` 文件；`git status --short -- backend/.env backend/.env.local backend/data frontend/dist` 无输出；真实 `backend/.env`、`backend/.env.local` 不存在；`.claude/`、`.trae/` 既有删除、`skills-lock.json` 既有改动与未跟踪 `.qoder/` 未暂存、未处理；各任务仅提交对应文件 | 通过 |

## 阶段 4 收尾

- 完成情况：`tasks.md` 7 个任务（1.1–1.3、2.1–2.2、3.1–3.2）全部完成并勾选，每个任务在“任务验证”有通过记录。
- 阶段 4 代码恢复点：`75ff94c`（任务 2.2 提交，包含全部代码、测试与 `backend/API.md` 变更；任务 3.1 提交 `ad3df2b` 与任务 3.2 仅更新流程文档，不改变代码）。回退时按 `design.md` 的 Rollback 对阶段 4 提交执行 `git revert` 即可，不涉及数据恢复。
- 验证结果：后端全量 `pytest -q tests` → 970 passed, 1 skipped；删除面与用途表测试 51 passed；前端 `npx tsc --noEmit` 退出码 0、`npm run lint` 0 错误 0 警告、`npm run build` 成功（仅 `/`、`/_not-found`、`/workspace`）并已还原清理 `frontend/dist`；临时环境浏览器 QA 57 项全部通过；受保护路径无改动，真实密钥与演示数据未触碰，无关既有工作区改动未暂存。
- 本阶段未执行正式规格同步、规格一致性检查、独立代码审查与阶段 5 QA，等待用户确认后进入阶段 5。

## 未覆盖的范围

- W1（前端 5 个场景无仓库内自动化断言）：按 `design.md` D8 不新增前端测试框架，改由任务 3.1 临时环境浏览器 QA（57 项）覆盖；用户已在阶段 5 门禁确认接受该取舍。
- S4/S5/S6 已记为范围外问题 I-017、I-018、I-019，不在本变更修复：`backend/API.md` 技术栈/数据模型过时、`README.md` 与 `项目说明文档.md` 仍列旧页面接口、首页保留文案与当前能力不符（D4 有意保留文案）。
- R8：`.viberigor/artifacts/project/context/baseline.md` 仍记已删除页面的警告与 933 passed，按流程在阶段 7 交付后刷新测试基线时更新。
- `frontend/tsconfig.json` 排除了已入库的过期生成类型 `dist/types/app/onboarding`（对应已删除路由）；`frontend/dist` 不在本变更提交范围，待部署方式确认后另行清理。
- 未运行类别与原因：CI（项目无 `.github/workflows`）、Git hook（本克隆 `core.hooksPath` 未设置，已运行等效提交信息检查）；前端无单元/组件测试框架（D8）。
- `point_tagging` 用途保留但当前无调用方：按提案与规格保留，不视为缺陷。
- 阶段 5 未重复浏览器走查：审查修复只改类型检查范围、测试断言与流程/规则文档，未改变运行时代码，任务 3.1 QA 证据继续有效。

## 交付

### 变更说明

- 后端：删除被核心工作区取代的旧接口 `/api/chat`、`/api/chat/extract-star`、`/api/jd/analyze`、`/api/match/*`、`/api/resume/generate|evaluate`、`/api/optimization/*` 与旧 `/api/gap/*`，请求这些路径现在返回 404；删除旧路由、模块、模型、缓存与 5 个退役 LLM 用途（`jd_analysis`、`gap_star`、`semantic_match`、`resume_tailor`、`optimization`）。`/api/profile`、`/api/experience`、`/api/profiles` 及全部核心工作区、AI 增强接口保留。
- 前端：删除旧页面 `/chat`、`/onboarding`、`/resume`、`/warehouse`、仅旧页面使用的组件与 `apiClient` 方法，移除死链 `/jd-input`；首页 `/` 保留并提供模型配置入口，原旧流程链接改为指向 `/workspace`。
- 对使用的影响：核心工作区、模型配置、点库、选点、缺口追问、快照与导出流程不变；浏览器书签或外部调用指向旧页面/旧接口时会得到 404。
- 升级注意：无数据格式、配置或密钥迁移，已有 `.env` 中的 `FLUXCV_API_KEY` 继续有效；部署环境若有客户端仍调用旧接口，需要改用核心工作区对应接口。

### 正式规格同步

- `.viberigor/specs/legacy-cleanup/spec.md`：新建，含 4 条需求（旧后端接口与旧模块已移除、LLM 用途表移除旧用途、前端旧页面与旧入口移除、前端旧调用与死代码移除）。
- `.viberigor/specs/llm-management/spec.md`：修改 3 条需求——`统一调用入口`（同步路径场景改用保留用途）、`用途配置`（用途清单收窄为 5 个并声明退役用途、新增“已退役用途按未知用途拒绝”场景）、`现有行为不变`（承诺范围限定为保留业务接口）。其余需求与场景未改动。
- 同步后自检：无变更标题、每条需求有 SHALL/MUST 与 WHEN/THEN 场景、无重复需求、无空 Requirements。

### 交付状态

- 提交：正式规格更新与本节变更说明提交 `177237c`；问题清单状态回写提交 `b7c1a24`。
- 推送与 PR：已推送分支 `refactor/legacy-cleanup` 并开 PR #22（Jin-sjh 创建，base `main`）。
- 合并与发布：PR #22 已合并（merge commit `49c88eb`，合并人 Jin-sjh），本地 `main` 已同步；无生产发布。
- 范围外问题：I-017、I-018、I-019 已经用户同意提交为 GitHub Issues #23、#24、#25，`issues.md` 状态已回写。
- 归档：需求目录已移至 `.viberigor/changes/archive/2026-12-16-legacy-cleanup/`；正式规格 `legacy-cleanup`、`llm-management` 均为已一致。
- 测试基线：已按本次结果刷新（977 passed/1 skipped、构建 3 个路由、Lint 0 警告）。
