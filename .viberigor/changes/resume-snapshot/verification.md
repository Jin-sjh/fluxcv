# 验证记录：resume-snapshot

任务起点提交：3c0c215

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `pytest -q tests/test_resume_snapshot.py -k "model or exception"`；全量 `pytest -q tests` | 通过；全量 350 passed | 实现前测试在收集阶段因 `resume_snapshot` 模型和 `ResumeSnapshotException` 不存在而报错；实现后一次通过。同一台机器上另一个项目的测试在占 CPU，期间命令多次超时转后台，不是本项目用例变慢（本文件 28 个用例 0.4 秒） |
| 1.2 | `pytest -q tests/test_resume_snapshot.py -k storage`；全量 `pytest -q tests` | 通过；全量 363 passed | 实现前 13 个用例按预期失败（方法不存在），实现后全部通过。写入失败用例模拟 `os.replace` 抛错，原文件内容不变且没有残留临时文件 |
| 1.3 | `pytest -q tests/test_point_api.py -k resume`（用户删除相关用例）；全量 `pytest -q tests` | 通过；全量 367 passed，原有的用户删除用例不变 | 实现前 2 个用例失败；另 2 个（简历文件删不掉时用户删除仍成功、非法 id 不触及简历）实现前就通过，说明这两条约束本来成立，保留。测试放在 test_point_api.py（用户删除的现有用例都在那里），没放 test_resume_profile.py，与 tasks.md 写的文件不同。简历删除放在独立的 try 里，点库删除失败时简历仍被删除，有测试 |
| 1.4 | `pytest -q tests/test_resume_snapshot.py -k "freeze or default_title"`；全量 `pytest -q tests` | 通过；全量 378 passed | 实现前测试在收集阶段因 `freeze` 模块不存在而报错；实现后一次通过。五种 `INVALID_SELECTION` 的 reason、固定检查顺序、跨模块顺序（同模块按请求、模块按模板）、深拷贝、不改输入、id 截断都有用例。“点是草稿或已归档、项目被场景隐藏”靠 `build_structure` 的输出里本来就没有它们来表达，用例里直接从结构里删掉对应的点和模块 |
| 1.5 | `pytest -q tests/test_resume_snapshot.py -k "create or list or get or frozen"`；全量 `pytest -q tests` | 通过；全量 392 passed | 实现前测试在收集阶段因 `service` 模块不存在而报错；实现后一次通过。冻结用例：保存之后修改点原文、归档点、改档案，读取结果与保存时完全一致；读取用例把点库、档案读取和 `build_structure` 都换成一调用就报错的假实现，证明读取只依赖快照文件。`get` 和 `list_resumes` 是同步函数（没有 await 的必要），`create` 是 async |
| 2.1 | `pytest -q tests/test_resume_snapshot.py -k "update or submit or archive or transition"`；全量 `pytest -q tests` | 通过；全量 402 passed | 这一步测试和实现在同一次调用里写完，没有单独跑出“实现前失败”的红灯，与前几步不同；用例覆盖状态机全部合法/非法转移、409 的 details、422 APPLICATION_INCOMPLETE、naive 时间按 UTC、空 PATCH 不写入（updated_at 不变）、其他简历不受影响 |
| 2.2 | `pytest -q tests/test_resume_snapshot.py -k sync`；全量 `pytest -q tests` | 通过；全量 412 passed | 实现前 10 个用例失败（1 个因 sync 不存在以外的原因本来就通过）。一个用例先失败是因为我的测试前提错了（档案 POST 不传 education 时保留原值），改成显式传空列表，不是实现问题。并发用例用会真正让出事件循环的假 build_structure，同时跑 sync 和 submit：投递成功，sync 在最终检查时得到 409，投递记录没有丢 |
| 2.3 | `pytest -q tests/test_resume_snapshot.py -k "copy or delete"`；全量 `pytest -q tests` | 通过；全量 418 passed | 实现前 6 个用例失败（另 3 个只断言“不存在就 404”或不依赖实现的约束，本来就通过）。覆盖：任何状态可复制、副本是草稿且无投递记录、与原件相互独立、标题截断到 100、删除后列表和读取都找不到、再删得 404、不改点库与档案 |
| 2.4 | `pytest -q tests/test_resume_snapshot.py -k http`；全量 `pytest -q tests` | 通过；全量 422 passed | 路由和测试同一步写完，没有单独跑红灯。覆盖：保存与复制返回 201、完整流程、各错误码与状态码（404/400/409/422）、非法 status 筛选 422、多余字段 422、已有 /api/resume/* 路由仍在（从 OpenAPI 读路径）、所有路由都不写点库和档案文件（逐个调用前后对比哈希）。两次测试自身的小错（取路由的方式）已修正，不是实现问题 |
| 2.5 | 真实 uvicorn（端口 8765）跑在演示数据副本上，脚本 cp2_snap_trial.py：迁移 → 保存两份 → 改点库后同步 → 投递 → 重复投递 → 复制 → 淘汰 → 改已淘汰 → 重启服务 → 列表对比 → 删除 → 删用户 | 通过：保存/复制 201；同步后原文是改过的；重复投递、改已淘汰都是 409；重启前后列表完全一致；删除后 404；删用户后简历文件不存在；`git status --short backend/data` 为空 | 点库文件有变化，是试跑里我自己改了一条点的原文，用户档案文件的哈希不变。服务是我启动的，按进程号停掉，端口已释放；没有调用 LLM（密钥已清空） |
| 3.1 | `backend/API.md` 新增第 10 节 | 已写：9 个端点、状态机、201、请求/快照/同步/投递的字段、错误码表、连带删除、单进程假设 | 本任务无测试，为文档；字段与实现、HTTP 测试对照过 |

## 规格一致性

## Verification Report: resume-snapshot

| Dimension | Status |
|---|---|
| Completeness | 11/11 任务已勾选；`resume-snapshot` 12 条 ADDED、`user-profile` 1 条 MODIFIED，均找到实现；无 REMOVED、RENAMED |
| Correctness | 13/13 条需求有对应代码，37+6 个场景逐个对照过测试，均有覆盖（见下） |
| Coherence | 设计的 11 条决定均已遵循；代码风格与既有模块一致 |

本检查只读文件和搜索代码，没有运行测试；测试结果见“任务验证”和阶段 5 的回归记录。

### 需求与实现对照

| 需求 | 实现 | 测试 |
|---|---|---|
| 保存简历、请求限制 | `models/resume_snapshot.py`、`service.create`、`routes/resume_snapshot.py` | `test_model_create_*`、`test_create_*`、`test_http_*` |
| 场景与用户 id | `service.create` 经 `build_structure` | `test_create_scenario_comes_from_*`、`test_create_invalid_user_id_*` |
| 选择的校验 | `freeze.freeze_selection` | `test_freeze_invalid_selection_reasons`、`test_freeze_checks_run_in_a_fixed_order`、`test_create_hidden_type_and_draft_points_are_rejected` |
| 冻结的内容 | `freeze.freeze_selection` | `test_freeze_*`、`test_snapshot_is_frozen_*`、`test_get_reads_only_the_snapshot_file_*` |
| 列表与读取 | `service.list_resumes/get` | `test_list_*`、`test_get_unknown_*`、`test_users_cannot_see_*` |
| 修改草稿 | `service.update` | `test_update_*` |
| 标记已投递 | `service.submit` | `test_submit_*` |
| 标记已淘汰 | `service.archive` | `test_archive_*` |
| 同步点库最新 | `freeze.refresh`、`service.sync` | `test_sync_*`（含并发） |
| 复制 | `service.copy` | `test_copy_*` |
| 删除 | `service.delete` | `test_delete_*` |
| 写入安全 | `Database.save_resumes`（原子替换）、各服务方法的同步段 | `test_storage_failed_write_*`、`test_*_write_nothing`、`test_http_routes_never_write_*` |
| 删除用户连带删除简历（user-profile） | `Database.delete_user` 里独立的 try | `test_delete_user_*resume*`（4 个） |

### CRITICAL
无。

### WARNING
无。

### SUGGESTION
1. `backend/app/modules/resume_snapshot/service.py` 的 `copy` 在函数体内才 `import TITLE_MAX_CHARS`，其余导入都在文件顶部；建议挪到顶部的导入里，行为不变。
2. “失败不留痕”场景里，状态冲突（409）和 422 没有逐字节对比简历文件，只有“选择无效”做了对比；这几条在代码里都发生在写入之前（`_transition` 先检查再写），风险低，阶段 5 的代码审查会再看一遍。

### Assessment
No critical issues（0 warning，2 suggestion）。本检查不含运行测试；回归结果另行记录。

## 回归

- 全量 `cd backend && ./venv/Scripts/python -m pytest -q tests`：423 passed（变更前基线 322，新增 101 个）。
- 静态检查 `python -m compileall -q app tests`：无输出，通过。
- 提交信息检查 `sh tools/check-commit-msg.sh --range 3c0c215..HEAD`：退出码 0。
- 对变更 diff 的密钥扫描：无发现；`git diff 3c0c215..HEAD -- backend/data` 无改动。

## 代码审查

由没有参与开发的子 agent 独立审查（只给代码和规格，不给结论），读代码并在临时数据目录里做了探测。结论：状态机、读-查-改-写不跨 await、冻结与同步规则、复制标题截断、用户删除的连带删除、API.md 内容都与规格一致，未发现重要缺陷。

| 发现 | 处理 |
|---|---|
| 简历文件内容是顶层 `[]` 之类的畸形数据时，被当成"没有简历"，下次写入会整体覆盖 | 已修复（提交 a27c00a）：只有文件不存在才当空，畸形文件报错且不改动；加了测试 |
| `copy` 在函数体内导入常量 | 已修复，挪到文件顶部 |
| 用户 id 区分大小写而文件名在 Windows/macOS 不区分，`Alice` 与 `alice` 共用文件 | 范围外，记为 I-013（档案、点库同样有此问题） |
| `INVALID_USER_ID` 的详情原样回显整个 id | 范围外，记为 I-014（函数改动前就存在） |
| 文件损坏返回 500、一条记录坏了会拖垮整个列表 | 按设计接受（与点库一致，设计里已写）；坏文件不会被覆盖，没有静默丢数据 |
| 422 默认响应回显输入 | 按 API.md 的说明接受（FastAPI 默认格式），大小受请求体限制 |

## 验收证据

| # | 验收标准 | 证据 |
|---|---|---|
| 1 | 保存返回 201 和完整快照，点带 id/版本，模块与顺序 | `test_create_returns_a_draft_snapshot`、`test_freeze_*`、`test_http_full_flow`；CP1 落盘 JSON |
| 2 | 保存时各种校验与错误码，失败不保存 | `test_model_create_rejects_invalid`、`test_create_scenario_*`、`test_create_invalid_*`、`test_freeze_invalid_selection_reasons`、`test_http_error_bodies_and_codes` |
| 3 | 冻结 | `test_snapshot_is_frozen_against_later_library_and_profile_changes`、`test_get_reads_only_the_snapshot_file_not_the_library` |
| 4 | 列表、读取、404、用户隔离 | `test_list_*`、`test_get_unknown_resume_is_404_*`、`test_users_cannot_see_each_others_resumes`（大小写不敏感文件系统的例外见 I-013） |
| 5 | 草稿可改，其他状态 409 | `test_update_*` |
| 6 | 投递与淘汰的规则 | `test_submit_*`、`test_archive_*` |
| 7 | 同步与未同步原因 | `test_sync_*`（含并发用例）；CP2 试跑 |
| 8 | 复制 | `test_copy_*` |
| 9 | 删除 | `test_delete_*` |
| 10 | 删用户连带删简历，非法 id 不删 | `test_delete_user_*resume*`（4 个）；CP2 试跑 |
| 11 | 原子写入、失败不留痕、只读接口不写 | `test_storage_failed_write_keeps_previous_file`、`test_list_and_get_write_nothing`、`test_http_routes_never_write_the_library_or_profile`、`test_malformed_top_level_file_*` |
| 12 | pytest 覆盖、不调 LLM、原有测试通过、API.md | 全量 423 passed；测试里没有任何 LLM 调用；API.md 第 10 节 |

CP2：真实 uvicorn 在演示数据副本上跑通完整流程并重启核对，`git status --short backend/data` 为空。

## 交付

### 变更说明（本项目没有 CHANGELOG，记在这里）

- 新增简历快照：`/api/resumes/{user_id}` 一组接口，保存即冻结选中的点和档案模块，带草稿、已投递、已淘汰三种状态和投递记录，草稿可同步点库最新，任何状态可复制和删除。不调用 LLM。
- 删除用户时连带删除该用户的全部简历。
- 新增 4 个错误码：`INVALID_SELECTION`、`RESUME_NOT_FOUND`、`RESUME_STATUS_CONFLICT`、`APPLICATION_INCOMPLETE`。
- 规格：新增 `resume-snapshot`，修改 `user-profile` 的“删除用户及其数据”；`backend/API.md` 新增第 10 节。

### 规格同步

- `.viberigor/specs/resume-snapshot/spec.md`：新建，12 条需求、37 个场景。
- `.viberigor/specs/user-profile/spec.md`：修改“删除用户及其数据”，场景由 3 个增至 6 个，其余 3 条需求未动。
- 同步后的自检：无增量标题残留，每条需求都有 SHALL 或 MUST 和带 WHEN/THEN 的场景，需求名无重复。

### PR 描述

草稿在会话的临时目录里（`pr-resume-snapshot.md`），推送前和用户确认。

### 范围外问题

I-012（演示数据乱码）、I-013（用户 id 大小写与文件名）、I-014（`INVALID_USER_ID` 回显整个 id）：待用户决定是否提交到问题跟踪系统；之前暂缓的 I-002 到 I-011 同样待问。
