# 验证记录：resume-structure

任务起点提交：4959fc4

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `pytest -q tests/test_point_api.py tests/test_point_migration.py -k type`；全量 `pytest -q tests` | 通过；全量 114 passed | `test_api_project_type_work_and_research`、`test_split_keeps_work_and_research_type` 修复前失败；`test_api_project_type_rejects_unknown` 属于约束测试，旧规则下已经通过，没有看到它失败；点库原有 100 个测试未改 |
| 1.2 | `pytest -q tests/test_resume_profile.py -k model`；全量 `pytest -q tests` | 通过；全量 125 passed | 9 个模型测试修复前失败（其中 1 个是 KeyError 而不是断言失败）；“旧格式档案仍可构造”属于约束测试，修复前就通过 |
| 1.3 | `pytest -q tests/test_resume_profile.py -k read`；`pytest -q tests/test_characterization.py`；全量 `pytest -q tests` | 通过；特征测试 11 passed；全量 128 passed | `test_read_new_fields_after_reload` 修复前失败；“旧文件缺新字段”和“脏数据容错”两个测试在实现前就通过（当时还没读取新字段），属于约束测试，没有看到它们失败 |
| 1.4 | `pytest -q tests/test_resume_profile.py`；全量 `pytest -q tests`；`git diff --exit-code 4959fc4 -- backend/tests/test_characterization.py backend/tests/conftest.py` | 通过：21 passed，全量 135 passed，特征测试和 conftest 无差异 | 6 个保存测试修复前失败；`test_save_explicit_courses_replace_old` 在实现前就通过（旧代码本来就整体替换），属于约束测试。实现中发现 `created_at`、`updated_at` 只存在内存里，重启后会丢失，这是现有行为；测试比较时排除这两个字段，spec 措辞改为“除这两个字段外相同” |
| 2.1 | `pytest -q tests/test_resume_structure.py -k template`；全量 `pytest -q tests`；带 lifespan 启动一次 TestClient | 通过：6 passed，全量 141 passed；启动时日志列出三个场景 | 先建空的 `load_templates` 存根，6 个测试以断言失败后再实现；模板在 lifespan 里加载，配置无效会导致启动失败 |
| 2.2 | `pytest -q tests/test_resume_structure.py -k scenarios_api`；全量 `pytest -q tests` | 通过：2 passed，全量 143 passed | 路由不存在时 2 个测试失败，实现后通过 |
| 2.3 | `pytest -q tests/test_resume_structure.py -k timeline`；全量 `pytest -q tests` | 通过：18 passed，全量 161 passed | 先建存根，15 个测试以断言失败后再实现（3 个“识别不出”的用例对存根也成立）；第一次全量跑时，2.3 的测试辅助函数和 2.1 的 `_order` 重名，覆盖了后者，导致 2.1 的测试失败。属于测试自身的错误，改名后全部通过 |
| 2.4 | `pytest -q tests/test_point_library.py -k snapshot`；全量 `pytest -q tests` | 通过：3 passed，全量 164 passed | 先建返回空值的存根，`test_snapshot_returns_all_projects_and_points` 以断言失败后再实现；“不写文件”和“未知用户不建文件”两个约束测试对存根也成立，没有看到它们失败 |
| 2.5 | `pytest -q tests/test_resume_structure.py -k assemble`；全量 `pytest -q tests` | 通过：8 passed，全量 172 passed | 先建返回空值的存根，8 个测试全部失败；实现后有 5 个仍失败，原因是测试辅助函数构造点时漏了 `created_at`（测试自身的错误），补上后全部通过。组装实现成纯函数 `assemble`，不读写文件 |
| 2.6 | `pytest -q tests/test_resume_structure.py`；全量 `pytest -q tests` | 通过：41 passed，全量 179 passed | 路由不存在时 7 个测试全部失败，实现后通过；只读测试比较的是整个临时 DATA_DIR 下每个文件的哈希，三种场景和默认场景各调一次后完全相同，默认场景也没有被改写 |
| 2.7 | 真实 uvicorn（`DATA_DIR` 指向 `backend/data` 的副本，端口 8766），脚本 `cp2_trial.py` 对 5 个演示用户先迁移、再按三种场景调用；`git status --short backend/data` | 通过：5 个用户迁移前都提示 `POINT_LIBRARY_EMPTY`，迁移后共 10 个项目、49 个点；不传场景时都返回 `SCENARIO_REQUIRED`（演示数据没有默认场景）；三种场景的模块顺序与模板一致，社招里的实习进了“工作经历”，经历按时间倒序（如 user_fullstack_001：字节 2024.06 在美团 2023.06 之前）；`backend/data` 无改动 | 发现：user_demo_003 的“新世相 2021.07-至今”在旧数据里类型是 other，社招模板不显示 other，所以这段当前工作在社招简历里不出现。已提交用户在 CP2 决定 |
| CP2 后调整 | 先改测试：社招模板的顺序和映射、`test_assemble_social_shows_other_last`；全量 `pytest -q tests` | 改测试后 3 个失败；改 `scenarios.json` 后全量 180 passed | 用户在 CP2 决定社招也显示“其他经历”（排在最后）。design 的社招表格和 resume-structure spec 的对应场景已同步 |
| 3.1 | 逐项对照 `app/routes/resume_structure.py`、`app/modules/resume_structure/service.py`、`app/database.py` 的路径、错误码和 id 规则，以及 `app/models/base.py` 的字段；全量 `pytest -q tests` | 一致；全量 180 passed | No test needed：只改文档。档案一节按现在的格式重写（旧文档的结构早已过时）；新增第 7、8 节；其余过时的章节不在本任务范围，没动 |
