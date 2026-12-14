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

## 回归验证

基于 bae41c8。测试基线里后端没有已知失败。

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|
| 静态检查 | 后端没有配置 Lint 和类型检查；`cd backend && ./venv/Scripts/python -m compileall -q app` | 编译通过 | 无 | 无 |
| 单元 | `cd backend && ./venv/Scripts/python -m pytest -q tests`（模型、时间解析、模板加载、组装纯函数） | 193 passed | 无 | 无 |
| 集成 | 同上（`test_resume_profile.py`、`test_resume_structure.py`、`test_point_api.py` 经 TestClient 走 HTTP；`test_review_startup_fails_on_bad_config` 走 lifespan） | 包含在 193 passed 中 | 无 | 无 |
| 兼容性回归 | `pytest -q tests/test_characterization.py`；`git diff --exit-code 4959fc4 -- backend/tests/test_characterization.py backend/tests/conftest.py`；`git diff --name-only 4959fc4 -- frontend backend/data` | 11 passed；两个文件都没改；前端和演示数据没有改动 | 无 | 无 |
| 端到端 | 见 QA：真实 uvicorn，经 HTTP 调用，中途重启一次 | 20/20 | 无 | 无 |
| 性能与安全 | 非法 user id 返回 400，且在读任何文件之前就拒绝；场景取值非法返回 422；简历结构接口用整个数据目录的哈希对比证明只读；新模块里没有 LLM 调用（grep 结果为 0）；没有做性能测试（演示规模，每次请求读一次档案和一次点库） | 通过 | 无 | 无 |
| 提交信息 | `sh tools/check-commit-msg.sh --range 4959fc4..HEAD` | 17 条全部合格；本地 hook 已启用（`core.hooksPath=tools/git-hooks`）；项目没有 CI | 无 | 无 |

前端没有改动，未运行前端检查。

## QA

后端是 HTTP API，没有页面改动，所以按真实的使用方式验证：

- 脚本 `qa_rs.py` 把 `backend/data` 复制到 scratchpad，以 `DATA_DIR` 指向副本，自己启动 `uvicorn app.main:app --port 8767`。
- 第一轮跑完后关掉服务，再启动一次，检查重启后的结果。
- 代码审查的修复完成后，在 bae41c8 上重跑了一遍，20 项全部通过：
  - `/api/scenarios` 返回三种场景；
  - 演示档案的新字段都是空值；不传场景且没有默认场景时，返回 `SCENARIO_REQUIRED`；
  - 只发 `default_scenario`，其余字段完全不变；
  - 先保存新字段，再按旧前端的格式（只有旧字段，教育条目不带 courses/ranking）保存：新字段和默认场景都还在，电话按第二次请求更新；
  - `default_scenario=gov` 返回 422；
  - 迁移前，默认场景生效（`scenario_source=default`），并提示 `POINT_LIBRARY_EMPTY`；
  - 迁移后，三种场景都返回 200，校招和社招的模块顺序与模板一致；
  - 三次调用前后，数据目录里所有文件的哈希都不变；
  - `bad.id` 返回 400 `INVALID_USER_ID`；`scenario=gov` 返回 422；
  - 点库可以把项目改成 `work` 类型；旧的 `/api/experience` 仍然正常；
  - 重启后档案除时间戳外完全相同，默认场景仍然生效；
  - 仓库工作区没有改动。

另外，阶段 4 的 2.7 在 5 个演示用户上试跑了三种场景（见任务验证）。

未做真实浏览器验证：本次不涉及前端。

## 验收条件

| # | 证据 |
|---|---|
| 1 | `test_api_project_type_work_and_research`（创建和修改为 work、research）、`test_api_project_type_rejects_unknown`（422）、`test_split_keeps_work_and_research_type`（迁移照搬），以及迁移里原有的 other 兜底测试；QA“点库可以把项目改成 work” |
| 2 | `test_read_new_fields_after_reload`（POST 新字段后马上 GET，以及重新加载后 GET，都原样读回，包括 courses/ranking）；QA 的旧格式保存那一项 |
| 3 | `test_save_old_format_keeps_new_fields`、`test_save_only_default_scenario_changes_nothing_else`（两者都在同一进程内和重新加载后各读一次）；QA 中途真实重启服务后比较，除时间戳外完全一致 |
| 4 | `test_model_rejects_invalid_values`、`test_save_rejects_invalid_default_scenario`（422）、`test_save_null_clears_default_scenario`；QA 中 `gov` 返回 422 |
| 5 | `test_scenarios_api_lists_three`、`test_scenarios_api_social_mapping`、`test_template_repo_config_matches_design`（顺序、6 种类型的映射、guidance）；QA 的 `/api/scenarios` |
| 6 | `test_assemble_order_follows_template_and_drops_empty`、`test_assemble_full_profile_order_campus`；QA 的校招和社招顺序 |
| 7 | `test_assemble_experience_sorted_by_time`、时间解析的 18 个测试加 `test_review_until_now_needs_separator`、`test_assemble_social_maps_internship_and_hides_campus`、`test_assemble_point_status_filter_and_empty_projects`；2.7 试跑中 user_fullstack_001 的字节排在美团前面，社招里实习进了“工作经历” |
| 8 | `test_structure_api_uses_default_scenario`、`test_structure_api_request_overrides_default`、`test_structure_api_scenario_required`（400 `SCENARIO_REQUIRED`）、`test_structure_api_invalid_scenario`（422）、`test_structure_api_invalid_user_id`（400）；QA 的对应几项 |
| 9 | `test_structure_api_is_read_only`（三种场景加默认场景，整个 DATA_DIR 的哈希不变）；QA 的哈希对比 |
| 10 | 全量 193 passed，运行时没有配置 LLM Key；本次新增的模块和路由里没有任何 LLM 调用（grep 结果为 0），新测试只调用档案、点库和简历结构接口；特征测试 11 passed，且没有改动 |

## 未覆盖的范围

- 前端：本次不涉及，前端仍然不知道新字段和新接口，接入放到后续变更。
- 性能：没有测量，演示规模下每次请求读一次档案和一次点库。
- 旧字段的脏数据读取会返回 500（I-011），改动前就有，不在本次范围。
- 档案的 `created_at`、`updated_at` 只存在内存里，重启后为 null，是原有行为，本次不改。

## 交付

变更说明（项目没有 CHANGELOG）：

- **新增：简历结构后端**
  - `GET /api/scenarios`：列出实习、校招、社招三种场景模板；模板在 `backend/app/modules/resume_structure/scenarios.json`，服务启动时校验，配置无效则不启动；
  - `GET /api/resume-structure/{user_id}?scenario=`：按场景把档案和点库组装成有序的简历模块，只读，不调用 LLM；不传场景时用档案的默认场景；
  - 档案新增可选字段：求职意向、证书与语言、自我评价、默认场景，教育条目新增主修课程和排名；
  - 点库的项目类型从 4 种扩为 6 种（新增 `work`、`research`）。
- **对使用的影响**：
  - **保存档案的语义变了**：`POST /api/profile/{user_id}` 现在只更新请求里出现的顶层字段，没出现的保留原值（以前没发的字段会被清空）。要清空某个字段，需要显式发送空值。教育条目没带课程或排名时，沿用原档案里同一所学校、专业、学历的值。
  - 其余现有接口不变。前端还没有接入新字段和新接口，旧前端的保存请求仍然可以正常使用，不会丢新字段。
- **升级注意**：
  - 没有数据迁移：旧档案读出来新字段是空值；
  - 旧经历需要先调用 `POST /api/points/{user_id}/migrate` 迁移，简历结构接口才有经历内容，否则返回 `POINT_LIBRARY_EMPTY` 提示；
  - 回退时直接回退代码即可，已写入档案文件的新字段会被旧代码忽略。

| 步骤 | 状态 | 链接或说明 |
|---|---|---|
| 正式规格已同步 | 已完成 | `.viberigor/specs/resume-structure/spec.md`（新建，8 条需求，22 个场景）；`.viberigor/specs/user-profile/spec.md`（新增 3 条需求、11 个场景，共 4 条需求、14 个场景）；`.viberigor/specs/experience-point-library/spec.md`（修改项目管理、从旧经历迁移，新增 3 个场景，共 11 条需求、34 个场景）；自检通过 |
| 推送和 PR | 已完成 | 分支 `feat/resume-structure`（24 个提交）已推送；本机没有 `gh`，PR 由用户在 GitHub 上建：https://github.com/SinanHammer/fluxcv/pull/4 （`feat/resume-structure` → `main`） |
| 合并 | 已完成 | #4 已合入 `main`（bd95ffc）。核对：`git merge-base --is-ancestor 29606cd origin/main` 成立；本地 main 已快进到 origin/main |
| 发布 | 不适用 | 部署方式待确认（architecture 待确认问题 2） |
| 发布后验证 | 不适用 | — |

本任务记下的范围外问题：I-011（旧字段脏数据读取返回 500）。问题清单 I-002～I-011 共 10 条待提交，用户决定全部暂缓，留在 `.viberigor/issues.md`，下一个任务的阶段 6 再问。

