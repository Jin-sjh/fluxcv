# 验证记录：resume-markup

任务起点提交：d692cf9

## 任务验证

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `pytest -q tests/test_resume_export.py`；全量 `pytest -q tests` | 通过；全量 467 passed | 实现前测试在收集阶段因 `render` 模块和 `resume_export` 模型不存在而报错；实现后一次通过。覆盖：七种换行、`<!--`、`｜`、行首记号、标签净化与去重保序、front matter 取值的引号规则、响应模型的格式限制 |
| 1.2 | `pytest -q tests/test_resume_export.py -k markup`；全量 `pytest -q tests` | 通过；全量 484 passed | 实现前 17 个用例失败（render_markup 不存在）。一个用例是我的测试前提错了：`ResumeModule.key` 是固定取值，造不出未知键，改用 `model_construct` 造；这说明“未知模块键被跳过”在经 API 读快照时到不了（读文件时模型就会拒绝），只是防御。黄金文本、front matter 变体与引号、模块顺序、标题规则、标签去重保序、metric 不输出、档案各模块、净化场景、按行解析回结构的小解析器都有用例 |
| 1.3 | `pytest -q tests/test_resume_export.py -k "text or render"`；全量 `pytest -q tests` | 通过；全量 491 passed | 实现前 7 个用例失败（render_text、render 不存在）。有一处测试写得草（带 `or True` 的断言和模糊的空快照断言），实现后收紧；又因为测试辅助 `_snap` 默认带岗位，空快照用例要显式传 position=""，是测试的错不是实现的错。覆盖：黄金纯文本、不含任何协议记号和标签、头部行缺失时跳过且首行不是空行、与协议文本内容顺序逐项一致、净化同样生效、render 按格式分发并拒绝未知格式 |
| 2.1 | `pytest -q tests/test_resume_export.py -k http`；全量 `pytest -q tests` | 通过；全量 498 passed | 实现前 6 个用例失败（路由不存在；另 1 个“导出不写文件”因为 404 本来也不写文件而空过，路由出来后它才真正有意义）。我的一个断言写错了姓名（测试辅助用的是“张三”不是“张明”），改测试。覆盖：两种格式 200 与响应字段、内容与直接渲染一致、三种状态都能导出、422/404/400、跨用户 404、导出前后数据目录哈希与 updated_at 不变、点库档案改了之后再导出逐字相同、把点库档案读取换成一调用就报错的假实现仍成功、现有快照接口不受影响 |
| 2.2 | 真实 uvicorn（端口 8766）跑在演示数据副本上，脚本 cp2_exp_trial.py：迁移 → 保存一份 → 导出两种格式并读渲染结果 → 对比数据目录哈希；`backend/API.md` 新增第 11 节 | 通过：两种格式都是 200，渲染结果读过，项目标题不重复组织名（“阿里巴巴 · 算法实习生”），教育、荣誉、技能都正常；导出前后数据目录哈希一致；format=pdf 和缺 format 返回 422，不存在的简历 404；`git status --short backend/data` 为空 | 服务是我启动的，按进程号停掉，端口已释放；没有调用 LLM。试跑中核对原始值发现变更 4 记下的 I-012（演示数据乱码）不成立：文件里是正常的“硕士”，乱码是控制台显示问题，已把 I-012 标为已放弃并更正了变更 4 归档的 knowledge.md。API.md 示例取自黄金文本，字段与实现和 HTTP 测试对照过 |
