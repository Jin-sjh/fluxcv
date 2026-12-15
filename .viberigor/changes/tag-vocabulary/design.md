# Design

## Context

- 点库（`backend/app/modules/point_library/service.py`）每个用户一个 JSON 文件，里面有 `projects`、`points`、`history`。写入路径有四条：`create_point`（经 `_add_point`）、`update_point`、`add_suggested_points`（gap-fill 的 AI 草稿）、`rollback`；迁移（`point_library/migration.py`）从旧经历创建点，也走 `PointCreate`。
- 标签现在原样保存。选点（`resume_selection/candidates.py`、`prompts.py`、`validation.py`）把点的标签放进提示词并原样带回；`list_points` 按 `tag in p.tags` 过滤。
- gap-fill 的草稿标签由 LLM 给出，经 `gap_fill/validation.py` 清洗后交给 `add_suggested_points`。
- 演示数据：`backend/data/user_*.json` 里的经历标签共 60 处、40 个不同取值（见提案）。点库文件只在运行时由迁移生成，仓库里没有现成的点库文件。
- 第二步（AI 历史打标）需要大模型，会用已有的 `point_tagging` 用途（`llm_purposes.py`），本变更不调用。

## Goals / Non-Goals

**Goals:**
- 内置一份版本化的词表（三层 + 别名），启动时校验。
- 所有点写入路径统一把标签归一为标准标签；词表外的标签不保存到点上，记入每个用户的「待归位」清单。
- 用户可新增自定义标签（必须指定能力域）；提供「标签 → 能力域」的查询。
- 现有点的迁移：先预览，确认后写入；写入前备份整个点库文件。

**Non-Goals:**
- 不调用大模型，不做 AI 打标（第二步）。
- 不做前端页面（只改 API 文档）。
- 不改选点算法、不改 gap-fill 的提示词和校验规则（只是草稿标签经过归一）。
- 不做"自定义标签晋升进词表"和"用户私有别名"（留给后续）。

## Impact Analysis

- **Direct changes**:
  - 新增 `backend/app/modules/tag_vocabulary/`：
    - `vocabulary.json`：内置词表（能力域、技能、工具、别名）。内容由用户审阅定稿（见提案草稿）。
    - `vocabulary.py`：加载、校验、解析（别名 → 标准标签）、能力域查询。
    - `normalize.py`：点写入时的标签归一，返回（保留的标准标签、待归位标签）。
    - `migration.py`：迁移预览与确认（纯函数生成计划；确认时备份并写入）。
  - 新增 `backend/app/routes/tags.py`，挂在 `/api` 下（`routes/__init__.py` 注册）。
  - 修改 `backend/app/modules/point_library/service.py`：
    - `_load` 对缺失的新键补默认值（`custom_tags`、`pending_tags`），老文件照常读；
    - `_add_point`、`update_point`、`add_suggested_points`、`rollback` 调用归一（回滚恢复的历史标签也经归一，见规格）；迁移（`point_library/migration.py`）经 `PointCreate` 进入 `_add_point`，自动归一；
    - `list_points` 的 `tag` 过滤先把查询词归一；
    - 新增 `custom_tags`、`pending_tags`、`resolve_pending`、`add_custom_tag`、`tag_overview` 方法。
  - `backend/API.md`：新增一节。
  - 测试：新增 `backend/tests/test_tag_vocabulary.py`、`test_tag_library_writes.py`、`test_tag_migration.py`、`test_tag_routes.py`。
- **Upstream / downstream and interfaces**:
  - 上游：`ExperiencePoint`、`PointCreate`、`PointUpdate` 模型不变；点库方法签名不变。
  - 下游：选点、gap-fill、简历生成读取点的 `tags` 字段——仍是字符串列表，内容变为标准标签。
  - 新接口：`/api/tags/...`，与现有路径不冲突。
  - 现有点库接口的请求、响应结构不变。变化：写入时词表外的标签不再出现在 `tags` 里（见 Decisions 4）。
- **Existing data and state**:
  - 点库文件新增两个键：`custom_tags`、`pending_tags`。没有这两个键的老文件视为空。
  - 旧点的标签只有在用户确认迁移后才改；迁移前的标签保留在版本历史里。
  - 迁移确认时在 `DATA_DIR/point_library/` 旁边写一个备份文件（见 Rollback）。

## Decisions

1. **词表是版本化的代码数据，不是用户数据**。能力域对齐招聘职能大类（11 类，见 `vocabulary-draft.md` v2），不是按简历内容自造的分类。`vocabulary.json` 随代码发布；启动（导入）时校验：能力域 id 唯一；技能和工具都挂在存在的能力域下；标准标签（含别名）大小写不敏感地唯一；别名只指向一个标准标签。校验失败直接报错，服务不启动。理由：词表是产品定义，不应被用户或接口修改；用文件便于审阅。没采用数据库表：本项目用 JSON 文件存数据，词表不需要新存储。

2. **归一规则**：比较键 = 去掉首尾空白、折叠内部空白、大小写不敏感（casefold）。解析顺序：标准标签 → 别名 → 当前用户的自定义标签；都不命中则为待归位。保留的结果按出现顺序去重。理由：Python / python、数据分析 / 数据驱动这类写法差异都能归一，且规则可测试。

3. **自定义标签**：`POST /api/tags/{user_id}/custom` 的 `{name, domain}`。`domain` 必须是存在的能力域 id，否则 422 `UNKNOWN_DOMAIN`。`name` 的比较键不能与标准标签或别名冲突，冲突返回 409 `TAG_CONFLICT`。自定义标签存在用户的点库文件的 `custom_tags` 里（`{name: domain}`）。它们参与归一和检索，但不属于内置词表（不进 `vocabulary.json`）。理由：用户数据留在用户文件里，不影响其他用户。

4. **词表外的标签不保存到点上，记入待归位**。写入点时，归一结果里的待归位标签从点的 `tags` 中去掉，同时在 `pending_tags[raw]` 里记下这个点的 id（`{point_ids: [...], first_seen}`）。理由：保证点上的标签只有标准标签和自定义标签，选点和检索才有确定的词汇。
   - 这会改变现有接口的写入结果：提交的标签有一部分不出现在响应的 `tags` 里。响应结构不变；被去掉的标签通过 `GET /api/tags/{user_id}` 查看。这一点写进 API.md，并在交付说明里提醒。
   - 编辑点时，`update_point` 先从所有待归位记录里移除这个点的 id，再按新的标签重新归一；同一个点的旧待归位记录不会残留。

5. **待归位的处理**：`POST /api/tags/{user_id}/pending/{raw}/resolve`，请求体 `{target}`，`target` 必须是标准标签、别名（解析为标准）或已存在的自定义标签，否则 422 `UNKNOWN_TAG`。处理对 `point_ids` 里的每个点：把 target 加进 `tags`（去重），版本号 +1，历史记录 action 为 `tag_resolve`；然后删除这条待归位记录。点已被删除或归档的，跳过（不报错）并从记录中去掉。理由：一次决定一个原始标签，不逐点处理。
   - 不提供"记住这个映射"：本版本没有用户私有别名。

6. **迁移：预览与确认**（只用于现有点）：
   - `POST /api/tags/{user_id}/migration/preview`：纯函数计算计划，不写任何文件。返回 `{fingerprint, mapped: [{point_id, from, to}], pending: [{raw, point_ids}], unchanged: N}`。`fingerprint` 是点库文件内容（去掉时间戳字段前后的规范化 JSON）的 sha256。
   - `POST /api/tags/{user_id}/migration/confirm`：请求体 `{fingerprint}`。服务端重新计算 fingerprint，与请求的不一致则 409 `STALE_PLAN`（预览后点库有变化，要求重新预览）。一致则：先备份，再按计划写入（每个 mapped 点版本号 +1，action 为 `tag_migration`，历史保留迁移前的标签），并把 pending 写入 `pending_tags`。
   - 迁移只做归一和待归位，不做 AI 猜测。
   - 迁移对已经是标准标签的点不产生任何写入（unchanged）。

7. **备份**：确认迁移前，把当前点库文件复制到 `DATA_DIR/point_library/backups/<user_id>-<UTC 时间>.json`。写入失败则不做迁移。理由：回滚只需用备份覆盖原文件，不需要逐点回滚。

8. **能力域回溯**：`resolve_domain(tag)`：标准标签或别名 → 所属能力域；自定义标签 → 记录的能力域；未知 → None。不改选点算法；本变更只提供查询，并通过 `GET /api/tags/vocabulary` 和 `GET /api/tags/{user_id}` 返回能力域信息。

9. **列表过滤**：`list_points(tag=...)` 先把 `tag` 参数归一（别名 → 标准），再按归一后的值过滤。未知的查询词返回空，不报错。

10. **接口清单**（全部在 `/api/tags` 下）：
    - `GET /vocabulary`：能力域、技能、工具、别名（只读，内置）。
    - `GET /{user_id}`：`{custom: [{name, domain}], pending: [{raw, point_count}]}`。
    - `POST /{user_id}/custom`、`POST /{user_id}/pending/{raw}/resolve`、`POST /{user_id}/migration/preview`、`POST /{user_id}/migration/confirm`。
    - 错误码：`UNKNOWN_DOMAIN`（422）、`UNKNOWN_TAG`（422）、`TAG_CONFLICT`（409）、`STALE_PLAN`（409）、`PENDING_NOT_FOUND`（404）。用户 id 的校验沿用现有 `validate_user_id`。

## Compatibility

- 老点库文件无需迁移即可读取（缺少的键补默认值）。
- 点库已有接口的请求和响应结构不变；写入时标签的内容会被归一（见 Decision 4）。这是有意的行为变化，在交付说明里写明。
- 选点、简历生成、gap-fill 读取的数据结构不变，只是标签内容可能不同。它们的测试使用自己的数据，不依赖迁移，所以现有测试应当全部通过；若某个测试依赖旧标签文字，按提案要求在设计中说明并更新测试数据，不放宽断言。
- 前端没有接入；前端现有代码不调用这些接口。

## Regression Scope

- 点库全部测试：`test_point_library.py`、`test_point_api.py`、`test_point_migration.py`。
- 选点、gap-fill、简历结构、快照、导出测试（`test_resume_selection.py`、`test_gap_fill*.py`、`test_resume_structure.py`、`test_resume_snapshot.py`、`test_resume_export.py`）。
- 全量 `pytest -q tests`（当前 720 passed）。
- 检查：`backend/data` 无改动（测试使用临时 `DATA_DIR`）。

## Rollback

- 代码：回退提交即可。
- 数据：迁移确认前的备份文件在 `DATA_DIR/point_library/backups/`。回滚某个用户的迁移：把备份文件覆盖回 `DATA_DIR/point_library/<user_id>.json`（文件名按现有约定）。回滚后，老代码能读取（新增的两个键会被忽略）。
- 没有其他数据迁移；`custom_tags` 和 `pending_tags` 在老代码里是多出来的键，不影响读取。

## Risks / Trade-offs

- [归一改变了用户看到的标签] → 通过预览让用户先看到变化；写入点时的变化在 API.md 和交付说明里写明。
- [词表内容不合适] → 词表是 JSON 文件，改动只需要改文件和测试；词表校验保证结构正确。
- [待归位积压] → 本版本只提供清单和逐个处理，没有批量操作；记为后续改进。
- [预览后的点库被修改] → fingerprint 校验，过期则 409，要求重新预览。
- [并发写入] → 沿用点库现有的整文件读写方式（与之前一致）；本变更不改变并发模型，记为已知限制。
- [词表的部分内容未定] → 提案中的 ❓ 项在进入阶段 4 之前由用户决定，写进 `vocabulary.json`；这些决定不影响本设计的结构。

## Open Questions

（无。词表内容的 ❓ 项在阶段 4 开始前由用户确认，不影响设计。）
