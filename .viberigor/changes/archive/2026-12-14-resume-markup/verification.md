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

## 规格一致性

## Verification Report: resume-markup

| Dimension | Status |
|---|---|
| Completeness | 5/5 任务已勾选；`resume-export` 7 条 ADDED 需求均找到实现；无 MODIFIED、REMOVED、RENAMED |
| Correctness | 7/7 条需求有对应代码，24 个场景逐个对照过测试，均有覆盖 |
| Coherence | 设计的 10 项决策均已遵循；阶段 5 审查后的 4 处补充已同步回设计和规格 |

本检查只读文件和搜索代码，没有运行测试；测试结果见“任务验证”和下面的回归记录。

| 需求 | 实现 | 测试 |
|---|---|---|
| 导出接口 | `routes/resume_export.py`、`models/resume_export.py` | `test_http_*` |
| 协议文本的整体结构 | `render.render_markup`、`_body` | `test_markup_golden_text`、`test_markup_front_matter_*`、`test_markup_modules_*` |
| 经历模块的写法 | `render._experience_groups` | `test_markup_project_headings`、`test_markup_tags_*`、`test_markup_points_*`、`test_markup_projects_*` |
| 档案模块的写法 | `render._education_groups`、`_profile_groups` | `test_markup_education_variants`、`test_markup_profile_modules`、`test_markup_unknown_and_malformed_modules_are_skipped` |
| 纯文本 | `render.render_text` | `test_text_*` |
| 用户内容的净化 | `render.clean`、`line`、`tag`、`scalar` | `test_clean_*`、`test_line_*`、`test_tag*`、`test_scalar_*`、`test_markup_sanitises_user_text`、`test_text_never_has_marker_lines_*` |
| 只读与冻结 | 渲染是纯函数，路由只调用 `service.get` | `test_http_export_writes_nothing`、`test_http_export_is_frozen_*`、`test_http_export_does_not_read_library_or_profile` |

### CRITICAL
无。

### WARNING
无。

### SUGGESTION
1. “未知模块键被跳过”在经 API 读快照时到不了（`ResumeModule.key` 是固定取值，读文件时模型就会拒绝）；测试用 `model_construct` 造出来验证，代码里的跳过只是防御。
2. 2.1 的“导出不写文件”测试在路由出现之前就通过了（404 本来也不写文件），路由出来后才真正有意义；已在任务验证里写明。

### Assessment
No critical issues（0 warning，2 suggestion）。本检查不含运行测试。

## 回归

- 全量 `cd backend && ./venv/Scripts/python -m pytest -q tests`：504 passed（变更前基线 423，新增 81 个）。
- 静态检查 `python -m compileall -q app tests`：通过。
- 提交信息检查 `sh tools/check-commit-msg.sh --range d692cf9..HEAD`：退出码 0。
- 对变更 diff 的密钥扫描：无发现；`git diff d692cf9..HEAD -- backend/data` 无改动。

## 代码审查

由没有参与开发的子 agent 独立审查（只给代码和规格，不给结论），读代码并运行了探测脚本。结论：路由、OpenAPI、错误码、API.md 都正确；换行、`## `、`<!--`、`｜`、行首记号在协议文本里伪造不了结构；各种类型不对的值不会让渲染崩溃。

| 发现 | 处理 |
|---|---|
| 重要：纯文本里姓名、模块标题、项目和教育标题行没有前缀固定行的类型，用户文字是 `# a`、`---` 时会输出成 `#` 开头的行或恰好是 `---` 的行，违反“纯文本没有这类行” | 已修复（提交 c7c7766）：这些行的行首记号加反斜杠；先写了失败的测试；规格补了一个场景 |
| 纯文本保留 `-->` | 已修复：`-->` 在普通文字里替换成 `--&gt;`；规格和设计同步 |
| `\x1c`、`\x1d`、`\x1e` 没有当换行折叠，按 `splitlines` 切分的消费者会看到伪造的行 | 已修复并补测试；规格的换行字符清单同步 |
| 纯文本在内容全空时返回空串，与“恰好一个换行”不符 | 已修复：总是以一个换行结尾 |
| 标签 `# #a` 变成 `##a` | 已修复：去开头的 `#` 和空白后再折叠 |
| 一条畸形条目会让整个模块被跳过（例如证书里混进一个字符串） | 按设计接受：规格写明形状不对的模块跳过；逐条跳过留给以后 |
| 类型不对的值用 Python 的字符串形式输出（如 `['a']`） | 按设计接受：只保证不崩溃、不破坏结构 |
| 模块标题为空时输出 `## `（标题来自场景模板，不会为空） | 不处理 |

## 验收证据

| # | 验收标准 | 证据 |
|---|---|---|
| 1 | 协议文本：front matter 与模块顺序 | `test_markup_golden_text`、`test_markup_front_matter_variants`、`test_markup_front_matter_quotes_unsafe_values`、`test_markup_modules_keep_snapshot_order_*`、`test_http_exports_both_formats` |
| 2 | 经历模块：标题、标签、点逐条原文 | `test_markup_project_headings`、`test_markup_tags_*`、`test_markup_points_are_listed_in_order_verbatim_and_metric_is_not_added` |
| 3 | 档案模块都能输出，缺的不出现，字符串不丢 | `test_markup_education_variants`、`test_markup_profile_modules`、`test_markup_unknown_and_malformed_modules_are_skipped` |
| 4 | 纯文本无协议记号，顺序一致 | `test_text_golden`、`test_text_has_no_markup_symbols_or_tags`、`test_text_and_markup_have_the_same_content_in_the_same_order`、`test_text_never_has_marker_lines_*` |
| 5 | 特殊字符不破坏、不伪造结构 | `test_clean_*`、`test_line_*`、`test_tag*`、`test_markup_sanitises_user_text`、`test_markup_roundtrips_to_the_same_structure`、`test_text_sanitises_user_text_too` |
| 6 | 只读与冻结 | `test_http_export_writes_nothing`、`test_http_export_is_frozen_against_library_and_profile_changes`、`test_http_export_does_not_read_library_or_profile`；真实服务试跑哈希不变 |
| 7 | 错误码与各状态可导出 | `test_http_errors`、`test_http_every_status_can_be_exported` |
| 8 | pytest 覆盖、不调 LLM、原有测试通过、API.md | 全量 504 passed；测试里没有任何 LLM 调用；API.md 第 11 节 |

真实服务试跑（任务 2.2）：在演示数据副本上导出两种格式，读过渲染结果，数据目录哈希前后一致，`git status --short backend/data` 为空。

## 交付

### 变更说明（本项目没有 CHANGELOG，记在这里）

- 新增简历导出：`GET /api/resumes/{user_id}/{resume_id}/export?format=markup|text`，把已保存的简历快照导出成类 Markdown 的协议文本或不带记号的纯文本。只读，不存储，不调用 LLM。
- 导出时对用户写的文字做净化（换行折叠、注释记号转实体、行首记号转义），不承诺字节还原；点的量化结果 `metric` 不拼进文字。
- 规格：新增 `resume-export`；`backend/API.md` 新增第 11 节。

### 规格同步

- `.viberigor/specs/resume-export/spec.md`：新建，7 条需求、24 个场景。
- 同步后的自检：无增量标题残留，每条需求都有 SHALL 或 MUST 和带 WHEN/THEN 的场景，需求名无重复，需求名与增量规格逐条一致。

### PR 描述

草稿在会话的临时目录里（`pr-resume-markup.md`），推送前和用户确认。

### 范围外问题

本任务没有新记范围外问题。撤回了变更 4 记下的 I-012（误报，见任务 2.2）。I-013、I-014 以及之前暂缓的 I-002 到 I-011 待用户决定是否提交到问题跟踪系统。
