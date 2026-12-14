# 验证记录：two-layer-selection

任务起点提交：646d559

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `pytest -q tests/test_resume_selection.py -k "model or exception"`；全量 `pytest -q tests` | 通过；全量 209 passed | 实现前整个测试文件因导入不存在的模块而在收集阶段报错，不是断言失败（模块还不存在，按规则先报错再实现）；`test_exception_is_turned_into_http_response` 临时往 app 上挂一条探针路由，用完立即移除 |
| 1.2 | `pytest -q tests/test_resume_selection.py -k candidates`；全量 `pytest -q tests` | 通过；全量 214 passed | 实现前测试在收集阶段因模块不存在而报错；测试用手工构造的结构，不依赖点库 |
