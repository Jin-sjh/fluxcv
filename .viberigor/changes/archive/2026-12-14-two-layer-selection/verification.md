# 验证记录：two-layer-selection

任务起点提交：646d559

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `pytest -q tests/test_resume_selection.py -k "model or exception"`；全量 `pytest -q tests` | 通过；全量 209 passed | 实现前整个测试文件因导入不存在的模块而在收集阶段报错，不是断言失败（模块还不存在，按规则先报错再实现）；`test_exception_is_turned_into_http_response` 临时往 app 上挂一条探针路由，用完立即移除 |
| 1.2 | `pytest -q tests/test_resume_selection.py -k candidates`；全量 `pytest -q tests` | 通过；全量 214 passed | 实现前测试在收集阶段因模块不存在而报错；测试用手工构造的结构，不依赖点库 |
| 1.3 | `pytest -q tests/test_resume_selection.py -k prompt`；全量 `pytest -q tests` | 通过；全量 223 passed | 实现前测试在收集阶段因 `prompts` 模块不存在而报错；实现后第一次运行即全部通过。三段提示词的措辞要在 CP1 由用户审阅，测试只证明约束短语、数据块、数量上限和别名都在 |
| 1.4 | `pytest -q tests/test_resume_selection.py -k "requirements or layer1"`；全量 `pytest -q tests` | 通过；全量 245 passed | 实现前测试在收集阶段因 `validation` 模块不存在而报错；实现后第一次运行即全部通过。约束类用例（扩展字段被容忍、恰好 12 条不告警）在实现前无法运行，没有“先失败”的记录 |
| 1.5 | `pytest -q tests/test_resume_selection.py -k "layer2 or uncovered or assemble"`；全量 `pytest -q tests` | 通过；全量 281 passed | 实现前测试在收集阶段因函数不存在而报错。实现后第一次运行 19 个失败，原因都是测试夹具：它选了 3 个项目、却只给 2 个项目组，于是出现了本来就该有的 PROJECT_WITHOUT_POINTS 告警；改的是夹具（默认只选 p1，需要多个项目的用例显式传 select），实现没改。同时把 1.1 的 `LLMPointPick.requirements` 从 `List[Any]` 放宽为 `Any`：spec 要求“不是列表时按空处理”，原来的类型会让整个点被判为格式错误 |
| 1.3 补充 | `pytest -q tests/test_resume_selection.py -k header`；全量 `pytest -q tests` | 通过；全量 282 passed | CP1 渲染提示词时发现项目标题会重复组织名（“阿里巴巴（阿里巴巴 | …）”）；先写测试（失败），再改 `_project_header`：组织名与项目名相同时不再重复 |
| 2.1 | `pytest -q tests/test_resume_selection.py -k call_llm`；全量 `pytest -q tests` | 通过；全量 292 passed | 实现前测试在收集阶段因 `llm` 模块不存在而报错；实现后第一次运行 1 个失败：LLM 返回的是 JSON 数组而不是对象，被归成 upstream_error，应为 invalid_output，已补上判断。失败类别靠匹配 `llm_service` 抛出的异常文字区分（它没有区分校验失败和上游错误），这是个脆弱点，文字变了测试会失败 |
| 2.2 | `pytest -q tests/test_resume_selection.py -k service`；全量 `pytest -q tests` | 通过；全量 304 passed | 实现前测试在收集阶段因 `service.select` 不存在而报错；实现后第一次运行 1 个失败，是测试自己的问题：点库接口不能直接创建 suggested 状态的点（只允许 draft、confirmed、locked），改用 draft 表示“未确认的点不是候选”，实现没改。没有候选和场景错误的用例验证了 LLM 调用次数为 0 |
| 2.3 | `pytest -q tests/test_resume_selection.py`（含 route 用例）；全量 `pytest -q tests`（含特征测试 11 个） | 通过；全量 316 passed | 实现前 12 个 route 用例按预期失败（路由不存在），实现后全部通过；422、400、503、502 都经真实 HTTP 走过；503 用例不打桩，走真实的 `call_llm`；只读用例比较整个 DATA_DIR 的哈希，成功和 LLM 失败各一次，前后一致 |
| 2.4 | 演示数据副本 + 确定性的假 LLM：`cp2_sel_server.py`（fake）、`cp2_sel_trial.py`；不打桩再调一次 `cp2_sel_503.py`（均在 scratchpad，不进仓库） | 5 个演示用户 × 3 个场景共 15 次调用全部 200；不打桩 503 LLM_NOT_CONFIGURED；bad.id 400、空白 JD 422；整个数据目录哈希前后一致；`git status --short backend/data` 为空 | 用的是假 LLM，只证明接口链路、别名映射、校验丢弃（故意给的 p99 和重复点都被丢并产生 UNKNOWN_PROJECT、DUPLICATE_POINT 告警）、覆盖计算和只读，没有验证真实模型的选择质量。试跑中发现：不存在的用户返回 400 NO_CANDIDATE_POINTS 而不是 404，与变更 2 的简历结构接口行为一致，未改；第一次试跑脚本把文件名当用户 id、一次 curl 在 Windows 下中文编码出错，都是试跑脚本的问题，改脚本后重跑，服务按任务号停掉 |
| 3.1 | 逐项对照 `routes/resume_selection.py`、`models/resume_selection.py`、`exceptions.py`、`llm.py`、`validation.py`、`service.py`；全量 `pytest -q tests` | 路径、请求体约束、响应字段、9 个告警码、2 个提示码、6 个错误码、45 秒超时、2 次尝试、12 条要求上限、300 字理由上限均与代码一致；全量 316 passed | 只改文档，没有新增测试。在 `API.md` 新增第 9 节，点库摘要仍是第 8 节，未重排编号 |

## 规格一致性

按 `vr-spec-verify` 的检查项对照 `tasks.md`、`specs/resume-selection/spec.md`、`design.md` 和代码，只读文件、不运行测试。

| 维度 | 状态 |
|---|---|
| Completeness | 10/10 个任务已勾选；9 条 ADDED 要求全部在代码里找到实现 |
| Correctness | 9/9 条要求有实现；45 个场景都有对应测试（含审查后补的“恰好 4 个点”边界） |
| Coherence | 10 条设计决定都已遵循 |

**CRITICAL**：无。

**WARNING**
- 设计与规格的措辞不一致：设计写“去掉首尾空白后完全相等”，规格写“完全相等”，代码和测试按设计。已把规格改成与设计一致（`specs/resume-selection/spec.md` 的第二层选描述一条）。
- 第二层把所有点都丢光时，响应是 200、`modules` 为空，但 `hints` 为空，只有 `PROJECT_WITHOUT_POINTS` 之类的告警；规格只规定第一层为空时给 `NOTHING_SELECTED`。这是规格没覆盖的缺口，不修，留给用户确认，见“未覆盖的范围”和小结。

**SUGGESTION**
- 第一层先判理由、再判别名：别名不存在而理由也为空时告警码是 `MALFORMED_ITEM` 而不是 `UNKNOWN_PROJECT`。丢弃结果一致，只是码不同。
- `clean_requirements` 先去重再截断到 200 字符，前 200 字相同的两条长要求截断后会重复。规格没规定，影响很小。

结论：没有 CRITICAL；两个 WARNING 一个已处理、一个留给用户确认。

## 回归验证

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|
| 静态检查 | `python -m compileall -q app tests`（环境没有 pyflakes，项目也没有后端静态检查命令） | 无输出，通过 | 0 | 无 |
| 单元 | `pytest -q tests/test_resume_selection.py` | 129 passed（审查修复后） | 0 | 无 |
| 集成 | 同上文件里的 service、route 用例（经 TestClient 走真实 HTTP，LLM 打桩；503 用例走真实 `call_llm`） | 通过 | 0 | 无 |
| 兼容性回归 | `pytest -q tests`（含特征测试 11 个、点库、迁移、档案、简历结构） | 322 passed | 0 | 无 |
| 端到端 | 见 QA：演示数据副本 + 假 LLM 起真实服务，5 用户 × 3 场景 | 全部 200 | 0 | 无 |
| 性能与安全 | 数据块标记注入、告警回显限长、上游错误不外泄、不读写 `backend/data`、diff 里没有密钥形态的字符串 | 通过（审查发现两处问题，已修） | 0 | 无 |
| 提交信息 | `sh tools/check-commit-msg.sh --range 646d559..HEAD` | 通过，退出码 0 | 0 | 无 |

没有运行：性能压测（接口耗时取决于外部 LLM，本变更没有性能验收条件）；CI（项目没有 CI）。注意：同时跑多个 pytest 时整套耗时会从约 5 秒涨到 1–2 分钟，是机器忙，不是用例变慢。

## 审查

由全新上下文的子代理只读审查 `646d559..HEAD` 的 `backend` 改动。逐条核实后处理如下。

| 意见 | 来源 | 处理 |
|---|---|---|
| 数据块边界清洗只替换一遍，`<<<DATA_<<<DATA_END>>>END>>>` 这样的嵌套写法可拼回边界标记，造成提示词注入 | 审查 | 属实，已修：`_clean` 循环删到稳定；先加 3 个嵌套用例（失败）再改。后端只认候选别名和合法编号，所以此前也不能引入点库外的内容 |
| `_classify` 靠文字里是否含 `not configured` 判 503，上游错误碰巧带这几个字会误判 | 审查 | 属实，已修：`call_llm` 开头已经检查过 Key，这个分支多余，删掉；先加用例（失败）再改 |
| 告警里回显 LLM 的别名和编号，没有长度限制 | 审查 | 属实，已修：`warn` 把消息限在 200 字符；先加用例（失败）再改 |
| `test_prompt_requirements_puts_jd_in_data_block` 的断言带 `or`，几乎不会失败 | 审查 | 属实，已改成精确断言 |
| `LOW_POINT_COVERAGE` 边界值 4 没有测 | 审查 | 已补用例 |
| 规格与设计对要求编号去空白的措辞不一致 | 审查 | 已统一，见“规格一致性” |
| 第二层全部丢光时 `hints` 为空，用户只看到空结果 | 审查 | 属实，但是规格没规定的行为，补 hint 会改变对外行为。不修，留给用户确认 |
| 45 秒总预算与重试前的等待叠加，第一次耗时长时第二次尝试很难生效，失败类别可能被报成 `timeout` | 审查 | 属实，是 `design.md` 已接受的预算。不改，留给用户确认 |
| 其余小点：第一层告警码顺序、先去重再截断、候选无数量上限、第二层点内容里的换行没有折叠、`_digest` 只比较文件内容、日志里仍有上游原文 | 审查 | 不影响结果正确性或已在设计里接受，不改，记入“未覆盖的范围” |

## QA

这是纯后端接口，没有页面，没做浏览器验证。用真实使用方式代替：在 `backend/data` 的副本上起真实服务（uvicorn），把 LLM 调用换成确定性的假实现，对 5 个演示用户、3 个场景各调一次，共 15 次，再测错误路径。

- 15 次全部返回 200；假 LLM 故意给的不存在项目 p99 和重复点都被丢弃，并出现 `UNKNOWN_PROJECT`、`DUPLICATE_POINT` 告警；未覆盖要求为 R3、R4。
- 不换成假实现、也不配 Key 时返回 503 `LLM_NOT_CONFIGURED`。
- `bad.id` 返回 400，空白 JD 返回 422，不存在的用户返回 400 `NO_CANDIDATE_POINTS`（与简历结构接口一致，不是 404）。
- 整个数据目录的哈希前后一致；`git status --short backend/data` 为空。
- 试跑用的服务都按任务号停掉了。
- 审查修复只动了提示词清洗、告警长度和失败分类，之后重跑了全量 pytest（322 passed），没有重跑这次试跑。

## 验收条件

| 验收条件 | 证据 | 结论 |
|---|---|---|
| 1 场景、默认场景、`SCENARIO_REQUIRED`、非法场景 422、`INVALID_USER_ID`、空白 JD 422 且不调 LLM | `test_route_validation_errors_are_422_and_call_nothing`、`test_route_invalid_user_id_is_400`、`test_route_scenario_required_and_default_scenario`、`test_service_scenario_required_and_default_scenario`、`test_service_invalid_user_id_calls_nothing`、`test_model_request_rejects_invalid` | 通过 |
| 2 没有候选 400 `NO_CANDIDATE_POINTS` 且不调 LLM；1–4 个点给 `LOW_POINT_COVERAGE` | `test_service_no_candidates_is_400_and_calls_nothing`、`test_service_points_only_in_hidden_types_is_400_and_calls_nothing`、`test_route_no_candidates_is_400`、`test_service_low_coverage_hint`（3 个点）、`test_service_exactly_four_points_is_low_coverage`、`test_service_enough_candidates_has_no_low_coverage_hint`（5 个点） | 通过 |
| 3 候选只含 confirmed 或 locked 的点 | `test_service_unconfirmed_points_are_not_candidates`（草稿点不出现在提示词里）。suggested、archived 点的过滤由变更 2 的简历结构保证，其测试在 `test_resume_structure.py`；本变更的测试没有单独造这两种状态的点，因为点库接口不能直接创建 suggested 的点 | 通过 |
| 4 第一层只能选候选项目，不存在的被丢弃并告警 | `test_layer1_unknown_alias_is_dropped_with_warning`、`test_layer1_duplicate_keeps_first`、`test_layer1_malformed_item_is_dropped_with_warning`、`test_layer1_valid_picks_keep_candidate_order_not_llm_order`；QA 里的 p99 | 通过 |
| 5 第二层只能选该项目的点，不存在、别的项目、重复的被丢弃；顺序与 LLM 一致；点全被丢弃的项目不出现 | `test_layer2_points_keep_llm_relevance_order`、`test_layer2_unknown_point_is_dropped_with_warning`、`test_layer2_point_in_wrong_project_is_dropped`、`test_layer2_duplicate_point_keeps_first_across_groups`、`test_layer2_all_points_of_a_project_dropped_means_project_absent`、`test_layer2_project_without_points_is_dropped_with_warning` | 通过 |
| 6 每个入选项目和点带理由；点带对应要求，且必须出自 JD 解析结果 | `test_layer2_requirement_ids_must_match_exactly`、`test_layer2_requirements_not_a_list_count_as_empty`、`test_layer2_malformed_point_is_dropped`、`test_layer1_reason_is_truncated_to_300_chars`、`test_layer2_reason_truncated`、`test_route_success_response_has_every_field` | 通过 |
| 7 `uncovered_requirements` 由入选点算出，全覆盖时为空 | `test_uncovered_only_counts_kept_points`、`test_uncovered_dropped_point_does_not_cover`、`test_uncovered_empty_when_everything_covered_and_all_when_nothing_kept`；QA 里的 R3、R4 | 通过 |
| 8 LLM 失败返回明确错误码，不返回部分结果，不降级 | `test_call_llm_without_key_is_503`、`test_call_llm_upstream_error_hides_the_original_text`、`test_call_llm_invalid_output`、`test_call_llm_timeout`、`test_service_layer2_failure_raises_without_partial_result`、`test_service_no_usable_requirements_stops_after_the_first_call`、`test_route_llm_failure_is_502_with_category_only` | 通过 |
| 9 接口不写任何文件 | `test_route_is_read_only_on_success_and_on_failure`（整个数据目录哈希，成功和失败各一次）；QA 里的哈希和 `git status --short backend/data` | 通过 |
| 10 pytest 覆盖且 LLM 全部打桩；特征测试通过；`API.md` 补上接口 | 全量 322 passed，特征测试 11 个在内；业务测试打桩 `service.call_llm`，`call_llm` 本身用假的 `get_async_openai_client`，测试里没有真实 Key，不访问网络；`backend/API.md` 第 9 节已逐项对照代码 | 通过 |

## 未覆盖的范围

- **真实 LLM 的选择质量没有验证**：全部测试和试跑用的是桩或假 LLM。三段提示词是否让真实模型选得准、理由是否自然、“宁少勿多”是否被遵守，要用真实 Key 试跑才知道。未经用户同意没有使用用户的 Key。
- 第二层全部丢光时 `hints` 为空（上面的 WARNING），待用户决定是否补一个 hint。
- 45 秒总预算与重试等待叠加：慢模型下“最多 2 次尝试”可能只剩 1 次，失败类别可能报成 `timeout`。设计已接受，待用户决定是否改成每次尝试单独计时。
- 候选项目和点的数量没有上限：点库很大时第二层提示词可能超出上游上下文，表现为 502 `upstream_error`，没有更明确的提示。
- 点内容里的换行在第二层提示词里没有折叠，可以伪造一行点标记；后端校验兜底，不影响结果。
- 日志里仍会有上游错误原文（可能带鉴权信息）；响应里没有。设计已接受。
- 失败类别靠匹配 `llm_service` 的异常文字区分，文字变了测试会失败。
- 前端没有接入这个接口（本变更只做后端），`frontend/src/types/` 没有改动。

## 交付

变更说明（项目没有 CHANGELOG，写在这里）：

- **新增接口** `POST /api/resume-selection/{user_id}`：给一份 JD，按简历场景从用户已确认的经历点里先选经历、再选每段经历里的描述，每一项带命中理由，并列出 JD 里没有被任何入选描述覆盖的要求。接口只读，不保存结果，不改点库。
- **会调用 LLM，产生费用**：每次请求约 3 次调用，单次超时 45 秒，最多尝试 2 次。需要配置 `FLUXCV_API_KEY`；没配置时返回 503，LLM 失败时返回 502，没有降级结果，也不返回部分结果。
- **选择偏保守**：结果可以很少甚至为空，不会为了凑数补点；LLM 返回的不存在的项目、点、要求编号会被后端丢弃，并在 `warnings` 里说明。
- **升级注意**：没有现有接口、数据文件或配置项被改动，无需迁移。前端暂未接入，`frontend/src/types/` 没有改动。接口说明见 `backend/API.md` 第 9 节。
- **局限**：真实 LLM 下的选择质量还没有验证过；第二层把点全部丢光时，响应里没有专门的提示，只有告警。

| 步骤 | 状态 | 链接或说明 |
|---|---|---|
| 正式规格已同步 | 已完成 | 新建 `.viberigor/specs/resume-selection/spec.md`：9 条要求、45 个场景，与变更里的规格一致 |
| PR | 分支已推送，PR 待用户创建 | 用户同意后推送到 `origin/feat/two-layer-selection`；`gh` 未安装，PR 由用户在 GitHub 创建 |
| 合并 | 待 PR | |
| 发布 | 未做 | 项目没有发布流程，本变更只是后端新增接口 |
| 发布后验证 | 未做 | 同上 |

本任务记下的范围外问题：无。遗留的 I-002 至 I-011 仍全部暂缓，将在推送和 PR 之后再问用户。

