# 验证记录：known-issue-fixes

任务起点提交：fb33f8b

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `cd backend && ./venv/Scripts/python -m pytest -q tests/test_known_issue_fixes.py tests/test_resume_profile.py tests/test_resume_structure.py`；`cd backend && ./venv/Scripts/python -m pytest -q tests` | 87 passed；1253 passed，1 skipped（146.23s） | 新测试在旧实现上 10 失败 1 通过（`education` 非列表为行为约束测试，旧实现已返回空列表）；实现后通过。阶段 5 审查后追加保存容错与时间戳测试，全量见“回归验证” |
| 1.2 | `cd backend && ./venv/Scripts/python -m pytest -q tests/test_known_issue_fixes.py tests/test_fixes_batch.py tests/test_point_api.py tests/test_admin_auth.py`；`cd backend && ./venv/Scripts/python -m pytest -q tests` | 71 passed；1256 passed，1 skipped（156.23s） | 3 条 I-014 测试在旧实现上失败（缺常量 1、长度 5000/74 未截断 2）；实现后通过 |
| 1.3 | `cd backend && ./venv/Scripts/python -m pytest -q tests/test_known_issue_fixes.py tests/test_point_library.py tests/test_resume_snapshot.py tests/test_characterization.py`；`cd backend && ./venv/Scripts/python -m pytest -q tests` | 189 passed；1263 passed，1 skipped（152.98s） | 6 条隔离/路径测试在旧实现上失败（大小写共用文件、备份名未编码、缺 `_legacy_user_path`）；大写档案重载用例旧实现已通过（行为约束）；实现后通过 |
| 1.4 | 人工核对 `backend/API.md` diff：新增“用户 id 与数据文件”节；读取档案容错、简历/点库/旧档案文件路径、备份与回滚路径、错误详情截断均与代码一致 | 通过（无测试） | 仅文档；代码未变，全量仍为 1.3 的 1263 passed、1 skipped |
| 2.1 | 用 `npx tsc src/lib/api-error.ts --target ES2020 --module commonjs --skipLibCheck --outDir <临时目录>` 编译后用 Node 运行 13 条断言（含 `message` 优先、字符串 `detail`、422 数组/空 `loc`/无效项/数字 `loc`、空数组回退、非对象 body、回退 `statusText`/`HTTP <status>`、不含 `[object Object]`）；`cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint`；`cd frontend && npm run build` | 13 条断言通过；tsc 退出 0；ESLint `No ESLint warnings or errors`；build 成功（workspace/resume 静态导出）；`git restore -- frontend/dist` + `git clean -fd frontend/dist` 后 `git status --short frontend/dist` 为空 | 首次断言失败源于临时脚本把空白 `message` 期望成回退（与 D4 的 `length > 0` 不 trim 不符），修正脚本期望后通过，代码未改 |
| 2.2 | `git diff --stat` 核对三份文档；Grep 核对 `issues.md` 各条目状态（I-005/I-008 已失效；I-011/I-013/I-014/I-016 已修复；新增 I-020 待修复）；核对 `overview.md` 与 `architecture.md` 已知限制与数据文件路径句 | 通过（无测试） | 仅文档记录；阶段 5 规格一致性又更新 `overview.md` 4 处残留路径 |
| 2.3 | `cd backend && ./venv/Scripts/python -m pytest -q tests/test_known_issue_fixes.py`；`cd backend && ./venv/Scripts/python -m pytest -q tests` | 25 passed；1267 passed，1 skipped（137.55s） | 阶段 5 审查后追加：保存畸形旧文件、时间戳容错、旧文件名不覆盖测试；测试与实现同轮完成，随后跑全量回归与隔离 HTTP QA |

## 规格一致性

只读子 agent 对照 `proposal.md`、`design.md`、`tasks.md`、4 份规格变更与 `fb33f8b..HEAD` 实现：

| 级别 | 位置 | 意见 | 处理 |
|---|---|---|---|
| WARNING | `overview.md:75,76,83,92` | 业务链路与本地文件句仍写旧路径，未标注大写 id 文件名编码 | 已采纳：4 处均改为“文件名编码后的 user_id（全小写 id 不变）” |
| SUGGESTION | `database.py:88-92` | 读取容忍 `user_profile` 非对象，但随后保存会在 `existing_data["user_profile"]["user_id"]` 抛 TypeError | 已采纳：`_save_user_data` 归一文件根与 `user_profile`，补测试与规格场景 |
| SUGGESTION | `test_known_issue_fixes.py:155-165,176-191` | 简历隔离只做文件层测试；仅 `Alice` 有档案时 `alice` 读空未单测 | 部分采纳：补了“仅 Alice 有档案时 alice 得空档案”断言；简历 API 隔离由 `Database.load_resumes/delete_resumes` 的路径编码与路由直接委托覆盖，保留文件层测试 |
| — | tasks 1.1–2.2、实现、规格、API.md、issues.md、architecture.md | 无 CRITICAL；任务全部完成，无漏做、做偏或残留旧逻辑 | 通过 |

## 回归验证

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|
| 静态检查 | `cd frontend && npx tsc --noEmit`；`cd frontend && npm run lint` | tsc 退出 0；ESLint 无警告无错误（阶段 5 复查，前端代码自任务 2.1 后未变） | 无 | 无 |
| 单元 | `cd backend && ./venv/Scripts/python -m pytest -q tests`（阶段 5 审查修订后） | 1267 passed，1 skipped（137.55s） | 无 | 1 skipped 为既有平台跳过（Windows POSIX 权限用例，见 baseline.md） |
| 集成 | `cd backend && ./venv/Scripts/python -m pytest -q tests/test_known_issue_fixes.py` | 25 passed | 无 | 无 |
| 兼容性回归 | 全量回归包含 `test_point_library.py`、`test_point_api.py`、`test_resume_snapshot.py`、`test_resume_profile.py`、`test_resume_structure.py`、`test_characterization.py`、`test_fixes_batch.py`、`test_admin_auth.py` 等；小写 id 文件名与 JSON 结构不变 | 全部通过 | 无 | 无 |
| 端到端 | 隔离后端真实 HTTP QA（见 QA）；前端纯函数 Node 13 条断言；`cd frontend && npm run build`（任务 2.1，通过；构建后 `git restore -- frontend/dist` + `git clean -fd frontend/dist` 还原） | 通过；dist 已还原，`git status --short frontend/dist` 为空 | 无 | 无前端自动化测试框架（既有） |
| 性能与安全 | 审查代码：`validate_user_id` 先校验再编码，编码结果只含原字符集字符、`%` 与两位大写十六进制，不引入路径分隔符或 `..`；`details.user_id` 截断到 64 字符限制响应体；无新增依赖、无密钥写入日志/响应；大小写用户文件隔离消除跨用户读写删 | 通过 | 无 | 无 |
| 提交信息 | `bash tools/check-commit-msg.sh --range fb33f8b..HEAD`（用 Git Bash；阶段 5 修订提交前）；各任务提交经本地 commit-msg hook | 退出码 0；hook 接受全部任务提交 | 无 | 无 |

## 审查

独立只读子 agent 审查 `git diff fb33f8b..HEAD`，意见逐条核实处理：

| 意见 | 来源 | 处理 |
|---|---|---|
| CRITICAL：既有大写用户 id 文件（`Alice.json`、`user_Alice.json`）升级后读不到/删不掉，且会与新编码文件并存导致加载顺序不定 | 代码审查 #1 | **不迁移旧文件**：提案与设计已明确“仓库与演示数据均为全小写，无迁移；大写旧文件不再被找到”，经用户确认。**采纳派生风险**：`_load_all_data` 只加载文件名与 `_legacy_user_path(user_id).name` 一致的文件，跳过旧 `user_Alice.json` 不覆盖新文件；补 `test_old_uppercase_file_does_not_shadow_encoded_file`，规格与设计同步。写入/读取旧大写文件仍按确认范围不兼容，回退说明保留 |
| WARNING：`_save_user_data` 读取畸形旧文件后保存会在 `existing_data["user_profile"]["user_id"]` 抛 TypeError 500 | 代码审查 #2、规格一致性建议 | 已修：文件根非对象按 `{}`，`user_profile` 非对象重置为 `{}`；补 `test_profile_can_be_saved_after_malformed_existing_file`、`test_save_after_non_object_root_file`；规格“保存档案只更新发来的字段”补充句子与场景，设计记录 |
| WARNING：`created_at`/`updated_at` 非字符串时 Pydantic 校验 500 | 代码审查 #3 | 已修：新增 `_optional_text`，非字符串按 `None`；补 `test_profile_non_string_timestamps_read_as_null`；规格与设计同步 |
| SUGGESTION：`education` 列表单项损坏导致整列表清空 | 代码审查 #4 | 不改：沿用既有行为，规格已写明“列表内单条继续按既有规则容错” |
| SUGGESTION：`message`/字符串 `detail` 未去空白与 422 `msg` 不一致；前端断言未固化为仓库测试 | 代码审查 #5 | 不改：D4 与规格明确 `message` 长度 > 0 不 trim 以保持既有优先级，仅 `msg` 去空白；项目无前端测试框架且任务约定不新增，断言按 task 2.1 用临时编译 + Node 执行并记入本文件 |

## QA

- **后端隔离 HTTP 验证（通过）**：用临时 `DATA_DIR` 与临时 `FLUXCV_ENV_FILE`（`FLUXCV_ADMIN_TOKEN=qa-token`）在端口 8123 启动 `uvicorn app.main:app` 独立进程，脚本通过 `urllib` 发真实 HTTP 请求（`X-Admin-Token`）：
  - 写入畸形 `user_qa_bad.json`（`basic_info: null`、`skills` 字符串、`honors` 对象、`education` 对象）后 `GET /api/profile/qa_bad` 返回 200，`basic_info` 三项为空串、`skills`/`honors`/`education` 为空列表；`GET /api/resume-structure/qa_bad?scenario=internship` 返回 200；随后 `POST /api/profile/qa_bad` 返回 200，`GET` 姓名变为“修复”。
  - `GET /api/points/{5000 个 a}/projects` 返回 400 `INVALID_USER_ID`，`len(details.user_id) == 64`。
  - `AliceQA` 与 `aliceqa` 各自 `POST /api/points/.../projects` 后只看到自己的项目（`项目甲`/`项目乙`）；双方保存档案互不读取（仅 `AliceQA` 有档案时 `aliceqa` 得空名称）；`DELETE /api/profile/AliceQA` 后只删除 `user_%41lice%51%41.json` 与 `point_library/%41lice%51%41.json`，`aliceqa` 的档案/点库文件仍在。
  - 脚本首次运行失败是脚本自身错误（临时目录自删、把 `AliceQA` 编码期望写成 `%41liceQA` 漏了 `Q`/`A`），修正脚本后输出 `S5 HTTP QA PASS: I-011 read/save malformed, I-014 truncate 64, I-013 Alice/alice isolation`。
- **前端（未做真实浏览器 422 触发，原因记录）**：现有工作区 UI 在提交前做非空校验，正常操作无法发出会触发 422 的请求；本任务只改纯函数与 `toAPIError`，无页面/布局变更。按 design 约定用独立编译 `api-error.ts` + Node 13 条断言覆盖规格全部分支（全部通过），并跑 `npx tsc --noEmit`、`npm run lint`、`npm run build`（均通过，dist 已还原）。项目没有前端 E2E 框架。

## 验收条件

| 验收条件 | 证据（测试名、命令输出或可观察结果） | 结论 |
|---|---|---|
| 1. I-011 旧字段容错后 `/api/profile` 与 `/api/resume-structure` 返回 200，值按空值/过滤处理 | `test_profile_missing_basic_info_reads_empty_and_structure_ok`、`test_profile_invalid_basic_info_reads_empty`（4 组参数）、`test_profile_non_list_skills_and_honors_are_empty`（3 组）、`test_profile_mixed_skills_and_honors_keep_strings`、`test_profile_education_non_list_reads_empty`、`test_user_profile_non_object_still_loaded`、`test_profile_can_be_saved_after_malformed_existing_file`、`test_save_after_non_object_root_file`、`test_profile_non_string_timestamps_read_as_null`；HTTP QA `qa_bad` 通过 | 通过 |
| 2. I-013 仅大小写不同用户点库/简历/档案分别存储、互不读取、删除互不影响；小写路径不变；备份不冲突 | `test_lowercase_paths_unchanged`、`test_case_variant_point_library_files_are_separate`、`test_case_variant_point_library_api_isolated`、`test_case_variant_resume_files_are_separate`、`test_case_variant_backup_name_is_encoded`、`test_case_variant_profiles_api_isolated_and_delete`、`test_uppercase_profile_saved_file_reloads`、`test_old_uppercase_file_does_not_shadow_encoded_file`；HTTP QA `AliceQA`/`aliceqa` 通过 | 通过 |
| 3. I-014 5000 字符 id 返回 400 `INVALID_USER_ID`，`details.user_id` 长度 ≤64 | `test_user_id_max_chars_constant_matches_resume_snapshot`、`test_invalid_user_id_details_truncate_to_64`、`test_validate_user_id_truncates_details`；HTTP QA 返回 400 且长度 64 | 通过 |
| 4. I-016 422 `detail` 数组生成可读 `APIError.message`，无 `[object Object]`，优先级与回退保持 | Node 13 条断言通过（含 `body.content: Field required`、多错误 `；` 连接、空 `loc`、数字 `loc`、空数组回退“请求参数不合法”、`message` 优先、字符串 `detail`、非对象 body、`statusText`/`HTTP <status>`）；`api-client.ts` 代码审查与 `tsc`/`lint`/`build` 通过 | 通过 |
| 5. `issues.md` 中 I-005/I-008 已失效并写依据；I-011/I-013/I-014/I-016 已修复并写改动与验证 | Grep `^## I-0...|状态：` 输出与 `git diff` 核对；新增 I-020 | 通过 |
| 6. 后端新增测试覆盖 1–3 且全量通过；前端 tsc/lint/build 通过并还原 dist | 全量 1267 passed、1 skipped；`test_known_issue_fixes.py` 25 passed；tsc 0、lint 0、build 成功、`git status --short frontend/dist` 为空 | 通过 |
| 7. `backend/API.md` 与实现一致；已有相关测试全通过，无新增失败 | `API.md` 新增“用户 id 与数据文件”节及路径/容错/截断说明，人工 diff 核对；全量 1267 passed、1 skipped 无新增失败 | 通过 |

## 未覆盖的范围

- 未做真实浏览器 UI 触发 422 的验证：工作区前端校验拦截非法请求，无可达 UI 路径；改用独立编译纯函数 + Node 断言覆盖全部格式化分支，并跑通类型检查、Lint 与生产构建。
- 既有大写/混合大小写旧数据文件不迁移（用户确认的提案范围）；升级后这些旧文件不再被读取，回退代码可恢复；详见审查表第 1 条与 `issues.md` I-013/I-020。
- `education` 列表内单条损坏仍按整列表清空（既有行为，规格已写明“沿用现有容错”）。
- 未修复范围外既有问题：I-020（`user_` 前缀别名共用文件）等 `issues.md` 中其余条目。

## 交付

### 规格同步报告

同步变更：`known-issue-fixes`；范围：`specs/` 下 4 个能力；动笔前逐能力定性：`user-profile`、`experience-point-library`、`resume-snapshot` 为合并，`frontend-api-errors` 为新建；无退役/已同步/阻塞能力。新建能力 Purpose 已填写（“前端统一解析后端错误响应并生成可读的错误消息供各页面展示……”）；合并前补齐 `user-profile`“保存档案只更新发来的字段”变更块中正式规格原有的 5 个场景，未改需求语义。

| 能力 | 正式规格 | 结果 | 新增需求 | 修改需求 | 删除 | 改名 |
|---|---|---|---|---|---|---|
| `user-profile` | `.viberigor/specs/user-profile/spec.md` | 合并 | 无 | 删除用户及其数据；读取档案；保存档案只更新发来的字段（3） | 无 | 无 |
| `experience-point-library` | `.viberigor/specs/experience-point-library/spec.md` | 合并 | 无 | 用户标识校验（1） | 无 | 无 |
| `resume-snapshot` | `.viberigor/specs/resume-snapshot/spec.md` | 合并 | 无 | 列表与读取（1） | 无 | 无 |
| `frontend-api-errors` | `.viberigor/specs/frontend-api-errors/spec.md` | 新建 | 前端解析后端错误消息（1） | 无 | 无 | 无 |

门禁前待处理：无（无阻塞能力、无新建 TBD Purpose、无退役能力）。同步自检通过：无 `## ADDED/MODIFIED/REMOVED/RENAMED` 变更标题、需求均有 SHALL/MUST 与 WHEN/THEN 场景、修改块保留原有场景、未提及内容未变、无重名/空 Requirements。

### 交付状态

| 步骤 | 状态 | 链接或说明 |
|---|---|---|
| 规格同步 | 已完成 | 4 个能力已落盘并自检通过（见上表） |
| 变更说明 | 已完成 | 见下方“变更说明”；项目无 CHANGELOG，未新建文件 |
| 本地提交 | 已完成 | 规格同步与记录提交 `736f5ba`、`db7a68e`（任务阶段 1–5 提交见提交信息检查） |
| 推送 | 已完成 | 分支 `fix/known-issue-fixes` 已推送至 `origin/fix/known-issue-fixes` |
| 开 PR | 已完成 | 以 Jin-sjh 执行 `gh pr create` 创建 [PR #28](https://github.com/SinanHammer/fluxcv/pull/28)（base `main`，head `fix/known-issue-fixes`），按项目注册的通用 PR 模板填写（项目无自有模板） |
| CI 与审批 | 不适用 | 项目未配置 CI，`gh pr checks 28` 无检查项；PR 由 Jin-sjh 创建并在用户明确同意后合并 |
| 合并 | 已完成 | 用户明确同意后执行 `gh pr merge 28 --merge`：PR 状态 `MERGED`，merge commit `fa81b4b`（2026-12-19T05:57:08Z），已进入 `origin/main`；本地 `main` 已快进到 `fa81b4b` |
| 发布及发布后验证 | 未做 | 项目无发布流程配置，用户未要求发布 |
| 范围外问题 | 本任务新记 I-020（待修复，未提交 GitHub） | `.viberigor/issues.md` I-020；GitHub Issues #13/#14/#15/#16/#19 未做关闭/评论（本任务未获外部写操作授权） |

### 变更说明

**修复内容**
- 读取档案（I-011）：旧数据文件缺少 `basic_info`、`basic_info` 为空/非对象、`name`/`phone`/`email` 为 null 或非字符串、`skills`/`honors`/`education` 不是列表时，读取档案及依赖档案的接口按空值容错返回 200，不再 500；列表中的非字符串项忽略。读取畸形旧文件后仍可正常保存档案。
- 用户 id 大小写隔离（I-013）：仅大小写不同的用户 id（如 `Alice` 与 `alice`）视为不同用户，点库、简历快照与档案文件分开存放，互不读取、互不覆盖、删除互不影响。全小写用户 id 的文件名与原来完全一致；文件名中的大写字母转义为 `%XX`（`Alice` → `%41lice`）。
- 错误详情截断（I-014）：`INVALID_USER_ID` 400 响应的 `details.user_id` 最多回显 64 个字符。
- 前端错误消息（I-016）：FastAPI 422 的 `detail` 数组解析为可读文本（如 `body.content: Field required`，多项用 `；` 连接；无可用消息时显示“请求参数不合法”），界面不再显示 `[object Object]`；既有 `message`/字符串 `detail` 优先级与 401/503 令牌事件不变。
- 问题清单：I-005、I-008 核实为已失效（旧页面/调用已删除）；I-011、I-013、I-014、I-016 已修复；新增 I-020（旧档案 `user_` 前缀别名共用文件）待后续处理。

**升级注意事项**
- 全小写用户 id 的现有数据文件无需迁移，路径与格式不变。升级前已存在的全大写/混合大小写用户数据文件（如 `Alice.json`、`user_Alice.json`）不会自动迁移，升级后这些旧文件不再被读取（文件仍保留在原处）；如本机存在此类数据，升级前请改为全小写用户 id 或先备份迁移；代码回退可恢复读取旧大写文件。
- 新旧旧档案文件并存时（`user_Alice.json` 与 `user_%41lice.json`），启动加载只读取编码后的新文件，旧文件被跳过。
- 前端若将 422 响应的错误文本直接展示，文案由 `[object Object]` 变为可读的字段定位与错误描述。

本任务记下的范围外问题：新增 I-020（`.viberigor/issues.md`），旧档案 `user_` 前缀别名（`alice` 与 `user_alice`）共用文件，改动前已存在，待后续评估。

阶段 7：已写入 `knowledge.md`，需求目录归档至 `.viberigor/changes/archive/2026-12-19-known-issue-fixes/`，测试基线刷新见 `.viberigor/artifacts/project/context/baseline.md`。
