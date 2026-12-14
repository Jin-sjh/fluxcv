# Design

## Context

- **现状**：
  - 变更 1 的点库按用户一个文件放在 `DATA_DIR/point_library/{user_id}.json`，`Database` 里有读、整文件原子替换、删除三个同步方法；服务层每个公开方法都是一次同步的"读—改—写"，中间没有 await。
  - 变更 2 的 `build_structure(user_id, scenario)` 一次读出档案和点库，返回按场景组装好的模块：档案模块（基本信息、教育、技能等，空的不出现）加经历模块（只含 confirmed、locked 的点，项目按时间倒序）。它还负责校验用户 id 和决定场景（请求优先，其次档案默认场景，都没有返回 400 `SCENARIO_REQUIRED`）。经历模块的内容是 `[{"project": {...}, "points": [{...}]}]`，点里已有 `id`、`line`、`tags`、`metric`、`version`。
  - 变更 3 的选择结果不保存，前端拿到后由用户调整。
  - `Database.delete_user` 在删档案和旧经历之后，还会删点库（id 不合法时跳过），日志记录失败。`DELETE /api/profile/{user_id}` 调用它。
  - 现有简历相关路径：`/api/resume/*`（旧的生成和导出）、`/api/resume-structure`、`/api/resume-selection`。新路径用复数 `/api/resumes`。
- **引用的归档经验**：
  - `2026-12-14-resume-structure/knowledge.md`："从原值取值再写回时先判断类型"，"新增规则表先用真实演示数据试跑"，"嵌套结构的新字段按每一项设计和测试"。本设计的做法：快照的内容整块来自 `build_structure` 的输出，不自己再拼一遍；同步时按点逐个处理，点缺失只影响这一个点（决策 6）；CP1、CP2 在演示数据副本上试跑。
  - `2026-12-13-experience-point-library/knowledge.md`："先在演示数据副本上试跑，看过结果再定规则"。同上。
  - `2026-12-14-two-layer-selection/knowledge.md`："响应里回显外部输入的地方都要限长"，"真实 LLM 的质量不要提前宣称"。本变更不调 LLM；用户输入的标题、公司、岗位、渠道、JD 原文都设了长度上限。
- **约束**：后端规则要求测试不读写 `backend/data`、不调用真实 LLM；新接口不得扩大 I-003（无鉴权）暴露的数据面之外的东西，简历里有姓名、电话、邮箱，暴露面与 `user_*.json` 相同，不更大。

## Goals / Non-Goals

**Goals:**

- 满足 proposal 的 12 条验收。
- 快照保存即冻结：读取一份已保存的简历，结果只取决于这份文件，不再读点库和档案。
- 每个写操作要么完全生效，要么什么都不改。

**Non-Goals:**

- 覆盖层、协议文本、主题、渲染、PDF 导出。
- 重新按 JD 选点、调 LLM。
- 前端、鉴权、限流、简历数量上限。
- 完整的投递管理（提醒、统计、多渠道）。

## Impact Analysis

- **Direct changes**:
  - 新增 `backend/app/modules/resume_snapshot/`：`service.py`（保存、读取、修改、状态流转、同步、复制、删除）、`freeze.py`（把选择冻结成模块、同步时刷新）；
  - 新增 `backend/app/models/resume_snapshot.py`，在 `models/__init__.py` 导出；
  - 新增 `backend/app/routes/resume_snapshot.py`，在 `routes/__init__.py` 挂载到 `/api`；
  - `backend/app/database.py`：新增 `load_resumes`、`save_resumes`、`delete_resumes`，`delete_user` 连带删除简历；
  - `backend/app/exceptions.py`：新增 `ResumeSnapshotException`；
  - `backend/API.md`：新增一节；
  - 新增测试 `backend/tests/test_resume_snapshot.py`，并在 `test_resume_profile.py` 里补用户删除连带删简历的用例。
- **Upstream / downstream and interfaces**:
  - 只读调用 `build_structure`、`get_templates`，不修改它们。
  - 新接口是新增契约；唯一改变的现有契约是 `DELETE /api/profile/{user_id}` 的副作用（多删简历），响应不变。
  - 前端没有调用方；`frontend/src/types/` 不改。
- **Existing data and state**: 新增 `DATA_DIR/resumes/{user_id}.json`；`user_*.json` 和点库文件不改。没有数据迁移；没有简历文件的用户读出来是空列表。

## Decisions

1. **接口**：路径 `/api/resumes/{user_id}`，用户 id 校验和点库一致（字母、数字、`_`、`-`，最长 64）。

   | 操作 | 方法与路径 | 成功状态码 |
   |---|---|---|
   | 保存 | `POST /api/resumes/{user_id}` | 201 |
   | 列表 | `GET /api/resumes/{user_id}?status=` | 200 |
   | 读取 | `GET /api/resumes/{user_id}/{resume_id}` | 200 |
   | 修改标题和 JD | `PATCH /api/resumes/{user_id}/{resume_id}` | 200 |
   | 标记已投递 | `POST .../{resume_id}/submit` | 200 |
   | 标记已淘汰 | `POST .../{resume_id}/archive` | 200 |
   | 同步点库最新 | `POST .../{resume_id}/sync` | 200 |
   | 复制 | `POST .../{resume_id}/copy` | 201 |
   | 删除 | `DELETE .../{resume_id}` | 200，`{"success": true, "id": ...}` |

   - 为什么状态流转用动作子路径、不用 `PATCH status`：每个动作的前置条件和附带数据不同（投递要带公司、岗位、渠道），分开写校验更清楚，也与点库的 `/{point_id}/status` 风格一致。
   - 所有请求模型 `extra="forbid"`。

2. **保存请求**：`{"title"?, "scenario"?, "jd": {"company", "position", "text"}, "selection": [{"project_id", "point_ids": [...]}]}`。
   - `title` 最长 100，去首尾空白；保存时没给或为空，取"公司 · 岗位"（只有一个非空取那一个，都没有取"未命名简历"），拼完后统一截断到 100。`PATCH` 只改请求里给出的字段，改了公司或岗位时标题不会自动重算；`PATCH` 里显式给空标题返回 422。
   - `jd.text` 去首尾空白后非空、最长 10000（与变更 3 一致）；`company`、`position` 默认空，各最长 100。
   - `selection` 至少一项、最多 50 个项目；每项 `point_ids` 至少一个、最多 200 个；`project_id` 和每个点 id 最长 64 个字符。写进错误 `details` 的 id 一律截断到 64 个字符，`RESUME_NOT_FOUND` 里回显的 `resume_id` 同样截断。
   - 项目和点的顺序就是简历里的顺序，但冻结时按模块分组、模块按模板顺序：同一模块内与请求一致，请求里跨模块交错的顺序不保留。
   - 为什么由前端传选定的点：用户可能在变更 3 的结果上增删、重排，后端只做校验和冻结，不重新选（proposal 已确认）。

3. **冻结的做法**：保存时调用 `build_structure(user_id, scenario)`（得到场景、档案模块和当前可用的项目与点），再从它的输出里挑选，不额外读点库或档案。
   - 档案模块原样拷贝（深拷贝）。
   - 经历模块：遍历 `build_structure` 返回的经历模块，把每个模块的内容替换成"请求里选中的、属于该模块的项目，按请求顺序，每个项目只带选中的点，按请求顺序"；没有被选中项目的模块丢掉。模块顺序仍是模板顺序。
   - 点只保留 `id`、`line`、`tags`、`metric`、`version`（PRD 的"点 id + 当时版本"，加上原文），不带 `status`、`source` 等内部字段；项目只保留 `id`、`name`、`organization`、`role`、`time`、`type`。
   - 选中的项目和点必须出现在 `build_structure` 的输出里。不在的统一返回 400 `INVALID_SELECTION`，`details` 带 `reason` 和对应 id，`reason` 取 `duplicate_project`、`unknown_project`（项目不存在，或没有可用的点，或该项目的类型在当前场景下被隐藏）、`duplicate_point`、`unknown_point`（点不存在，或状态不是 confirmed、locked，或所属项目不可用）、`point_not_in_project`（点在 `build_structure` 的输出里，但属于别的项目）。判断顺序固定：先查项目重复，再查项目是否可用，然后逐个点依次查重复、是否存在、是否属于该项目；遇到第一个问题就返回。为什么不区分"不存在"和"状态不对"：区分要多读一次点库，用户看到的修复办法一样（刷新选点页）。
   - 保存的场景记在快照里，之后同步用它；场景的决定与变更 2 相同（请求优先，其次档案默认场景，都没有返回 400 `SCENARIO_REQUIRED`）。
   - 为什么经历内容复用 `build_structure` 的输出：它已经保证了"只含 confirmed、locked 的点"，重新实现会漂移。

4. **快照结构**（存储和返回同一个形状）：

```json
{
  "id": "uuid", "title": "字节 · 产品实习生", "status": "draft",
  "scenario": "campus_recruit",
  "jd": {"company": "字节", "position": "产品实习生", "text": "……"},
  "modules": [
    {"key": "basic_info", "title": "基本信息", "content": {"name": "张三", "phone": "", "email": ""}},
    {"key": "internship_experience", "title": "实习经历",
     "content": [{"project": {"id": "...", "name": "...", "organization": "", "role": "", "time": "", "type": "internship"},
                  "points": [{"id": "...", "line": "……", "tags": [], "metric": null, "version": 3}]}]}
  ],
  "applied_to": null,
  "created_at": "…", "updated_at": "…"
}
```

   - `applied_to`：`{"company", "position", "applied_at", "channel"}` 或 null。
   - 文件结构：`{"schema_version": 1, "user_id": "...", "resumes": {"<id>": {...}}}`，字典保持插入顺序；`modules` 的形状与 `ResumeModule` 一致，方便以后协议文本直接取用。
   - 列表摘要：`id`、`title`、`status`、`scenario`、`jd.company`、`jd.position`、`applied_to`、`created_at`、`updated_at`，不含模块内容。按插入顺序倒序（最新的在前）；为什么不按 `created_at` 排：同一毫秒保存的两份时间戳会相同，插入顺序更稳。
   - 为什么用"字典 + id 做键"而不是列表：读、改、删都按 id，不用遍历。

5. **状态机**（只有三个状态，动作是边）：
   - `draft` → `submitted`（`submit`）；`draft`、`submitted` → `archived`（`archive`）；`archived` 是终态。
   - `PATCH` 和 `sync` 只允许 `draft`；`submit` 只允许 `draft`；`archive` 允许 `draft`、`submitted`。
   - 违反时返回 409 `RESUME_STATUS_CONFLICT`，`details` 带当前状态和被拒绝的动作，文件不变。
   - `submit` 请求体可以不带（模型字段都有默认值）：`{"company"?, "position"?, "applied_at"?, "channel"?}`。公司和岗位没给时各自取 `jd` 里的；**任何一个**最后仍为空，返回 422 `APPLICATION_INCOMPLETE`（业务异常，格式与其他业务错误一致，不是 FastAPI 的 `detail` 格式）。`applied_at` 没给取当前时间（UTC，ISO 格式），给了就按用户给的记，不校验是否是未来、没带时区按 UTC；`channel` 默认空，最长 100。
   - 已投递（`submitted`）的整份冻结：除 `archive` 外没有任何写操作；删除除外（决策 8）。

6. **同步点库最新**：只对草稿。调用 `build_structure(user_id, 快照里的场景)` 得到当前的档案模块和可用的项目与点，然后：
   - **档案模块**：以当前为准，整体换成当前值。后来被用户清空的模块会消失，响应的 `dropped_modules` 列出这些模块的 key，让前端提示用户；新出现的模块会加进来。
   - **模块顺序**：按当前模板的顺序排；经历模块只保留快照里已有的（不新增、不删除），快照里有但当前模板已没有的经历模块按原相对顺序放在最后。
   - **经历模块**：以快照里的（项目 id，点 id）为键逐个处理。点在 `build_structure` 输出里、并且仍属于同一个项目 → 用当前的 `line`、`tags`、`metric`、`version` 覆盖；否则保留快照里的原文不动，记进响应的 `unsynced_points`（点 id、项目 id、原文、`reason`）：`moved`（点现在属于别的项目）或 `unavailable`（已归档、状态不再是 confirmed 或 locked、已不存在、所在项目不可用）。
   - **项目信息**：项目还在 `build_structure` 的输出里时，刷新 `name`、`organization`、`role`、`time`；`type` 保持保存时的值，因为模块归属是按它定的，改了会让 `type` 与所在模块不一致。项目已不可用时保留原样。
   - **不改**：项目和点的顺序、模块归属、选了哪些点（点库里新增的点不会自动加入）。
   - 响应：`{"resume": 完整快照, "unsynced_points": [...], "dropped_modules": [...]}`；`updated_at` 总是更新（记录最近一次同步，哪怕没有变化）。
   - 为什么不重新选点：proposal 已确认，重新选点就是再调一次变更 3 的接口、再保存一份。
   - 为什么缺失的点保留原文：用户已经把它写进简历，丢掉内容比留着旧内容更难发现和恢复。

7. **复制**：任意状态都可以复制，复制出新的 `draft`：新 id，`modules`、`scenario`、`jd` 深拷贝，`applied_to` 置空，标题为"原标题（副本）"，超过 100 个字符时截掉原标题的末尾，保证加上后缀正好不超限；原简历不变。

8. **删除**：任何状态都可以删，只删这一份；不存在返回 404。删除不可恢复（和点库的删除用户一致）。为什么已投递的也能删：简历归用户所有（PRD 4.7），用户有权清理；"已淘汰"才是用来保留记录的状态。

9. **用户删除连带删简历**：`Database.delete_user` 里在删点库之后调用 `Database.delete_resumes(user_id)`，**放在自己独立的 try 里**，捕获与点库删除相同的两类异常（`PointLibraryException`、`OSError`），不能和点库删除共用一个 try：点库删除失败不能让简历被跳过。只对合法 id；失败只记日志（日志级别 error），不让用户删除因此失败。`DELETE /api/profile/{user_id}` 的响应不变。删除失败会留下残留文件，同一个 user_id 重建后旧简历会重新可见，写进风险。

10. **存储与并发**：`Database.load_resumes / save_resumes / delete_resumes`，一个用户一个文件，整文件写临时文件再替换，与点库完全一致。服务层的每个公开方法在 `build_structure` 返回之后，用**同一段同步代码**完成"读文件、查找简历、检查状态、修改、写文件"，中间没有 await；检查状态不能放在 await 之前再直接写。需要 `build_structure` 的 `save` 和 `sync` 可以在 await 之前先做一次便宜的存在性和状态预检，只用来尽早返回错误，最终以 await 之后的检查为准。路由一律用 `async def`（与点库路由同理，不能用线程池的 `def`）。单进程 asyncio 下同一用户的写不会交错；这依赖"await 之后到写完之间没有挂起点"，测试里用一个会真正让出事件循环的假 `build_structure` 来验证状态检查在 await 之后。
   - 失败不留痕：校验都在写之前完成；写用原子替换。
   - 为什么不放进 `user_*.json`：它按白名单重写（变更 2 的经验），简历快照体积大且独立演进；单独的文件让"保存简历"永远不会影响档案和点库。
   - 为什么不放进点库文件：点库有自己的版本和历史规则，混在一起会让两边的读改写互相影响。

11. **错误码**（新增的公共契约，请在确认方案时一并确认）：

    | 情况 | 状态码 | `code` |
    |---|---|---|
    | 用户 id 不合法 | 400 | `INVALID_USER_ID`（已有） |
    | 没有场景 | 400 | `SCENARIO_REQUIRED`（已有） |
    | 选择无效 | 400 | `INVALID_SELECTION`，`details.reason` |
    | 简历不存在 | 404 | `RESUME_NOT_FOUND` |
    | 状态不允许这个动作 | 409 | `RESUME_STATUS_CONFLICT` |
    | 投递时公司或岗位为空 | 422 | `APPLICATION_INCOMPLETE` |
    | 请求体或查询参数校验失败（含 `?status=` 非法值、id 过长、数量超限） | 422 | FastAPI 默认格式 |

    保存和复制返回 201，现有接口都是默认 200，这是有意的变化（proposal 验收 1 已写明），在 `API.md` 里说明。

    新异常类 `ResumeSnapshotException(message, code, status_code, details)`，与 `ResumeSelectionException` 同形。

## Compatibility

- 现有接口的请求、响应、错误码都不变；唯一的行为扩展是用户删除多删简历。
- 对 `build_structure`、`get_templates` 只读调用；对点库、档案服务不调用写方法。
- `Database` 只新增静态方法和 `delete_user` 里一次调用，不改现有方法的签名。
- 不新增依赖、环境变量。新错误码 `INVALID_SELECTION`、`RESUME_NOT_FOUND`、`RESUME_STATUS_CONFLICT` 要写进 `API.md`。
- 快照里的 `schema_version` 为以后加覆盖层、协议文本、主题字段留口：新字段缺失时读出为空。

## Regression Scope

- 新增行为：`test_resume_snapshot.py`；用户删除的连带删除放在 `test_resume_profile.py`。
- 必跑：全量 `pytest -q tests`，其中 `test_characterization.py` 11 个必须原样通过；`test_point_*.py`、`test_resume_structure.py`、`test_resume_selection.py` 证明被复用的部分没变；`test_resume_profile.py` 里用户删除的原有用例必须仍通过。
- 不需要前端检查（没有改动）。
- 阶段 5 的 QA：真实 uvicorn、演示数据副本，走完整个流程，中途重启一次（证明冻结不依赖内存），并比较 `user_*.json` 和点库文件的哈希前后不变。

## Rollback

- 回退代码即可。已写入的 `DATA_DIR/resumes/*.json` 会变成没人读的孤立文件，不影响其他功能；需要时整个删除 `DATA_DIR/resumes/` 目录。仓库里的 `backend/data` 没有这个目录，演示数据不受影响。
- 用户删除的连带删除回退后不再清理简历文件，同样只是孤立文件。

## Checkpoints

- **CP1（存储、冻结、保存做完之后）**：停下，在演示数据副本上对一个用户保存一份简历，把实际落盘的 JSON 和读取结果给用户看，确认快照的形状（保留哪些字段、档案模块是否合适）。这是以后覆盖层、协议文本要依赖的结构，改它最贵。
- **CP2（全部接口做完之后）**：在演示数据副本上用真实 uvicorn 走完整个流程：保存、读取、改点库后再读取（验证冻结）、同步（验证 `unsynced_points`）、标记已投递、复制、删除、删除用户；中途重启一次；比较 `user_*.json` 和点库文件的哈希前后不变。把报告交给用户。

## Risks / Trade-offs

- **快照可能比点库旧，用户没发现** → 同步只对草稿，已投递的就是要冻结；列表里带 `updated_at`；同步时 `unsynced_points` 把无法刷新的点列出来。前端要展示它们。
- **缺失的点保留原文，可能保留了用户已经想放弃的内容** → 这是有意的取舍（决策 6）；用户可以复制后重新选点，或删除这份简历。
- **删除不可恢复，删除用户会连简历一起删** → 与点库的删除用户行为一致，proposal 已确认；删除简历接口的响应里不做二次确认，确认由前端负责。
- **没有数量上限，一个用户的简历文件会越来越大** → 每份快照约几 KB，几百份才到 MB 级，整文件替换仍然很快；本变更不做上限，记为已知限制。
- **用户删除时简历删除失败会留下残留文件** → 日志记 error；同一个 user_id 重建后旧简历会重新可见。与点库的删除行为一致，不在本变更里解决。
- **简历文件损坏（非法 JSON）时读取返回 500** → 与点库一致；写入是原子替换，正常使用不会产生损坏文件。
- **删除已投递的简历与"回溯投给谁的是哪一版"的目的有张力** → 简历归用户所有，由用户决定；想保留记录就用"已淘汰"。
- **单进程假设** → 与点库一致；多进程部署时同一用户的并发写会互相覆盖，需要另行处理，不在本变更范围内。
- **无鉴权（I-003）** → 简历里有姓名、电话、邮箱，知道 user_id 的人能读、改、删；暴露面与 `user_*.json` 相同，不更大，也不在本变更里解决。
- **模板在保存和同步之间变了** → 经历模块以快照里已有的为准，不新增也不删除；档案模块按当前模板。模板是随代码发布的，这种情况很少。

## Open Questions

- 标题、公司、岗位、渠道的长度上限（100）、JD 原文上限（10000）是初始值，不影响规格和接口。
- 列表接口是否分页：现在不分页，返回摘要；数量大了再加，属于后续变更。

## 工程评审

由全新上下文的子 agent 对照真实代码评审：0 Critical / 7 Important / 8 Minor。事实性描述（`build_structure` 的输出足够做校验和冻结、`Database` 的写法、异常和路由风格、测试可行）都与代码一致。逐条核实后全部属实，已处理：

| 编号 | 问题 | 处理 |
|---|---|---|
| I1 | 默认标题"公司 · 岗位"最长 203 字符，超出标题自己的 100 上限；`PATCH` 改 JD 后标题是否重算、空标题怎么办没写 | 决策 2：拼完截断到 100；`PATCH` 只改给出的字段，标题不重算，显式空标题 422 |
| I2 | 选点请求里的 id 没有长度和数量上限，还会回显进 `details` | 决策 2：id 最长 64，最多 50 个项目、每项最多 200 个点；`details` 和 `RESUME_NOT_FOUND` 里的 id 截断到 64 |
| I3 | 同步时点被移到别的项目没有规定，与"点属于哪个项目"矛盾 | 决策 6：以（项目 id，点 id）为键；点现在属于别的项目按缺失处理，`reason` 为 `moved`，另一种是 `unavailable`；项目信息刷新时 `type` 保持原值，避免与模块不一致 |
| I4 | 同步时档案模块"整体换成当前值"与缺失点"保留原文"的原则不一致，空模块会悄悄消失 | 决策 6：明确档案以当前为准，消失的模块列在响应的 `dropped_modules`；给出确定的模块排序算法 |
| I5 | 状态检查必须放在 await 之后的同一段同步代码里，路由必须是 `async def`；这个前提原本没写 | 决策 10：写明；`save`、`sync` 可以在 await 前预检，以 await 后的检查为准；测试用真正让出事件循环的假 `build_structure` 验证 |
| I6 | `delete_user` 里新增的调用必须独立 try，否则点库删除失败会跳过简历；失败后重建同一 user_id 旧简历会重新可见 | 决策 9：独立 try，日志级别 error；残留文件写进风险 |
| I7 | `submit` 的 422 与错误码表不一致；"都得不到"含义不清；无请求体时可能 422 | 决策 5、11：业务异常 `APPLICATION_INCOMPLETE`（422），公司和岗位任一为空即报错；请求体字段都有默认值；`applied_at` 不校验是否未来 |
| M1 | 保存和复制用 201，与现有接口风格不同 | 有意变化，决策 11 写明，`API.md` 说明 |
| M2 | `INVALID_SELECTION` 的判断顺序没定 | 决策 3：固定顺序，遇到第一个问题就返回 |
| M3 | AC1"顺序与请求一致"与按模块分组冲突 | 改为"同一模块内与请求一致"，proposal 验收 1 同步修改 |
| M4 | 列表排序措辞与 proposal 不一致 | proposal 验收 4 改为"最新保存的在前" |
| M5 | `?status=` 非法值没写 | 决策 11：422（FastAPI 默认） |
| M6 | 损坏文件读取返回 500 | 写进风险，与点库一致 |
| M7 | 删除已投递简历与冻结的产品目的有张力 | 保持（简历归用户所有），写进风险 |
| M8 | 同步无变化是否更新 `updated_at` | 决策 6：总是更新，记录最近一次同步 |
