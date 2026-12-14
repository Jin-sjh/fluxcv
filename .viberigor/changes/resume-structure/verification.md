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

## 规格一致性

`vr-spec-verify`，基于 cbcd4c6。

| 维度 | 状态 |
|---|---|
| 完整性 | 12/12 任务已完成；13 条需求（ADDED 11，MODIFIED 2）在代码里都找到了实现 |
| 正确性 | 13/13 条需求有对应的实现；45 个场景中有 43 个已有测试覆盖，缺的 2 个已补测试（见 W1、W2） |
| 一致性 | design 的 11 项决策都按设计实现 |

需求与实现的对应关系：

- `experience-point-library`：
  - 项目管理：`app/models/point.py` 的 `ProjectType`；
  - 从旧经历迁移：`migration.py` 的 `_PROJECT_TYPES = set(get_args(ProjectType))`。
- `resume-structure`：
  - 列出场景模板：`routes/resume_structure.py` 的 `list_scenarios`；
  - 模板配置必须完整：`models/resume_structure.py` 的 `ScenarioTemplate._check_consistency`、`templates.load_templates`，以及 `main.py` 的 lifespan；
  - 组装、经历模块的内容、点库为空时提示：`service.py` 的 `assemble`、`_profile_content`、`_experience_entries`；
  - 经历按时间倒序：`timeline.py`；
  - 场景的选择与错误、只读：`service.py` 的 `build_structure`，以及 `routes/resume_structure.py`。
- `user-profile`：
  - 读取档案：`profile_service.py` 的 `_read_extra_fields`，以及 `database.py` 的 `_load_all_data`；
  - 新增字段：`models/base.py`；
  - 保存时只更新发来的字段：`routes/data_entry/profile.py` 传入 `model_fields_set`，`profile_service.py` 的 `update_profile`、`_merge_education`，以及 `database.py` 的 `_save_user_data`。

### CRITICAL

无。

### WARNING

- **W1 场景“还没迁移”没有测试**（resume-structure / 点库为空时提示）：已有测试只覆盖“没有任何数据的新用户”和直接调用纯函数，没有覆盖“有旧经历但还没迁移”的用户。已修复：新增 `test_structure_api_hint_before_migration`。补测试时它直接通过，因为提示的判断条件和有没有旧经历无关。
- **W2 场景“不存在的用户”没有断言新字段**（user-profile / 读取档案）：特征测试只检查了旧字段，模型测试检查的是模型的默认值，不是接口的返回值。已修复：新增 `test_read_unknown_user_has_empty_new_fields`，补测试时直接通过。

### SUGGESTION

- `profile_service.py` 每次读写新字段都要新建一个 `TypeAdapter`。字段只有 4 个，开销可以忽略，所以不改；如果以后字段变多，可以改成在模块级缓存。
- 社招模板加上“其他经历”之后，spec 里场景名“社招合并实习、隐藏校园”仍然准确：现在只隐藏校园经历，场景的 THEN 已经同步修改。

### 结论

没有严重问题。2 条 WARNING 都已补测试，1 条 SUGGESTION 不改。本检查只读了代码和产物，不能代替运行验证，运行验证见后面的回归验证和 QA。

## 代码审查

由全新上下文的子 agent 审查 `git diff 4959fc4..6bd7294 -- backend`：0 Critical / 1 Important / 7 Minor。每条都对照代码核实过，属实。

| 编号 | 问题 | 处理 | 证据 |
|---|---|---|---|
| I-1 | 某个教育条目的 courses/ranking 不合法时，整个 education 列表读成空 | 已修：逐条解析，只丢掉不合法的那一项 | `test_review_bad_course_field_keeps_education` 先失败后通过 |
| M-1 | 没发的字段如果原值不是列表（脏数据），合并时会被拆成字符 | 已修：原值是列表才复制，否则原样保留 | `test_review_merge_keeps_non_list_raw_value` 先失败后通过 |
| M-2 | 配置缺少某个场景时照样能启动，之后请求这个场景会返回 500 | 已修：仓库配置要求三个场景齐全 | `test_review_all_three_scenarios_required` 先失败后通过 |
| M-3 | 模板里拼错的字段会被悄悄忽略 | 已修：模板模型 `extra="forbid"` | `test_review_template_rejects_unknown_field` 先失败后通过 |
| M-4 | 证书 detail 发 null 时返回 422 | 已修：null 按空字符串处理，user-profile spec 已注明 | `test_review_certificate_detail_null_is_empty` 先失败后通过 |
| M-5 | 名称里的“今”（如今日头条）被当成至今 | 已修：“今”要紧跟分隔符；spec 和 design 已同步 | `test_review_until_now_needs_separator` 的反例先失败后通过，4 个正例保持通过 |
| M-6 | lifespan 里的模板校验接线没有测试 | 已补测试 | `test_review_startup_fails_on_bad_config`：补上即通过，说明接线本来就对 |
| M-7 | 带齐 courses/ranking 的新条目不占用原条目，可能和按位置对应的直觉不同 | 不改：完全符合 spec 和用户确认过的规则 | — |

范围外：读取档案时，旧字段的脏数据会导致 500。这是改动前就有的问题，已记为 `.viberigor/issues.md` I-011。

修复后全量 193 passed。

