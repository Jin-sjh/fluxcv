# Design

## Context

现状核对自代码（提交 a42ee63）：

- **档案的保存与加载都是白名单**：
  - `ProfileService.update_profile` 只把 basic_info 的三个字段，以及 education、skills、honors、updated_at、created_at 组成字典，交给 `Database.create_or_update_profile`。
  - 后者把这个字典整个替换进内存 `_memory_storage["profiles"][user_id]`，再由 `_save_user_data` 把 basic_info、education、skills、honors 写回 `user_*.json`。
  - 启动时 `_load_all_data` 也只读这几个键。
  - `ProfileService.get_profile` 同样逐字段拼出 `UserProfile`。

  所以新字段要改四处：模型、`update_profile`、`_save_user_data`、`_load_all_data`/`get_profile`。少改一处，新字段就会悄悄丢失。education 是整列表原样存取的，Education 模型加了字段，文件里自然会带上。
- **POST 是整体替换**：`POST /api/profile/{user_id}` 收到的是完整的 `UserProfile`，请求里没带的字段取模型默认值。旧前端只发旧字段。
- **`created_at` 和 `updated_at` 只存在内存里，不写文件**：这是现有行为，本次不改。
- **项目类型**：`app/models/point.py` 的 `ProjectType = Literal["internship","project","campus","other"]`。迁移时，不在这 4 种之内的类型记为 other。旧接口 `Experience.type` 是自由字符串。演示数据里的旧经历类型只有 internship、project、other 三种。
- **时间格式**：演示数据的经历和教育时间都是 `YYYY.MM-YYYY.MM`，或者 `YYYY.MM-至今`。项目的 `time` 是自由字符串。
- **路由**：都挂在 `/api` 下。点库用 `/api/points`，简历生成占用了 `/api/resume/...`。
- **错误**：`FluxCVException` 支持 `status_code`，由 `main.py` 统一转成 `{"status":"error","code","message","details"}`。参数校验失败返回 FastAPI 默认的 422，这是变更 1 记下的例外。
- **工程评审**：全新上下文子 agent 只读审查，0 Critical / 5 Important / 11 Minor，已逐条核对代码确认属实，处理如下：
  - 合并取内存原值，交给保存的永远是完整字典，见决策 2；
  - 读取容错，见决策 2a；
  - 只发默认场景会清空档案：把"只更新发来的字段"扩到旧字段，见决策 2，用户已确认；
  - 教育条目改为一对一匹配，见决策 2；
  - 回退说明已改正。

  Minor 也都已采纳：删掉了"修改 4 类型断言"的说法，改正了状态过滤的理由，定义了 `POINT_LIBRARY_EMPTY`，细化了时间解析和错误判断顺序，规定了显式 null 的处理，CP2 先迁移再试跑，改正了文件路径，补上 API.md，点库只读一次，模板校验加了重复键检查。
- **前人经验**：`archive/2026-12-13-experience-point-library/knowledge.md`（modules 含 backend/database）。这次沿用其中两点：
  - 改动现有数据结构，先在 `backend/data` 的副本上试跑：CP2 用演示数据副本，调用简历结构接口看三种场景的实际输出；
  - 新文件写入一律原子写入。本次的新写入都在 `user_*.json` 现有的保存路径上，见 Risks。

## Goals / Non-Goals

**Goals:**

- 档案能存取 4 个新的可选字段和默认场景，旧前端保存档案时不会把它们清掉。
- 项目类型有 6 种。
- 实习、校招、社招三种场景模板作为仓库配置，后端可以读取和校验。
- 简历结构接口：按场景组装模块，不调 LLM，不写文件。
- 满足 proposal 的 10 条验收。

**Non-Goals:**

- 两层选择（选经历、选描述）、按相关性排序描述、列出没覆盖的 JD 要求：都属于变更 3。
- 保存选择结果或简历快照（PRD 4.7）。
- 删除旧接口（另开变更），以及旧 `Experience.type` 的取值。
- 用户自定义模板、国企和体制内场景。
- 前端、Markdown 协议文本和渲染（PRD 4.6）。
- 旧档案接口的 user id 校验（I-010）。

## Impact Analysis

- **Direct changes**：
  - `app/models/base.py`：
    - 新增 `JobIntention`（positions、cities）、`Certificate`（name、detail）；
    - `Education` 加 `courses`、`ranking`；
    - `UserProfile` 加 `job_intention`、`certificates`、`self_evaluation`、`default_scenario`；
    - 新增 `ScenarioKey = Literal["internship","campus_recruit","social_recruit"]`。
  - `app/models/point.py`：`ProjectType` 加 `work`、`research`。
  - 新增 `app/models/resume_structure.py`：场景模板和结构响应的模型。
  - `app/modules/data_entry/profile_service.py`：读写新字段，合并请求里没带的字段（决策 2）。
  - `app/database.py`：`_save_user_data` 和 `_load_all_data` 的白名单加新键。
  - `app/modules/point_library/migration.py`：类型照搬的范围用 `ProjectType` 的取值，不再写死 4 种。
  - 新增 `app/modules/resume_structure/`：
    - `scenarios.json`：三份模板；
    - `templates.py`：加载并校验模板；
    - `service.py`：组装结构。
  - 新增 `app/routes/resume_structure.py`，挂两个路由：`GET /api/scenarios`、`GET /api/resume-structure/{user_id}`。
  - `app/routes/data_entry/profile.py` 的 POST 把请求里出现过的字段（`model_fields_set`）传给服务。
  - `app/modules/point_library/service.py`：加一个公开的只读方法，一次读出全部项目和点（决策 6）。
  - `backend/API.md`：按后端规则，补上改到的档案接口和两个新接口。
  - 测试：
    - 新增 `tests/test_resume_profile.py`（档案新字段）和 `tests/test_resume_structure.py`；
    - 点库已有测试没有把类型限定为 4 种的断言，可以原样通过；新增 work、research 的建项目、改类型和迁移测试。
- **Upstream / downstream and interfaces**：
  - `GET /api/profile` 的响应多出 4 个字段；每个 education 条目多出 `courses`、`ranking`。旧字段不变。
  - `POST /api/profile` 接受这些新字段，响应不变。
  - 点库接口的 `type` 多两种合法取值。
  - 新增两个只读接口。
  - 简历生成、匹配、优化会话读的是 experiences 和 skills，不受影响。
- **Existing data and state**：
  - 已有的 `user_*.json` 不迁移，缺键时按空值处理。
  - 已有点库里类型为 other 的项目保持原样：迁移有幂等记录，不会重跑。
  - 演示数据不改。

## Decisions

1. **新字段放进现有档案接口和 `user_*.json`**（已与用户确认）。不另开文件：档案只存在一处，前端读一个接口就够了。代价是要改白名单保存路径的四处地方，测试逐一覆盖。

2. **POST 只更新请求里出现过的字段**（工程评审第 1、3 条）：
   - 路由把 `profile.model_fields_set` 传给 `ProfileService.update_profile`。
   - 合并在服务层做：先用 `Database.get_profile` 取**内存里**的原档案（GET 读的也是它），把没出现的顶层字段沿用原值，组成**完整**的档案字典，再交给 `create_or_update_profile`。内存和文件拿到的是同一份完整数据，不会出现"文件保住了、内存丢了"。不在 `_save_user_data` 里做合并：它对缺的键会写默认值。
   - **范围**：这条规则同时作用于旧字段（basic_info、education、skills、honors）和新字段。只作用于新字段的话，前端只发 `default_scenario` 时就会把姓名、教育等全部清空。现有前端（onboarding、resume 页）每次都发完整的旧字段，行为不变；只有"只发一部分字段"的请求，从"清空没发的字段"变为"保留没发的字段"。**这是对现有行为的改动，2026-12-14 用户已确认。**
   - 要清空一个字段，就显式发送空值：`""`、`[]`、空对象；`default_scenario` 发 `null`。列表或对象字段显式发 `null` 时返回 422，避免把"清空"和"没发"混在一起。
   - 教育条目的 `courses`、`ranking`：某个条目没带这两个键时，按顺序在原列表里找第一个**还没被用过**、且 school、major、degree 都相同的条目，沿用它的值，每个原条目只用一次。三项都为空的条目不参与匹配。找不到就为空。
   - 备选方案是所有字段都整体替换。没有采用，因为旧前端每保存一次档案，新字段就会被清掉一次。

2a. **读取容错**（工程评审第 2 条）：`get_profile` 读新字段时，缺键按空值处理；值不合法（比如 `default_scenario` 不在三种之内、`job_intention` 不是对象）时按空值处理，并记 warning 日志，不抛异常。这和现有代码对 education 的容错方式一致。否则一个脏文件会让档案、匹配、简历生成、迁移等所有调用 `get_profile` 的接口都返回 500。

3. **默认场景取值与写入**：
   - `default_scenario` 只能是 `internship`、`campus_recruit`、`social_recruit` 之一，或者为 null，其他值返回 422。
   - 它由前端在用户选完场景后，通过 POST 写入；简历结构接口不会顺手写回（验收 9）。
   - 场景键不用 `campus`，是为了不和项目类型 `campus` 混淆。

4. **场景模板是仓库里的 JSON 配置**：`app/modules/resume_structure/scenarios.json`，启动时加载并用 Pydantic 校验。校验内容：
   - 6 种项目类型都必须出现在映射里，值可以是某个经历模块，也可以是 null（不显示）；
   - 每个映射到的经历模块都必须出现在模块顺序里；
   - 模块键必须是已知的键，模块顺序里不能有重复的键。

   三个场景必须齐全，模板里不能有未知字段（代码审查 M-2、M-3）。校验失败时启动报错，不会带着一份坏模板运行。不开放用户自定义（已确认）。备选方案是把模板写成 Python 常量。没有采用，因为 JSON 不懂代码的人也能审阅和修改，变更 3 的提示词也能直接读。

5. **模块键（固定集合）**：

   | 键 | 内容来源 | 何时算空 |
   |---|---|---|
   | `basic_info` | 档案 basic_info | name、phone、email 都为空 |
   | `job_intention` | 档案 job_intention | positions 和 cities 都为空 |
   | `self_evaluation` | 档案 self_evaluation | 去掉空白后为空 |
   | `education` | 档案 education（含 courses、ranking；按模板的 `education_detail` 决定是否带出这两项） | 列表为空 |
   | `internship_experience`、`work_experience`、`project_experience`、`campus_experience`、`research_experience`、`other_experience` | 点库的项目和点，按模板的类型映射归入 | 没有任何项目归入，或归入的项目都没有可用的点 |
   | `skills` | 档案 skills | 列表为空 |
   | `certificates` | 档案 certificates | 列表为空 |
   | `honors` | 档案 honors | 列表为空 |

   经历模块的标题由模板给出，同一个键在不同场景下可以有不同的标题。例如社招的 `work_experience` 叫"工作经历"，实习场景里实习和工作合并成 `internship_experience`，叫"实习经历"。

6. **简历结构里的经历内容**：
   - 只用点库的数据，不读旧的 `experiences`：旧经历通过迁移进入点库，变更 3 的选择也只从点库里选。
   - **`POINT_LIBRARY_EMPTY`**：用户在点库里一个项目都没有（包括点库文件不存在）时，响应的 `hints` 带上它，提示前端引导用户迁移。有项目、但没有可用点的情况不算，经历模块照常按"空"处理。
   - 一个项目下只列出状态为 `confirmed` 或 `locked` 的点。`draft` 是用户还没写完的点；`suggested` 是 AI 提出、用户还没确认的点（点库规格里它存进库，但 PRD 要求用户接受后才算数）；`archived` 不参与拼接。这三种都不进简历。没有可用点的项目不出现。`list_points` 默认只排除 archived，所以组装时还要再过滤一次。（2026-12-14 用户已确认，验收 7 已同步修改。）
   - 点的顺序按创建顺序（点库文件里的顺序）。按相关性排序是变更 3 的事。
   - 点库只读一次：给 `PointLibraryService` 加一个公开的只读方法，一次读出某用户的全部项目和点，避免每个项目都重读一次文件，同时保证同一次组装用的是同一份数据。

7. **项目按时间倒序**（工程评审补了各种边界情况）：
   - 从 `time` 里按出现顺序找时间点。可识别的写法：`YYYY.M(M)`、`YYYY/M(M)`、`YYYY年M(M)月`、单独的 `YYYY`。为了不和区间分隔符混淆，不识别 `YYYY-MM`。`2023.6` 和 `2023.06` 视为同一个月。
   - 第一个时间点是开始时间。最后一个时间点是结束时间；如果 `time` 里含有 `至今`、`现在`、`目前`，或分隔符后紧跟 `今`（如 `2021.07-今`），结束时间视为最晚；单独出现在名称里的“今”不算（代码审查 M-5）。只有一个时间点时，结束时间等于开始时间。
   - 时间点比较时，只有年份的记为该年 0 月，所以在同一年内排在有月份的时间点之后。
   - 排序键依次为：结束时间降序、开始时间降序。解析不出时间的项目放到最后，彼此保持点库里的顺序（稳定排序）。
   - 上面每条规则各有一个测试。只用正则解析，不引入日期库。

8. **接口形状**：
   - `GET /api/scenarios` → `[{key, name, modules:[{key,title}], type_mapping:{<type>: <module_key>|null}, education_detail:{courses:bool, ranking:bool}, guidance:{<module_key>: {entries:"2-4", bullets:"3-5", focus:"..."}}}]`
   - `GET /api/resume-structure/{user_id}?scenario=<key>` → `{user_id, scenario, scenario_source: "request"|"default", modules:[{key, title, content}], hints:[...]}`
   - 各模块的 `content`：
     - 经历模块：`[{project:{...Project}, points:[...ExperiencePoint]}]`；
     - 教育：条目列表；
     - 其余：对应字段的原值。
   - 错误：
     - `scenario` 取值非法：422；
     - user id 不合法：400 `INVALID_USER_ID`（复用点库的 `validate_user_id`）；
     - 没传场景、档案也没有默认场景：400 `SCENARIO_REQUIRED`（新增 `ResumeStructureException`，继承 `FluxCVException`）。
   - **判断顺序**：先校验用户 id，再判断场景。user id 合法、但档案和点库都不存在时：带了场景就返回 200，模块全部为空（只有 `hints`）；没带场景就返回 `SCENARIO_REQUIRED`。FastAPI 先校验 query 参数，所以 user id 和场景同时非法时，返回的是 422。这一点写进 spec。
   - 选用 `/api/scenarios`，而不是 `/api/resume-structure/scenarios`：后者会把一个叫 "scenarios" 的用户 id 挡住。

9. **简历结构接口只读**：读档案时走 `ProfileService.get_profile`，读点库时走 `PointLibraryService` 的公开读方法（`list_projects`、`list_points`），两者都不写文件。测试用调用前后的文件哈希验证。`get_profile` 会就地规范化内存里的旧经历（变更 1 记过），但不写文件，不影响验收 9。

10. **项目类型扩为 6 种**：`ProjectType` 加 `work`、`research`。迁移改用 `typing.get_args(ProjectType)` 判断类型是否合法，6 种都照搬。旧 `ExperienceType` 枚举不动，它在删除旧接口的变更里一并处理。

## 场景模板（2026-12-14 用户已审核通过）

三份模板共用决策 5 的模块键。"建议"是给变更 3 的选择提示词用的软约束，用户可以超出（Q9）。

**实习（`internship`）**：面向在校生找实习，突出可迁移能力和学习能力。

| 顺序 | 模块 | 标题 | 建议 |
|---|---|---|---|
| 1 | basic_info | 基本信息 | |
| 2 | job_intention | 求职意向 | |
| 3 | education | 教育背景（带主修课程、排名） | |
| 4 | internship_experience ← internship、work | 实习经历 | 1–3 段，每段 3–4 条；侧重与岗位相关的具体产出 |
| 5 | project_experience ← project、research | 项目经历 | 1–3 段，每段 3–4 条；侧重个人承担的部分和用到的技能 |
| 6 | campus_experience ← campus | 校园经历 | 1–2 段，每段 2–3 条；侧重组织、协作、执行 |
| 7 | other_experience ← other | 其他经历 | 0–1 段，每段 2–3 条 |
| 8 | skills | 专业技能 | |
| 9 | certificates | 证书与语言 | |
| 10 | honors | 荣誉奖项 | |
| 11 | self_evaluation | 自我评价 | |

**校招（`campus_recruit`）**：面向应届生的正式岗位，教育和实习同样重要，科研并入项目。

| 顺序 | 模块 | 标题 | 建议 |
|---|---|---|---|
| 1 | basic_info | 基本信息 | |
| 2 | job_intention | 求职意向 | |
| 3 | education | 教育背景（带主修课程、排名） | |
| 4 | internship_experience ← internship、work | 实习经历 | 2–4 段，每段 3–5 条；侧重量化结果和与岗位的直接对应 |
| 5 | project_experience ← project、research | 项目经历 | 1–3 段，每段 3–5 条；侧重技术或方法深度 |
| 6 | campus_experience ← campus | 校园经历 | 1–2 段，每段 2–3 条；侧重领导力和成果 |
| 7 | other_experience ← other | 其他经历 | 0–1 段，每段 2–3 条 |
| 8 | honors | 荣誉奖项 | |
| 9 | skills | 专业技能 | |
| 10 | certificates | 证书与语言 | |
| 11 | self_evaluation | 自我评价 | |

**社招（`social_recruit`）**：面向有工作经验的人，工作经历优先，教育压缩，校园经历不显示，其他经历放在最后。

| 顺序 | 模块 | 标题 | 建议 |
|---|---|---|---|
| 1 | basic_info | 基本信息 | |
| 2 | job_intention | 求职意向 | |
| 3 | self_evaluation | 职业概述 | 放在前面，作为概述 |
| 4 | work_experience ← work、internship | 工作经历 | 2–4 段，每段 3–5 条；侧重业务结果、职责范围、量化指标 |
| 5 | project_experience ← project、research | 项目经历 | 1–3 段，每段 3–5 条；侧重个人角色和项目规模 |
| 6 | education | 教育背景（不带主修课程和排名） | |
| 7 | skills | 专业技能 | |
| 8 | certificates | 证书与语言 | |
| 9 | honors | 荣誉奖项 | |
| 10 | other_experience ← other | 其他经历 | 0–1 段，每段 2–3 条（CP2 后用户决定加上：旧数据里类型标成 other 的工作，在社招下不能被隐藏） |
| — | campus → 不显示 | | |

## Compatibility

- 旧字段的格式和含义不变；新字段只是追加。旧前端会忽略不认识的字段，保存时也不会清掉新字段（决策 2）。
- POST 从"整体替换"改为"只更新发来的顶层字段"（决策 2）。现有前端每次都发完整的旧字段，结果和原来一样；特征测试同样发完整档案，可以原样通过。
- 缺少新键的旧 `user_*.json` 读出来是空值，不需要迁移。
- 项目类型只是放宽了取值，已有点库数据仍然合法。
- 新接口是新增路径，没有和现有路径冲突（已核对 `/api/resume/...`、`/api/points/...`）。

## Regression Scope

- `pytest -q tests` 全量运行。特征测试 11 个原样通过，重点是档案往返写入和写到数据目录这两个。
- 点库 100 个测试原样通过。
- 档案接口：
  - 只带旧字段保存、带新字段保存、混合保存、只发 `default_scenario`；
  - 每种都在**同一进程里**马上 GET，再模拟重启（`_load_all_data`）后读取；
  - 文件里有脏值或缺键时，档案、匹配、迁移不返回 500。
- 简历结构：三种场景、空模块、点的状态过滤、时间排序、错误码、只读。
- CP2 在演示数据副本上，先调用迁移接口生成点库（副本里原本没有点库），再用真实 uvicorn 调用三种场景，人工查看输出。

## Rollback

- revert 本变更的提交即可。
- `user_*.json` 里多出的顶层新键在旧代码下会被忽略。旧代码保存档案时会先读出整个文件，只覆盖 4 个旧键，所以顶层新键会保留；只有 education 条目里的 `courses`、`ranking` 会被前端发来的旧格式覆盖而丢失。
- 点库里类型为 `work`、`research` 的项目，在旧代码下会让 `list_projects` 和 `update_project` 校验失败返回 500，`list_points` 不受影响。回退前要先把它们改成 `other`，这一条写进交付说明。
- 不涉及外部系统。

## Checkpoints

- **CP1**：模型、档案新字段的存取、项目类型 6 种都已完成，全量测试通过。停下汇报：档案往返和保留原值的测试结果。
- **CP2**：场景模板配置和简历结构接口已完成。停下汇报：在演示数据副本上跑三种场景的实际输出，请用户看模块顺序、合并和过滤是否符合预期。
- **CP3**：回归和审查之前，全量测试通过，`backend/data` 没有改动。

## Risks / Trade-offs

- **[`user_*.json` 的保存不是原子写入，也没有锁]** → 这是现有行为，本次只在白名单里加键。整体改成原子写入属于存储层重构，不在本次范围。新增的字段让单次写入多了几个键，并不扩大风险面。
- **[POST 改为只更新发来的字段，旧字段也一样]** → 现有前端都发完整的旧字段，不受影响；只发一部分字段的调用方，从"清空没发的字段"变为"保留"。用户已确认，写进 spec。
- **[教育条目靠 school、major、degree 一对一匹配来保留 courses 和 ranking]** → 用户改了学校名等字段后，这个条目的 courses 和 ranking 会被清空。可以接受：改了学校名，原来的课程本来就未必还适用。新前端会整体发送这两个字段，不依赖匹配。
- **[时间解析有限]** → 只认常见格式，解析不出的排到最后，不报错。CP2 试跑时检查演示数据的排序。
- **[模板内容是 AI 起草的]** → 方案阶段请用户逐场景审核，以后要改只需改 JSON，并加测试校验配置的完整性。
- **[经历只来自点库]** → 没迁移的用户看不到经历模块。用 `POINT_LIBRARY_EMPTY` 提示前端引导用户迁移，不在这个只读接口里自动迁移（验收 9）。

## Open Questions

- 无。决策 2 的保存语义、决策 6 的状态过滤和三种场景模板，用户都已确认。
