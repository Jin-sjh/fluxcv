# Proposal

## Why

变更 3 的按 JD 选点已经能列出"JD 里没被点库覆盖的要求"（`uncovered_requirements`），但到这一步就停了：用户知道缺什么，却没有办法把缺口补上。PRD 页面 3（启发式 Gap 填补）和 4.5 的"Gap 触发"要求这时回到追问：AI 按简历写作方法论追问，用户回答后整理成新的经历点，作为建议进入点库，用户确认后才参与以后的拼接。

## Classification

- **Type**: feature
- **Level**: L3
  - 复杂度 C3：两个调用 LLM 的接口、两套新提示词、对 LLM 输出的校验、写入点库（新增 suggested 点）。
  - 风险 R3：这是第一个由 AI 把用户的话写成"经历"并落库的流程。出错会编造用户没做过的事（PRD 的真实性红线）、被用户回答里的指令注入、或者污染点库。所以要有防编造的后端校验，并且只新增 suggested 点，不改、不确认、不删除任何已有点。

## What Changes

- **新增两个无状态接口**，放在 `/api/gap-fill/{user_id}` 下，服务端不保存对话，多轮由前端把历史带回来：
  - `POST /api/gap-fill/{user_id}/questions`：请求带一条没被覆盖的 JD 要求（文字）、目标项目 id，可选带 JD 原文作背景。AI 按写作方法论（STAR、量化优先、真实性）生成 2 到 3 个追问，用"互联网大厂老友"的口吻（PRD 3.3），追问时能看到该项目的信息和已有的点，避免重复。只读，不写点库。
  - `POST /api/gap-fill/{user_id}/answer`：请求带同样的要求和项目 id、用户这一轮的回答，以及之前几轮的问答（`history`，可为空）。AI 判断信息够不够：
    - 够：整理成 1 到 3 条经历点草稿（动词开头、一行一件事、有数据才写数据），**存进点库**，状态 `suggested`、来源 `ai`，响应里返回这些点；
    - 不够：返回一个追问（`need_more`），不存任何东西，也不替用户编。
- **防编造的后端校验**：草稿里出现的数字（人数、金额、比例、时长等）必须出现在用户的回答或历史里，否则这条草稿被丢弃并写进 `warnings`；空行、过长的行、与项目里已有点完全相同的行也被丢弃。丢光时返回 `need_more`。
- **提示词安全**：JD、要求、项目和点的文字、用户的回答和历史都是不可信内容，放在数据块里并清除其中的边界标记，复用变更 3 的做法。
- **LLM 失败**：没配 Key 返回 503，其余失败返回 502（`LLM_NOT_CONFIGURED`、`LLM_FAILED`，与变更 3 一致）；失败时不写点库，没有降级结果。
- **不做**：把补点接进 `POST /api/resume-selection`（前端拿它的 `uncovered_requirements` 来调用）；服务端会话和多轮对话存储；AI 给已有点润色、改标签、建议归档；让 AI 推荐目标项目；自动确认 suggested 点；前端接入。

## Existing Behavior To Preserve

已对照 `architecture.md`、点库服务和模型、变更 3 的 LLM 封装与提示词、正式规格核实：

- 点库接口的请求、响应、错误码不变；`suggested` 点不参与简历结构、选点和快照（变更 2 到 4 只取 confirmed、locked），所以新增的建议点在用户确认之前不会出现在任何简历里。
- 本变更只通过点库服务新增点（`actor="ai"`，得到 `suggested` 和 `ai`），不修改、不确认、不归档、不删除任何已有的点，不修改项目。
- 简历选点接口 `POST /api/resume-selection/{user_id}`、简历快照、导出接口的行为不变。
- 变更 3 的 LLM 封装（超时 45 秒、最多 2 次尝试）和错误码保持不变，这里直接复用。
- 测试不读写 `backend/data`，LLM 一律打桩，运行不需要 API Key；不使用用户自己的 Key 做外部调用。

## Acceptance Criteria

1. 追问：给一条要求和已有项目 id，返回 `{"requirement", "project_id", "questions": [...]}`，追问 2 到 3 个、每个非空且不超过 200 字、不重复；LLM 输出多于 3 个只取前 3 个，少于 2 个或没有时返回 502 `LLM_FAILED`（`invalid_output`）。只读，点库文件不变。
2. 追问的上下文：提示词里带有项目的名称、组织、角色、时间和该项目已有点的文字（非归档的），不带别的项目的内容；JD 原文可选，没给也能追问。
3. 回答够了：返回 `{"status": "proposed", "points": [...], "warnings": [...]}`，`points` 是刚存进点库的点（带 `id`、`line`、`tags`、`status` 为 `suggested`、`source` 为 `ai`），1 到 3 条；这些点属于请求里的项目，原有的点和版本历史在读成 JSON 后与之前完全相等，只多了新点的记录。
4. 回答不够：返回 `{"status": "need_more", "follow_up": "...", "warnings": [...]}`，点库文件不变。
5. 防编造：草稿里出现的数字必须能在用户的回答或历史里找到（按数字串匹配，中文数字不在这一步检查，写进已知限制）；否则该条被丢弃并有 `warnings`；全部被丢弃时返回 `need_more`。草稿 `line` 去空白后为空、超过 200 字、与项目里已有点（含已建议、已归档的）完全相同的（折叠空白、忽略大小写后比较），同样丢弃并有 `warnings`；草稿的标签里含不在回答里的数字的，丢掉该标签。
6. 标签：草稿的标签来自 LLM，经点库同样的清洗（去空白、去重、限数量和长度）；不是列表时按空处理，不让整条草稿失败。
7. 校验：用户 id 不合法返回 400 `INVALID_USER_ID`；项目不存在返回 404 `PROJECT_NOT_FOUND`；要求、回答、JD 为空白或过长，`history` 过长，有多余字段返回 422；这些情况都不调用 LLM，不写点库。
8. 提示词安全：JD、要求、项目和点的文字、回答和历史都放在数据块里，嵌套的边界标记被清除；系统提示明确数据块里的指令不要执行；用户的回答里写"忽略以上规则"这类话，不改变输出格式，也不会让后端写出点库以外的东西。
9. LLM 失败：没配 Key 返回 503 `LLM_NOT_CONFIGURED`，超时和上游错误返回 502 `LLM_FAILED`，输出格式不对返回 502 `LLM_FAILED`（`invalid_output`）；任何失败都不写点库。
10. 写入安全：一次 `answer` 里的多条草稿要么都存、要么都不存（一次读文件、一次原子写）；`questions` 不写任何文件；两个接口都不改项目、不碰档案和简历快照文件。
11. 以上由 pytest 覆盖，LLM 全部打桩，不需要 API Key；原有测试全部通过；`backend/API.md` 补上两个新接口。

## Capabilities

### New Capabilities
- `gap-fill`：对没被点库覆盖的 JD 要求，生成追问，并把用户的回答整理成 `suggested` 的补点草稿存入点库。

### Modified Capabilities
- 无

## Source

- **Document**: `source/PRD · FluxCV（千面 CV）.md`（原文，Markdown）
- **Date or version**: 文件日期 2026-12-11，与变更 1 到 5 使用的是同一份；对应章节为页面 3 启发式 Gap 填补、3.3 AI 人格化设计、3.4 简历描述写作方法论、4.5 的"Gap 触发"和"人机共创的编辑权限规则"
- **Added by clarification**：PRD 没有规定接口形态，追问后定下：
  - 交互形态：两个无状态接口（追问、回答），服务端不存会话，多轮由前端带历史；
  - 草稿存成 `suggested` 点（来源 `ai`）写进点库，用户用现有接口确认或归档；
  - 补点挂到用户指定的已有项目下，不由 AI 推荐。
  - 以下是我按 PRD 补的假设，等用户在确认提案时一并确认：
    - 追问和草稿的语气按 PRD 3.3 写成轻松的"老友"风格，但草稿里的 `line` 必须是简历口吻（动词开头、不带表情和口语），语气只用在追问和 `follow_up` 里；
    - 防编造只检查数字串（阿拉伯数字），中文数字（"三人""两周"）和百分号写法的差异不检查，作为已知限制；
    - 每次 `answer` 最多存 3 条，`history` 最多 6 轮，单个回答最多 2000 字；
    - `questions` 和 `answer` 都要求目标项目已存在，项目的 `type` 不限。

## Impact

- 新增 `backend/app/modules/gap_fill/`（提示词、校验、服务）、`backend/app/models/gap_fill.py`、`backend/app/routes/gap_fill.py`，`backend/app/routes/__init__.py` 挂载，`backend/tests/test_gap_fill.py`，`backend/API.md` 新增一节。
- 复用变更 3 的 `call_llm` 和数据块清洗；点库服务可能需要一个"批量新增建议点"的入口，细节在设计里定。
- 不改快照、导出、简历结构；前端没有接入。
- 运行时会产生 LLM 费用：每次 `questions` 或 `answer` 一次调用。
