# Design

## Context

要处理的是 `.viberigor/issues.md` 中未关闭的 6 条问题：I-005、I-008（核实后已失效）、I-011、I-013、I-014、I-016。范围与验收见 `proposal.md`。

相关现状（已核对代码）：

- `backend/app/database.py`：`validate_user_id` 用 `^[A-Za-z0-9_-]{1,64}$` 校验；`_point_library_path`、`_resumes_path`、`_save_user_data`、`Database.delete_user` 直接拿原始 `user_id` 拼文件名；`backup_point_library` 的备份名也用原始 `user_id`。`_load_all_data` 读取 `user_*.json` 时假设 `basic_info` 是对象，且把 `name`/`phone`/`email`（可能为 null）原样放进内存档案。
- `backend/app/modules/data_entry/profile_service.py` 的 `get_profile`：`BasicInfo(name=..., phone=..., email=...)` 对 null/非字符串会抛 `ValidationError`；`skills`/`honors` 直接传给 `UserProfile`，不是 `list[str]` 时同样抛错，导致 `GET /api/profile/{user_id}` 与依赖它的 `/api/resume-structure/{user_id}` 返回 500。新增字段已由 `_read_extra_fields` 容错，旧字段没有。
- `backend/app/exceptions.py` 的 `PointLibraryException` 由全局 handler 返回 `{status, code, message, details}`；`validate_user_id` 的 `details.user_id` 未截断。
- `frontend/src/lib/api-client.ts` 的 `toAPIError` 取 `body.message || body.detail || res.statusText || HTTP ${res.status}`；FastAPI 422 的 `body.detail` 是数组，最终被 `Error` 转成 `[object Object]`。
- 归档经验：`2026-12-14-resume-snapshot/knowledge.md` 记录了大小写不敏感文件系统上 `Alice`/`alice` 共用文件的根因与“文件名直接拼用户 id”的教训，本次按用户选择的文件名编码方案处理；`2026-12-16-core-workspace/knowledge.md` 记录了 I-016 的根因是既有 `toAPIError`，不是 React 渲染问题；`2026-12-15-api-access-control/knowledge.md` 说明 `api-client` 的请求与错误处理共用 `send`/`toAPIError`，改错误解析要保留 401/503 令牌事件。

## Goals / Non-Goals

- 目标：按 `proposal.md` 的 7 条验收修复 I-011、I-013、I-014、I-016，并把 I-005、I-008 在问题清单中标为已失效。
- 非目标：不改用户 id 允许字符、不把现有全小写用户数据迁移到新路径、不重写前端错误展示组件、不新增前端测试框架、不处理 `issues.md` 以外的缺陷、不改 `.viberigor/issues.md` 的已修复条目。

## Impact Analysis

| 契约或数据 | 变化 | 兼容性 | 调用方或证据 |
|---|---|---|---|
| `validate_user_id` / `INVALID_USER_ID`（400） | `details.user_id` 超长时截断到 64 字符；错误码、状态码、消息不变 | 兼容（只缩短回显） | 全局异常处理；`experience-point-library`、`resume-structure`、`resume-snapshot` 等所有接口 |
| 用户 id 落盘文件名 | 仅大写字母 `A-Z` 编码为 `%XX`；全小写 id 文件名不变 | 小写完全兼容；大写 id 的旧文件（若存在）不再被找到，仓库与演示数据均为小写，无需迁移 | `database.py` 五处路径构造：点库、简历、旧档案保存/删除、点库备份 |
| `GET /api/profile/{user_id}` | 旧字段（`basic_info`、`skills`、`honors`、`education`）异常时按空值返回 200，原为 500 | 修复缺陷；正常数据返回不变 | `routes/data_entry/profile.py`、`resume_structure.build_structure`、`resume_snapshot` 等 |
| 前端 `APIError.message`（422） | 由 `[object Object]` 变为可读文本（`loc: msg`，多项 `；` 连接） | 仅改善消息文本；`status`、`code`、`details` 不变 | 所有经 `toAPIError` 的请求；`errors.ts`/`ai-errors.ts` 展示 `message` |
| 其他接口路径、请求/响应字段 | 不变 | 兼容 | `backend/API.md`、`frontend/src/types/index.ts` |

存量数据与状态：不修改任何数据文件内容；不删除或重命名已有小写数据文件；测试只用临时 `DATA_DIR`。

## Decisions

### D1（I-013）：文件名转义大写字母

- 在 `database.py` 增加一个集中函数（如 `_encoded_user_id(user_id)`）：先调用 `validate_user_id`，再把每个 `A-Z` 替换为 `%{ord:02X}`（`Alice` → `%41lice`，`user_Alice` → `user_%41lice`）。原字符集不含 `%`，编码无歧义；保证“仅大小写不同的用户 id”在全大小写不敏感的文件系统上落到不同文件。
- 已知限制（不属本次修复，记录为 I-020）：旧档案路径保留 `user_` 前缀归一逻辑，`alice` 与 `user_alice`（以及 `Alice` 与 `user_Alice`）仍共用 `user_alice.json` / `user_%41lice.json` 这类文件；这是改动前就存在的前缀别名冲突，与本条大小写变体冲突不同，待后续单独评估。
- 所有用户文件路径统一经它或基于它的 helper 生成：
  - `_point_library_path` → `point_library/{encoded}.json`
  - `_resumes_path` → `resumes/{encoded}.json`
  - 旧档案路径抽成 `_legacy_user_path(user_id)`：保留 `user_` 前缀规则（`user_id.startswith("user_")` 时 `{encoded}.json`，否则 `user_{encoded}.json`），`_save_user_data` 与 `Database.delete_user` 共用。
  - `backup_point_library` 目标名用 `source.stem`（已是编码后的 id）加时间戳。
- 内存存储 `_memory_storage["profiles"/"experiences"]` 仍以文件内容里的原始 `user_id` 为键，保持读取精确匹配；`_load_all_data` 继续从文件内容取 `user_id`，且只加载文件名与 `_legacy_user_path(user_id).name` 一致的文件：旧的 `user_Alice.json` 即使与新编码文件并存也会被跳过，不会覆盖新数据（阶段 5 审查采纳）。
- 不选“文件内校验 user_id 并返回 409”：用户选择的方案让大小写不同的两个 id 都能独立使用，且不新增错误码。

### D2（I-011）：读取档案对旧字段容错

- `Database._load_all_data`：`user_profile` 不是对象时按 `{}` 处理；`basic_info` 不是对象（缺失、null、字符串等）时按 `{}` 处理，避免整个用户文件被跳过。
- 阶段 5 审查补充：`_save_user_data` 读取已有文件时，根不是对象则按 `{}` 处理，`user_profile` 不是对象则重置为 `{}`，使读取畸形文件后仍能正常保存档案（原本会 `TypeError` 500）；`get_profile` 的 `created_at`/`updated_at` 非字符串时按 `None` 返回。
- `ProfileService.get_profile`：
  - 新增 `_text_or_empty(value)`：`isinstance(value, str)` 时返回值，否则返回 `""`；用于 `name`、`phone`、`email`。
  - 新增 `_string_list(value)`：`isinstance(value, list)` 时返回其中 `isinstance(item, str)` 的项（保持顺序），否则返回 `[]`；用于 `skills`、`honors`。
  - `education` 非列表时直接得到 `[]`（不依赖抛异常被捕获）；列表内单条解析继续用现有 `_parse_education` 和整列表回退。
  - 新增字段继续用现有 `_read_extra_fields`，不改。
- 已知取舍：列表里混入的非字符串项被忽略而不是整体清空；`name` 等非字符串按空字符串返回，不尝试数字转字符串。

### D3（I-014）：错误详情截断到 64 字符

- 在 `database.py` 定义 `USER_ID_MAX_CHARS = 64`，`_USER_ID_PATTERN` 用它构造 `{1,64}`；`validate_user_id` 的 `details` 改为 `{"user_id": str(user_id)[:USER_ID_MAX_CHARS]}`，与 `resume_snapshot.truncate_id` 的 `str(value)[:64]` 口径一致。不从模型层导入，避免依赖方向倒置；测试同时断言 `USER_ID_MAX_CHARS == ID_MAX_CHARS == 64`，锚住两处口径。

### D4（I-016）：前端错误消息格式化

- 新增纯函数模块 `frontend/src/lib/api-error.ts`（无任何依赖，便于单独编译验证），导出 `formatAPIErrorMessage(body: unknown, statusText: string, status: number): string`：
  1. `body` 是对象（非 null、非数组）且 `message` 是长度大于 0 的字符串 → 返回 `message`（保持原 `body.message || ...` 优先级；不 trim）。
  2. `detail` 是长度大于 0 的字符串 → 返回 `detail`。
  3. `detail` 是数组：丢弃非对象项（字符串、null 等）和 `msg` 不是非空字符串的项；`msg` 取去首尾空白后的值；`loc` 为数组时把其中字符串/数字项转成字符串用 `.` 连接，拼出的前缀非空才输出 `loc: msg`，否则只输出 `msg`；剩余项用 `；` 连接；结果非空则返回，否则返回 `"请求参数不合法"`。
  4. 其他情况（`body` 非对象、`detail` 为对象/数字等）回退 `statusText`（非空时），再回退 `HTTP ${status}`。任何分支都不把对象或数组交给 `Error` 构造。
- `toAPIError` 先用 `res.json().catch(() => ({}))` 取 body，非对象（null、数组、原始值）归一成 `{}`，再调 `formatAPIErrorMessage`；`notifyAuthFailure(res.status, body.code)`、`APIError(status, message, body.details, body.code)` 保持不变。
- 不把 JSON 转为 `[object Object]`；不展示 `input` 等可能含请求体的字段。

### D5：文档与问题清单

- `backend/API.md`：在用户 id 规则处注明“仅大小写不同的用户 id 视为不同用户、数据文件互不冲突；`INVALID_USER_ID` 的 `details.user_id` 截断到 64 个字符”；数据文件路径示例补充编码说明（全小写 id 不变）。
- `.viberigor/issues.md`：I-005、I-008 改为已失效并写明核实依据；I-011、I-013、I-014、I-016 改为已修复并写明改动和验证；新增记录 I-020（`user_` 前缀别名冲突，改动前已存在，待后续处理）。
- 项目文档：`.viberigor/artifacts/project/context/overview.md` 与 `architecture.md` 中把 I-013/I-014/I-016 列为已知限制或描述旧文件路径的句子，在阶段 5 核对并按修复后事实更新，避免文档与代码不一致。
- 正式规格：阶段 3 为本变更涉及的 `user-profile`、`experience-point-library`、`resume-snapshot` 写规格变更并新增 `frontend-api-errors`；阶段 6 同步进 `.viberigor/specs/`。

## Compatibility

- 旧数据文件（全小写 id）路径与内容不变；不会移动或重命名。
- 已有的新旧档案格式均可读取；正常数据输出不变。
- `INVALID_USER_ID` 的 code/status 不变，仅 details 变短。
- 前端错误事件 `fluxcv:admin-token-required` / `fluxcv:admin-token-unconfigured` 触发条件不变。
- 不新增依赖、环境变量或配置项；不触碰 `backend/.env` 与真实 `backend/data/`。

## Test Plan

- I-011（后端接口测试，`backend/tests/`）：在临时 `DATA_DIR` 写旧档案文件后重载内存，覆盖 `basic_info` 缺失、`basic_info` 为 null/字符串、`name`/`phone`/`email` 为 null 或数字、`skills`/`honors` 为字符串/对象/混合列表、`education` 非列表、`user_profile` 非对象；断言 `GET /api/profile/{uid}` 返回 200 且值为空字符串/空列表或过滤后的字符串列表，带场景的 `GET /api/resume-structure/{uid}?scenario=internship` 返回 200。阶段 5 审查补充：读取畸形 `user_profile` 或根为数组的文件后 POST 档案成功并可重载；`created_at`/`updated_at` 为数字/对象时读取为 null。
- I-013（后端存储与接口测试）：断言小写路径不变（`user_{id}.json`、`point_library/{id}.json`、`resumes/{id}.json`）；`Alice` 与 `alice` 分别保存/读取/删除点库、简历、旧档案互不影响；点库备份名使用编码后 id；大写 id 写入的旧档案可被 `_load_all_data` 重新加载且键为原始 id；只有 `Alice` 有档案时 `alice` 读取为空；旧文件名 `user_Alice.json` 与编码文件并存时重载取编码文件。
- I-014（后端接口/单元测试）：`USER_ID_MAX_CHARS == ID_MAX_CHARS == 64`；对 5000 字符的 id 请求 `GET /api/points/{id}/projects` 返回 400 `INVALID_USER_ID` 且 `len(details.user_id) == 64`；`validate_user_id` 直接调用同样截断。
- I-016（前端纯函数验证）：用 `npx tsc` 将 `frontend/src/lib/api-error.ts` 单独编译到临时目录，用 Node 断言：`message` 优先；字符串 `detail`；FastAPI 422 数组含 `loc`/无 `loc`/空 `loc`/非对象项/非字符串 `msg`/空数组；`body` 为 null/数组；回退 `statusText` 与 `HTTP <status>`；结果均不含 `[object Object]`。

## Regression Scope

- 后端全量 `pytest -q tests`（基线 1242 passed、1 skipped）；重点相关：`test_fixes_batch.py`、`test_resume_profile.py`、`test_point_library.py`、`test_point_api.py`、`test_resume_snapshot.py`、`test_characterization.py`、`test_admin_auth.py`。
- 前端 `npx tsc --noEmit`、`npm run lint`、`npm run build`（运行后还原 `frontend/dist`）。
- QA：隔离 `DATA_DIR`/`FLUXCV_ADMIN_TOKEN` 后端上验证 I-011/I-013/I-014 的真实 HTTP 路径；前端按可行路径做浏览器冒烟（工作区加载、错误提示不显示 `[object Object]`），若无法用 UI 触发 422 则记录原因并以上述纯函数断言代替。

## Rollback

- 代码回退本次提交即可恢复原路径规则与原解析；本次不迁移任何已有数据文件，回退不会丢失文件。
- 改动前已存在的全大写/混合大小写用户数据文件在改动后无法被找到；回退代码后恢复可见。仓库和演示数据没有此类文件。
- 改动上线后按编码路径新写入的大写/混合大小写用户数据，回退代码后同样会读不到（文件仍在磁盘上，编码名可手工改回原名）；变更说明中提示此点。

## Checkpoints

- **CP1（后端）**：完成 I-011、I-013、I-014 与对应测试，跑相关测试和全量后端测试，停下请用户确认。
- **CP2（前端与收尾）**：完成 I-016、`API.md`、`issues.md` 更新，跑前端检查与纯函数验证，停下请用户确认后进入阶段 5。

## Risks

- `%` 出现在文件名中在 Windows/macOS/Linux 均合法；如未来引入对文件名的额外校验需同步考虑编码函数。
- 用户若在本机已用大写 id 存过数据，升级后该数据不再显示（不是删除，文件仍在原处）；将在变更说明与 `issues.md` 中写明。
- 读取容错把部分脏数据当作空值，可能掩盖数据文件损坏；日志已由现有路径记录（超长或不可序列化值不会导致 500）。
- `overview.md` 和 `architecture.md` 中把 I-013/I-014/I-016 列为“已知限制”的文字会在修复后过期；阶段 5 核对并更新对应句子，避免文档与代码再次不一致。
