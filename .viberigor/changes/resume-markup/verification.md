# 验证记录：resume-markup

任务起点提交：d692cf9

## 任务验证

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `pytest -q tests/test_resume_export.py`；全量 `pytest -q tests` | 通过；全量 467 passed | 实现前测试在收集阶段因 `render` 模块和 `resume_export` 模型不存在而报错；实现后一次通过。覆盖：七种换行、`<!--`、`｜`、行首记号、标签净化与去重保序、front matter 取值的引号规则、响应模型的格式限制 |
| 1.2 | `pytest -q tests/test_resume_export.py -k markup`；全量 `pytest -q tests` | 通过；全量 484 passed | 实现前 17 个用例失败（render_markup 不存在）。一个用例是我的测试前提错了：`ResumeModule.key` 是固定取值，造不出未知键，改用 `model_construct` 造；这说明“未知模块键被跳过”在经 API 读快照时到不了（读文件时模型就会拒绝），只是防御。黄金文本、front matter 变体与引号、模块顺序、标题规则、标签去重保序、metric 不输出、档案各模块、净化场景、按行解析回结构的小解析器都有用例 |
