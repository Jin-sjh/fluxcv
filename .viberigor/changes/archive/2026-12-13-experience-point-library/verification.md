# 验证记录：experience-point-library

任务起点提交：3110cc7

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `pytest -q tests/test_point_library.py`；全量 `pytest -q tests` | 通过；全量 13 passed | 先建空子类，测试以断言失败（400≠409）后再实现 |
| 1.2 | `pytest -q tests/test_point_library.py -k model`；全量 `pytest -q tests` | 通过；全量 17 passed | 先建空模型，4 个模型测试以断言失败后再实现 |
| 1.3 | `pytest -q tests/test_point_library.py -k storage`；全量 `pytest -q tests` | 通过；全量 27 passed | 先建空函数，9 个存储测试以断言失败后再实现；含 7 种非法 id |
| 1.4 | `pytest -q tests/test_point_library.py -k service`；全量 `pytest -q tests` | 通过；全量 42 passed | 先建空服务类，15 个服务测试失败后再实现 |
| 1.5 | `pytest -q tests/test_point_library.py`；全量 `pytest -q tests`；`git diff --exit-code 3110cc7 -- tests/test_characterization.py tests/conftest.py` | 通过；全量 67 passed；特征测试与 conftest 未改 | 26 个新测试先因方法缺失失败后再实现；含状态转换表 10 行、5 组非法转换、重载一致 |
| 2.1 | `pytest -q tests/test_point_api.py`；全量 `pytest -q tests` | 通过；全量 81 passed | 14 个接口测试先全部失败（路由不存在）后再实现；覆盖验收 2–6、9 及各错误码 |
| 2.2 | `pytest -q tests/test_point_api.py -k delete_user`；全量 `pytest -q tests`；`git diff --exit-code 3110cc7 -- tests/test_characterization.py tests/conftest.py` | 通过；全量 84 passed；特征测试未改 | 连带删除测试先失败后实现；非法 id 测试属于“不得发生”约束，实现前已通过，未看到它失败 |
| 3.1 | `pytest -q tests/test_point_migration.py -k split`；全量 `pytest -q tests` | 通过；全量 99 passed | 先建返回空值的函数，15 个测试失败后再实现；类型不在四种取值内时记为 other（设计未写，按模型约束补）；序号后紧跟数字不视为序号（1.5 倍） |
| 3.2 | `pytest -q tests/test_point_migration.py`；全量 `pytest -q tests` | 通过；全量 105 passed | 6 个迁移测试中 5 个先失败（接口不存在）后实现；`test_migrate_leaves_old_data_untouched` 属于“不得改动”约束，实现前已通过，未看到它失败；迁移前后用户文件 sha256 相同 |
| 3.3 | `git check-ignore -v backend/data/point_library/x.json`；`git check-ignore -q backend/data/user_demo_001.json` | 命中新规则；演示数据仍不被忽略（退出码 1） | No test needed：只改忽略规则 |
| 4.1 | scratchpad 复制 `backend/data` 后运行 `trial_migrate.py`（DATA_DIR 指向副本），5 个演示用户各迁移两次；`git status --short backend/data` | 第一次共 10 个项目、69 个点；第二次全部新增 0；副本里 `user_*.json` 前后 sha256 相同；`backend/data` 无改动 | 拆点结果待用户确认（CP3）：每个项目 7 个点左右，其中 STAR 的 action、result 两行是 raw_input 各行的压缩复述，与原行近似重复；精确去重识别不了，暂未打勾 |
| 3.4 | `pytest -q tests/test_point_migration.py`；全量 `pytest -q tests` | 通过；全量 106 passed | CP3 试跑后用户决定改规则：先回阶段 3 改 spec（来源优先级、新场景）、验收 7、design 决策 11、tasks 加 3.4；改测试后 3 个失败，再实现 |
| 4.1 | 新规则下重跑：重新复制 `backend/data` 到 scratchpad，`trial_migrate.py` 对 5 个演示用户各迁移两次；`git status --short backend/data` | 第一次 10 个项目、49 个点（旧规则 69 个），近似重复的 STAR 摘要点消失；第二次全部新增 0；副本 `user_*.json` sha256 不变；`backend/data` 无改动 | 用户已在 CP3 确认规则；剩余杂项是“参与××项目”式概述行，保留由用户在点库中处理 |

## 规格一致性

`vr-spec-verify`，提交 ce2f84d，只读代码和测试，不运行测试。

| Dimension | Status |
|---|---|
| Completeness | 12/12 tasks；12 条 ADDED 需求（experience-point-library 11、user-profile 1），无 MODIFIED/REMOVED/RENAMED |
| Correctness | 12/12 需求找到实现；33 个场景均有对应测试 |
| Coherence | 设计决策 1–12 均已遵循；2 处 WARNING、2 处 SUGGESTION |

需求到代码的对应：用户 id 校验 `database.py` `validate_user_id`；项目管理、新建、查询、人工优先、删除 `modules/point_library/service.py` 83–270；状态转换、版本、回滚 `service.py` 275–355；持久化 `database.py` `_atomic_write_json`、`load/save/delete_point_library`；迁移 `migration.py`；删除用户 `database.py` `delete_user`。

### CRITICAL

无。

### WARNING

- W1 实现与 spec 字面有出入：迁移时旧经历的 `type` 不是四种取值之一（含空字符串）时项目类型记为 `other`（`backend/app/modules/point_library/migration.py:56-62`），spec“从旧经历迁移”写的是“类型照搬”。行为是有意的（Project 模型只接受四种取值），建议修订 spec 措辞。
- W2 场景覆盖不足：“持久化”需求要求写入中断不留下损坏文件，实现用临时文件 + `os.replace`（`backend/app/database.py` `_atomic_write_json`），但没有测试模拟写入中途失败。建议在 `tests/test_point_library.py` 补一个让 `json.dump` 抛错、确认原文件内容不变的测试。

### SUGGESTION

- S1 `migration.py` 直接调用服务的私有方法 `_load`、`_add_project`、`_add_point`、`_save`（`migration.py:91-108`）。同包内可以接受；若以后还有别的批量写入，可在服务上提供公开的批量写入入口。
- S2 去序号规则比 design 列出的多了 `1)` 和 `·`（`migration.py:17`），建议 design 决策 11 的列表同步补上。

### Assessment

No critical issues：2 warnings、2 suggestions。处理情况见下方“审查”表。

## 审查

| 意见 | 来源 | 处理 |
|---|---|---|
| W1 迁移项目类型非法时记为 other，spec 写“照搬” | 规格一致性 | 已修复：spec 措辞补上“不在四种取值内时记为 other”，代码不变 |
| W2 写入中断场景无测试 | 规格一致性 | 已修复：新增 `test_storage_failed_write_keeps_previous_file`；它暴露失败时残留 `.tmp`，`_atomic_write_json` 失败时删除临时文件。去掉该修复时测试失败、加上后通过；全量 107 passed |
| S1 迁移调用服务私有方法 | 规格一致性 | 不改：同包内调用，记为可选重构 |
| S2 去序号规则多于 design 列表 | 规格一致性 | 已修复：design 决策 11 补全列表 |
| 1（Important）标题判断作用在去掉小标题后的第一行，“主要工作：”在前时会把真实内容当标题丢掉 | 代码审查（全新上下文子 agent，范围 3110cc7..e2032af） | 已修复：只对 raw_input 第一个非空行（去序号后、去小标题前）做判断；新增 `test_split_title_check_only_applies_to_first_raw_line`，修复前失败 |
| 1 附带：role 很短时互相包含会误判 | 代码审查 | 不改：符合已确认 spec，记入 design 风险 |
| 2 空 PATCH 也加版本并把 AI 点变成人工来源 | 代码审查 | 已修复：没有改动时直接返回当前点；`tags: null` 视为不改；spec 新增场景“没有改动的修改不算写入”，design 写明；新增 `test_api_empty_patch_is_not_a_write`，修复前失败 |
| 3 标签过滤不去空白 | 代码审查 | 已修复：查询前 strip，空串视为不过滤；新增 `test_api_tag_filter_ignores_surrounding_spaces`，修复前失败 |
| 4 422 不是统一错误格式 | 代码审查 | 不改：加全局处理器会改变旧接口的 422 响应；design 写明为例外 |
| 5 Windows 下 user id 大小写不敏感 | 代码审查 | 不改：会改变已确认的 id 规则；旧存储同样如此；记入 design 风险 |
| 6 点库文件被占用时 delete_user 返回 500 | 代码审查 | 已修复：同时捕获 `OSError` 并记日志；新增 `test_delete_user_survives_locked_point_library_file`，修复前失败 |
| 7 原子写入没有 fsync | 代码审查 | 已修复：`os.replace` 前 `flush` + `fsync`（未做断电测试） |
| 8 迁移调用服务私有方法 | 代码审查 | 不改：同规格一致性 S1 |
| QA 脚本期望历史 4 个版本，实际 5 个 | QA | 脚本写错：迁移本身是第 1 版，迁移→改→回滚→归档→恢复共 5 版，行为正确；改脚本后重跑 |

## 回归验证

基于 613e74f。测试基线（`baseline.md`）里后端没有已知失败。

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|
| 静态检查 | 后端没有配置 Lint/类型检查（基线：不适用）；`cd backend && ./venv/Scripts/python -m compileall -q app` | 编译通过 | 无 | 无 |
| 单元 | `cd backend && ./venv/Scripts/python -m pytest -q tests`（含 `test_point_library.py` 模型、存储、服务） | 111 passed | 无 | 无 |
| 集成 | 同上（`test_point_api.py`、`test_point_migration.py` 经 TestClient 走 HTTP） | 包含在 111 passed 中 | 无 | 无 |
| 兼容性回归 | `test_characterization.py` 11 个；`git diff --exit-code 3110cc7 -- backend/tests/test_characterization.py backend/tests/conftest.py`；`git diff --name-only 3110cc7 -- frontend backend/data` | 11 passed；两个文件未改；前端与演示数据无改动 | 无 | 无 |
| 端到端 | 见 QA：真实 uvicorn + HTTP | 16/16 通过 | 无 | 无 |
| 性能与安全 | 非法 user id（`bad.id`、`..\x`、`../x`、超长、中文）返回 400 且不触及文件；`delete_user` 诱饵文件测试；写入失败不留 `.tmp`、原文件不变 | 通过；未做性能测试（演示规模，整文件读写，design 已记风险） | 无 | 无 |
| 提交信息 | `sh tools/check-commit-msg.sh --range 3110cc7..HEAD` | 14 条全部合格 | 无 | 无 |

前端没有改动，未跑前端检查。

## QA

后端是 HTTP API，没有页面改动，按真实使用方式验证：把 `backend/data` 复制到 scratchpad，以 `DATA_DIR` 指向副本启动 `uvicorn app.main:app --port 8765`，用脚本 `qa_http.py` 发真实 HTTP 请求，16 项全部通过：

- 迁移 `user_demo_001` 得到 10 个点，再迁移一次新增 0；
- 迁移前后该用户 `user_*.json` 的 sha256 和 `GET /api/profile` 响应都不变，旧的 `GET /api/experience` 仍返回 2 条；
- 人工修改→版本 2；AI 修改人工点→409 `POINT_PROTECTED`；回滚到版本 1→版本 3、内容复原；归档后默认列表少 1 个，恢复回 `confirmed`；历史依次为 migrate、update、rollback、archive、restore；空 PATCH 不加版本；
- `GET /api/points/bad.id`→400 `INVALID_USER_ID`；
- 点库文件写在副本的 `point_library/` 下，无 `.tmp` 残留；仓库工作区无改动。

未做真实浏览器验证：本次不涉及前端。

## 验收条件

| 验收条件 | 证据（测试名、命令输出或可观察结果） | 结论 |
|---|---|---|
| 1 现有 11 个后端测试通过，特征测试未改 | `test_characterization.py` 11 passed；`git diff --exit-code 3110cc7 -- backend/tests/test_characterization.py` 无差异 | 通过 |
| 2 创建项目、在项目下增改查点，每次修改版本加 1，历史可见 | `test_api_project_crud`、`test_api_create_and_query`、`test_api_update_versions_and_history`；QA 第 6、12 项 | 通过 |
| 3 回滚到任意版本，版本继续递增，历史不丢 | `test_api_rollback`、`test_service_rollback_restores_content`；QA 第 8、12 项 | 通过 |
| 4 AI 写 locked 或人工来源的点被拒（明确错误码），AI 删除被拒 | `test_api_ai_cannot_overwrite_or_delete`、`test_service_ai_cannot_overwrite_protected`；QA 第 7 项 | 通过 |
| 5 AI 新增为 suggested；人工改 AI 的点后 source 为 ai_edited_by_human | `test_api_ai_and_human_sources`、`test_service_ai_create_is_suggested`、`test_service_human_edits_ai_point` | 通过 |
| 6 归档不出现在默认查询，按 archived 能查到，恢复后回到原状态 | `test_api_status_and_archive`、`test_service_status_transitions`（4 种起始状态的归档与恢复）；QA 第 9–11 项 | 通过 |
| 7 迁移按规则拆点，用户文件逐字节不变 | `test_migrate_creates_projects_and_points`、`test_migrate_leaves_old_data_untouched`（sha256）、`test_split_*`（9 个）；试跑 5 个演示用户 49 个点 | 通过 |
| 8 重复迁移数量不变 | `test_migrate_is_idempotent`；试跑与 QA 第 2 项 | 通过 |
| 9 重启后点、项目、历史都在 | `test_api_data_survives_reload`、`test_service_survives_reload`；QA 中服务进程读取的是磁盘文件 | 通过 |
| 10 以上由 pytest 覆盖，不需要 LLM Key | 全部测试在 `conftest.py` 清空 Key 的条件下运行，111 passed；迁移不调用 LLM | 通过 |

## 未覆盖的范围

- 断电场景下 `fsync` 的效果没有实测。
- 多进程（多个 uvicorn worker）并发写同一用户没有测试；design 已记为风险，单进程是前提。
- Linux/macOS 上没有运行；Windows 下 user id 大小写不敏感的问题未处理（design 风险）。
- 前端没有接入点库，浏览器路径没有验证。

## 交付

变更说明（项目没有 CHANGELOG）：

- **新增：经历点库后端**
  - 项目和原子经历点的接口 `/api/points/{user_id}...`：增删改查、状态变更（确认、锁定、解锁、归档、恢复）、历史和回滚；
  - 旧经历迁移接口 `POST /api/points/{user_id}/migrate`。
- **对使用的影响**：现有接口不变。删除用户（`DELETE /api/profile/{user_id}`）时，会一并删除该用户的点库。前端还没有接入。
- **升级注意**：
  - 点库数据存在 `DATA_DIR/point_library/`，已加入 `.gitignore`；
  - 旧经历不会自动迁移，需要调用迁移接口，可以重复调用；
  - 回退时删除该目录即可。

| 步骤 | 状态 | 链接或说明 |
|---|---|---|
| 正式规格已同步 | 已完成 | `.viberigor/specs/experience-point-library/spec.md`（11 条需求，31 个场景）、`.viberigor/specs/user-profile/spec.md`（1 条需求，3 个场景），均为新建，自检通过 |
| PR | 已创建并合并 | https://github.com/SinanHammer/fluxcv/pull/1 （`chore/viberigor-onboarding` → `main`）；https://github.com/SinanHammer/fluxcv/pull/2 （`feat/experience-point-library` → `chore/viberigor-onboarding`，叠放）；https://github.com/SinanHammer/fluxcv/pull/3 （`chore/viberigor-onboarding` → `main`，补合并 #2） |
| 合并 | 已完成 | #1 于 2026-12-13 19:55 合入 `main`（8108637）；#2 于 19:56 合入 `chore/viberigor-onboarding`（efcb72b），base 未自动改到 main；#3 于 19:59 合入 `main`（2ffabed）。核对：`git merge-base --is-ancestor f1e217c origin/main` 成立；本地 main 合入 origin/main（c03ff57），内容无差异 |
| 发布 | 不适用 | 部署方式待确认（architecture 待确认问题 2） |
| 发布后验证 | 不适用 | — |

本任务记下的范围外问题：I-010（旧接口 user id 未校验）。问题清单 I-002～I-010 由用户决定全部暂缓，留在 `.viberigor/issues.md`，下一个任务的阶段 6 再问。

