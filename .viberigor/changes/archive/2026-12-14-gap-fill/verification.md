# 验证记录：gap-fill

任务起点提交：cb5d1a6

## 任务验证

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `pytest -q tests/test_gap_fill.py`；全量 `pytest -q tests` | 通过（17 个新测试）；全量 521 passed | 实现前测试在收集阶段因 gap_fill 模型模块不存在而报错（红）。已有旧模型 GapFillRequest/GapFillResponse（旧的 resume_gen 接口在用），所以新模型命名为 GapQuestions*/GapAnswer*/LLMGap*，避免冲突；设计里写的 LLMQuestions/LLMAnswer 对应 LLMGapQuestions/LLMGapAnswer。 |
| 1.2 | `pytest -q tests/test_gap_fill.py`；全量 `pytest -q tests`；`python -m compileall -q app tests` | 通过（本文件共 82 个）；全量 586 passed | 实现前测试在收集阶段因 validation 模块不存在而报错（红）。数字规则用例覆盖评审给的各种输入。同时在点库服务里新增公共函数 line_key（折叠空白、忽略大小写），草稿去重和任务 2.1 的写入时去重共用。检查点 1 在此停下给用户看。 |
| 2.1 | `pytest -q tests/test_gap_fill_store.py`；全量 `pytest -q tests`；`python -m compileall -q app tests` | 通过（12 个新测试）；全量 598 passed | 实现前 11 个用例失败（方法不存在）。方法签名定为 add_suggested_points(user_id, requests: List[PointCreate])，只接受 actor=ai，返回（新增的点，因重复被跳过的行）；设计里写的 (user_id, project_id, drafts) 改成按请求各自带项目。有 2 个失败是我的测试输入写错（中文里没有内部空格），改测试，没有改实现。检查点 2 在此停下。 |
| 3.1 | `pytest -q tests/test_gap_fill.py -k prompt`；全量 `pytest -q tests`；`python -m compileall -q app tests` | 通过（本文件共 90 个）；全量 606 passed | 实现前测试在收集阶段因 prompts 模块不存在而报错（红）。整个上下文（要求、JD、项目、已有点、历史、回答）放进一个数据块里的 JSON 对象，比设计里“已有点和历史用 JSON”更彻底；测试从数据块里解析出 JSON 来断言，并有一个测试守住与变更 3 辅助函数的耦合。 |
| 3.2 | `pytest -q tests/test_gap_fill.py`；全量 `pytest -q tests`；`python -m compileall -q app tests` | 通过（本文件共 129 个）；全量 645 passed | 实现前测试在收集阶段因 service 模块不存在而报错（红）。全部 HTTP 测试用 FakeGapLLM 打桩，没有真实 LLM；没配 Key 的 503 用不打桩的真实调用；上游失败的用例打桩 create_instructor_response_async，并断言响应里没有上游原始文字。“建议点不进简历”的测试一开始是空测试（没有档案，结构接口不会返回内容），补了对照（已确认的点会出现）后才算数。设计里的 invalid_output 由本模块自己构造；service 增加 NO_DRAFTS 告警（信息够但没给草稿）。 |
| 4.1 | 真实服务（演示数据副本，端口 8767，LLM 打桩）：questions、answer 的够/不够/编数字/重复、422/404/400；`git status --short backend/data`；全量 `pytest -q tests` | 通过；backend/data 无改动；全量 645 passed | 读了全部返回。questions 只返回 3 个追问（换行折成空格）；不够和编数字（UNGROUNDED_NUMBER，回到固定追问）、再次提交同样的回答（两条 DUPLICATE_LINE）都没有改任何文件；够了的那次只改了点库文件，点库里多出 2 个 suggested/ai 的点，原有的 confirmed 点还在。422、404、400 符合规格。没有用真实 LLM，没有用 Key，所以没配 Key 的 503 只由 pytest 的路由测试覆盖。试跑后只停了自己起的服务（任务 b8nc9vow2）。观察：全部草稿都重复时返回的是通用追问文字，对用户不太贴切，只记录，不在本变更里改。 |

## 规格一致性

## Verification Report: gap-fill

| Dimension | Status |
|---|---|
| Completeness | 6/6 任务已勾选；`gap-fill` 8 条 ADDED 需求都找到实现；无 MODIFIED、REMOVED、RENAMED |
| Correctness | 8/8 条需求有对应代码，35 个场景逐个对照过测试，均有覆盖 |
| Coherence | 设计的 11 项决策都已遵循；3 处与设计的出入（见下）已同步回设计、规格或 API.md |

本检查只读文件和搜索代码，没有运行测试；测试结果见“任务验证”和“回归”。

| 需求 | 实现 | 测试 |
|---|---|---|
| 追问接口 | `service.ask`、`validation.clean_questions`、`routes/gap_fill.py` | `test_questions_*`、`test_route_questions_*` |
| 回答接口 | `service.answer`、`validation.clean_follow_up` | `test_route_answer_*`、`test_follow_up_*` |
| 请求校验与错误顺序 | `models/gap_fill.py`、`service._project_context` | `test_model_*`、`test_route_bad_bodies_are_422_before_any_llm_call`、`test_route_bad_answer_bodies_are_422`、`test_route_invalid_user_id_*` |
| 防编造校验 | `validation.digits_grounded`、`_source_numbers` | `test_digits_grounded_*`、`test_drafts_ungrounded_*`、`test_drafts_numbers_in_questions_*`、`test_drafts_tags_with_unsupported_numbers_*` |
| 草稿的行与标签 | `validation.clean_drafts`、`_clean_tags` | `test_drafts_*` |
| 写入点库 | `PointLibraryService.add_suggested_points` | `tests/test_gap_fill_store.py` 全部、`test_route_answer_enough_stores_suggested_points`、`test_route_answer_project_deleted_during_the_llm_call_is_404`、`test_route_touches_only_the_point_library_file` |
| 提示词安全与上下文 | `prompts.py` | `test_prompt_*`、`test_route_questions_prompt_has_the_project_*`、`test_route_injection_in_the_answer_*` |
| LLM 失败 | 复用 `call_llm`；`validation.invalid_output` | `test_route_without_an_api_key_is_503_*`、`test_route_upstream_failure_is_502_*`、`test_route_llm_exception_from_the_wrapper_is_passed_through` |

### CRITICAL
无。

### WARNING
1. 规格的“草稿全部不合格”场景写“`warnings` 写明每条被丢弃的原因”，而代码里 `warnings` 最多 10 条（审查后加的上限）。已修复规格：补了告警上限和一个“告警太多”场景，API.md 也有 `MORE_WARNINGS`。

### SUGGESTION
1. `add_suggested_points` 的签名是 `(user_id, requests: List[PointCreate])`，设计里写的是 `(user_id, project_id, drafts)`；行为一致，设计的“Decisions 7”没有改，以实际代码和任务验证里的说明为准。
2. 3 条上限先于“与已有点重复”的检查：前 3 条草稿都与已有点重复、第 4 条是新的时，第 4 条也被丢弃，返回 `need_more`。这与规格字面一致（“只存前 3 条”），审查提出但不处理。
3. 全部草稿都重复时返回通用追问文字，对用户不太贴切；以后可以改成单独的提示。

### Assessment
No critical issues（1 warning 已修复，3 suggestion）。本检查不含运行测试。

## 回归

- 全量 `cd backend && ./venv/Scripts/python -m pytest -q tests`：658 passed（变更前 423 + 变更 5 的 81 = 504 为本变更起点；新增 154 个）。
- 静态检查 `python -m compileall -q app tests`：通过。
- 提交信息检查 `sh tools/check-commit-msg.sh --range cb5d1a6..HEAD`：退出码 0。
- 对变更 diff 的密钥扫描：无发现；`git diff cb5d1a6..HEAD --stat -- backend/data` 无改动；`git status --short backend/data` 为空。
- 现有的点库、简历选点、结构、快照、导出测试全部仍通过。

## 代码审查

由没有参与开发的子 agent 独立审查（只给代码和规格，不给结论），读代码并运行了探测脚本。结论：没有重要问题；错误顺序、写入的原子性、提示词隔离、对奇怪 LLM 输出不崩溃、对现有模块没有破坏，都核对过。

| 发现 | 处理 |
|---|---|
| 小数的小数部分都算独立数字：用户说“12.5%”，草稿写“5 人”会通过（防编造的漏洞） | 已修复：只有“年.月”写法（4 位.1 到 2 位）的两段才各算一个数；写了失败的测试，规格、设计、API.md 同步 |
| 零宽字符能把数字隔开或藏起来 | 已修复：比较前去掉格式字符；写了失败的测试 |
| 小数末尾的零导致 `1.50` 与 `1.5` 被当成不同的数 | 已修复：去小数末尾的零 |
| `points: null` 会被当成无效输出变成 502，而不是 `need_more` | 已修复：null 当空列表；写了失败的测试 |
| 控制字符（NUL、制表符）会存进点里 | 已修复：折叠换行和制表符，去掉其他控制字符 |
| `warnings` 没有上限 | 已修复：最多 10 条加一条 `MORE_WARNINGS`；规格、API.md 同步 |
| 提示词的测试里有一个永远不会失败的断言 | 已修复：改成断言整个上下文是一行 JSON |
| 3 条上限先于重复检查 | 按规格字面接受，见上面的 suggestion |
| API.md 漏写了追问返回条数、不够却没追问返回 502 | 已补 |
| `include_router` 写在 `__all__` 之后 | 已移到前面 |

## 验收证据

| # | 验收标准 | 证据 |
|---|---|---|
| 1 | 追问：2 到 3 个、只读、不足 502 | `test_questions_*`、`test_route_questions_returns_the_llm_questions_and_writes_nothing`、`test_route_questions_keep_the_first_three`、`test_route_questions_with_unusable_output_is_502_invalid_output` |
| 2 | 追问的上下文：项目和已有点，没有别的项目，JD 可选 | `test_prompt_questions_messages_carry_*`、`test_prompt_jd_is_optional_*`、`test_route_questions_prompt_has_the_project_and_not_other_projects`、`test_route_questions_jd_is_optional_and_reaches_the_prompt` |
| 3 | 回答够了：存成 suggested 点，已有点不变 | `test_route_answer_enough_stores_suggested_points`、`tests/test_gap_fill_store.py`（`test_adds_suggested_ai_points_with_history`、`test_existing_points_and_history_are_equal_as_json_afterwards`）、`test_route_answer_suggested_points_do_not_enter_any_resume` |
| 4 | 回答不够：need_more，点库不变 | `test_route_answer_not_enough_returns_the_follow_up_and_writes_nothing`、`test_route_answer_not_enough_without_a_follow_up_is_502` |
| 5 | 防编造；空、过长、重复被丢；标签里的数字 | `test_digits_grounded_*`、`test_drafts_*`、`test_route_answer_all_drafts_dropped_falls_back_to_a_fixed_follow_up`、`test_route_answer_duplicates_of_existing_points_are_skipped_with_a_warning` |
| 6 | 标签清洗，非列表按空 | `test_drafts_tags_rules`、`test_drafts_tags_that_are_not_a_list_count_as_none` |
| 7 | 校验：422/400/404，不调 LLM 不写点库 | `test_route_bad_bodies_are_422_before_any_llm_call`、`test_route_bad_answer_bodies_are_422`、`test_route_invalid_user_id_is_400_and_unknown_project_is_404`、`test_route_invalid_user_id_with_an_invalid_body_is_422_first` |
| 8 | 提示词安全 | `test_prompt_user_text_cannot_forge_the_block_or_its_structure`、`test_route_injection_in_the_answer_only_ever_yields_validated_suggested_points`、`test_prompt_system_messages_state_the_rules` |
| 9 | LLM 失败：503、502，不写点库，不回显上游文字 | `test_route_without_an_api_key_is_503_and_writes_nothing`、`test_route_upstream_failure_is_502_without_the_upstream_text`、`test_route_llm_exception_from_the_wrapper_is_passed_through` |
| 10 | 写入安全：全有或全无，不碰别处 | `test_a_failure_before_saving_leaves_the_file_alone`、`test_a_single_save_for_the_whole_batch`、`test_nothing_to_write_does_not_touch_the_file`、`test_route_touches_only_the_point_library_file`、`test_route_answer_project_deleted_during_the_llm_call_is_404` |
| 11 | pytest 覆盖、不用 Key、原有测试通过、API.md | 全量 658 passed；测试里 LLM 全部打桩；API.md 第 12 节 |

真实服务试跑（任务 4.1）：打桩 LLM，在演示数据副本上跑了追问、够/不够/编数字/重复和错误码，读过返回，只有“够了”的那次改了点库文件，`backend/data` 无改动。

## 交付

### 变更说明（本项目没有 CHANGELOG，记在这里）

- 新增 Gap 补点追问：`POST /api/gap-fill/{user_id}/questions` 给出追问，`POST /api/gap-fill/{user_id}/answer` 判断信息够不够，够就把补点草稿存进点库（`suggested`、来源 `ai`），不够就再追问。服务端不存对话。
- 草稿里的数字必须出自用户自己的话，否则整条丢弃；写入点库一次读写、全有或全无，不改已有的点；任何 LLM 失败都不写点库。
- 点库新增 `add_suggested_points`；规格：新增 `gap-fill`；`backend/API.md` 新增第 12 节。

### 规格同步

- `.viberigor/specs/gap-fill/spec.md`：新建，8 条需求、35 个场景。
- 同步后的自检：无增量标题残留，每条需求都有 SHALL 或 MUST 和带 WHEN/THEN 的场景，需求名无重复，需求名与增量规格逐条一致。

### PR 描述

草稿在会话的临时目录里（`pr-gap-fill.md`），推送前和用户确认。

### 范围外问题

本任务没有新记范围外问题。I-002 到 I-011、I-013、I-014 仍待用户决定是否提交到问题跟踪系统。
