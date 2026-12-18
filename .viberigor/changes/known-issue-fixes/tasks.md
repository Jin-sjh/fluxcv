# Tasks

验证命令：后端 `cd backend && ./venv/Scripts/python -m pytest -q tests`（PowerShell：`backend\venv\Scripts\python -m pytest -q tests`）；前端 `cd frontend && npm run lint`、`cd frontend && npx tsc --noEmit`、`cd frontend && npm run build`，构建后按前端目录规则还原 `frontend/dist`。测试只用临时 `DATA_DIR` 与临时目录，不读写真实 `backend/.env` 与 `backend/data/`；不提交 `frontend/dist`。前端没有测试框架，不新增依赖；`api-error.ts` 用 `npx tsc` 单独编译到仓库外临时目录后用 Node 断言验证。每个任务完成后在 `.viberigor/changes/known-issue-fixes/verification.md` 的“任务验证”里追加一行：命令、结果、失败或跳过说明。

## 1. 后端修复（CP1）

- [x] 1.1 I-011：读取档案旧字段容错
  - Files: `backend/app/database.py`、`backend/app/modules/data_entry/profile_service.py`、`backend/tests/test_known_issue_fixes.py`（新建）
  - Steps: 先写失败测试，覆盖：`user_profile` 非对象、`basic_info` 缺失/null/字符串、`name`/`phone`/`email` 为 null/数字、`skills`/`honors` 为字符串/对象/混合列表、`education` 非列表；断言 `GET /api/profile/{uid}` 返回 200 且值为空字符串/空列表/仅保留字符串项，带场景请求 `GET /api/resume-structure/{uid}?scenario=internship` 返回 200；在旧实现上运行确认失败。再改 `_load_all_data` 对 `user_profile`/`basic_info` 非对象按 `{}` 处理；`ProfileService.get_profile` 增加 `_text_or_empty`、`_string_list` 并用于 basic_info/skills/honors，`education` 非列表直接按空列表
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_known_issue_fixes.py tests/test_resume_profile.py tests/test_resume_structure.py` 通过
  - Depends on: 无
- [x] 1.2 I-014：`INVALID_USER_ID` 错误详情截断到 64 字符
  - Files: `backend/app/database.py`、`backend/tests/test_known_issue_fixes.py`
  - Steps: 先写失败测试：`database.USER_ID_MAX_CHARS == 64 == resume_snapshot.models.ID_MAX_CHARS`；`GET /api/points/{5000 个字符}/projects` 返回 400 `INVALID_USER_ID` 且 `len(details.user_id) == 64`；直接调用 `validate_user_id` 超长字符串同样截断；确认旧实现失败。再在 `database.py` 定义常量、用它构造正则并截断 `details.user_id`
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_known_issue_fixes.py tests/test_fixes_batch.py tests/test_point_api.py tests/test_admin_auth.py` 通过
  - Depends on: 1.1
- [x] 1.3 I-013：文件名编码区分大小写用户
  - Files: `backend/app/database.py`、`backend/tests/test_known_issue_fixes.py`
  - Steps: 先写失败测试，覆盖：小写 id 现有文件名不变（`user_{id}.json`、`point_library/{id}.json`、`resumes/{id}.json`）；`Alice` 与 `alice` 的点库/简历分别保存、读取、删除互不影响且磁盘上为两个文件；通过 API 保存/读取/删除 `Alice` 与 `alice` 的档案互不影响；`backup_point_library("Alice")` 的备份名以 `%41lice-` 开头；大写 id 写入的旧档案在 `_load_all_data` 重载后仍以原 id 可读；确认旧实现中隔离用例失败。再实现 `_encoded_user_id`（转义 `A-Z` 为 `%XX`），用于 `_point_library_path`、`_resumes_path`、新的 `_legacy_user_path`（`_save_user_data` 与 `delete_user` 共用）和 `backup_point_library` 的备份名（用 `source.stem`）
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_known_issue_fixes.py tests/test_point_library.py tests/test_resume_snapshot.py tests/test_characterization.py` 通过
  - Depends on: 1.2
- [x] 1.4 同步后端接口文档（I-011/I-013/I-014）
  - Files: `backend/API.md`
  - Steps: 在用户 id 规则处补充仅大小写不同视为不同用户、数据文件分开存放；补充 `INVALID_USER_ID` 的 `details.user_id` 截断到 64 个字符；在点库/简历数据文件路径说明处注明编码后的文件名（全小写 id 不变）；核对与实现一致
  - Verify: 人工核对 `backend/API.md` diff，关键词“大小写”“截断到 64”“%XX/编码”各就位且与代码一致
  - Depends on: 1.1、1.2、1.3
  - No test needed: 仅文档

**CP1 检查点**：1.1–1.4 完成并跑全量后端 `pytest -q tests` 通过后停下，等用户确认再进入 CP2。

## 2. 前端与收尾（CP2）

- [x] 2.1 I-016：前端解析 422 校验错误消息
  - Files: `frontend/src/lib/api-error.ts`（新建）、`frontend/src/lib/api-client.ts`
  - Steps: 新增无依赖纯函数 `formatAPIErrorMessage(body, statusText, status)`，按 D4 实现 `message` → 字符串 `detail` → `detail` 数组（丢弃非对象/无效 `msg`，`msg` 去空白，`loc` 用 `.` 拼接且非空才作前缀，`；` 连接，空则“请求参数不合法”）→ `statusText` → `HTTP <status>`；`toAPIError` 把非对象响应体归一为 `{}` 并调用该函数，保留 `notifyAuthFailure` 与 `APIError` 字段。用临时目录验证：把 `api-error.ts` 编译为 JS 后用 Node 断言 design Test Plan 的全部 I-016 用例（含空 `loc`、非对象项、数字 `loc`、空数组、`message` 优先、非对象 body、回退），断言结果不含 `[object Object]`
  - Verify: 上述 Node 断言 0 失败；`cd frontend && npx tsc --noEmit` 退出码 0；`cd frontend && npm run lint` 0 错误 0 警告；`cd frontend && npm run build` 通过并按规则还原 `frontend/dist`
  - Depends on: 1.4
- [x] 2.2 更新问题清单与项目文档
  - Files: `.viberigor/issues.md`、`.viberigor/artifacts/project/context/overview.md`、`.viberigor/artifacts/project/architecture/architecture.md`
  - Steps: `issues.md` 中 I-005、I-008 改为已失效并写明旧页面/调用已删除的核实依据；I-011、I-013、I-014、I-016 改为已修复并写明改动与验证；新增 I-020 记录 `user_` 前缀别名冲突（改动前已存在，待后续处理）。核对 `overview.md` 与 `architecture.md` 中提及 I-013/I-014/I-016 已知限制、用户 id 落盘路径、旧页面/接口的句子，按修复后事实更新
  - Verify: 核对 `git diff` 三份文档；`rg "I-0(05|08|11|13|14|16|20)" .viberigor/issues.md` 显示状态与说明完整
  - Depends on: 1.4、2.1
  - No test needed: 仅文档记录

- [x] 2.3 审查后补强：畸形旧文件保存、时间戳容错与旧文件名加载一致性
  - Files: `backend/app/database.py`、`backend/app/modules/data_entry/profile_service.py`、`backend/tests/test_known_issue_fixes.py`、`specs/user-profile/spec.md`、`design.md`、`overview.md`
  - Steps: 针对阶段 5 规格一致性与代码审查意见：`_save_user_data` 对非对象文件根与 `user_profile` 归一为 `{}`；`get_profile` 的 `created_at`/`updated_at` 非字符串返回 `None`；`_load_all_data` 只加载文件名与编码路径一致的文件，跳过旧大写文件名；补 5 条测试并更新规格变更/设计/overview
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_known_issue_fixes.py tests/test_resume_profile.py tests/test_resume_structure.py` 通过；`cd backend && ./venv/Scripts/python -m pytest -q tests` 通过
  - Depends on: 2.2
  - 备注：审查发现的行为补充，按阶段 5 审查处理规则追加并记录

**CP2 检查点**：2.1–2.2 完成并跑后端全量、前端检查后停下，等用户确认再进入阶段 5。
