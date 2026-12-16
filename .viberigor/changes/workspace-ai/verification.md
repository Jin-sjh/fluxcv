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

## 检查点

- **CP1（后端抽取接口与点库流程）**：代码恢复点 `26dbe9b`（任务 1.4 提交；包含 1.1–1.4 全部后端代码与测试，本检查点文档提交不改变代码）。全量后端 `933 passed, 1 skipped`；`backend/.env`、`backend/.env.local`、`backend/data/`、`frontend/dist` 无改动。等待用户确认后进入 CP2 前端任务 2.1。
