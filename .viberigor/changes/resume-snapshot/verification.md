# 验证记录：resume-snapshot

任务起点提交：3c0c215

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `pytest -q tests/test_resume_snapshot.py -k "model or exception"`；全量 `pytest -q tests` | 通过；全量 350 passed | 实现前测试在收集阶段因 `resume_snapshot` 模型和 `ResumeSnapshotException` 不存在而报错；实现后一次通过。同一台机器上另一个项目的测试在占 CPU，期间命令多次超时转后台，不是本项目用例变慢（本文件 28 个用例 0.4 秒） |
| 1.2 | `pytest -q tests/test_resume_snapshot.py -k storage`；全量 `pytest -q tests` | 通过；全量 363 passed | 实现前 13 个用例按预期失败（方法不存在），实现后全部通过。写入失败用例模拟 `os.replace` 抛错，原文件内容不变且没有残留临时文件 |
