# 验证记录：resume-structure

任务起点提交：4959fc4

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `pytest -q tests/test_point_api.py tests/test_point_migration.py -k type`；全量 `pytest -q tests` | 通过；全量 114 passed | `test_api_project_type_work_and_research`、`test_split_keeps_work_and_research_type` 修复前失败；`test_api_project_type_rejects_unknown` 属于约束测试，旧规则下已经通过，没有看到它失败；点库原有 100 个测试未改 |
| 1.2 | `pytest -q tests/test_resume_profile.py -k model`；全量 `pytest -q tests` | 通过；全量 125 passed | 9 个模型测试修复前失败（其中 1 个是 KeyError 而不是断言失败）；“旧格式档案仍可构造”属于约束测试，修复前就通过 |
| 1.3 | `pytest -q tests/test_resume_profile.py -k read`；`pytest -q tests/test_characterization.py`；全量 `pytest -q tests` | 通过；特征测试 11 passed；全量 128 passed | `test_read_new_fields_after_reload` 修复前失败；“旧文件缺新字段”和“脏数据容错”两个测试在实现前就通过（当时还没读取新字段），属于约束测试，没有看到它们失败 |
