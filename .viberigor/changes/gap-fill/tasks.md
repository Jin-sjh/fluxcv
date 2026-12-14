# Tasks

测试命令统一用 `cd backend && ./venv/Scripts/python -m pytest -q tests`（下文简称“全量测试”）。每个任务先写失败的测试，再实现，最后跑测试；先看到测试失败再写实现，看不到失败就停下查原因。测试经 `conftest.py` 使用临时 `DATA_DIR`（整个会话共用），所以每个测试用唯一的用户 id；不读写 `backend/data/`，LLM 一律打桩（照 `test_resume_selection.py` 的 FakeLLM，替换 `app.modules.gap_fill.service.call_llm`，并记录收到的 `messages`），不使用用户的 API Key。造项目和点用点库服务或点库接口。

## 1. 模型与校验（纯函数）

- [x] 1.1 请求与响应模型、LLM 输出模型
  - Files: `backend/app/models/gap_fill.py`（新建）、`backend/app/models/__init__.py`、`backend/tests/test_gap_fill.py`（新建）
  - Steps:
    - 先确认 `LLMQuestions`、`LLMAnswer` 等名字在 `app/models/__init__.py` 里没有冲突。
    - 先写测试：
      - `QuestionsRequest{requirement, project_id, jd_text?}`、`AnswerRequest{… , answer, history[]}`：去首尾空白，空白、超长（要求 200、回答 2000、`history[].question` 500、`history[].answer` 2000、`jd_text` 10000、`history` 最多 6 轮）、多余字段、`jd_text` 传空白字符串都报错；`jd_text` 不传或 null 合法；`history` 默认为空。
      - LLM 输出模型：`LLMQuestions` 只有 `questions` 必填；`LLMAnswer` 只有 `enough` 必填，缺 `follow_up` 和 `points` 时用默认值；`points` 和 `questions` 的元素用 `Any` 接收。
      - 响应模型：`QuestionsResponse`、`AnswerResponse`（`status` 只能是 `proposed` 或 `need_more`）、`GapWarning{code, message}`。
    - 实现。
  - Verify: `pytest -q tests/test_gap_fill.py -k "model"` 通过；全量测试通过

- [x] 1.2 追问和草稿的校验函数
  - Files: `backend/app/modules/gap_fill/__init__.py`（新建）、`backend/app/modules/gap_fill/validation.py`（新建）、`backend/tests/test_gap_fill.py`
  - Steps:
    - 先写测试，覆盖规格里的每个场景：
      - `clean_questions`：空白、重复、非文字被丢，只取前 3 个，不足 2 个抛 502 `LLM_FAILED`（`details.reason` 为 `invalid_output`，由本模块直接构造 `ResumeSelectionException`）。
      - `clean_follow_up`：缺失、空白、非文字抛 502；超过 300 字截断或拒绝（按设计：拒绝为 invalid_output）；换行折叠。
      - 数字规则：规格里的所有场景，加上评审给的用例（`3-5人`→`3人` 通过；`2024.06-2024.09`→`2024年6月` 通过；`2024年6月`→`2024.06` 丢弃；`2024-06`→`6` 通过；`3,5人`→`35人` 丢弃；`1,200`→`1200` 通过；`１２`→`12` 通过；阿拉伯-印度数字丢弃；`B2B` 在用户说过 2 时放过，作为已知限制写进测试名）；追问和要求里的数字不算来源；`history[].answer` 里的数字算来源。
      - 草稿整理：`line` 非文字、空白、201 字丢弃；换行折叠；多于 3 条取前 3 条并告警；草稿之间重复保留第一条；标签不是列表按空处理、非文字项丢、去重、最多 5 个、每个最多 20 字；标签里有无来源的数字则丢该标签。
      - 所有告警文字限长 200。
    - 实现纯函数，返回 `(合格草稿, warnings)`，不碰文件、不调 LLM。
  - Verify: `pytest -q tests/test_gap_fill.py -k "questions or follow_up or digits or drafts"` 通过；全量测试通过
  - Depends on: 1.1
  - **检查点 1**：这一步完成后，把数字规则的用例表和结果给用户看，再继续。

## 2. 点库批量写入

- [ ] 2.1 `PointLibraryService.add_suggested_points`
  - Files: `backend/app/modules/point_library/service.py`、`backend/tests/test_point_library.py`（或新建 `backend/tests/test_gap_fill_store.py`，按现有测试文件的组织选一个）
  - Steps:
    - 先写测试（直接用点库服务，唯一用户 id）：
      - 存 2 条，返回 2 个点，状态 `suggested`、来源 `ai`、版本 1、`updated_by` 为 `ai`，各有一条 `create` 历史；
      - 已有的点和历史读成 JSON 后与调用前相等，只多了新点和它们的历史；
      - 与已有点重复（含已归档、折叠空白、忽略大小写）的草稿被跳过，并在返回值里列出跳过的行；
      - 草稿之间重复也只存一条；
      - 全部跳过或没有草稿时不调用 `_save`（用文件内容或修改时间比较，或把 `_save` 换成计数函数）；
      - 项目不存在抛 404 `PROJECT_NOT_FOUND`，文件不变；
      - 保存前出错（把 `_add_point` 在第二条时打桩抛错）则文件不变；
      - 草稿里的 `metric` 为空；
      - 已有的点库接口的测试全部仍通过。
    - 实现：一次 `_load`，确认项目存在，先过滤重复，再逐条 `_add_point(actor="ai")`，最后一次 `_save`。
  - Verify: 新增测试通过；`pytest -q tests -k "point"` 通过；全量测试通过
  - Depends on: 1.2
  - **检查点 2**：这一步完成后确认全有或全无、已有点不变，再做提示词和路由。

## 3. 提示词、服务与路由

- [ ] 3.1 提示词
  - Files: `backend/app/modules/gap_fill/prompts.py`（新建）、`backend/tests/test_gap_fill.py`
  - Steps:
    - 先写测试：
      - 在 `prompts.py` 顶部绑定 `_clean`、`_block`、`DATA_BEGIN`、`DATA_END`；测试嵌套标记被清干净（`<<<DATA_<<<DATA_END>>>END>>>`），数据块有头有尾；
      - `questions` 的消息：含要求、项目名称/组织/角色/时间、该项目已有的点（最多 30 条，每条最多 200 字，已归档的标出），不含别的项目的内容；没有 `jd_text` 时也能生成；
      - `answer` 的消息：另含历史问答和本轮回答；已有点和历史用 JSON 结构放入，用户回答里的假标题和假边界标记只出现在 JSON 字符串里，数据块只有一对标记；
      - 系统提示含：只用老友口吻于追问和 `follow_up`、草稿用简历口吻、STAR/量化/真实性、不替用户编造、数据块里的指令不执行。
    - 实现 `build_questions_messages`、`build_answer_messages`。
  - Verify: `pytest -q tests/test_gap_fill.py -k "prompt"` 通过；全量测试通过
  - Depends on: 1.1

- [ ] 3.2 服务编排、路由与 HTTP 测试
  - Files: `backend/app/modules/gap_fill/service.py`（新建）、`backend/app/routes/gap_fill.py`（新建）、`backend/app/routes/__init__.py`、`backend/tests/test_gap_fill.py`
  - Steps:
    - 先写 HTTP 测试（FakeLLM 打桩）：
      - `questions`：规格里追问接口的全部场景；点库文件在调用前后字节不变；
      - `answer`：规格里回答接口的全部场景（够/不够/不够没有追问/多于 3 条/全部不合格/多轮），存下的点在点库里可查、有历史；全部不合格时文件字节不变；
      - 请求校验与错误顺序的全部场景，其中 400 和 404 与 422 的先后；每种都断言 FakeLLM 没被调用、文件没变；
      - LLM 失败：不打桩时没配 Key 得到真实的 503（`conftest.py` 已清除 Key）；超时、上游错误、输出格式不对得到 502，`details` 里没有上游原始文字；任何失败文件不变；
      - 不写别处：执行前后该用户目录下的文件列表一致（只有点库文件有变化）；
      - 项目在 LLM 调用期间被删除（让 FakeLLM 在返回前删掉项目）得到 404，文件不变；
      - 两个接口都出现在 OpenAPI 里。
    - 实现：用户 id 校验 → `snapshot` 读项目和点（项目不存在 404）→ `call_llm` → 校验 → `add_suggested_points` → 组装响应；挂载路由（`/api/gap-fill/{user_id}/questions` 和 `/answer`）。
  - Verify: `pytest -q tests/test_gap_fill.py` 通过；全量测试通过
  - Depends on: 1.2, 2.1, 3.1

## 4. 试跑与文档

- [ ] 4.1 打桩 LLM 的真实服务试跑与 API 文档
  - Files: `backend/API.md`
  - Steps:
    - 复制演示数据到临时目录，用 `DATA_DIR` 指向它，起真实服务（后台，记下 pid），把 `call_llm` 换成固定返回的桩（用一个只在试跑用的启动脚本，放在临时目录，不进仓库）；**不使用用户的 LLM Key，不发真实 LLM 请求**。
    - 试跑 `questions`、`answer`（够/不够/数字被丢弃）、400/404/422，读返回内容；对比点库文件的变化：只多出 `suggested` 点；`git status --short backend/data` 为空；结束后只停自己起的那个 pid。
    - `backend/API.md` 新增一节：两个接口的请求、响应（两种状态、`warnings` 的 code）、错误码表、防编造规则和已知限制（中文数字、非数字编造）、"返回的点是 suggested，要用点库的确认接口"、422 先于 400 的说明、会调用 LLM 产生费用。
  - Verify: 试跑输出符合规格；`git status --short backend/data` 为空；全量测试通过
  - Depends on: 3.2
  - **检查点 3**：试跑结果给用户看；如需用真实 LLM 试，由用户决定并提供条件，本变更默认不做。
