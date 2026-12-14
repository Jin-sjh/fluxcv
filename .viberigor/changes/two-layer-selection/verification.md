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
