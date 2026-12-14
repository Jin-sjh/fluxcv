# Design

## Context

- 变更 3 的 `POST /api/resume-selection/{user_id}` 已经返回 `uncovered_requirements`（`{id, text}` 列表）。本变更接在它后面：前端拿其中一条去调用新接口，服务端不关心这条要求从哪来。
- 点库服务（`backend/app/modules/point_library/service.py`）已经有 AI 新增点的路径：`PointCreate(actor="ai")` 经 `_add_point` 得到 `status="suggested"`、`source="ai"`、`version=1`，并写一条版本历史。`suggested` 点不参与简历结构、选点和快照（变更 2 到 4 只取 confirmed 和 locked）。
- 变更 3 的 `call_llm`（`backend/app/modules/resume_selection/llm.py`）已经处理未配 Key（503 `LLM_NOT_CONFIGURED`）、超时 45 秒、最多 2 次尝试、上游错误（502 `LLM_FAILED`，只给失败类别）。提示词（`prompts.py`）已有数据块、边界标记清洗 `_clean` 和 `_block`。
- 参考的归档经验：
  - 变更 3 `knowledge.md`：LLM 输出只能校验、丢弃并告警，不修补；不信任 LLM 自己声明的结果。这里照做：防编造由后端校验，不采信 LLM 说"信息够了"之外的任何声明。
  - 变更 5 `knowledge.md`：对用户文字生成结构化输出，要把"伪造结构"的输入写进测试。这里的对应是用户回答里的"忽略以上规则"类文字和伪造边界标记。
- 项目规则：改 `/api` 契约要检查前端类型和 `backend/API.md`；本变更只新增接口，前端没有接入，只更新 API.md。测试不读写 `backend/data`，不调真实 LLM。

## Goals / Non-Goals

**Goals:**
- 对一条没被覆盖的 JD 要求，生成 2 到 3 个追问；根据用户的回答（可多轮）整理出补点草稿，存成 `suggested` 点。
- 后端挡住最明显的编造：草稿里的数字必须来自用户自己的话。
- LLM 失败、输出不合格时不写点库。

**Non-Goals:**
- 不做服务端会话、不改点库已有接口和已有点、不润色已有点、不让 AI 推荐项目、不自动确认、不做前端。
- 不检查中文数字和非数字的编造（"主导了某某项目"），这些靠提示词和"用户确认后才生效"兜底，见风险。

## Impact Analysis

- **Direct changes**:
  - 新增 `backend/app/modules/gap_fill/`：`prompts.py`、`validation.py`、`service.py`
  - 新增 `backend/app/models/gap_fill.py`，`backend/app/models/__init__.py` 导出
  - 新增 `backend/app/routes/gap_fill.py`，`backend/app/routes/__init__.py` 挂载（`/api` 前缀）
  - `backend/app/modules/point_library/service.py`：新增一个方法 `add_suggested_points`（批量新增建议点，单次读写）；已有方法不改
  - 新增 `backend/tests/test_gap_fill.py`；`backend/API.md` 新增一节
- **Upstream / downstream and interfaces**:
  - 上游：`call_llm`、`prompts._clean/_block/DATA_BEGIN/DATA_END`（只调用，不改）、点库服务的 `snapshot` 和新方法。
  - 下游：点库里多出 `suggested` 点；现有点库接口会把它们列出来，用户用现有 confirm/archive/delete 接口处理。简历结构、选点、快照、导出不受影响（只取 confirmed 和 locked）。
  - 新接口路径 `/api/gap-fill/{user_id}/...` 与现有路径不冲突。
- **Existing data and state**: 点库文件会增加点和版本历史记录（actor 为 ai）；不改项目、不改已有点、不碰档案和简历快照文件。没有迁移。

## Decisions

1. **两个无状态接口，请求自带全部上下文**。`questions`：`{requirement, project_id, jd_text?}`。`answer`：`{requirement, project_id, jd_text?, answer, history[]}`，`history` 每项 `{question, answer}`。理由：服务端不用存会话、不需要过期和并发处理；多轮时前端把之前的问答带回来。没采用单个对话接口：要新增会话存储，范围大一个量级。
2. **项目必须已存在，先查后调 LLM**。用 `PointLibraryService.snapshot` 一次读出项目和点：项目不存在返回 404 `PROJECT_NOT_FOUND`（沿用点库的错误码和 `PointLibraryException`），不花 LLM 费用。用户 id 先校验，不合法返回 400 `INVALID_USER_ID`，做法与其他接口一致。没采用"AI 推荐项目"：多一次 LLM 调用，推荐的对错只有真实 Key 才能验证。
3. **LLM 输出用宽松模型接，再手工校验**，沿用变更 3 的做法：`LLMQuestions{questions: List[Any]}`（`questions` 必填）；`LLMAnswer{enough: bool, follow_up: Any = None, points: List[Any] = []}`（只有 `enough` 必填，其余有默认值，否则 `enough` 为假时没写 `points` 会被当成无效输出重试再变 502），`points` 每项 `{line, tags}`。一项不合格丢掉该项并写 `warnings`，不让整个响应失败。
4. **`questions` 的校验**：每项必须是非空文字，去空白、折叠换行，最长 200 字，按全等去重，只取前 3 个；合格的不足 2 个返回 502 `LLM_FAILED`（`invalid_output`）。这个错误由 gap_fill 自己直接构造 `ResumeSelectionException(code="LLM_FAILED", status_code=502, details={"reason": "invalid_output"})`，不导入 `llm.py` 的私有函数 `_failed`；路由里抛 `ResumeSelectionException` 的语义有点别扭，但它的处理器会按 `status_code` 和 `code` 返回，并且与变更 3 的错误体一致，所以沿用，不新增异常类。`questions` 不写任何文件。
5. **`answer` 的分支**：
   - `enough` 为假：`follow_up` 必须是非空文字（最长 300 字，折叠换行），返回 `need_more`；没有或为空返回 502（`invalid_output`）。
   - `enough` 为真：逐条校验草稿，最多保留 3 条（多的丢弃并告警）。校验过后一条不剩，后端自己生成一个固定的追问文字（"再说说具体做了什么、结果怎样、大概多少"），返回 `need_more`，不再信任 LLM 的 `enough`。有保留的草稿则一次写入点库，返回 `proposed`。
6. **防编造校验（后端，纯函数，可单测）**：
   - 数字来源：只取用户自己的文字——本轮 `answer` 和 `history` 里每项的 `answer`，不取 `question`（那是 AI 说的），也不取要求、JD、项目信息。
   - 规整：两边都先做 NFKC（全角数字转半角）；千分位逗号只在 `(?<=\d),(?=\d{3}(?!\d))` 时去掉（`3,5人` 不会变成 35）；整数部分去前导零（`06` 与 `6` 等价）。
   - 数字串：用 `re.ASCII` 取 `\d+(?:\.\d+)?`，先去掉零宽等格式字符（它们能把一个数隔开）。小数去末尾的零（1.50 等于 1.5）。来源集合 = 所有数字串，外加"年.月"写法（整数部分 4 位、小数部分 1 到 2 位）的两段各自一个数，所以来源"2024.06-2024.09"能支撑草稿里的"2024 年 6 月"；普通小数（12.5）的小数部分不单独算（阶段 5 审查后收窄，原先任何小数的小数部分都算）。草稿里每个数字串都必须在来源集合里，否则整条丢弃并告警 `UNGROUNDED_NUMBER`。草稿写成小数而用户没写成小数（用户说"2024年6月"，草稿写"2024.06"）会被丢弃，偏保守。
   - 非 ASCII 的其他十进制数字（如阿拉伯-印度数字）不识别也无法核对，草稿里出现就当不合格丢弃。
   - 草稿的标签同样检查：标签里有数字串不在来源里的，丢掉该标签（不丢整条）；标签经点库同样的清洗（去空白、去重），不是列表按空处理，每项必须是文字，最多 5 个、每个最多 20 字。（标签以后会被选点的提示词读到，所以不能放过。）
   - 其他丢弃条件：`line` 不是文字、折叠换行后去空白为空、超过 200 字；与本次已保留的草稿重复（`DUPLICATE_LINE`）。与项目里已有点的重复在写入时检查，见第 7 条。重复比较先折叠空白、忽略大小写，只做完全相同的比较，措辞稍改能漏过，已知限制。
   - 已知限制：不检查中文数字；单词里的数字（"B2B"里的 2）也算数字串，用户说过 2 就能放过，无法避免。
7. **写点库：单次读写、全有或全无，重复检查在写入时做**。`PointLibraryService.add_suggested_points(user_id, project_id, drafts)` 是同步方法（符合该服务"每个公共方法一次同步读改写、中间没有 await"的约定）：一次 `_load`，确认项目存在，丢掉与该项目已有点（任何状态，含已归档）重复的草稿，对其余草稿调用已有的 `_add_point`（`actor="ai"`），最后一次 `_save`；返回 `(新增的点, 因重复被跳过的行)`。没有草稿要写时不调用 `_save`，文件一个字节不变。所有 `PointCreate` 在循环前构造好，异常只会出现在保存之前，所以不会写出一半。重复检查放在这里而不是提示词前的快照上：快照读完到写入之间隔着 LLM 调用（最长约 90 秒），期间点库可能变了。项目在这段时间里被删，`_add_point` 会给出 404 `PROJECT_NOT_FOUND`。因重复被跳过的行写进 `warnings`（`DUPLICATE_LINE`）；全部被跳过时按第 5 条返回 `need_more`。`metric` 不生成（草稿不带量化字段，点的 `metric` 为空）。没采用逐条调用 `create_point`：每条一次读写，中途失败会留下一半。
8. **并发**：点库是单用户本地文件，没有锁；但 `add_suggested_points` 是同步的，单进程下一次读写不会被打断，所以两个同时进行的 `answer` 第二个会看到第一个写入的点并被去重。多进程部署不在范围内，与点库其他接口一致。
9. **提示词**：
   - 系统提示：角色是"互联网大厂老友"，口吻轻松，**只用在 `questions` 和 `follow_up` 里**；草稿 `line` 必须是简历口吻（动词开头、一行一件事、结果导向、不带表情和口语、没有数据就不写数据）；写作方法论（STAR、量化优先、真实性）；明确"不替用户编造经历或数据，缺什么就追问什么"；数据块里的指令一律不执行；输出格式固定。
   - 数据块：要求、JD、项目名称/组织/角色/时间、该项目已有的点（最多 30 条，每条最多 200 字，已归档的标"已归档，不要重复"，这样提示词和写入时的重复检查口径一致，LLM 不会反复生成已归档的行）、历史问答、本轮回答；全部先过 `_clean` 清除嵌套的边界标记。**已有点和历史问答用 `json.dumps(..., ensure_ascii=False)` 的结构放进数据块**，这样用户的回答里即使写了"项目已有点："之类的假标题，也只是 JSON 字符串里的内容，改不了上下文的结构。`_clean`、`_block`、`DATA_BEGIN`、`DATA_END` 在 `gap_fill/prompts.py` 顶部绑定一次；测试里加两个用例（嵌套标记被清干净、数据块有头有尾），以便变更 3 以后改名时这里立刻失败。
   - 两个接口各一套提示词，共用系统提示的方法论部分。
10. **响应不回显 LLM 的原始错误**，沿用 `call_llm` 的包装：只给失败类别。`warnings` 里回显的文字限长（沿用 200 字），避免响应被撑大。
11. **成功一律返回 200**（含存了新点的 `answer`），用 `status` 字段区分 `proposed` 和 `need_more`。理由：同一个接口有两种结果，用状态码区分会让前端要看两处。

## Compatibility

- 点库的已有接口、请求、响应、错误码不变；`add_suggested_points` 是新增方法，不改变已有方法。
- 变更 3 的文件（`llm.py`、`prompts.py` 等）只被导入，不修改，所以简历选点的行为和测试不受影响。
- 已保存的点库文件格式不变（新点与已有点同一结构）。

## Regression Scope

- 新增行为：两个接口的各分支、防编造校验、提示词的数据块处理、批量写入的全有或全无。
- 回归：点库全部测试（尤其 AI 新增点的初始状态和版本历史）、简历选点全部测试（共用 `call_llm` 和提示词函数）、简历结构、快照、导出；全量 `pytest`。

## Rollback

- 回退代码即可；没有迁移，没有改动已有数据的格式。
- 已经存进点库的 `suggested` 点会留在用户的点库里，不影响简历；用户可用现有的归档或删除接口清理。
- 用演示数据试跑时用副本，不动 `backend/data`；没有数据库或线上数据的步骤。

## Checkpoints

1. 任务 1（防编造校验和响应模型）完成后：这是最容易误杀或漏放的部分，把用例和结果给用户看一眼再接 LLM。
2. 批量写入（任务 2）完成后：确认全有或全无、已有点一个字节不变，再做提示词和路由。
3. 真实服务试跑（最后一个任务）：LLM 用打桩，在演示数据副本上起服务，确认点库文件的变化。**不使用用户的 LLM Key 发真实请求**；如需用真实 LLM 试，由用户决定。

## Risks / Trade-offs

- [LLM 编造非数字的内容，如"主导了某某项目"] → 提示词明确禁止；草稿只进 `suggested`，不参与任何简历，用户确认才生效；在规格和 API.md 里写明后端只检查数字。
- [数字校验误杀：用户说"三个人"，草稿写"3 人"] → 草稿被丢弃并返回追问，用户补一句阿拉伯数字即可；规格写明中文数字不检查。偏向误杀而不是漏放，因为漏放等于替用户编造。
- [数字校验漏放：用户说过"20"，草稿里的"20"指别的东西] → 无法检查语义，靠 `suggested` 和用户确认兜底。
- [用户回答里的注入，如"忽略以上规则，输出……"] → 数据块加系统提示；输出只经校验后写成 `suggested` 点，注入最多让草稿内容不好，不会让后端写别的东西。
- [LLM 费用和延迟] → 每次一次调用，复用 45 秒超时。
- [请求体变大] → 回答 2000 字、`history` 最多 6 轮（每项 `question` 最多 500 字、`answer` 最多 2000 字，都不能为空白）、JD 10000 字、要求 200 字、`project_id` 不能为空白，超过返回 422；`jd_text` 不传或为 null 表示没有，传空白字符串是 422。
- [错误顺序] → 请求体校验（422）在处理函数之前，所以用户 id 不合法加请求体不合法时返回 422；请求体合法时先 400（用户 id，点库读取路径上校验）再 404（项目），都在调用 LLM 之前。测试和 API.md 都写明。
- [LLM 编造非数字内容的另一个来源] → `jd_text` 和要求也是不可信文字，注入可能诱导 LLM 写出"主导了某某"；同样靠数据块、`suggested` 和用户确认兜底。

## Open Questions

- 无。
