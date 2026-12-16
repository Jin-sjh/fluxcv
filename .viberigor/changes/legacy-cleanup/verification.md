# 验证记录：legacy-cleanup

任务起点提交：de98522

## 任务验证

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | 先运行 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_legacy_cleanup.py` 确认 23 项失败；实现后运行 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_legacy_cleanup.py tests/test_characterization.py tests/test_fixes_batch.py tests/test_llm_call_sites.py tests/test_llm_config_routes.py` → 71 passed；`cd backend && ./venv/Scripts/python -m pytest -q tests` → 950 passed, 1 skipped | 通过 | 删除旧路由/模块/缓存/模型，`test_legacy_cleanup.py` 覆盖 20 个旧路径 404、路由表无旧路径、旧模块不可导入；迁移 4 个指定测试；因旧路由删除导致 `test_admin_auth.py` 路由数阈值与 `test_resume_snapshot.py` 旧路由存在断言失败，同步改为 47 条路由阈值（≥40）与断言旧 `/api/resume/` 不存在（Files 外必要文件，已有说明） |

## 规格一致性

待阶段 5 填写。

## 回归验证

待阶段 5 填写。

## 审查

待阶段 5 填写。

## QA

待阶段 5 填写。

## 验收条件

待阶段 5 填写。

## 未覆盖的范围

待阶段 5 填写。

## 交付

待阶段 6 填写。
