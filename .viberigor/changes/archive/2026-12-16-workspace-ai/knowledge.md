---
modules: [backend/experience, frontend/workspace, frontend/api-client, backend/tests, workflow/spec-sync]
tags: [工作区AI, 导入抽取, 静态路由顺序, 宽松承接, 部分保存重试, 缺口追问, 草稿审阅, 日志口径, 浏览器QA]
problem_type: 功能
---

# 经验记录：工作区 AI 增强接入（workspace-ai）

## 现象

1. 既有 `POST /api/experience/structure` 从查询参数读取 `raw_input`，而前端 `structureExperience` 发 JSON body，调用一直 422；接口还返回旧的单条 `StarExperience`，无法表达项目信息与多条草稿。同时该静态路由注册在动态路由 `POST /{user_id}` 之后，请求实际会落入动态路由。
2. 现有 `resume-selection`、`gap-fill` 后端接口与正式规格齐备，但前端没有调用方法与界面。
3. 阶段 5 规格一致性发现 W1：`workspace-ai` 场景写“日志不包含密钥或上游原文”，但既有网关 `_log_failure` 会把经 `llm_redact` 脱敏后的上游文本写入日志，且正式规格 `llm-management` 明确“原始上游文字只写日志”；新增测试只断言日志不含密钥。
4. 阶段 5 审查与规格一致性同时指出 W2：29 个前端界面场景无仓库内自动化断言，仅靠 CP3 浏览器 QA 证据；项目按 `design.md` D8 不新增前端测试框架。
5. `verification.md` 与 `baseline.md` 对前端既有 tsc/lint 错误的描述已过期，实际 `npx tsc --noEmit` 与 `npm run lint` 均已无错误（保留 2 个既有 lint 警告）。

## 根因

1. 旧接口契约按查询参数与单条结构实现，前端新调用按 JSON 发送，且 FastAPI 路由按注册顺序匹配，静态 `/structure` 被 `/{user_id}` 抢先命中。
2. 严格 Pydantic 模型直接校验 LLM 输出时，单个坏点或非法类型会导致整批 502，无法做到逐项丢弃与类型回退。
3. 既有网关的脱敏边界是“密钥替换为 `***`，保留其余日志文本供排查”，而新规格把“日志不含上游原文”写成了超出网关边界的要求，二者冲突未在阶段 3 对齐。
4. 导入保存不是事务，创建项目与逐条创建点之间可能部分失败；若重试不做对账，会重复创建项目或重复点。
5. 项目没有前端测试框架，前端行为只能依赖浏览器 QA 与后端流程测试，需在设计中明确取舍并保留可核对证据。

## 失败的尝试

- 设计阶段放弃保留 `{success, structured}` 包装与旧 STAR 字段：无法表达项目信息与多条点草稿，也不能满足提案的 BREAKING 契约。
- 放弃严格 Pydantic 模型直接校验 LLM 输出：坏项会整体 `invalid_output`，不符合逐项清洗要求。
- 放弃跨模块复用 `resume_selection.llm.call_llm`：其抛出 `ResumeSelectionException`，领域语义不符；保留独立异常但复用消息、`details` 与脱敏做法。
- 放弃新增前端测试框架（超出本变更范围且项目无框架），改为在设计中记录并让浏览器 QA 覆盖界面场景。
- 未选改网关所有用途不记录上游文本（方案 B）：会影响所有 LLM 调用并与 `llm-management` 正式规格冲突；用户确认采用方案 A，仅调整 `workspace-ai` 措辞。

## 有效的方案

1. **路由顺序与 JSON 契约**：把 `POST /api/experience/structure` 注册在 `POST /{user_id}` 之前，请求改为 JSON `{raw_input}`（禁止多余字段，trim 后非空且 ≤10000 字），响应返回 `{project, points}`；新增路由级测试直接断言命中抽取接口且不写入 `user_id="structure"`。
2. **网关宽松承接 + 服务层逐项清洗**：LLM 输出使用 `LLMExperienceDraft`（`project: Any`、`points: List[Any]`，`points=null` 归一为 `[]`），服务层逐字段 `isinstance` 防护：空项目名按 `invalid_output`，非法类型回退 `other`，坏点/空行/重复行丢弃，`line` ≤2000、`tags` 去重且最多 5 个、`metric` 空或 >100 变 `null`；清洗后无有效点按 `invalid_output`，`GatewayError` 映射为 503 `LLM_NOT_CONFIGURED` 或 502 `LLM_FAILED` 且 `details={"reason": kind}`。
3. **错误口径统一**：响应与错误详情只返回分类 `reason`，前端使用固定中文提示；日志经网关既有 `llm_redact` 脱敏仅保证不含密钥，非密钥上游文本保留；W1 经用户确认采用方案 A 并同步修改 `workspace-ai` 规格、设计与任务措辞。
4. **导入预览与部分失败重试**：保存前本地校验项目名、至少一条点与每行 `line`；先创建项目再逐条创建 `status=draft` 点；部分失败后锁定已保存项目/行、刷新点库，重试前按 `listPoints` 的项目现有点与 `line_key` 对账跳过重复行；部分保存后放弃时明确提示已保存内容保留。
5. **JD 带入与缺口多轮追问**：匹配只读展示，带入时父级重新拉取 `listPoints`，仅合并仍存在且状态为 `confirmed`/`locked` 的推荐点并切到手动选点；缺口追问为空的 JD 省略 `jd_text`（不发空字符串避免 422），多轮 `history` 最多保留最近 6 轮、`question` ≤500 字且首轮拼接超长截取，`need_more` 不写库、`proposed` 刷新点库。
6. **草稿审阅只提交变化字段**：仅 PATCH 相对原始值有变化的字段（`metric` 清空显式 `null`）并携带 `expected_version`；无变化不发送 PATCH；确认前有未保存修改先 PATCH 再用新 version 确认；409/404 等拒绝展示可读中文并刷新点库。
7. **令牌感知的 AI 入口**：仅有管理令牌时探测 `GET /api/config`，以 `success && config.has_api_key` 决定显示；监听 `ADMIN_TOKEN_CHANGED_EVENT` 在保存/清除令牌后重新判断，无令牌不发探测，探测失败静默隐藏，核心四入口与 `?tab=` 行为不变。
8. **隔离验证**：后端、前端与浏览器 QA 分别在临时 `FLUXCV_ENV_FILE`、临时 `DATA_DIR` 副本与本地 OpenAI 兼容桩下进行，构建后还原清理 `frontend/dist`，不触碰真实 `backend/.env`、`backend/data/`。

## 验证证据

- 后端 `cd backend && ./venv/Scripts/python -m pytest -q tests`：933 passed、1 skipped（Windows 跳过 POSIX 权限位用例）。
- 前端 `npx tsc --noEmit` 退出码 0、0 错误；`npm run lint` 退出码 0、0 错误、2 个既有警告；`npm run build` 成功生成 10 个静态页（`/workspace` 19.7 kB / 158 kB），随后已还原清理 `frontend/dist`。
- 阶段 5 规格一致性：任务 14/14、需求 9/9、设计决定 8/8 符合；场景 37 中后端 7 个有自动化断言、其余 30 个由 CP3 浏览器 QA 或已知取舍覆盖；无 CRITICAL、无未核实、规格外对外行为 0。
- 独立只读代码审查：第 1 轮 CRITICAL 0 / WARNING 2 / SUGGESTION 5，S3 `backend/API.md` metric 说明笔误已修复（`82a0d81`）；W1 采用方案 A、W2 按 D8 由用户确认；第 2 轮无新问题。
- CP3 临时环境浏览器 QA 覆盖验收 1–7：无 Key 核心流程可用、令牌保存/清除重探、JD 匹配带入排除/补点预填、缺口空 JD 与多轮历史、导入预览保存与部分失败重试、草稿审阅确认与 409、503/502 固定提示且不泄露密钥/上游原文；真实 `backend/.env` 不存在、`backend/data/` 演示数据哈希不变、`frontend/dist` 无改动。
- PR #21 以 Merge commit `ef7310b` 合并；正式规格 `workspace-ai` 新建、`core-workspace` 与 `llm-management` 修改块同步且自检通过；提交信息检查与 `git diff --check` 通过。

## 预防

- **新增 `/xxx` 静态路由必须放在同前缀动态路由 `/{id}` 之前注册**，并用路由级测试断言实际命中的端点与参数来源，避免被动态路由抢占而返回意外错误或写入错误记录。
- **LLM 输出进入业务前用宽松承接模型 + 逐项清洗**，按字段做 `isinstance` 与长度限制，单个坏项丢弃而非整批失败；严格模型无法表达“逐项容错”时不要直接套用。
- **新规格中涉及跨模块基础设施（网关、日志、鉴权）的行为要求，先对照正式规格与既有测试确认边界**；若只是本次能力的需求，措辞不要扩大到基础设施全局约束，冲突时在阶段 3 由用户裁决口径，必要时修改本次规格措辞而非改共享行为。
- **非事务批量保存（先父后子）必须设计重试对账**：锁定已保存项、刷新父级数据、按业务键（如 `line_key`）跳过已存在行，并提示部分成功保留内容；不要寄希望于前端禁用按钮防重复。
- **可选字段为空时按接口契约省略或传 `null`**，不要发送空字符串触发后端长度/必填校验（如空 `jd_text`）。
- **强制依赖既有状态与版本保护的更新**：只提交变化字段、带 `expected_version`、无变化跳过写入；拒绝时刷新最新状态并展示可读错误，不绕过保护。
- **前端无自动化框架时在设计中明确取舍与覆盖边界**，保留浏览器 QA 的请求/ DOM/数据哈希证据，并在阶段 5 规格一致性中标为已确认取舍而非隐藏缺口；不要临时引入框架扩大本任务范围。
- **阶段 5 用本次实际命令校正过期基线与设计前提**，避免把已被历史提交修复的错误继续列为已知失败。
