# 验证记录：experience-point-library

任务起点提交：3110cc7

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `pytest -q tests/test_point_library.py`；全量 `pytest -q tests` | 通过；全量 13 passed | 先建空子类，测试以断言失败（400≠409）后再实现 |
| 1.2 | `pytest -q tests/test_point_library.py -k model`；全量 `pytest -q tests` | 通过；全量 17 passed | 先建空模型，4 个模型测试以断言失败后再实现 |
| 1.3 | `pytest -q tests/test_point_library.py -k storage`；全量 `pytest -q tests` | 通过；全量 27 passed | 先建空函数，9 个存储测试以断言失败后再实现；含 7 种非法 id |
| 1.4 | `pytest -q tests/test_point_library.py -k service`；全量 `pytest -q tests` | 通过；全量 42 passed | 先建空服务类，15 个服务测试失败后再实现 |
| 1.5 | `pytest -q tests/test_point_library.py`；全量 `pytest -q tests`；`git diff --exit-code 3110cc7 -- tests/test_characterization.py tests/conftest.py` | 通过；全量 67 passed；特征测试与 conftest 未改 | 26 个新测试先因方法缺失失败后再实现；含状态转换表 10 行、5 组非法转换、重载一致 |
| 2.1 | `pytest -q tests/test_point_api.py`；全量 `pytest -q tests` | 通过；全量 81 passed | 14 个接口测试先全部失败（路由不存在）后再实现；覆盖验收 2–6、9 及各错误码 |
| 2.2 | `pytest -q tests/test_point_api.py -k delete_user`；全量 `pytest -q tests`；`git diff --exit-code 3110cc7 -- tests/test_characterization.py tests/conftest.py` | 通过；全量 84 passed；特征测试未改 | 连带删除测试先失败后实现；非法 id 测试属于“不得发生”约束，实现前已通过，未看到它失败 |
| 3.1 | `pytest -q tests/test_point_migration.py -k split`；全量 `pytest -q tests` | 通过；全量 99 passed | 先建返回空值的函数，15 个测试失败后再实现；类型不在四种取值内时记为 other（设计未写，按模型约束补）；序号后紧跟数字不视为序号（1.5 倍） |
| 3.2 | `pytest -q tests/test_point_migration.py`；全量 `pytest -q tests` | 通过；全量 105 passed | 6 个迁移测试中 5 个先失败（接口不存在）后实现；`test_migrate_leaves_old_data_untouched` 属于“不得改动”约束，实现前已通过，未看到它失败；迁移前后用户文件 sha256 相同 |
| 3.3 | `git check-ignore -v backend/data/point_library/x.json`；`git check-ignore -q backend/data/user_demo_001.json` | 命中新规则；演示数据仍不被忽略（退出码 1） | No test needed：只改忽略规则 |
| 4.1 | scratchpad 复制 `backend/data` 后运行 `trial_migrate.py`（DATA_DIR 指向副本），5 个演示用户各迁移两次；`git status --short backend/data` | 第一次共 10 个项目、69 个点；第二次全部新增 0；副本里 `user_*.json` 前后 sha256 相同；`backend/data` 无改动 | 拆点结果待用户确认（CP3）：每个项目 7 个点左右，其中 STAR 的 action、result 两行是 raw_input 各行的压缩复述，与原行近似重复；精确去重识别不了，暂未打勾 |
| 3.4 | `pytest -q tests/test_point_migration.py`；全量 `pytest -q tests` | 通过；全量 106 passed | CP3 试跑后用户决定改规则：先回阶段 3 改 spec（来源优先级、新场景）、验收 7、design 决策 11、tasks 加 3.4；改测试后 3 个失败，再实现 |
| 4.1 | 新规则下重跑：重新复制 `backend/data` 到 scratchpad，`trial_migrate.py` 对 5 个演示用户各迁移两次；`git status --short backend/data` | 第一次 10 个项目、49 个点（旧规则 69 个），近似重复的 STAR 摘要点消失；第二次全部新增 0；副本 `user_*.json` sha256 不变；`backend/data` 无改动 | 用户已在 CP3 确认规则；剩余杂项是“参与××项目”式概述行，保留由用户在点库中处理 |
