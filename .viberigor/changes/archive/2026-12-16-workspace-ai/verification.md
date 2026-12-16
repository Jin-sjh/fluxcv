# 验证记录：工作区 AI 增强（workspace-ai）

任务起点提交：5866629

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | 先 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_experience_structure.py`（实现前：收集报错，`ExperienceStructureException` 不存在；首次实现后 16 通过 1 失败，修正测试空白输入后重跑）；再跑全量 `cd backend && ./venv/Scripts/python -m pytest -q tests` | 新增文件 `17 passed`；全量 `915 passed, 1 skipped`（跳过为既有 Windows 不适用 POSIX 权限用例） | 实现 `ExperienceStructureRequest`（extra forbid、strip 非空 ≤10000）、响应模型与宽松 `LLMExperienceDraft`（`points: null` 归一 `[]`）、`ExperienceStructureException` 与 `clean_experience_draft`（项目/点逐项清洗、10 条上限、`line_key` 去重、tags/metric 限制、无效项目或无有效点按 `invalid_output`）；`structure_experience` 经 `llm_gateway.structured("experience_structuring", ...)` 调用。为保持全量测试通过，同步更新 `tests/test_llm_call_sites.py::test_experience_structuring_uses_its_purpose` 为新响应契约（原用例仍断言旧 STAR 返回）；路由修复与错误映射留待 1.2 |
| 1.2 | 先跑 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_experience_structure.py tests/test_llm_call_sites.py`（实现前 11 failed：`/structure` 被动态 `POST /{user_id}` 抢占，返回旧 `success/experience_id`）；修改路由后目标文件 `35 passed`；再跑全量 `cd backend && ./venv/Scripts/python -m pytest -q tests` | 目标文件 `35 passed`；全量 `928 passed, 1 skipped` | `POST /api/experience/structure` 移到动态路由之前，接收 `ExperienceStructureRequest`、返回 `ExperienceStructureResponse`，移除宽 `try/except` 500（由 `FluxCVException` handler 按 503/502 返回）；路由测试覆盖成功响应不写入 `user_id="structure"`、空/空白/超长/多余字段/畸形 JSON 422 且不调 LLM、无令牌 401、无 Key 503、坏 JSON/清洗后无点 502 invalid_output、上游错误 502 upstream_error 且响应不泄露密钥与上游文本、超时 502 timeout；调用点测试已在前一任务更新并随本任务验证通过 |
| 1.3 | 人工核对 `backend/API.md` 新增的 `POST /api/experience/structure` 小节与 `experience_structure.py`、`experience_service.py`、路由实现及 1.2 路由测试断言 | 文档字段、校验限制、错误码与 reason、令牌/Key 前置条件、不写点库与 usage purpose 均与实现一致 | No test needed（仅文档更新）；未改动其他接口文档 |
| 1.4 | `cd backend && ./venv/Scripts/python -m pytest -q tests/test_workspace_ai_flow.py`；再跑全量 `cd backend && ./venv/Scripts/python -m pytest -q tests` | 新增流程测试 `5 passed`；全量 `933 passed, 1 skipped` | 新增 `tests/test_workspace_ai_flow.py` 锁定既有 AI 流程依赖行为：人工 `draft` 创建与编辑（`source=human`、清空 `metric`、无变化 PATCH 不升版本）、confirm 后 `confirmed` 并出现在默认/confirmed 列表、`actor=ai` 强制 `suggested/ai`、人工编辑变 `ai_edited_by_human` 再确认、归档点更新 409 `POINT_PROTECTED` 与确认 409 `INVALID_STATUS_TRANSITION`、版本不匹配 409 `VERSION_CONFLICT` 且状态/版本不变、归档点陈旧版本先报 `VERSION_CONFLICT`。本任务只补既有行为测试、不改实现，测试按预期直接通过（非行为变更任务） |
| 1.5 | `cd backend && ./venv/Scripts/python -m pytest -q tests`；`git status --short -- backend/.env backend/.env.local backend/data frontend/dist`；核对状态与任务清单 | 全量 `933 passed, 1 skipped`；相关路径无改动输出；CP1 全部任务已勾选 | CP1 集成检查通过；跳过用例为既有 Windows 不适用 POSIX 权限用例；工作区仅保留与本任务无关的既有未提交改动，本段未暂存或提交它们 |
| 2.1 | `cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint` | tsc 退出码 0、0 错误；lint 退出码 0、0 错误、2 个既有警告 | 前端无自动化测试框架，按任务 Verify 以类型检查与 lint 验证；2 个警告为 `chat/page.tsx`、`onboarding/page.tsx` 的既有 `react-hooks/exhaustive-deps`，未新增警告/错误。新增 AI 请求/响应类型（`jd_text` 允许 `null | undefined`）、`updatePoint`/`changePointStatus`/`selectPointsByJd`/`askGapQuestions`/`submitGapAnswer`，保留旧 `/api/gap/*` 方法；`ADMIN_TOKEN_CHANGED_EVENT` 在保存与清除令牌后派发 |
| 2.2 | `cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint` | tsc 退出码 0、0 错误；lint 退出码 0、0 错误、2 个既有警告 | 新增 `import-panel.tsx`：原文校验与抽取、可编辑项目/点预览、增删点与放弃、保存前校验、先建项目再逐条建 `status=draft` 点（无 `actor`）、每步写入后刷新点库；部分失败锁定已保存行、重试先 `listPoints` 按 `project_id` + `line_key` 对账补存，部分保存后放弃提示已保存点保留。另因 2.3/2.4 需复用同一固定 AI 错误映射（503/502 按 reason、422 固定中文），新增 `ai-errors.ts`（任务 Files 外同一行为的必要共享文件） |
| 2.3 | `cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint` | tsc 退出码 0、0 错误；lint 退出码 0、0 错误、2 个既有警告 | 新增 `jd-match-panel.tsx`：JD 非空 ≤10000 与场景选择（不指定不发送 `scenario`）、只读展示要求/分组项目推荐点/未覆盖要求/提示码中文映射与警告、“带入选点”调用父级回调并按结果提示带入/排除或全部不可带入、未覆盖要求回调预填缺口追问。首次 lint 因变量名 `module` 触发 `@next/next/no-assign-module-variable` 1 错误，改名后重跑 0 错误 |
| 2.4 | `cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint` | tsc 退出码 0、0 错误；lint 退出码 0、0 错误、2 个既有警告 | 新增 `gap-fill-panel.tsx`：项目/需求/可选 JD 本地校验（空 JD 省略 `jd_text`）、获取追问、回答校验与提交、多轮 `history` 仅保留最近 6 轮且首轮问题拼接截前 500 字、成功才追加历史；`need_more` 展示 `follow_up` 与 warnings 不刷新，`proposed` 展示 suggested 点与 warnings 并刷新点库且禁止重复提交；失败保留问题/历史/回答；支持父级预填（`GapPrefill`）与换项目/重新获取/开始新追问重置 |
| 2.5 | `cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint` | tsc 退出码 0、0 错误；lint 退出码 0、0 错误、2 个既有警告 | 新增 `draft-review-panel.tsx`：从父级 points 过滤 draft/suggested 按项目分组、行内编辑 line/tags/metric 本地校验与逗号解析去重；保存只 PATCH 变化字段（清空 metric 显式 null）带 `expected_version`，无变化不发 PATCH；确认存在未保存修改时先保存再用新 version 确认，保存成功确认失败提示“修改已保存，但确认失败”并刷新；409/404 等错误在 `role="alert"` 展示可读中文并刷新点库，确认成功移除行并刷新点库 |
| 2.6 | `cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint`；`cd frontend && npm run build` 后 `git restore --source=HEAD --worktree -- frontend/dist && git clean -fd -- frontend/dist`；`git status --short -- frontend/dist` | tsc 退出码 0、0 错误；lint 退出码 0、0 错误、2 个既有警告；build 退出码 0（10 个静态页生成，`/workspace` 19.7 kB / 158 kB）；dist 状态为空 | 新增 `ai-panel.tsx` 并改 `page.tsx`：保留四 tab 与 `?tab=`，header 下新增默认折叠 AI 区域（展开四个子区入口）；探测前 `getAdminToken()` 无令牌不请求 `/api/config` 并隐藏；有令牌按 `success === true && config?.has_api_key === true` 显示，失败静默隐藏；监听 `ADMIN_TOKEN_CHANGED_EVENT` 保存后重探测、清除后隐藏且不探测；父级带入回调重拉 `listPoints` 更新 points 并仅合并仍可选（confirmed/locked）点、无可用不改选择/不切 tab、有可用切手动选点；未覆盖要求预填缺口追问并切子区；统一 `onRefreshLibrary`。首次 lint 报 `onSelectTab` 未使用，经 AiPanel 带入包装使用后重跑通过 |
| 2.7 | `cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint`；`cd backend && ./venv/Scripts/python -m pytest -q tests`；`git status --short -- frontend/dist backend/.env backend/.env.local backend/data` | tsc 退出码 0、0 错误；lint 退出码 0、0 错误、2 个既有警告（均为 `react-hooks/exhaustive-deps`，非本变更文件）；后端全量 `933 passed, 1 skipped`（跳过为既有 Windows 不适用 POSIX 权限用例）；清理 lint 生成的 `frontend/dist/cache/eslint` 后 dist 状态为空，env 与 data 无改动 | CP2 集成检查通过；build 已在 2.6 同代码提交上通过（`/workspace` 19.7 kB / 158 kB），构建后已还原清理 dist；与旧基线（`baseline.md` 中历史前端错误/警告已由后续变更清零）相比无新增错误/警告；CP2 代码恢复点 `a727990`；未触碰无关工作区改动 |
| 3.1 | 临时 `FLUXCV_ENV_FILE` + 临时 `DATA_DIR` 启动真实 uvicorn，OpenAI 兼容桩（端口 9100）与 `frontend/dist` 静态服务（端口 3000）；在 in-app 浏览器按验收 1–7 逐项走查；`git status --short -- frontend/dist backend/.env backend/.env.local backend/data`；临时 demo 文件 sha256 对比 | 验收 1–7 全部场景通过；`git status` 受保护路径无输出；`backend/.env` 不存在（仅 `.env.example`）；6 个临时 demo JSON 哈希与基线一致；QA 后停服、关闭 scratch 标签并还原清理 `frontend/dist` | 临时 env 含测试 Key 与桩配置，标记 `QA-STRUCT-*/QA-SEL-*/QA-GAP-*` 驱动正常、坏输出、500、超时、部分失败、放弃、冲突等分支；证据与受保护路径核对见下节“CP3 浏览器 QA 证据”；未改动真实 `backend/.env`、`backend/data/`、`frontend/dist` |
| 3.2 | `cd backend && ./venv/Scripts/python -m pytest -q tests`；`cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint`；`cd frontend && npm run build` 后 `git restore --source=HEAD --worktree -- frontend/dist && git clean -fd -- frontend/dist`；`git status --short -- frontend/dist backend/.env backend/.env.local backend/data`；核对 `backend/API.md` 与验收 1–10 | 后端 `933 passed, 1 skipped`；tsc 退出码 0、0 错误；lint 退出码 0、0 错误、2 个既有警告（`chat/page.tsx:100`、`onboarding/page.tsx:229`）；build 退出码 0（10 个静态页，`/workspace` 19.7 kB / 158 kB）；dist 还原清理后状态为空；受保护路径无改动；`backend/API.md:319` 已含 `POST /api/experience/structure` 更新；验收 1–10 全部通过 | 跳过用例为既有 Windows 不适用 POSIX 权限用例；CP3 代码恢复点 `a727990`（3.1/3.2 仅流程文档提交，代码与 CP2 相同）；未暂存/提交无关工作区改动 |

## CP3 浏览器 QA 证据

- **运行与隔离**：后端以 `FLUXCV_ENV_FILE=.../env-key.env`、`DATA_DIR=.../data`（从 `backend/data` 复制的临时目录）启动，端口 8000；桩日志记录所有上游请求，测试 Key 为 `sk-qa-secret-DO-NOT-LEAK-12345`、上游原文含 `UPSTREAM-RAW-TEXT-QA-ONLY`；`env-nokey.env` 用于无 Key 分支；静态服务托管临时 build 后的 `frontend/dist`。
- **验收 1 无 Key 工作区可用**：无 Key 时 `GET /api/config` `has_api_key=false`，工作区无 AI 入口/无 AI 报错，录入、手动选点、无 JD 快照、Markdown/纯文本导出均成功（全 2xx，无 alert）；无令牌分支不请求 `/api/config`；配置探测失败静默隐藏 AI 区域且核心入口完整。
- **验收 2 有 Key 与令牌生命周期**：保存管理令牌后无需刷新出现 AI 区域，展开可见 JD 匹配、缺口追问、导入抽取、AI 草稿审阅四入口；清除令牌后隐藏且无额外配置探测/报错。
- **验收 3 JD 匹配与带入**：提交 JD+场景与不指定场景时请求体符合预期（不指定不含 `scenario`），展示 `jd_requirements`、按 `modules` 分组项目/推荐点及 `reason`/`matched_requirements`、`uncovered_requirements`、`hints` 与 `warnings`；匹配仅查询点库，无写点/快照请求，点库与快照列表不变。带入选点仅 `GET /api/points/user_qa_main`，合并仍可选点并切到 `?tab=select`，提示“已带入 1 个点到手动选点，已排除 1 个不可选或不存在的推荐点。”；外部归档全部推荐点后带入选点提示“推荐点当前都不可选或已不存在，当前选择未改变。”、URL 不切 tab、原选择保留且无 alert。未覆盖要求点“用此要求补点”预填需求与 JD 并切到缺口追问子区。
- **验收 4 缺口追问**：空 JD 请求体仅含 `requirement`、`project_id` 与 `history`（无 `jd_text` 空串）；本地校验空回答/超 200 字需求/超 2000 字回答均拦截且无请求。`need_more` 展示 `follow_up` 与 warnings、不写点库，点库文件哈希不变；多轮回答请求携带的 `history` 长度依次为 2,3,4,5,6（最多最近 6 轮，首轮 `question` 为多条追问拼接），页面提示“已提交 6 轮回答（最多携带最近 6 轮）。”；`proposed` 展示新 `suggested` 点与 `UNGROUNDED_NUMBER` 警告（未落地数字点被丢弃），刷新项目/点库且哈希由 `d8df…` 变为 `aadd…`；失败（502 `upstream_error` 等）固定中文提示并保留问题、历史与回答。
- **验收 5 导入抽取**：本地空/超 10000 字原文拦截无请求；坏输出 502 `invalid_output` 提示“AI 返回内容格式无效，请调整输入后重试”，上游 500/超时分别提示“AI 服务调用失败，请稍后重试”/“AI 服务响应超时，请稍后重试”；预览可编辑项目六字段与多条点，支持增删点、类型选择及放弃；校验空项目名/空行/超长行/超长 metric/无点均拦截；正常保存 POST 项目 1 次并逐条 POST 3 个 `status=draft` 点（不传 `actor`），成功清空预览并提示可在 AI 草稿审阅确认；模拟点 2 保存 500 后提示部分保存，点击重试先对账只补点 2、不重复项目/已保存点；部分保存后放弃提示已保存项目与草稿点保留且不删除。
- **验收 6 导入写入范围**：取消/放弃预览无写请求，点库哈希与全部恢复点哈希不变；正常保存仅新增 1 项目与 3 条 draft 点；旧 `resumes/` 档案与演示数据未变。
- **验收 7 草稿审阅与保护**：审阅仅列出 draft/suggested 点（不包含 confirmed/archived），页面重载后与点库一致；无修改确认只发 `POST .../status {"action":"confirm","actor":"human","expected_version":1}`，不发 PATCH；编辑 line/tags 并清空 metric 后确认先 PATCH 变化字段（`metric:null`）再以新 version 确认，AI 点 `source=ai_edited_by_human`、`status=confirmed` 且出现在手动选点可选列表；保存成功但确认失败显示“修改已保存，但确认失败：…”，行刷新为最新版本可重试；外部修改版本后保存触发 409 `VERSION_CONFLICT`，外部归档后确认触发 409 并刷新移除行；模拟 409 `POINT_PROTECTED`/`INVALID_STATUS_TRANSITION`/404 显示对应中文固定提示并刷新点库；直接 PATCH 已归档点返回 409 `POINT_PROTECTED`。
- **错误与不泄露、清理**：503 未配置 Key 提示“服务端尚未配置模型密钥（FLUXCV_API_KEY），请配置后重试”；所有错误 DOM、网络响应与页面消息均未出现测试 Key、`UPSTREAM-RAW-TEXT-QA-ONLY` 或 `[object Object]`。QA 结束清除临时 Key 后重载工作区无 AI 区域且核心接口全 200、无 alert。停服并关闭 scratch 浏览器标签，还原并清理 `frontend/dist`，最终 `git status --short -- frontend/dist backend/.env backend/.env.local backend/data` 为空；临时 `data/` 中 6 个演示 JSON 哈希与基线一致（`chat_sessions.json 68e100cf…`、`user_demo_001 b6e7c79d…`、`002 3f798f5f…`、`003 050bf988…`、`user_foauujth fd7e5e1b…`、`user_fullstack_001 c95bb7a9…`），最终点库文件 hash `dafb9561…`。

## 验收条件映射（proposal.md 1–10）

| # | 验收条件摘要 | 验证方式与证据 | 结论 |
|---|---|---|---|
| 1 | 无 Key 工作区无 AI 入口/报错，四核心入口可用 | 浏览器 QA 无 Key/无令牌/探测失败分支；录入、手动选点、无 JD 快照、Markdown/纯文本导出全 2xx；无 Key 重载 `hasAiPanel:false`、无 alert | 通过 |
| 2 | 有 Key 显示 JD 匹配/缺口追问/导入抽取/AI 草稿审阅四入口 | 浏览器 QA 保存管理令牌后无需刷新出现 AI 区域并可展开四个子区；清除令牌后隐藏且不额外探测 | 通过 |
| 3 | JD 匹配展示要求/项目点理由/未覆盖/提示警告，可带入候选点，不写点库不建快照 | 浏览器 QA 匹配请求与分区展示、不指定场景不含 `scenario`、仅读点库；带入仅合并可选点并切 `?tab=select`、排除归档提示、全不可带保留选择、未覆盖要求预填缺口追问 | 通过 |
| 4 | 缺口追问 need_more 不产点、proposed 产 suggested 并刷新、多轮 history | 浏览器 QA 空 JD 无 `jd_text`、need_more 展示 follow_up/warnings 且点库 hash 不变、history 长度 2..6 上限、未落地数字丢弃、proposed 生成 suggested 并刷新、失败保留历史与回答、本地校验拦截 | 通过 |
| 5 | 导入预览编辑多条草稿；`POST /api/experience/structure` JSON `{raw_input}`；空输入拒绝；失败固定提示不泄露 | 浏览器 QA 抽取请求体为 JSON `{raw_input}`、空/超长本地拦截、预览增删改与放弃、坏输出/500/超时/503 固定中文提示且无密钥/上游原文/`[object Object]`；后端 `tests/test_experience_structure.py` 随全量 933 passed；`backend/API.md:319` 已更新 | 通过 |
| 6 | 保存后新项目+draft 点；取消/未保存不新增；旧档案不变 | 浏览器 QA 正常保存创建 1 项目 + 3 条 `status=draft` 点（无 `actor`）、成功后提示草稿审阅；放弃/校验失败无写请求且点库 hash 不变；部分失败重试对账不重复、放弃保留已保存内容；旧档案/演示 JSON 哈希不变 | 通过 |
| 7 | draft/suggested 可编辑确认，确认后 confirmed 且手动选点可选；归档/保护点按既有规则拒绝并显示错误 | 浏览器 QA 无修改确认不发 PATCH、编辑后 PATCH 变化字段（metric 显式 null）再以新 version 确认、AI 点来源 `ai_edited_by_human`、确认后可手动选点；保存成功确认失败部分成功提示；409 `VERSION_CONFLICT`/`POINT_PROTECTED`/`INVALID_STATUS_TRANSITION`/404 中文提示并刷新；后端 `tests/test_workspace_ai_flow.py` 随全量 933 passed | 通过 |
| 8 | 后端新增测试覆盖并全量 pytest 通过 | 任务 1.1–1.4 新增/更新 `tests/test_experience_structure.py`、`tests/test_llm_call_sites.py`、`tests/test_workspace_ai_flow.py`；3.2 全量 `933 passed, 1 skipped` | 通过 |
| 9 | 前端 tsc/lint/build 通过，build 后清理 dist；`backend/API.md` 更新 | 3.2 `npx tsc --noEmit` 0 错误；`npm run lint` 0 错误 2 个既有警告；`npm run build` 10 个静态页后还原清理 `frontend/dist` 状态为空；`backend/API.md:319` 抽取接口小节已更新 | 通过 |
| 10 | 不提交 `.env`/真实密钥/`backend/data`/`frontend/dist` 改动 | 真实 `backend/.env` 不存在（仅 `.env.example`）；`git status --short -- frontend/dist backend/.env backend/.env.local backend/data` 为空；临时 QA 文件均在仓库外；提交仅含流程/代码/测试/文档相关文件 | 通过 |

## 检查点

- **CP1（后端抽取接口与点库流程）**：代码恢复点 `26dbe9b`（任务 1.4 提交；包含 1.1–1.4 全部后端代码与测试，本检查点文档提交不改变代码）。全量后端 `933 passed, 1 skipped`；`backend/.env`、`backend/.env.local`、`backend/data/`、`frontend/dist` 无改动。等待用户确认后进入 CP2 前端任务 2.1。
- **CP2（前端 AI 增强接入与构建）**：代码恢复点 `a727990`（任务 2.6 提交；包含 2.1–2.6 全部前端代码与测试相关记录，本检查点文档提交不改变代码）。`npx tsc --noEmit` 0 错误；`npm run lint` 0 错误、2 个既有警告（`chat/page.tsx:100`、`onboarding/page.tsx:229`）；`npm run build` 成功（10 个静态页，`/workspace` 19.7 kB / 158 kB），构建产物已还原清理（dist 状态为空）；全量后端 `933 passed, 1 skipped`；`backend/.env`、`backend/.env.local`、`backend/data/`、`frontend/dist` 无改动。等待用户确认后进入 CP3 浏览器 QA。
- **CP3（浏览器 QA、验收映射与收尾）**：代码恢复点 `a727990`（3.1/3.2 仅更新流程文档，代码与 CP2 相同；任务 3.1 提交 `fea8cfd`，任务 3.2 文档提交见执行记录）。浏览器 QA 覆盖验收 1–7 全部场景；后端全量 `933 passed, 1 skipped`；前端 `npx tsc --noEmit` 0 错误、`npm run lint` 0 错误 2 个既有警告、`npm run build` 成功（10 个静态页，`/workspace` 19.7 kB / 158 kB）并已还原清理 `frontend/dist`；验收 1–10 全部通过；真实 `backend/.env`、`backend/.env.local`、`backend/data/`、`frontend/dist` 无改动。等待用户确认后进入阶段 5。

## 规格一致性

检查时间：2026-12-16　轮次：第 1 轮
改动范围：`5866629..1b30fee`，共 23 个文件（+2956/-64）
检查方式：按 `vr-spec-verify` 逐条对照（只读阅读与搜索，未运行测试）

### 对照汇总

| 承诺来源 | 行数 | 符合 | 有问题 | 不适用 | 未核实 |
|---|---|---|---|---|---|
| 任务 | 14 | 14 | 0 | 0 | 0 |
| 需求（新增、修改） | 9 | 9 | 0 | 0 | 0 |
| 需求（删除） | 0 | 0 | 0 | 不适用：本变更无删除类需求 | 0 |
| 需求（改名） | 0 | 0 | 0 | 不适用：本变更无改名类需求 | 0 |
| 场景 | 37 | 7 | 30 | 0 | 0 |
| 设计决定 | 8 | 8 | 0 | 0 | 0 |
| 规格外行为 | — | — | 0 | — | — |

逐类说明：
- 任务：`tasks.md` 14/14 已勾选，1.1–3.2 在“任务验证”均有通过记录；`Files` 外的 `ai-errors.ts` 已在任务 2.2 备注说明为同行为共享文件。
- 需求：新增 `workspace-ai` 7 条需求与修改 `core-workspace`、`llm-management` 2 条需求均有对应实现：抽取模型/清洗/异常与路由在 `backend/app/models/experience_structure.py`、`backend/app/modules/data_entry/experience_service.py`、`backend/app/routes/data_entry/experience.py`、`backend/app/exceptions.py`；入口探测、四子区、令牌事件在 `frontend/src/app/workspace/page.tsx`、`ai-panel.tsx`、`admin-token.ts`、`admin-token-gate.tsx`；导入/JD/缺口/草稿审阅在对应 `*-panel.tsx`、`ai-errors.ts` 与 `api-client.ts`/`types/index.ts`；`llm-management` 的接口例外与 `backend/API.md:319-359` 同步，旧 `/api/gap/*` 前端方法与既有后端接口未删除或改行为。
- 场景：37 个场景（`workspace-ai` 32、`core-workspace` 2、`llm-management` 3）均能在代码中找到对应条件分支。后端 8 个场景（抽取接口 5、`llm-management` 3）有自动化测试；其中“抽取接口错误分类与不泄露”的日志断言只查密钥未查上游原文，见 W1。29 个前端/界面场景（入口显示与令牌生命周期、导入预览保存、JD 匹配带入、缺口多轮追问、草稿审阅与错误映射及 `core-workspace` 2 场景）无仓库内自动化断言，由 CP3 临时环境浏览器 QA 覆盖，见 W2。
- 设计决定：D1–D8 逐项核对均采用 `design.md` 写明的做法，未采用放弃选项（不新增前端测试框架、不新增批量保存接口、不复用旧 `call_llm`、不保留 `{success,structured}` 包装等）；D2 的日志脱敏口径与既有网关行为冲突见 W1。
- 规格外行为：反向核对未发现需要回写规格的规格外对外行为；新增前端类型、API 方法、窗口事件均服务于规格场景，`backend/API.md` 已更新抽取接口契约。

### CRITICAL

无

### WARNING

- **W1（归因：待用户裁决，规格/设计与既有网关日志口径冲突）** `backend/app/services/llm_gateway.py:114-116` 的 `_log_failure` 会把异常文本经 `llm_redact.redact` 后写入日志；当上游错误含非密钥原文时该原文进入日志（如 `test_experience_structure.py:310-328` 的 `marker`），测试仅断言 `key not in caplog.text`。这与 `specs/workspace-ai/spec.md:52` 场景“日志不包含密钥或上游原文”、`design.md:70,171` 及 `tasks.md:27` 的 `caplog` 断言不一致；而正式规格 `.viberigor/specs/llm-management/spec.md:93` 写的是“原始上游文字 MUST NOT 放进异常的 details，只写日志”，网关现有行为遵循后者。修法二选一：A）保持现有网关行为，后续由用户确认把 `workspace-ai` 规格/设计/风险措辞改为“响应与错误详情不含上游原文，日志经脱敏仅不含密钥”（推荐，改动仅措辞、不影响其他 LLM 调用）；B）改网关所有用途只记录分类/异常类型不记录上游文本，并同步修改 `llm-management` 正式规格与既有断言。本阶段未改代码或规格，等待用户确认口径。
- **W2（归因：实现/设计 D8 已知取舍）** `frontend/src/app/workspace/*-panel.tsx`、`page.tsx`、`ai-errors.ts` 及 `core-workspace` 的 29 个界面场景没有仓库内自动化断言，仅有 CP3 浏览器 QA 证据。`design.md:122-130`（D8）已明确项目无前端自动化测试框架并将前端场景交给 CP3 浏览器走查；如新增前端测试框架超出本变更范围。处理：记为未解决 WARNING，由用户在阶段 5 门禁确认接受“浏览器 QA 证据 + 无自动化断言”的取舍。

### SUGGESTION

无（审查意见中的 `backend/API.md:350` `metric` 文案笔误已在本阶段修正为“为空或超过 100 字时为 `null`”，见“审查”表 S3）。

### 未核实

无

### 结论

没有 CRITICAL；2 个 WARNING（W1 日志/规格口径冲突待用户裁决、W2 前端场景无自动化断言按 D8 取舍待用户确认）；无未核实项。本检查未运行测试，验收证据见本文件后续各节。

## 回归验证

失败项逐个对照测试基线，标明是新增还是历史遗留。

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|
| 静态检查 | `cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint`；`git diff --check 5866629..1b30fee` | tsc 退出码 0、0 错误；lint 退出码 0、0 错误、2 个既有警告（`frontend/src/app/chat/page.tsx:100`、`frontend/src/app/onboarding/page.tsx:229`）；`git diff --check` 退出码 0；后端无 lint/类型检查配置 | 无 | lint 2 个既有警告；`baseline.md` 中历史前端 tsc/lint 失败已由后续提交清零，本次以实际输出为准 |
| 单元 | `cd backend && ./venv/Scripts/python -m pytest -q tests` | 933 passed、1 skipped（31.98s） | 无 | 1 skipped 为 Windows 不适用的 POSIX 文件权限位用例，非失败 |
| 集成 | `cd backend && ./venv/Scripts/python -m pytest -q tests`（含 `test_experience_structure.py`、`test_workspace_ai_flow.py`、`test_llm_call_sites.py`、`test_llm_gateway.py`、`test_admin_auth.py`、`test_characterization.py` 等） | 933 passed、1 skipped；抽取接口契约/清洗/错误分类/令牌校验、点库草稿与确认流程、网关密钥脱敏、既有特征测试全部通过 | 无 | 无（W1 日志原文口径未作为失败计入，见规格一致性 W1） |
| 兼容性回归 | 全量 `pytest -q tests`；`cd frontend && npm run build`（之后 `git restore --source=HEAD --worktree -- frontend/dist && git clean -fd -- frontend/dist`）；`git status --short -- frontend/dist backend/.env backend/.env.local backend/data` | 全量测试通过；build 退出码 0，生成 10 个静态页（`/`、`/_not-found`、`/chat`、`/onboarding`、`/resume`、`/warehouse`、`/workspace` 等，`/workspace` 19.7 kB / 158 kB）；还原清理后受保护路径无输出，真实 `backend/.env` 不存在（仅 `.env.example`）；旧 `/api/gap/*` 方法保留，旧页面/接口/测试未改行为 | 无 | 无 |
| 端到端 | 任务 3.1 临时环境浏览器 QA（`FLUXCV_ENV_FILE`、临时 `DATA_DIR` 副本、本地 OpenAI 兼容桩与静态前端，见“CP3 浏览器 QA 证据”与“QA”） | 验收 1–7 全部场景通过，错误 DOM/响应无测试密钥、上游原文或 `[object Object]`；阶段 5 修复仅涉及 `backend/API.md` 一处文案，未改运行时代码/前端，QA 结论仍适用 | 无 | 无 |
| 性能与安全 | `git diff 5866629..1b30fee --stat -- backend/requirements* backend/pyproject.toml frontend/package.json frontend/package-lock.json`；全量 pytest 的 401/503/502、令牌门禁、密钥脱敏断言；受保护路径状态检查 | 依赖清单无改动；新路由无令牌 401、无 Key 503、上游失败 502 固定 details 断言通过；响应与错误详情无密钥/上游原文；临时 env/data 隔离，真实 `.env`/`backend/data/`/`frontend/dist` 无改动；无新增性能目标 | 无 | W1 既有网关脱敏后的非密钥上游原文进入日志；基线记录的依赖漏洞未重跑 `npm audit`（本次未改依赖） |
| 提交信息 | `sh tools/check-commit-msg.sh --range 5866629..1b30fee`；阶段 5 记录/修复提交后复跑 `--range 1b30fee..HEAD` | 修复前范围退出码 0、无错误输出；阶段 5 记录提交后复查通过（见执行记录） | 无 | 无 |

没有运行的类别写明原因。

- CI：项目没有配置 CI（无 `.github/workflows`），不适用。
- Git hook：本克隆 `core.hooksPath` 未设置（未修改 git 配置），已运行等效的提交信息检查命令并记录在上表。
- 基线说明：`baseline.md` 记录的前端 tsc/lint 已知失败已由后续历史提交修复而过期，本次以实际命令结果为准；后端跳过用例与基线一致。

## 审查

审查范围 `5866629..1b30fee`（第 1 轮）；修复范围 `1b30fee..HEAD`（第 2 轮，`backend/API.md` 文案修正与阶段 5 验证记录）。审查者均为全新上下文的子 agent（只读，未建 worktree、未运行测试、未改文件）。

| 意见 | 来源 | 处理 |
|---|---|---|
| [WARNING][引入] `backend/tests/test_experience_structure.py:328` 场景「抽取接口错误分类与不泄露」要求日志不含密钥或上游原文，tasks 1.2 也要求 `caplog` 不含上游原文；测试却只断言 `key not in caplog.text`。实际上游异常路径会经 `backend/app/services/llm_gateway.py:114`（存量 `_log_failure`）记录脱敏后的上游错误文本，测试 marker `https://upstream.example/secret-path` 会进入日志（密钥已脱敏），与规格字面及 llm-management“原始上游文字只写日志”存在冲突；需明确口径，或改日志并补 `marker not in caplog.text`。 | 子 agent 第 1 轮 #1 | 成立（规格/设计与既有网关日志口径冲突）；未改代码或规格：网关日志行为为存量且 `llm-management` 正式规格写明原始上游文字只写日志，改网关会影响所有 LLM 调用。已记为规格一致性 W1 未解决，等待用户选择口径（推荐保留现有网关行为并调整 `workspace-ai` 规格/设计措辞；或改网关日志策略并同步规格与测试）。用户已确认采用方案 A，阶段 6 已同步规格/设计/任务措辞并合并进正式规格 |
| [WARNING][引入] `frontend/src/app/workspace/*-panel.tsx`、`page.tsx:118` 前端新增/修改的全部场景（导入预览取消/部分保存重试、JD 带入排除、缺口多轮 `history`≤6、无变化确认不发 PATCH、令牌保存/清除重探、错误不泄露等）无自动化断言，仅靠 verification.md 浏览器 QA 记录证明；D8 已按项目无前端测试框架取舍，验收 8 的“导入保存与取消”后端测试同样无法证明取消不写库，按口径属“场景缺能证明的测试”。 | 子 agent 第 1 轮 #2 | 成立（按 D8 已知取舍）；不新增前端测试框架（超出本变更范围且 `design.md:122-130` 已放弃）；CP3 浏览器 QA 已对应用例留有 DOM/请求/哈希证据。记为规格一致性 W2 未解决，由用户在阶段 5 门禁确认接受该取舍。用户已确认接受 D8 取舍 |
| [SUGGESTION][引入] `backend/API.md:350` “`metric` 为空或不超过 100 字时为 `null`”与实现相反：`experience_service.py` 的 `_clean_metric` 是空或**超过** 100 字变 `null`、≤100 保留，文档需改为“为空或超过 100 字”。 | 子 agent 第 1 轮 #3 | 成立，已修复：本阶段修正 `backend/API.md:350` 为“`metric` 为空或超过 100 字时为 `null`”，与 `experience_service.py` `_clean_metric` 及规格一致 |
| [SUGGESTION][引入] `backend/app/modules/data_entry/experience_service.py:22-23` 跨模块导入 `point_library.service.line_key` 与 `resume_selection.prompts` 私有 `_block/_clean`；L2 分层规定 modules 只依赖 models/database/services/utils（prompts 有 gap_fill 先例，`line_key` 无）。另 `:248-249` 的 `except Exception`+`_classify` 兜底：网关已把异常统一为 `GatewayError`，此分支基本不可达，会把自身程序错误误报为 502 且重复一份提示词分类。 | 子 agent 第 1 轮 #4 | 不处理：`_block/_clean` 沿用 `gap_fill` 既有提示词约定，复用 `line_key` 避免重复实现去重口径；兜底分支保留脱敏日志与错误分类且不外泄细节，当前无行为偏差，留待后续模块重构整理 |
| [SUGGESTION][引入] `backend/tests/test_experience_structure.py:177` 成功路径只断言旧经历列表不变，未断言点库不新增；场景「JSON 请求返回项目与多条点草稿」THEN 同时要求“点库与旧档案不新增记录”，代码确实不写点库但缺对应断言。 | 子 agent 第 1 轮 #5 | 不处理：该路由与 service 路径没有点库写入调用，CP3 QA 已核对点库文件哈希不变；补断言属测试加强，不影响验收结论，可后续补强 |
| [SUGGESTION][引入] `frontend/src/app/workspace/import-panel.tsx:59-60` 重试对账 `lineKey` 用 `toLowerCase()`，后端 `backend/app/modules/point_library/service.py:42-44` 用 `casefold()`，非 ASCII 行的重试对账与后端去重口径可能不一致。 | 子 agent 第 1 轮 #6 | 不处理：中文与 ASCII 场景一致，差异仅特殊 Unicode 大小写折叠（JS 无内置 casefold）；不影响本变更规格场景与验收，可后续统一 |
| [SUGGESTION][引入] `frontend/src/app/workspace/ai-errors.ts`（提交 afd2a67）未列入 `tasks.md:73` 等任务 2.2/2.3/2.4 的 Files；verification.md 2.2 已说明为共享 503/502/422 固定错误映射，属必要抽取，无行为偏差。 | 子 agent 第 1 轮 #7 | 不处理：已在任务 2.2“任务验证”备注说明为同行为共享文件，行为归属明确，无需回改 `tasks.md` |
| 无新问题 | 子 agent 第 2 轮 #0 | 第 2 轮独立审查仅核对 `1b30fee..82a0d81`：`backend/API.md:350` metric 说明与 `_clean_metric` 及规格一致；`verification.md` 新增各节与实际事实一致、W1/W2 均标未解决且行号准确；`workflow-state.md` S16-5 与事件准确；提交仅改 3 个文档文件，未触碰代码、`backend/data`、`backend/.env`、`frontend/dist`。无新问题 |

子 agent 第 1 轮门禁提示：CRITICAL 0 条、WARNING 2 条、SUGGESTION 5 条；第 2 轮门禁提示：CRITICAL 0 条、WARNING 0 条、SUGGESTION 0 条。W1/W2 未解决并等待用户确认；S3 已修复（`82a0d81`），其余 4 条 SUGGESTION 不处理并写明理由。

阶段 5 门禁用户确认（2026-12-16）：W1 采用方案 A——保留既有网关日志行为，调整 `workspace-ai` 规格、设计、任务与风险措辞为“响应与错误详情不含密钥或上游原文，日志经脱敏不含密钥（非密钥上游文本按网关既有规则保留）”；W2 接受 D8 取舍，不新增前端测试框架，29 个界面场景由 CP3 浏览器 QA 证据覆盖。上述措辞修正已随阶段 6 同步落盘并合并进正式规格。

## QA

阶段 5 复核任务 3.1 的 CP3 浏览器 QA 证据：临时 `FLUXCV_ENV_FILE`、临时 `DATA_DIR` 副本、本地 OpenAI 兼容桩与临时构建的 `frontend/dist` 静态服务；验收 1–7 的请求体、页面展示、错误 DOM/不泄露、点库/旧档案哈希与清理核对记录见本文件“CP3 浏览器 QA 证据”。阶段 5 审查修复仅改 `backend/API.md` 一处文档文案，未改前端或运行时实现，QA 结论继续适用；阶段 5 重新运行 tsc/lint/build/pytest 均通过且 `frontend/dist` 已还原清理。验收 1–10 对应证据见“验收条件映射（proposal.md 1–10）”。

## 未覆盖的范围

- 前端无自动化测试框架，29 个界面场景由 CP3 临时环境浏览器 QA 覆盖，未新增前端单测/E2E 自动化（design D8）；未做跨浏览器（仅本次内置浏览器）、读屏/高对比度/键盘逐项无障碍专项与移动端布局验证。
- 浏览器 QA 与后端测试使用本地 OpenAI 兼容桩或打桩，未连接真实上游 LLM；真实模型输出质量、网络抖动与超时未验证。
- 当前为 Windows 环境，`test_atomic_write_uses_restricted_temp_permissions`（POSIX 权限位）被跳过，未在本机实测。
- 未在真实 `backend/.env` 或真实 `backend/data/` 上执行验证（按要求只用临时副本）；`backend/data/` 演示数据与旧档案仅哈希核对未修改。
- 未重跑 `npm audit`；依赖清单本次无改动，基线记录的依赖漏洞属历史遗留。
- 日志口径 W1 已由用户确认采用方案 A（规格/设计/任务措辞与正式规格已同步）；前端场景无自动化断言 W2 已由用户确认按 D8 取舍接受。

## 交付

### 规格同步

阶段 6 将三个能力的规格变更合并进正式规格（`vr-spec-sync` 自检通过）：

- `workspace-ai`：新建 [spec.md](../../../specs/workspace-ai/spec.md)，7 条需求、32 个场景。
- `core-workspace`：合并“无 Key 时工作区可用”修改块，新增“配置 Key 后显示 AI 区域且核心流程可用”场景，原场景保留。
- `llm-management`：合并“现有行为不变”修改块，新增“导入抽取接口按新契约”场景，原场景保留。

### 变更说明

- 改了什么：工作区在服务端配置 LLM Key 且用户保存管理令牌后显示可折叠的 AI 增强区域，提供 JD 匹配选点与带入、缺口多轮追问补点、导入抽取预览编辑保存、AI 草稿审阅与确认；`POST /api/experience/structure` 改为 JSON `{raw_input}`（禁止多余字段），返回项目信息与多条 `line/tags/metric` 草稿，并对 LLM 输出做宽松承接与清洗；新增对应前端 API 类型与方法，保留旧 `/api/gap/*` 与既有四个核心入口。
- 使用影响：未配置 Key 时工作区行为不变且不显示 AI 入口或报错；配置 Key 后需使用管理令牌；AI 结果不直接写快照，导入保存为点库 `draft` 点，草稿需在 AI 草稿审阅中确认后才进入手动选点候选；失败时显示固定中文提示，不展示上游原文、密钥或 `[object Object]`。
- 升级注意：`POST /api/experience/structure` 为 BREAKING 变更，旧的查询参数 `raw_input` 与旧单条 `StarExperience` 响应不再支持，外部调用方需改为 JSON 请求并读取项目 + 多条点草稿；需配置 `FLUXCV_API_KEY` 时 AI 能力才可用；无数据迁移、无新增依赖、无数据库结构变化。

### 交付状态

| 项 | 状态 | 说明 |
|---|---|---|
| 正式规格 | 已同步 | 上述三份正式规格已落盘并随阶段 6 本地提交 |
| 变更说明 | 已写入 | 见本节“规格同步”“变更说明” |
| 本地提交 | 阶段 6 同步提交 | 正式规格、规格变更/设计/任务措辞、`verification.md` 与执行记录 |
| 推送 | 已推送 | 新建分支 `feat/workspace-ai` 并推送至 `origin/feat/workspace-ai` |
| PR | 已合并 | https://github.com/SinanHammer/fluxcv/pull/21 （base `main`，head `feat/workspace-ai`，作者 Jin-sjh） |
| 合并 | 已合并 | 以 Merge commit `ef7310b` 合入 `main`；`git merge-base --is-ancestor 0676b9e origin/main` 通过 |
| 发布 | 未做 | 本项目无发布步骤，等待用户确认 |
| 范围外问题 | 无新增待提交条目 | 本次未新增范围外问题；既有 I-016 已于 #19 提交，不属于本变更 |
