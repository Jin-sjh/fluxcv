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
