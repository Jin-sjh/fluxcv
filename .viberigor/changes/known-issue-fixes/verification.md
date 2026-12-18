# 验证记录：known-issue-fixes

任务起点提交：fb33f8b

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `cd backend && ./venv/Scripts/python -m pytest -q tests/test_known_issue_fixes.py tests/test_resume_profile.py tests/test_resume_structure.py`；`cd backend && ./venv/Scripts/python -m pytest -q tests` | 87 passed；1253 passed，1 skipped（146.23s） | 新测试在旧实现上 10 失败 1 通过（`education` 非列表为行为约束测试，旧实现已返回空列表）；实现后通过 |
| 1.2 | `cd backend && ./venv/Scripts/python -m pytest -q tests/test_known_issue_fixes.py tests/test_fixes_batch.py tests/test_point_api.py tests/test_admin_auth.py`；`cd backend && ./venv/Scripts/python -m pytest -q tests` | 71 passed；1256 passed，1 skipped（156.23s） | 3 条 I-014 测试在旧实现上失败（缺常量 1、长度 5000/74 未截断 2）；实现后通过 |
| 1.3 | `cd backend && ./venv/Scripts/python -m pytest -q tests/test_known_issue_fixes.py tests/test_point_library.py tests/test_resume_snapshot.py tests/test_characterization.py`；`cd backend && ./venv/Scripts/python -m pytest -q tests` | 189 passed；1263 passed，1 skipped（152.98s） | 6 条隔离/路径测试在旧实现上失败（大小写共用文件、备份名未编码、缺 `_legacy_user_path`）；大写档案重载用例旧实现已通过（行为约束）；实现后通过 |
| 1.4 | 人工核对 `backend/API.md` diff：新增“用户 id 与数据文件”节；读取档案容错、简历/点库/旧档案文件路径、备份与回滚路径、错误详情截断均与代码一致 | 通过（无测试） | 仅文档；代码未变，全量仍为 1.3 的 1263 passed、1 skipped |

## 规格一致性

## 回归验证

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|
| 静态检查 | | | | |
| 单元 | | | | |
| 集成 | | | | |
| 兼容性回归 | | | | |
| 端到端 | | | | |
| 性能与安全 | | | | |
| 提交信息 | | | | |

## 审查

| 意见 | 来源 | 处理 |
|---|---|---|

## QA

## 验收条件

| 验收条件 | 证据（测试名、命令输出或可观察结果） | 结论 |
|---|---|---|

## 未覆盖的范围

## 交付

| 步骤 | 状态 | 链接或说明 |
|---|---|---|
| 正式规格已同步 | | |
| PR | | |
| 合并 | | |
| 发布 | | |
| 发布后验证 | | |

本任务记下的范围外问题：
