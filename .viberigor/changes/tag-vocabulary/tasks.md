# Tasks

测试命令统一用 `cd backend && ./venv/Scripts/python -m pytest -q tests`（下文简称“全量测试”）。每个任务先写失败的测试，再实现，最后跑测试；先看到测试失败再写实现，看不到失败就停下查原因。测试经 `conftest.py` 使用临时 `DATA_DIR`，每个测试用唯一的用户 id；不读写 `backend/data/`，不调用 LLM（本变更不涉及 LLM），不使用用户的 API Key。造项目和点用点库服务或点库接口。

**门禁（阶段 4 开始前）**：`design.md` 的词表 ❓ 项（平台类、行业类、开源项目、开放平台、AI产品、文案写作的归属）必须由用户确认，确认结果写进 `backend/app/modules/tag_vocabulary/vocabulary.json`。未确认前不开始任务 1.1。

## 1. 词表与归一（纯函数）

- [x] 1.1 词表数据与启动校验
  - Files: `backend/app/modules/tag_vocabulary/__init__.py`（新建）、`backend/app/modules/tag_vocabulary/vocabulary.json`（新建）、`backend/app/modules/tag_vocabulary/vocabulary.py`（新建）、`backend/tests/test_tag_vocabulary.py`（新建）
  - Steps:
    - 先写测试：加载内置词表后，能力域 id 唯一；每个技能和工具的能力域存在；标准标签和别名大小写不敏感地唯一；别名只指向一个标准标签；校验失败（用临时 JSON 构造的坏词表，如能力域不存在、别名冲突）抛出 `VocabularyError`，错误信息包含出错的标签名。
    - 实现 `load_vocabulary(path)` 和 `validate(vocab)`；`vocabulary.json` 按门禁确认后的内容写入。
    - 测试内置词表本身通过校验（这是启动时真正检查的数据）。
  - Verify: `pytest -q tests/test_tag_vocabulary.py -k vocabulary` 通过；全量测试通过
  - **门禁**：已由用户确认（按新分类定稿）。

- [x] 1.2 标签归一函数
  - Files: `backend/app/modules/tag_vocabulary/normalize.py`（新建）、`backend/tests/test_tag_vocabulary.py`
  - Depends on: 1.1
  - Steps:
    - 先写测试，覆盖规格中每个场景：比较键（去首尾空白、折叠内部空白、casefold）；别名解析为标准标签；大小写与空白变体归为同一标准标签；自定义标签命中时保持原名；未知标签进入待归位；结果按出现顺序去重；空字符串被丢弃。
    - 实现 `canonicalize(tag, custom) -> str | None` 和 `normalize_tags(tags, custom) -> (kept: list[str], pending: list[str])`。纯函数，不读写文件。
  - Verify: `pytest -q tests/test_tag_vocabulary.py -k normalize` 通过；全量测试通过

- [x] 1.3 能力域查询
  - Files: `backend/app/modules/tag_vocabulary/vocabulary.py`、`backend/tests/test_tag_vocabulary.py`
  - Depends on: 1.2
  - Steps:
    - 先写测试：标准标签和别名返回其能力域；自定义标签返回指定的能力域；未知标签返回 None；查询不改变词表。
    - 实现 `resolve_domain(tag, custom) -> str | None`。
  - Verify: `pytest -q tests/test_tag_vocabulary.py -k domain` 通过；全量测试通过

## 2. 点库写入路径接入归一

- [x] 2.1 点库文件的兼容读取与待归位维护
  - Files: `backend/app/modules/point_library/service.py`、`backend/tests/test_tag_library_writes.py`（新建）
  - Depends on: 1.2
  - Steps:
    - 先写测试：用旧格式（没有 `custom_tags`、`pending_tags` 键）的点库文件读取，结果正常，两个键视为空；保存后写出这两个键。
    - 实现：`_load` 对缺失键补默认值；新增 `_sync_pending(data, point_id, pending_raw_tags)`：先从所有待归位记录中删除该点的 id，再按新的待归位标签添加记录；清空的原始标签记录被删除。
  - Verify: 新测试通过；`pytest -q tests/test_point_library.py tests/test_point_api.py` 通过（它们读的是旧格式文件，验证兼容）；全量测试通过

- [x] 2.2 新建、修改、AI 建议、回滚写入归一
  - Files: `backend/app/modules/point_library/service.py`、`backend/tests/test_tag_library_writes.py`
  - Depends on: 2.1
  - Steps:
    - 先写测试，覆盖规格的每个场景：
      - 新建点：标签“数据驱动”（别名）保存为“数据分析”；“区块链”不保存到点上，记入待归位；响应中的标签与保存的一致。
      - 修改点：标签改为 `["区块链", "Python"]` 后点上只有“Python”，待归位更新；修改后点的旧待归位记录被移除。
      - AI 建议：`add_suggested_points` 的标签同样归一，待归位同步。
      - 回滚：历史版本的标签经归一；“区块链”进入待归位，不恢复到点上。
      - 删除或归档的点：从待归位清单中移除其 id。
    - 实现：`_add_point`、`update_point`、`add_suggested_points`、`rollback` 调用 `normalize_tags`，写入后调用 `_sync_pending`；`delete_point` 与 `change_status` 归档时移除该点的待归位 id。
    - 调用归一所需的自定义标签从 `data["custom_tags"]` 读取。
  - Verify: 新测试通过；`pytest -q tests/test_point_library.py tests/test_point_api.py tests/test_point_migration.py` 通过；全量测试通过
  - 若已有测试断言的标签文字因归一而变化：在 `design.md` 说明并更新测试数据，不放宽断言。

- [x] 2.3 标签过滤归一与旧经历迁移归一
  - Files: `backend/app/modules/point_library/service.py`、`backend/app/modules/point_library/migration.py`、`backend/tests/test_tag_library_writes.py`
  - Depends on: 2.2
  - Steps:
    - 先写测试：`list_points(tag="数据驱动")` 返回标签为“数据分析”的点；`tag` 为未知标签时返回空。迁移一条旧经历，标签 `["数据驱动", "区块链"]` 归一后点上为 `["数据分析"]`，“区块链”入待归位；旧数据文件迁移前后逐字节相同（沿用现有约束）。
    - 实现：`list_points` 对查询的 `tag` 先归一；迁移经 `_add_point` 自动归一，只需补充待归位同步的测试覆盖。
  - Verify: 新测试通过；`pytest -q tests/test_point_migration.py` 通过；全量测试通过
  - **检查点 1**：这一步完成后，把 `test_point_library.py`、`test_point_api.py`、`test_point_migration.py` 中因归一而改动的断言（若有）列给用户看，再继续。

## 3. 自定义标签、待归位与查询接口

- [x] 3.1 词表查询与用户标签清单接口
  - Files: `backend/app/routes/tags.py`（新建）、`backend/app/routes/__init__.py`、`backend/tests/test_tag_routes.py`（新建）
  - Depends on: 2.3
  - Steps:
    - 先写测试：`GET /api/tags/vocabulary` 返回能力域、技能、工具和别名；`GET /api/tags/{user_id}` 返回 `custom`（`[{name, domain}]`）和 `pending`（`[{raw, point_count}]`）；非法用户 id 返回 400 `INVALID_USER_ID`；用户从未写入过点库时返回空清单（200）。
    - 实现路由；路由只做参数接收和调用，逻辑在服务中；挂在 `/api` 下。
  - Verify: `pytest -q tests/test_tag_routes.py -k "vocabulary or list"` 通过；全量测试通过

- [x] 3.2 新增自定义标签
  - Files: `backend/app/modules/tag_vocabulary/custom.py`（新建）、`backend/app/routes/tags.py`、`backend/tests/test_tag_routes.py`
  - Depends on: 3.1
  - Steps:
    - 先写测试：`POST /api/tags/{user_id}/custom` 的 `{name, domain}`：合法的写入 `custom_tags`；`domain` 不存在返回 422 `UNKNOWN_DOMAIN` 且不写入；与标准标签或别名归一后相同返回 409 `TAG_CONFLICT` 且不写入；已存在的自定义标签重复提交幂等（200，不重复写入）；之后写入该标签进入点而不进入待归位。
    - 实现 `add_custom_tag`，写入点库文件的 `custom_tags`（经点库服务的原子写入）。
  - Verify: `pytest -q tests/test_tag_routes.py -k custom` 通过；全量测试通过

- [x] 3.3 处理待归位标签
  - Files: `backend/app/modules/tag_vocabulary/pending.py`（新建）、`backend/app/routes/tags.py`、`backend/tests/test_tag_routes.py`
  - Depends on: 3.2
  - Steps:
    - 先写测试：`POST /api/tags/{user_id}/pending/{raw}/resolve` 的 `{target}`：目标为标准标签、别名或自定义标签时，关联点的标签加入目标、版本号加 1、历史有 `tag_resolve` 记录，待归位记录删除；目标不合法返回 422 `UNKNOWN_TAG` 且不变；原始标签不存在返回 404 `PENDING_NOT_FOUND`；关联点已归档时跳过该点、处理成功、归档点不变；`raw` 在 URL 中含中文和空格时正确解析。
    - 实现：在点库服务中提供按点写入标签的方法（走版本与历史记录），处理完成后删除待归位记录。
  - Verify: `pytest -q tests/test_tag_routes.py -k resolve` 通过；全量测试通过
  - **检查点 2**：这一步完成后，演示一次“待归位 → 处理 → 查询清单为空”的完整流程（用临时数据目录，不用 `backend/data`），结果给用户看，再继续。

## 4. 迁移：预览与确认

- [x] 4.1 迁移计划与指纹（纯计算）
  - Files: `backend/app/modules/tag_vocabulary/migration.py`（新建）、`backend/tests/test_tag_migration.py`（新建）
  - Depends on: 2.3
  - Steps:
    - 先写测试：对一组点计算计划，每个标签归入“映射”“待归位”“已是标准”之一；`unchanged` 计数正确；同样的点库内容得到相同指纹；内容改变（任一点的标签或新增点）指纹改变；指纹不包含时间戳字段（点的 `updated_at`、历史时间不影响指纹）。
    - 实现 `build_plan(data, vocab) -> Plan` 和 `fingerprint(data) -> str`（去掉时间戳字段后规范化 JSON 的 sha256）。纯函数，不写文件。
  - Verify: `pytest -q tests/test_tag_migration.py -k plan` 通过；全量测试通过

- [x] 4.2 预览接口与备份
  - Files: `backend/app/modules/tag_vocabulary/migration.py`、`backend/app/routes/tags.py`、`backend/app/database.py`（只新增备份路径函数，不改现有函数）、`backend/tests/test_tag_migration.py`、`backend/tests/test_tag_routes.py`
  - Depends on: 4.1
  - Steps:
    - 先写测试：`POST /api/tags/{user_id}/migration/preview` 返回计划和指纹；调用前后点库文件逐字节相同（规格场景）；备份路径位于 `DATA_DIR/point_library/backups/`，文件名含用户 id 和 UTC 时间。
    - 实现预览，以及备份函数（复制点库文件到备份目录，目录不存在时创建；写入失败抛异常）。
  - Verify: `pytest -q tests/test_tag_migration.py -k "preview or backup"` 通过；全量测试通过

- [x] 4.3 确认迁移：指纹校验、备份、写入
  - Files: `backend/app/modules/tag_vocabulary/migration.py`、`backend/app/routes/tags.py`、`backend/tests/test_tag_migration.py`、`backend/tests/test_tag_routes.py`
  - Depends on: 4.2
  - Steps:
    - 先写测试，覆盖规格的每个迁移场景：
      - 指纹不一致（预览后新增了点）返回 409 `STALE_PLAN`，点库不变，不写备份。
      - 备份失败（备份目录不可写，用临时目录的只读替身或 monkeypatch 备份函数抛异常）时中止，点库不变。
      - 指纹一致：备份文件存在；映射的点标签已归一、版本号加 1、历史 action 为 `tag_migration`，历史保留迁移前的标签；待归位写入 `pending_tags`。
      - 没有需要迁移的点：计划为空，确认后没有任何点写入（版本号不变）。
    - 实现确认流程：先重算指纹并比较，再备份，再写入；写入使用点库服务的原子写入。
  - Verify: `pytest -q tests/test_tag_migration.py tests/test_tag_routes.py -k "confirm or stale or backup"` 通过；全量测试通过
  - **检查点 3**：这一步完成后，在临时数据目录中对一份复制的演示点库执行预览和确认，列出备份文件、迁移前后的标签对比，给用户看，再继续。

## 5. 文档与回归

- [x] 5.1 API 文档
  - Files: `backend/API.md`
  - Depends on: 4.3
  - Steps:
    - 新增一节“标签词表”：列出 6 个接口（`GET /api/tags/vocabulary`、`GET /api/tags/{user_id}`、`POST .../custom`、`POST .../pending/{raw}/resolve`、`POST .../migration/preview`、`POST .../migration/confirm`）、请求和响应、错误码。
    - 写明两条有意的行为变化：点库写入时词表外的标签不再保存在 `tags` 中；标签过滤和回滚经过归一。
    - 检查前端 `frontend/src/types/` 和 api-client：本变更没有调用新接口，前端无需改动；记录这一点。
  - Verify: `grep -n "tags/" backend/API.md` 能找到 6 个接口；`git diff --stat` 中只有 API.md 和后端文件
  - No test needed: 文档变更

- [x] 5.2 全量回归与数据目录检查
  - Files: 无代码改动
  - Depends on: 5.1
  - Steps:
    - 运行全量测试，记录通过数量（基线 720 passed，新增测试后的数量写入 verification.md）。
    - 运行 `python -m compileall -q app tests`。
    - 检查 `git status --short backend/data` 为空；检查测试没有在 `backend/data` 下生成文件。
    - 检查：新代码中没有直接构造 LLM 客户端（本变更不应涉及）。
  - Verify: 全量测试全部通过；compileall 通过；`backend/data` 无改动
  - No test needed: 验证任务，不改代码
