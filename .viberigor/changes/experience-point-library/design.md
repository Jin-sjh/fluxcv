# Design

## Context

现状核对自代码（提交 424a7b9）：

- **存储**：`app/database.py` 启动时调用 `_load_all_data()`，用非递归的 `DATA_DIR.glob("user_*.json")` 把用户文件读进内存 `_memory_storage`。之后每次写入都由 `_save_user_data()` 先读出整个文件，再改其中的 `user_profile` 字段，最后整份写回。写入不是原子的；文件名由 `user_id` 直接拼成，没有校验。
- **旧经历**：没有自带 `id` 的旧经历，加载时补成 `exp_{序号}`。只要文件里的顺序不变，这个 id 就稳定。
- **错误处理**：`FluxCVException` 由 `main.py` 统一转成 `{"status":"error","code","message","details"}`，HTTP 状态码固定为 400。`HTTPException` 转成 `code: "HTTP_ERROR"`。
- **后端规则**：
  - 依赖方向为 routes → modules → models/database。
  - 文件路径只在 `database.py` 里拼。
  - 测试经 `conftest.py` 使用临时 `DATA_DIR`，不调用真实 LLM。
- `ProfileService.get_profile` 会就地修改内存里的旧经历：`pop("refined_content")`，并把 `exp["star"]` 换成 `StarExperience` 对象。所以 `Database.get_experiences` 返回的元素可能还是 dict，也可能已被改写。
- **演示数据的 `raw_input` 不是每行都是经历**：首行常是项目标题，还有“主要工作：”这样的小标题和“1. …”这样的列表序号。
- **前人经验**：`.viberigor/changes/archive/` 还不存在，没有可引用的 `knowledge.md`。

## Goals / Non-Goals

**Goals:**

- 后端有项目和经历点两类记录，点的状态、来源、版本规则在服务层统一执行，HTTP 层和以后的 AI 调用走同一套规则。
- 提供点库 REST 接口和迁移接口，满足 proposal 的 10 条验收。
- 现有的用户文件和旧接口行为不变。

**Non-Goals:**

- 受控标签词表、别名归一、AI 映射标签。
- AI 建议态流程，即“建议不落库、接受后写入”的交互。
- 合并点、Agent B 选点、拼接、简历快照。
- 前端页面和 `frontend/src/types/`。
- Supabase。
- 鉴权：`actor` 字段只是协作规则的标记，不是安全边界（见 Risks）。

## Impact Analysis

- **Direct changes**：
  - 新增 `app/models/point.py`：Project、ExperiencePoint、PointVersion 和请求模型。在 `app/models/__init__.py` 导出。
  - 新增 `app/modules/point_library/`：
    - `service.py`：规则和增删改查；
    - `migration.py`：旧经历拆点。
  - 新增 `app/routes/point_library.py`，在 `app/routes/__init__.py` 以 `/api` 前缀挂载，路由前缀 `/points`。
  - `app/database.py` 新增：
    - `Database.load_point_library(user_id)` 和 `Database.save_point_library(user_id, data)`；
    - 原子写入辅助函数；
    - 用户 id 校验。
    
    同时修改 `Database.delete_user`：删除用户时连同点库文件一起删。
  - `app/exceptions.py`：`FluxCVException` 加可选参数 `status_code`（默认 400），新增子类 `PointLibraryException`。
  - `main.py` 的 `fluxcv_exception_handler` 改为 `getattr(exc, "status_code", 400)`。
  - 新增 `tests/test_point_library.py`、`tests/test_point_migration.py`。
- **Upstream / downstream and interfaces**：
  - 只新增 `/api/points/...` 一组接口，现有接口的路径、参数、响应都不变。
  - 迁移经 `ProfileService.get_profile(user_id)` 取规范化的 `Experience` 模型（它兼容 dict、`refined_content`、对象三种形态），只读不写。`get_profile` 返回 None 时视为没有旧经历。
  - 简历生成、匹配、能力缺口、优化会话没有任何改动。
- **Existing data and state**：
  - 点库存成独立文件 `DATA_DIR/point_library/<user_id>.json`，不写入现有的 `user_*.json`。
  - 迁移只读旧数据。
  - 仓库里的演示数据不预先迁移：`backend/data/point_library/` 不入库，`.gitignore` 加一行忽略它。

## Decisions

1. **点库用独立文件，不加进 `user_*.json`。**
   - **为什么**：proposal 的 Impact 原写“`user_*.json` 增加点库键”。改成独立文件后，旧文件从头到尾不被写，验收 7 的“旧 `user_profile` 不变”变成结构上的保证。现有的 `_save_user_data` 是读改写整份文件，两套写入共用一个文件会互相放大风险。
   - **为什么不被加载**：`_load_all_data` 的 glob 不递归，`point_library/` 子目录不会被当成用户文件加载。
   - **备选**：
     - 放进 `user_*.json` 的新键：多一个共享写入点，回退时要清理旧文件。
     - 每个用户多个文件：没有必要。
2. **点库文件结构**（`schema_version: 1`）：
   ```json
   {
     "schema_version": 1,
     "user_id": "...",
     "projects": {"<id>": {...}},
     "points":   {"<id>": {...}},
     "history":  {"<point_id>": [{"version": 1, "snapshot": {...}, "actor": "human", "action": "create", "at": "..."}]},
     "migrated_experience_ids": ["exp_0"]
   }
   ```
   - 每个用户的点库整份读进内存，修改后整份写回，同一个用户的读写只走这一个文件。演示规模下够用。
   - 换 Supabase 时，只需替换 `Database` 里的这两个方法。
3. **原子写入与不加锁的前提**：先写 `<file>.tmp`，再用 `os.replace` 替换。
   - 服务层的写方法是普通同步函数，一次完成“读文件 → 改 → 写回”，中间没有 `await`。
   - 点库路由必须写成 `async def`，这样在单进程 asyncio 下同一用户的写入不会交错。写成 `def` 的话，FastAPI 会把它放进线程池并发执行，可能丢写。
   - 迁移先 `await` 读完旧经历，再一次性读改写点库。
   - 不加锁，也不做内存缓存：每个请求都从文件读点库。所以验收 9“重启后数据还在”等同于新请求重新读文件。
4. **用户 id 校验**：只接受 `^[A-Za-z0-9_-]{1,64}$`，不合法返回 400 `INVALID_USER_ID`。现有接口直接用 user_id 拼文件名，有路径穿越风险。新接口不沿用这个写法；旧接口不在本次范围内，作为范围外问题记录。
   - 这条校验放在 `Database` 里点库的读、写、删三个入口。`delete_user` 连带删除点库文件前也要过这条校验，不合法就跳过、只记日志。这样含 `..`、斜杠或反斜杠的 id 不会经由新代码指向别的文件；旧接口原有的删除行为不变。
5. **模型字段**：
   - `ExperiencePoint`：id（uuid4）、project_id、line（去掉首尾空白后不能为空）、tags（去重保序）、metric、status、source、version、updated_by、updated_at、created_at、archived_from。
   - PRD 的 `project: str` 落地为 `project_id`，项目名从 Project 记录取。
   - `archived_from` 记录归档前的状态，恢复时用。
   - `Project`：id、name、organization、role、time、type（internship/project/campus/other）、source_experience_id（迁移来源，可为空）、created_at、updated_at。
6. **身份（actor）**：写操作的请求体（删除用查询参数）带 `actor: "human" | "ai"`，默认 `human`。规则在 `service.py` 里执行，以后后端的 AI 流程直接调服务方法并传 `ai`。
7. **规则表**：

   | 操作 | human | ai |
   |---|---|---|
   | 新建点 | 允许；status 可选 `draft`/`confirmed`（默认）/`locked`；source=`human` | 允许；status 强制 `suggested`，source=`ai` |
   | 改内容（line/tags/metric/project_id） | 允许，`archived` 除外；source 为 `ai` 时改为 `ai_edited_by_human` | 只在 source=`ai` 且 status 不是 `locked`/`archived` 时允许 |
   | confirm（draft/suggested → confirmed） | 允许 | 拒绝 |
   | lock / unlock（unlock 回到 confirmed） | 允许 | 拒绝 |
   | archive / restore | 允许 | 拒绝；PRD 规定 AI 只能提归档建议，本次不做 |
   | 回滚 | 允许，`archived` 除外 | 拒绝 |
   | 删除（连同历史） | 允许 | 拒绝 |

   状态转换只能由 human 发起；起始状态不在下表中时，返回 409 `INVALID_STATUS_TRANSITION`：

   | action | 允许的起始状态 | 结果状态 |
   |---|---|---|
   | confirm | draft、suggested | confirmed |
   | lock | draft、suggested、confirmed | locked |
   | unlock | locked | confirmed |
   | archive | draft、suggested、confirmed、locked | archived，`archived_from` 记下原状态 |
   | restore | archived | 恢复为 `archived_from` |

   - 被拒绝时返回 HTTP 409，`code` 为 `POINT_PROTECTED`，`details` 写明原因：locked、human_source、ai_not_allowed 或 archived。
   - 不合法的状态转换返回 409 `INVALID_STATUS_TRANSITION`。
   - 找不到点或项目时返回 404，`code` 为 `POINT_NOT_FOUND` 或 `PROJECT_NOT_FOUND`。
8. **版本**：凡是改变点的写操作，version 都加 1，包括改内容、状态变更和回滚，并把写入后的完整快照追加进 history。
   - 新建点时 version=1，同时写入第一条历史。
   - 回滚到第 k 版：把 line/tags/metric/project_id 恢复成第 k 版的值，status 保持当前值，version 加 1。
     - source 不随回滚恢复，而是按人工编辑的规则重新计算：当前为 `ai` 时改成 `ai_edited_by_human`，否则保持不变。这样人工改过的点回滚后仍受保护。
   - 写操作可带 `expected_version`。传了且不等于当前版本时，返回 409 `VERSION_CONFLICT`。用于人工和 AI 同时编辑的情况，可以不传。
9. **项目规则**：项目可以增删改查，不做版本。项目下还有任何点（包括已归档的）时，删除返回 409 `PROJECT_NOT_EMPTY`。
10. **接口**（前缀 `/api/points`；项目的路由先于 `/{point_id}` 注册，避免路径冲突）：
    - `GET|POST /{user_id}/projects`、`PATCH|DELETE /{user_id}/projects/{project_id}`
    - `GET /{user_id}`：查询参数 `project_id`、`status`、`tag`。不传 `status` 时排除 archived，传 `status=archived` 时只返回已归档的点。
    - `POST /{user_id}`：新建点
    - `GET|PATCH|DELETE /{user_id}/{point_id}`
    - `POST /{user_id}/{point_id}/status`：`{action: confirm|lock|unlock|archive|restore, actor}`
    - `GET /{user_id}/{point_id}/history`、`POST /{user_id}/{point_id}/rollback`：`{version, actor}`
    - `POST /{user_id}/migrate`：返回 `{projects_created, points_created, skipped_experiences}`

    - 例外：请求体或查询参数校验失败时（如描述为空、`status` 取值不对）返回 FastAPI 默认的 422 `{"detail": [...]}`，不是统一错误格式。改成统一格式要加全局 `RequestValidationError` 处理器，会改变所有旧接口的 422 响应，不在本次范围。（代码审查第 4 条）
    - 修改请求里不传的字段、以及传 null 的 `line`、`tags`、`project_id` 都视为不改；`metric` 传 null 表示清空。没有任何字段要改时不写入、不加版本。（代码审查第 2 条）

    响应直接返回模型或模型列表，与现有的 `GET /api/experience` 风格一致。错误统一用上面的错误格式。用户不存在时，查询接口返回空列表，与现有 profile 接口“未知用户返回空档案”一致。
11. **迁移的按行规则**（`migration.py`，纯函数加一个写入入口）：
    - **项目**：每条 `migrated_experience_ids` 里没有的旧经历生成一个 Project。
      - name 取 `company`，为空时取 `role`，再为空时取“未命名项目”；
      - organization、role、time、type 照搬；
      - source_experience_id 记录旧经历的 id。
    - **来源优先级**（CP3 试跑后用户决定）：raw_input 拆出至少一行时只用它；否则用 `star.action`、`star.result`；再否则用 description。试跑中 STAR 的两行是 raw_input 各行的压缩复述，同时使用会让每个项目多出约 2 个近似重复的点，精确去重识别不了。
    - **候选行**：按换行拆分。每一行：
      - 去掉首尾空白；
      - 去掉开头的列表序号或符号（`1.`、`1、`、`1)`、`(1)`、`（1）`、`-`、`*`、`•`、`·`；序号后紧跟数字时不算序号，如“1.5 倍”）；
      - 丢掉空行，以及以 `:` 或 `：` 结尾的小标题行。
    - **去重**：同一条经历内，按去掉全部空白后的文本去重，保留先出现的一条。
    - **跳过项目标题**：raw_input 的第一行去掉空白后，与 company、role 或项目名互相包含时，视为项目标题跳过。不按长度判断，以免误删“发表SCI论文1篇”这类真实短句。
    - **点的字段**：tags 为旧经历的 `tags` 与 `star.tags` 合并去重；status=`confirmed`，source=`human`，updated_by=`human`，version=1，并写入一条 action 为 `migrate` 的历史。
    - **兜底**：raw_input 和 STAR 都没拆出行时，用 `description` 生成一个点；description 也为空就只建项目。
    - **与验收 7 字面的偏差**：验收 7 写的是“每个非空且不重复的行各生成一个点”。本设计多了三条：去掉小标题行、跳过项目标题行、一个点都没有时用 description 兜底；另外，“不重复”按去掉序号和空白后的文本判断。这几处需用户确认，确认后回写到 proposal 的验收 7。
    - 处理完的经历 id 写进 `migrated_experience_ids`，所以重复执行时不会重复生成。
    - 以后通过旧接口新加的经历，再调一次迁移就会补上。
    - 规则偏保守，拆出的行可能仍有标题之类的杂项。用户可以在点库里归档或删除，这比让 LLM 改写原文更可控。
12. **错误状态码**：`FluxCVException` 新增可选的 `status_code`，默认 400；点库的错误用子类 `PointLibraryException` 抛出，带 404、409 等状态码。`main.py` 的处理函数读这个属性。旧的异常类不传这个参数，仍返回 400。

## Compatibility

- 现有的所有 `/api` 接口的路径、参数、响应不变。`backend/tests/test_characterization.py` 的 11 个测试不改，必须全部通过。
- **`DELETE /api/profile/{user_id}`**：行为在原有基础上扩展，删除用户时一并删除 `point_library/<user_id>.json`；响应不变。不扩展的话，被删用户的点库会留成孤儿文件。
- **`main.py` 的异常处理**：只有新异常会返回非 400 状态码。旧异常的状态码和响应体不变，由测试固定。
- 前端不改动，也不调用新接口。I-009 不受影响。

## Regression Scope

- 跑全部后端测试：现有 11 个加上新增的测试。
- **测试数据**：后端规则禁止测试读 `backend/data/`。迁移用例在测试代码里内嵌一份仿照 `user_demo_001` 结构的固定数据，包含 `exp_0` 这类 id、标题行、序号行和小标题行。测试先把它写进临时 `DATA_DIR`，再显式调用 `database._load_all_data()`。整个测试会话共用一个临时目录，所以每个用例用不同的用户 id。
- 新增测试要额外覆盖：
  - 先调 `GET /api/profile/{id}`（会就地改写旧经历）再迁移，结果与直接迁移相同；
  - 用不合法的用户 id 访问点库返回 400；`delete_user` 遇到不合法的 id 时不删除任何点库文件；
  - 状态转换表的每一行，以及一组非法转换；
  - 人工改过的点回滚到 AI 写的版本后，source 仍为 `ai_edited_by_human`，AI 写入被拒绝；
  - 迁移前后，用户文件 `user_<id>.json` 的字节完全相同（哈希比较）；
  - `GET /api/profile`、`GET /api/experience` 在迁移后的返回不变；
  - 删除用户时点库文件也被删除；
  - 旧异常仍返回 400；
  - 删除点库文件后，`_load_all_data` 仍能正常加载，`point_library/` 不会被当成用户文件。
- 前端不改，不需要跑前端检查。

## Rollback

- **代码**：每个检查点一个提交，可以逐个 `git revert`。
- **数据**：
  - 本次只新建 `DATA_DIR/point_library/` 下的文件，不修改也不删除任何已有文件。唯一的例外是删除用户时连带删除点库文件，这本来就是删除操作。
  - 回退数据只要删除 `point_library/` 目录，不需要备份。
  - 验证：回归测试比较迁移前后 `user_*.json` 的哈希；在本地对 `backend/data` 的副本运行迁移，然后用 `git status backend/data` 确认已入库的文件没有被改。
- 没有生产环境，也没有外部系统。

## Checkpoints

1. **CP1 模型、存储、规则服务**：
   - 内容：`models/point.py`、`database.py` 新增的读写和校验、`exceptions.py` 与 `main.py` 的状态码、`modules/point_library/service.py`，以及服务层单元测试（规则表、版本、回滚、归档恢复、持久化重载）。
   - 停下前：全部测试通过，再提交。
2. **CP2 点库接口**：
   - 内容：`routes/point_library.py` 及挂载、接口测试（验收 2–6、9 和各错误码），删除用户时连带删除点库文件。
   - 停下前：全部测试通过，再提交。
3. **CP3 迁移**：
   - 内容：`migration.py`、迁移接口和迁移测试（验收 7、8，原文件哈希不变），`.gitignore` 加 `backend/data/point_library/`，在 `backend/data` 的临时副本上试跑并核对拆点结果。
   - 停下前：全部测试通过，再提交，然后进入阶段 5。

## Risks / Trade-offs

- **[Windows 文件系统不区分大小写，`Alice` 和 `alice` 落到同一个点库文件]** → 现有的 `user_*.json` 也有同样的问题；前端生成的 id 是小写。没有收紧 id 规则（会改变已确认的规格），留给认证变更统一处理用户标识。（代码审查第 5 条）
- **[标题判断是“互相包含”，role 很短时（如“开发”）会把以它为子串的首行当标题跳过]** → 只影响 raw_input 的第一行，符合已确认的 spec；试跑中没有出现。如需更严格，以后改为名称至少 3 个字才参与判断。（代码审查第 1 条附带的风险）

- **[`actor` 由调用方自报，任何人都能以 human 身份覆盖]** → 项目本来就没有登录（`architecture.md` 待确认问题 3）。本次的规则只防止系统内的 AI 流程误覆盖，不防恶意调用。在 Non-Goals 和接口说明里写明；鉴权留给后续的认证变更。
- **[每次写入都整份重写用户的点库文件，历史会越来越大]** → 演示和 MVP 规模下可以接受。换 Supabase 时历史改成独立表。
- **[按行规则会拆出标题等杂项，并且直接标成 confirmed]** → 去序号、去小标题、跳过项目标题三条规则加以缓解；迁移接口返回统计；CP3 用演示数据试跑并在小结里展示结果，由用户决定是否调整规则。
- **[多进程部署（多个 uvicorn worker）时，同一用户的并发写会丢数据]** → 现有存储也有同样的问题；本次的原子写入只保证文件不损坏。部署方式待确认（待确认问题 2）。
- **[旧接口没有校验用户 id，有路径穿越风险]** → 新接口做了校验；旧接口记入 `issues.md`，作为范围外问题。

## Open Questions

- 点数据以后是否要同步回旧的 `experiences`，供旧链路使用：留给拼接引擎变更决定，不影响本次。
