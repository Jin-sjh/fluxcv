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
