# 验证记录：工作区 AI 增强（workspace-ai）

任务起点提交：5866629

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | 先 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_experience_structure.py`（实现前：收集报错，`ExperienceStructureException` 不存在；首次实现后 16 通过 1 失败，修正测试空白输入后重跑）；再跑全量 `cd backend && ./venv/Scripts/python -m pytest -q tests` | 新增文件 `17 passed`；全量 `915 passed, 1 skipped`（跳过为既有 Windows 不适用 POSIX 权限用例） | 实现 `ExperienceStructureRequest`（extra forbid、strip 非空 ≤10000）、响应模型与宽松 `LLMExperienceDraft`（`points: null` 归一 `[]`）、`ExperienceStructureException` 与 `clean_experience_draft`（项目/点逐项清洗、10 条上限、`line_key` 去重、tags/metric 限制、无效项目或无有效点按 `invalid_output`）；`structure_experience` 经 `llm_gateway.structured("experience_structuring", ...)` 调用。为保持全量测试通过，同步更新 `tests/test_llm_call_sites.py::test_experience_structuring_uses_its_purpose` 为新响应契约（原用例仍断言旧 STAR 返回）；路由修复与错误映射留待 1.2 |
