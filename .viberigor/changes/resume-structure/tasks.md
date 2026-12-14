# Tasks

测试命令统一用 `cd backend && ./venv/Scripts/python -m pytest -q tests`（下文简称“全量测试”）。每个任务先写失败的测试，再实现，最后跑测试。测试经 `conftest.py` 使用临时 `DATA_DIR`，不读写 `backend/data/`，不调用 LLM。

## 1. 项目类型与档案字段（检查点 CP1）

- [x] 1.1 项目类型扩为 6 种
  - Files: `backend/app/models/point.py`、`backend/app/modules/point_library/migration.py`、`backend/tests/test_point_api.py`、`backend/tests/test_point_migration.py`
  - Steps:
    - 先写测试：
      - 经接口创建 `work` 项目，再改为 `research`，都成功；
      - 类型为 `job` 时返回 422；
      - 迁移类型为 `work`、`research` 的旧经历时，类型照搬；
      - 类型为空时仍记为 other。
    - `ProjectType` 加 `work`、`research`。
    - 迁移判断类型是否合法时，改用 `typing.get_args(ProjectType)`，不再写死 4 种。
  - Verify: `pytest -q tests/test_point_api.py tests/test_point_migration.py -k "type"` 通过；全量测试通过，点库原有 100 个测试不改

- [x] 1.2 定义档案新字段的模型
  - Files: `backend/app/models/base.py`、`backend/app/models/__init__.py`、`backend/tests/test_resume_profile.py`（新建）
  - Steps:
    - 先写测试：
      - `default_scenario` 只接受三个场景键和 null；
      - `job_intention`、`certificates` 显式为 null 时校验失败；
      - `Education` 的 `courses` 默认为空列表，`ranking` 默认为空字符串；
      - 旧格式的档案字典能直接构造 `UserProfile`。
    - 新增 `ScenarioKey`、`JobIntention`、`Certificate`。
    - `Education` 加 `courses`、`ranking`；`UserProfile` 加 `job_intention`、`certificates`、`self_evaluation`、`default_scenario`。
  - Verify: `pytest -q tests/test_resume_profile.py -k model` 通过
  - Depends on: 1.1

- [x] 1.3 读取档案时带出新字段并容错
  - Files: `backend/app/modules/data_entry/profile_service.py`、`backend/app/database.py`、`backend/tests/test_resume_profile.py`
  - Steps:
    - 先写测试：
      - 数据文件里只有旧字段时，GET 返回空的新字段；
      - 数据文件里 `default_scenario` 为 `gov`、`job_intention` 为字符串时，GET 返回 200 且这两个字段为空，迁移接口也返回 200；
      - 直接写一份带新字段的数据文件，重新加载（`_load_all_data`）后，GET 能读到这些字段。
    - `_load_all_data` 的白名单加上新键。
    - `ProfileService.get_profile` 逐个字段容错读取新字段：缺键或值不合法时取空值，并记 warning 日志。
  - Verify: `pytest -q tests/test_resume_profile.py -k read` 通过；`pytest -q tests/test_characterization.py` 11 passed
  - Depends on: 1.2

- [x] 1.4 保存档案只更新发来的字段
  - Files: `backend/app/routes/data_entry/profile.py`、`backend/app/modules/data_entry/profile_service.py`、`backend/app/database.py`、`backend/tests/test_resume_profile.py`
  - Steps:
    - 先写测试，对应 user-profile 规格的各个场景：
      - 保存并读回全部新字段；
      - 非法默认场景返回 422 且档案不变；
      - 发送 `default_scenario: null` 可以清除默认场景；
      - 旧格式请求不清掉新字段；
      - 只发默认场景，其他字段都不变；
      - 教育条目保留课程，重复条目各自匹配，三项都为空的条目不参与匹配；
      - 每种情况都在同一进程内马上 GET，再重新加载后 GET，两次结果一致。
    - 路由把 `profile.model_fields_set`（去掉 `user_id`）传给 `ProfileService.update_profile`。
    - 服务层先取内存里的原档案，把没发的顶层字段沿用原值，教育条目按规格一对一匹配，组成完整的档案字典，再交给 `Database.create_or_update_profile`。
    - `_save_user_data` 的白名单加上新键。
  - Verify: `pytest -q tests/test_resume_profile.py` 通过；全量测试通过；`git diff --exit-code <起点> -- backend/tests/test_characterization.py backend/tests/conftest.py` 无差异。**到这里停下，做 CP1 汇报。**
  - Depends on: 1.3

## 2. 场景模板与简历结构（检查点 CP2）

- [x] 2.1 场景模板的模型、配置与校验
  - Files: `backend/app/models/resume_structure.py`（新建）、`backend/app/models/__init__.py`、`backend/app/modules/resume_structure/__init__.py`（新建）、`backend/app/modules/resume_structure/scenarios.json`（新建）、`backend/app/modules/resume_structure/templates.py`（新建）、`backend/tests/test_resume_structure.py`（新建）
  - Steps:
    - 先写测试：
      - 仓库里的配置能加载出三个模板，内容与 design 的“场景模板”一节一致：模块顺序、类型映射、教育是否带课程和排名、经历模块的建议；
      - 用临时配置验证四种校验失败：缺少某个类型的映射、映射到不在模块顺序里的模块、未知的模块键、模块键重复。
    - 定义模板模型和模块键的固定集合。
    - 按 design 的表格写 `scenarios.json`。
    - `templates.py` 负责加载和校验配置，失败时抛出带原因的异常；在应用启动时加载一次。
  - Verify: `pytest -q tests/test_resume_structure.py -k template` 通过
  - Depends on: 1.4

- [x] 2.2 列出场景模板的接口
  - Files: `backend/app/routes/resume_structure.py`（新建）、`backend/app/routes/__init__.py`、`backend/tests/test_resume_structure.py`
  - Steps:
    - 先写测试：
      - `GET /api/scenarios` 返回三个模板，每个都含 6 种类型的映射；
      - 社招模板把 internship、work 映射到 `work_experience`，campus、other 映射到 null。
    - 新建路由，挂在 `/api` 下。
  - Verify: `pytest -q tests/test_resume_structure.py -k scenarios_api` 通过
  - Depends on: 2.1

- [x] 2.3 时间解析与排序
  - Files: `backend/app/modules/resume_structure/timeline.py`（新建）、`backend/tests/test_resume_structure.py`
  - Steps:
    - 先写测试，覆盖规格“经历按时间倒序”的各个场景和 design 决策 7 的每条规则：
      - 写法：`YYYY.M`、`YYYY.MM`、`YYYY/MM`、`YYYY年M月`、只有年份；
      - “至今”“现在”“目前”“今”视为最晚；
      - 只有一个时间点、识别不出时间时都能正确排序，且排序是稳定的。
    - 实现 `sort_key(time_text)` 和按时间倒序的稳定排序，只用正则。
  - Verify: `pytest -q tests/test_resume_structure.py -k timeline` 通过
  - Depends on: 2.1

- [ ] 2.4 点库一次读出全部数据的只读方法
  - Files: `backend/app/modules/point_library/service.py`、`backend/tests/test_point_library.py`
  - Steps:
    - 先写测试：
      - 一次返回某个用户的全部项目和点，包括各种状态的点；
      - 没有点库文件时返回空，且不创建文件；
      - 调用前后点库文件的哈希相同。
    - 在 `PointLibraryService` 上加一个公开方法，内部只读一次点库。
  - Verify: `pytest -q tests/test_point_library.py -k snapshot` 通过；全量测试通过
  - Depends on: 1.1

- [ ] 2.5 按场景组装简历模块
  - Files: `backend/app/modules/resume_structure/service.py`（新建）、`backend/tests/test_resume_structure.py`
  - Steps:
    - 先写测试，对应规格里“按场景组装简历模块”“经历模块的内容”“点库为空时提示”三个需求的各个场景：
      - 模块按模板顺序排列，空模块不出现；
      - 社招的教育条目不带课程和排名，自我评价标题为“职业概述”；
      - 社招里的实习项目进入 `work_experience`，campus 项目不出现；
      - 只列出 confirmed、locked 的点，没有可用点的项目不出现；
      - 项目一个都没有时 `hints` 含 `POINT_LIBRARY_EMPTY`，有只含 draft 点的项目时不含；
      - 经历模块里的项目按时间倒序。
    - 实现组装服务：读一次档案和一次点库，按模板组装，不写任何文件。
  - Verify: `pytest -q tests/test_resume_structure.py -k assemble` 通过
  - Depends on: 2.1、2.3、2.4

- [ ] 2.6 简历结构接口与错误码
  - Files: `backend/app/routes/resume_structure.py`、`backend/app/exceptions.py`、`backend/tests/test_resume_structure.py`
  - Steps:
    - 先写测试，对应规格“场景的选择与错误”和“简历结构只读”两个需求的各个场景：
      - 使用默认场景，`scenario_source` 为 `default`；
      - 没有可用场景时返回 400 `SCENARIO_REQUIRED`；
      - 场景取值非法时返回 422；
      - `bad.id` 返回 400 `INVALID_USER_ID`；
      - 新用户带场景时返回 200 和空模块；
      - 依次按三种场景请求后，档案文件和点库文件的哈希都不变，也没有新增文件。
    - 新增 `ResumeStructureException`（继承 `FluxCVException`）。
    - 路由先用 `validate_user_id` 校验用户 id，再决定场景，然后调用组装服务。
  - Verify: `pytest -q tests/test_resume_structure.py` 通过；全量测试通过
  - Depends on: 2.2、2.5

- [ ] 2.7 在演示数据副本上试跑（CP2）
  - Files: 不改仓库文件；脚本和输出放在 scratchpad
  - Steps:
    - 把 `backend/data` 复制到 scratchpad，以 `DATA_DIR` 指向副本，启动 uvicorn。
    - 对每个演示用户先调用迁移接口，再按三种场景调用简历结构接口，把输出整理成可读的报告。
    - 检查 `git status --short backend/data` 为空。
  - Verify: 报告里列出每个用户、每种场景的模块顺序和各模块的项目数，经历的时间顺序与规则一致；`git status --short backend/data` 无输出。**到这里停下，做 CP2 汇报，请用户看输出。**
  - No test needed: 人工试跑，自动化覆盖已在 2.1–2.6
  - Depends on: 2.6

## 3. 文档

- [ ] 3.1 更新 `backend/API.md`
  - Files: `backend/API.md`
  - Steps:
    - 写明档案接口新增的字段和“只更新发来的字段”的保存规则。
    - 写明 `GET /api/scenarios` 和 `GET /api/resume-structure/{user_id}` 的参数、响应和错误码。
    - 写明点库项目类型改为 6 种。
  - Verify: 文档里的字段名、路径、错误码与代码一致（逐项对照 `app/routes/resume_structure.py`、`app/models/base.py`）；全量测试通过
  - No test needed: 只改文档
  - Depends on: 2.6
