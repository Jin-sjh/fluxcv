# Tasks

测试命令统一用 `cd backend && ./venv/Scripts/python -m pytest -q tests`（下文简称“全量测试”）。每个任务先写失败的测试，再实现，最后跑测试。测试经 `conftest.py` 使用临时 `DATA_DIR`，不读写 `backend/data/`，不调用 LLM。测试里的用户 id 用唯一值（临时目录在整个测试会话里共享）。造数据用档案接口、点库接口，像 `test_resume_selection.py` 的 `_sel_user` 那样。

## 1. 模型、存储、冻结与保存（检查点 CP1）

- [x] 1.1 请求、响应模型和异常类
  - Files: `backend/app/models/resume_snapshot.py`（新建）、`backend/app/models/__init__.py`、`backend/app/exceptions.py`、`backend/tests/test_resume_snapshot.py`（新建）
  - Steps:
    - 先写测试：
      - 保存请求模型：`jd.text` 去空白后为空、超过 10000 字符、`title`/`company`/`position` 超过 100 字符、`selection` 为空或超过 50 项、某项 `point_ids` 为空或超过 200 个、任何 id 超过 64 字符、多余字段、`scenario` 为 `gov` 都校验失败；合法请求通过，`scenario` 为 null 通过；
      - 修改请求（全部字段可选，显式空标题失败，不给任何字段也通过）、投递请求（字段都有默认值，不带 body 通过，`channel` 超过 100 字符失败）；
      - 响应模型能构造出 design 决策 4 的结构，摘要模型不含模块内容；
      - `ResumeSnapshotException(message, code, status_code, details=None)` 经 TestClient 能被 `main.py` 的处理器转成 HTTP 响应；`details` 里的 id 经截断函数限在 64 个字符内。
    - 新增请求模型（`extra="forbid"`）、快照模型、摘要模型、同步响应模型；在 `models/__init__.py` 导出；新增异常类，写法同 `ResumeSelectionException`。
  - Verify: `pytest -q tests/test_resume_snapshot.py -k "model or exception"` 通过；全量测试通过

- [x] 1.2 简历文件的存储
  - Files: `backend/app/database.py`、`backend/tests/test_resume_snapshot.py`
  - Steps:
    - 先写测试：
      - `Database.save_resumes` 把数据写到 `DATA_DIR/resumes/{user_id}.json`，`load_resumes` 读回相同内容，没有文件时返回 None，`delete_resumes` 删除后返回 True、再删返回 False；
      - 用户 id 不合法时三个方法都抛 400 `INVALID_USER_ID`，且不创建任何文件；
      - 写入是原子的：模拟 `os.replace` 失败时，原文件内容不变，目录里没有残留的临时文件；
      - 不同用户的文件互不影响。
    - 新增 `_resumes_path`、三个静态方法，写法与点库的三个方法一致，复用 `_atomic_write_json` 和 `validate_user_id`。
  - Verify: `pytest -q tests/test_resume_snapshot.py -k storage` 通过；全量测试通过
  - Depends on: 1.1

- [x] 1.3 用户删除时连带删除简历
  - Files: `backend/app/database.py`、`backend/tests/test_resume_profile.py`
  - Steps:
    - 先写测试（对应 user-profile 规格的三个新场景）：
      - 有简历文件的用户调用 `DELETE /api/profile/{user_id}` 后，`DATA_DIR/resumes/{user_id}.json` 不存在，其他用户的简历文件还在，响应不变；
      - 模拟点库删除抛 `OSError` 时，简历文件仍被删除，接口返回成功；
      - 用户 id 不合法时，`resumes/` 目录下没有任何文件被删除。
    - 在 `Database.delete_user` 里、点库删除之后，加一段**独立的 try**调用 `delete_resumes`，捕获 `PointLibraryException` 和 `OSError`，日志级别 error，不影响返回值。
  - Verify: `pytest -q tests/test_resume_profile.py` 通过（原有用例不变）；全量测试通过
  - Depends on: 1.2

- [x] 1.4 冻结：把选择整理成模块
  - Files: `backend/app/modules/resume_snapshot/__init__.py`（新建）、`backend/app/modules/resume_snapshot/freeze.py`（新建）、`backend/tests/test_resume_snapshot.py`
  - Steps:
    - 先写测试（对应 spec 的“冻结的内容”“选择的校验”）：
      - 用手写的 `ResumeStructure` 作为输入：档案模块深拷贝；经历模块只含选中的项目和点，项目只保留 6 个字段、点只保留 5 个字段（没有 `status`、`source`）；同一模块内顺序与请求一致，模块按结构里的（模板）顺序，没有选中项目的经历模块不出现；
      - `INVALID_SELECTION` 的五种 `reason`：`duplicate_project`、`unknown_project`（项目不在输出里）、`duplicate_point`、`unknown_point`、`point_not_in_project`；检查顺序固定（同时有两个问题时报先检查的那个）；`details` 里的 id 截断到 64 个字符；
      - 默认标题：公司和岗位都有、只有一个、都没有、拼出超过 100 个字符时截断；
      - 冻结的结果是深拷贝：改动输入不影响结果。
    - 实现 `freeze_selection(structure, selection)` 返回模块列表和不合法时抛 `ResumeSnapshotException`；`default_title(company, position)`；`truncate_id(value)`。
  - Verify: `pytest -q tests/test_resume_snapshot.py -k freeze` 通过
  - Depends on: 1.1

- [x] 1.5 保存、列表和读取的服务层（检查点 CP1）
  - Files: `backend/app/modules/resume_snapshot/service.py`（新建）、`backend/tests/test_resume_snapshot.py`
  - Steps:
    - 先写测试：
      - `create`：调用 `build_structure` 得到场景和模块，校验并冻结，返回草稿快照；`id` 是新的，`created_at`、`updated_at` 有值，`applied_to` 为 null；场景来自请求或档案默认值，都没有时 `SCENARIO_REQUIRED`，用户 id 不合法时 `INVALID_USER_ID`；失败（选择无效、场景缺失）时简历文件不存在或内容不变；
      - 冻结：保存之后修改、归档、删除点库里的点，修改档案，再 `get` 得到的内容不变；
      - `list`：最新保存的在前；`status` 筛选；没有简历时返回空列表；返回的是摘要；
      - `get`：不存在抛 404 `RESUME_NOT_FOUND`；用户之间隔离；
      - 读和列表不写文件（数据目录哈希不变）。
    - 实现 `create`、`list_resumes`、`get`。`create` 在 `build_structure` 返回之后，用同一段同步代码读文件、写入新简历、保存。
    - **检查点 CP1**：这个任务做完后停下。在演示数据副本上对一个用户（迁移后）保存一份简历，把实际落盘的 JSON 和读取结果给用户看，确认快照的形状。
  - Verify: `pytest -q tests/test_resume_snapshot.py -k "create or list or get"` 通过；全量测试通过
  - Depends on: 1.2、1.4

## 2. 状态流转、同步、复制、删除、路由与试跑（检查点 CP2）

- [ ] 2.1 修改、投递、淘汰
  - Files: `backend/app/modules/resume_snapshot/service.py`、`backend/tests/test_resume_snapshot.py`
  - Steps:
    - 先写测试（对应 spec 的“修改草稿”“标记已投递”“标记已淘汰”）：
      - `update`：只改给出的字段；标题不因 JD 变化重算；非草稿抛 409 `RESUME_STATUS_CONFLICT`，`details` 带当前状态和动作，内容不变；
      - `submit`：用 JD 里的公司和岗位；请求里给的覆盖 JD 的；任何一个仍为空抛 422 `APPLICATION_INCOMPLETE`；`applied_at` 默认当前时间（UTC），没带时区按 UTC，不校验未来时间；`channel`；非草稿抛 409；
      - `archive`：草稿和已投递可以，`applied_to` 保留；已淘汰再 `archive`、`submit`、`update` 都 409；
      - 状态检查在读文件之后的同一段代码里：失败时文件内容不变。
    - 实现 `update`、`submit`、`archive`：同步的“读—检查状态—改—写”，不存在抛 404。
  - Verify: `pytest -q tests/test_resume_snapshot.py -k "update or submit or archive"` 通过
  - Depends on: 1.5

- [ ] 2.2 同步点库最新
  - Files: `backend/app/modules/resume_snapshot/freeze.py`、`backend/app/modules/resume_snapshot/service.py`、`backend/tests/test_resume_snapshot.py`
  - Steps:
    - 先写测试（对应 spec 的“同步点库最新”全部场景）：
      - 点被修改：换成新原文和新版本号，`unsynced_points` 为空；
      - 点被归档、改成草稿、被删除：保留原文，`unsynced_points` 里 `reason` 为 `unavailable`；点改属别的项目：保留原文，留在原项目下，`reason` 为 `moved`；
      - 项目信息：`name`、`organization`、`role`、`time` 取当前值，`type` 保持，模块不变；项目已不可用时保持原样；
      - 档案模块以当前为准：后来清空的模块不在了，`dropped_modules` 列出；后来新增的模块出现；模块顺序按当前模板，快照里有而模板里没有的经历模块放在最后（用假模板测）；
      - 点库新增的点不加入；项目和点的顺序不变；`updated_at` 更新；
      - 非草稿 409，文件内容不变；点库和档案文件的哈希不变；
      - **并发**：把 `build_structure` 换成会真正让出事件循环的假实现，同时发起 `sync` 和 `submit`：`submit` 先完成时，`sync` 最终返回 409，简历内容不被同步覆盖。
    - 实现 `freeze.refresh(snapshot, structure)` 和 `service.sync`：可以在 await 之前先预检存在性和状态，但最终的状态检查必须在 `build_structure` 返回之后、同一段同步代码里。
  - Verify: `pytest -q tests/test_resume_snapshot.py -k sync` 通过
  - Depends on: 2.1

- [ ] 2.3 复制与删除
  - Files: `backend/app/modules/resume_snapshot/service.py`、`backend/tests/test_resume_snapshot.py`
  - Steps:
    - 先写测试（对应 spec 的“复制为新简历”“删除简历”）：
      - `copy`：任意状态（含已淘汰）都能复制；新 id、草稿、`applied_to` 为 null、内容深拷贝与原简历一致、标题为“原标题（副本）”、原标题 100 字符时截到 96 个字符再加后缀、原简历不变；复制出的内容改动不影响原简历；
      - `delete`：任何状态可删，只删这一份；不存在抛 404；删除后读取 404；其他简历、点库、档案不变；删除最后一份后文件状态合理（读取列表为空）。
    - 实现 `copy`、`delete`。
  - Verify: `pytest -q tests/test_resume_snapshot.py -k "copy or delete"` 通过
  - Depends on: 1.5

- [ ] 2.4 路由与端到端的接口测试
  - Files: `backend/app/routes/resume_snapshot.py`（新建）、`backend/app/routes/__init__.py`、`backend/tests/test_resume_snapshot.py`
  - Steps:
    - 先写测试，经 TestClient 走真实 HTTP：
      - 9 个接口的成功路径、状态码（保存和复制 201，其余 200）、响应字段；
      - 422：请求体不合法、`?status=` 非法值、`PATCH` 给空标题、id 过长；400：`INVALID_USER_ID`、`SCENARIO_REQUIRED`、`INVALID_SELECTION`；404、409、`APPLICATION_INCOMPLETE`（422）；
      - `submit` 不带请求体时成功；
      - 整个流程：保存 → 读取 → 修改点库 → 再读取（不变）→ 同步 → 投递 → 淘汰 → 复制 → 删除；
      - 只读和不触及其他数据：保存、修改、投递、同步、复制、删除之后，`user_*.json` 和点库文件的哈希不变；列表和读取之后整个数据目录的哈希不变；
      - 简历路径不与 `/api/resume`、`/api/resume-structure`、`/api/resume-selection` 冲突（这些接口的原有测试仍通过）。
    - 新增路由文件，所有处理函数用 `async def`；在 `routes/__init__.py` 挂载到 `/api`。
  - Verify: `pytest -q tests/test_resume_snapshot.py` 全部通过；全量测试通过（特征测试 11 个原样通过）
  - Depends on: 2.1、2.2、2.3

- [ ] 2.5 演示数据上的完整试跑（检查点 CP2）
  - Files: scratchpad 里的脚本（不进仓库）
  - Steps:
    - 复制 `backend/data` 到 scratchpad；写启动脚本：设 `DATA_DIR` 为副本，导入 `app.main:app`，用 `uvicorn.run` 启动，仓库里的代码不改。
    - 写试跑脚本：对每个演示用户迁移点库，保存简历；改点库里的点、归档一个点、改档案，再读取，确认没变；同步，检查 `unsynced_points` 和 `dropped_modules`；投递、淘汰、复制、删除；删除用户后确认简历也没了；中途重启一次服务，确认简历还在；比较 `user_*.json` 和点库文件的哈希前后不变；确认 `git status --short backend/data` 为空。
    - 停服务：按后台任务号停，不按进程名。
    - **检查点 CP2**：把试跑报告给用户。
  - Verify: 试跑脚本退出码 0，报告里各项都是通过
  - Depends on: 2.4

## 3. 文档

- [ ] 3.1 更新 `backend/API.md`
  - Files: `backend/API.md`
  - Steps:
    - 新增“简历快照”一节：9 个接口的路径、请求体、响应、状态流转图（文字）、错误码表（400 `INVALID_USER_ID`/`SCENARIO_REQUIRED`/`INVALID_SELECTION`、404 `RESUME_NOT_FOUND`、409 `RESUME_STATUS_CONFLICT`、422 `APPLICATION_INCOMPLETE` 和 FastAPI 的 422）；
    - 写明：保存即冻结、同步只对草稿、缺失的点保留原文并列出、保存和复制返回 201、不调用 LLM、简历内容里没有覆盖层和协议文本；
    - 在用户删除的说明里补一句“同时删除该用户的全部简历快照”；
    - 对照 `routes/resume_snapshot.py`、`models/resume_snapshot.py`、`exceptions.py` 核对路径、字段、错误码和限长。
  - Verify: 逐项对照代码一致；全量测试通过
  - No test needed: 只改文档
  - Depends on: 2.4
