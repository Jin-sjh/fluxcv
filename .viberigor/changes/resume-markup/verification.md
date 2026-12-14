# 验证记录：resume-markup

任务起点提交：d692cf9

## 任务验证

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `pytest -q tests/test_resume_export.py`；全量 `pytest -q tests` | 通过；全量 467 passed | 实现前测试在收集阶段因 `render` 模块和 `resume_export` 模型不存在而报错；实现后一次通过。覆盖：七种换行、`<!--`、`｜`、行首记号、标签净化与去重保序、front matter 取值的引号规则、响应模型的格式限制 |
