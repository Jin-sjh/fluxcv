# Tasks

测试命令统一用 `cd backend && ./venv/Scripts/python -m pytest -q tests`（下文简称“全量测试”）。每个任务先写失败的测试，再实现，最后跑测试。

## 1. 模型、存储与规则服务（检查点 CP1）

- [x] 1.1 让异常带 HTTP 状态码，旧异常保持 400
  - Files: `backend/app/exceptions.py`、`backend/app/main.py`、`backend/tests/test_point_library.py`（新建）
  - Steps:
    - 先写测试：
      - 抛出 `PointLibraryException(status_code=409)` 的临时路由返回 409 和统一错误体；
      - 现有异常类 `ProfileNotFoundException` 返回 400。
    - `FluxCVException.__init__` 增加可选参数 `status_code=400`。
    - 新增 `PointLibraryException`。
    - 处理函数改用 `getattr(exc, "status_code", 400)`。
  - Verify: `pytest -q tests/test_point_library.py -k status_code` 通过；全量测试通过

- [x] 1.2 定义项目和经历点的模型
  - Files: `backend/app/models/point.py`（新建）、`backend/app/models/__init__.py`、`backend/tests/test_point_library.py`
  - Steps:
    - 先写测试：
      - `line` 只有空白时校验失败；
      - `tags` 去重并保留顺序；
      - `type`、`status`、`source`、`actor` 只接受规定的取值。
    - 定义模型：
      - 记录：`Project`、`ExperiencePoint`（带 `archived_from`）、`PointVersion`；
      - 请求体：`ProjectCreate`、`ProjectUpdate`、`PointCreate`、`PointUpdate`（带 `expected_version`）、`StatusChange`、`RollbackRequest`、`MigrationResult`。
  - Verify: `pytest -q tests/test_point_library.py -k model` 通过
  - Depends on: 1.1

- [x] 1.3 点库文件的读、写、删，以及用户 id 校验
  - Files: `backend/app/database.py`、`backend/tests/test_point_library.py`
  - Steps:
    - 先写测试：
      - 非法 id（`bad.id`、`..\x`、长度 65）抛出 400 `INVALID_USER_ID`；
      - 写入后再读，得到相同的数据；
      - 文件位于 `DATA_DIR/point_library/<id>.json`；
      - 写入完成后没有残留的 `.tmp` 文件；
      - 不存在的用户读到 None；
      - 在 `DATA_DIR/point_library/` 下放一个文件后调用 `_load_all_data()`，它不被当成用户文件加载。
    - 实现：
      - `validate_user_id`；
      - `Database.load_point_library` / `save_point_library` / `delete_point_library`，写入用临时文件加 `os.replace`。
  - Verify: `pytest -q tests/test_point_library.py -k storage` 通过
  - Depends on: 1.1

- [x] 1.4 点库服务：项目和点的增删改查，以及人工优先规则
  - Files: `backend/app/modules/point_library/__init__.py`、`service.py`（新建）、`backend/tests/test_point_library.py`
  - Steps:
    - 先写测试，覆盖 spec 的这些需求：“项目管理”、“新建经历点”、“查询经历点”、“人工优先的内容修改”、“删除仅限人工”。
    - 实现 `PointLibraryService`：每个方法都同步完成“读文件 → 改 → 写回”，中间没有 await；出错时抛出 `PointLibraryException`。
  - Verify: `pytest -q tests/test_point_library.py -k service` 通过
  - Depends on: 1.2, 1.3

- [x] 1.5 点库服务：状态转换、版本、历史、回滚
  - Files: `backend/app/modules/point_library/service.py`、`backend/tests/test_point_library.py`
  - Steps:
    - 先写测试：
      - design 状态转换表的每一行，以及非法转换和 AI 发起的情况；
      - 每次写入版本号加 1，并新增一条历史；
      - `VERSION_CONFLICT`；
      - 回滚：恢复内容、状态不变、来源仍受保护、目标版本不存在返回 404；
      - 归档后恢复回原状态；
      - 构造一个新的服务实例重新读取，数据与写入时相同。
    - 实现上述逻辑。
  - Verify: `pytest -q tests/test_point_library.py` 通过；全量测试通过。**CP1**：停下确认，提交
  - Depends on: 1.4

## 2. 点库接口（检查点 CP2）

- [x] 2.1 点库路由，挂载到 `/api/points`
  - Files: `backend/app/routes/point_library.py`（新建）、`backend/app/routes/__init__.py`、`backend/tests/test_point_api.py`（新建）
  - Steps:
    - 先写 TestClient 测试，覆盖验收 2–6、9：
      - 各接口的正常路径；
      - 错误码：`INVALID_USER_ID` 400，`PROJECT_NOT_FOUND`、`POINT_NOT_FOUND` 404，`POINT_PROTECTED`、`INVALID_STATUS_TRANSITION`、`VERSION_CONFLICT`、`PROJECT_NOT_EMPTY` 409，描述为空 422；
      - 未知用户返回空列表。
    - 实现：
      - 全部路由写成 `async def`；
      - 项目路由先于 `/{point_id}` 注册；
      - 路由层只调用服务方法。
  - Verify: `pytest -q tests/test_point_api.py` 通过
  - Depends on: 1.5

- [x] 2.2 删除用户时一并删除点库
  - Files: `backend/app/database.py`（`delete_user`）、`backend/tests/test_point_api.py`
  - Steps:
    - 先写测试，覆盖 `user-profile` spec 的三个场景：
      - 有点库的用户被删除后，`GET /api/points` 返回空列表；
      - 删除不存在的用户返回 200 和原有的响应；
      - 非法 id 不删除任何点库文件。非法 id 的测试直接调用 `Database.delete_user("..\\x")`，并检查点库目录里预先放的文件仍在。
    - 在 `delete_user` 删除用户文件之后，先校验 id，合法时调用 `delete_point_library`，不合法只记日志。
  - Verify: `pytest -q tests/test_point_api.py -k delete_user` 通过；全量测试通过（`test_characterization.py` 未修改，用 `git diff --exit-code backend/tests/test_characterization.py` 确认）。**CP2**：停下确认，提交
  - Depends on: 2.1

## 3. 旧经历迁移（检查点 CP3）

- [x] 3.1 按行拆点的纯函数
  - Files: `backend/app/modules/point_library/migration.py`（新建）、`backend/tests/test_point_migration.py`（新建）
  - Steps:
    - 先写测试，对一条 `Experience` 模型检查 `split_experience(exp)` 的结果：
      - spec“首次迁移”场景；
      - 去掉行首序号：`1.`、`1、`、`(1)`、`-`、`*`、`•`；
      - 丢掉小标题行；
      - 跳过项目标题行；
      - 去掉空白后去重；
      - “发表SCI论文1篇”这样的短句保留；
      - 一行都不剩时用 description，description 也为空时得到 0 个点；
      - 项目名依次取公司、角色、“未命名项目”。
    - 实现上述逻辑。
  - Verify: `pytest -q tests/test_point_migration.py -k split` 通过
  - Depends on: 1.2
- [x] 3.2 迁移服务和迁移接口
  - Files: `migration.py`、`backend/app/routes/point_library.py`、`backend/tests/test_point_migration.py`
  - Steps:
    - 先写测试：
      - 测试里内嵌一份仿照 `user_demo_001` 结构的 `user_mig_*.json`，写入临时 `DATA_DIR`，调用 `database._load_all_data()`；
      - 迁移结果的项目数和点数，与按规则算出的期望值一致；
      - 第二次迁移新增为 0；
      - 迁移前后 `user_*.json` 的 sha256 相同，`GET /api/profile` 的响应相同；
      - 先 GET profile 再迁移，结果相同；
      - 对没有档案的用户迁移，返回 0。
    - 实现：
      - 用 `await ProfileService.get_profile` 取旧经历；
      - 一次性读改写点库，记录 `migrated_experience_ids`；
      - 加路由 `POST /api/points/{user_id}/migrate`。
  - Verify: `pytest -q tests/test_point_migration.py` 通过
  - Depends on: 3.1, 2.1

- [x] 3.3 忽略本地生成的点库数据
  - Files: `.gitignore`
  - Steps: 加一行 `backend/data/point_library/`
  - Verify: `git check-ignore backend/data/point_library/x.json` 能命中
  - No test needed: 只改忽略规则，不改行为
  - Depends on: 3.2
- [x] 3.4 来源优先级：有原始输入时不用 STAR（CP3 试跑后新增）
  - Files: `backend/app/modules/point_library/migration.py`、`backend/tests/test_point_migration.py`
  - Steps:
    - 先改测试：spec“首次迁移”的期望改为 2 个点；新增“没有原始输入时用 STAR”场景；集成测试的期望点数按新规则重算。
    - `split_experience` 改为：raw_input 有行就只用它，否则 action+result，否则 description。
  - Verify: `pytest -q tests/test_point_migration.py` 通过；全量测试通过
  - Depends on: 3.2

## 4. 集成检查

- [x] 4.1 用演示数据的副本试跑迁移
  - Files: 无改动；副本放在 scratchpad
  - Steps:
    - 把 `backend/data` 复制到 scratchpad；
    - 用这个副本作为 `DATA_DIR` 启动后端，或在脚本里设置 `DATA_DIR` 后调用服务；
    - 对 5 个演示用户执行迁移，再执行一次；
    - 把拆出来的点列给用户看。
  - Verify:
    - 第二次迁移新增为 0；
    - 副本里的 `user_*.json` 前后 sha256 不变；
    - `git status --short backend/data` 为空；
    - 全量测试通过。
    - **CP3**：停下确认拆点结果，然后提交
  - Depends on: 3.3
