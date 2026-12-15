# Verification

## 任务验证

| 任务 | 命令 | 结果 |
|---|---|---|
| 1.1 词表数据与启动校验 | `cd backend && ./venv/Scripts/python -m pytest -q tests/test_tag_vocabulary.py` | 10 passed（先写测试，导入失败→占位→断言失败→实现） |
| 1.1 | `cd backend && ./venv/Scripts/python -m pytest -q tests` | 730 passed（基线 720 + 新增 10） |
| 1.2 标签归一函数 | `pytest -q tests/test_tag_normalize.py` | 先写测试（导入失败）→ 实现 → 10 passed。一处期望修正：“内部  工具”与“内部工具”不同（归一只折叠空白为单个空格，不删除），测试按设计改为折叠后的比较 |
| 1.3 能力域查询 | `pytest -q tests/test_tag_vocabulary.py -k domain` | 先 3 failed（函数不存在）→ 实现 → 通过 |
| 1–1.3 全量 | `cd backend && ./venv/Scripts/python -m pytest -q tests` | 743 passed |
| 2.1 兼容读取 | `pytest -q tests/test_tag_library_writes.py -k "legacy or saving"` | 先失败（键不存在）→ 实现 `ensure_tag_state` → 通过 |
| 2.2 写入归一 | `pytest -q tests/test_tag_library_writes.py` | 先 11 failed → 接入 `_add_point`、`update_point`、`add_suggested_points`（经 `_add_point`）、`rollback`、`delete_point`、归档 → 通过 |
| 2.3 过滤与迁移 | 同上（含迁移端到端测试） | 过滤归一与迁移归一通过 |
| 2.x 全量 | `cd backend && ./venv/Scripts/python -m pytest -q tests` | 首次运行 5 个既有测试失败，原因是测试数据使用了词表外的标签（增长、数据、新、t1、新标签），属于本变更预期的行为变化，见下 |

### 既有测试数据的改动（检查点 1）

只改输入标签，断言的含义不变，没有放宽断言：

| 文件 | 原标签 → 新标签 | 原因 |
|---|---|---|
| `tests/test_gap_fill.py`（约 575、583 行，接口测试） | 增长 → 用户运营 | “增长”不在词表 |
| `tests/test_gap_fill_store.py`（27、54、59 行） | 数据 → 数据分析 | “数据”不在词表 |
| `tests/test_point_library.py`（246–247、404–408 行） | 新 → Python；t1 → Python | 非词表标签 |
| `tests/test_resume_snapshot.py`（754、759 行） | 新标签 → Python | 非词表标签 |

`tests/test_gap_fill.py` 中其余的“增长”“数据”只出现在纯校验函数的测试里（不经过点库），保持不变。

## 任务 3（接口）

| 任务 | 命令 | 结果 |
|---|---|---|
| 3.1 查询接口 | `pytest -q tests/test_tag_routes.py -k "vocabulary or state"` | 先失败（路由不存在）→ 实现 `routes/tags.py` 并挂载 → 通过 |
| 3.2 自定义标签 | `pytest -q tests/test_tag_routes.py -k custom` | 通过。实现选择：同名同能力域重复提交返回 200 幂等；同名不同能力域返回 409 `TAG_CONFLICT`（规格未写，设计按冲突处理） |
| 3.3 待归位处理 | `pytest -q tests/test_tag_routes.py -k resolve` | 通过。归档时清单已移除该点，因此“跳过归档点”分支通过人为留下一条指向归档点的记录来覆盖（防御分支） |
| 3 全量 | `cd backend && ./venv/Scripts/python -m pytest -q tests` | 773 passed |

## 任务 4（迁移）

| 任务 | 命令 | 结果 |
|---|---|---|
| 4.1 计划与指纹 | `pytest -q tests/test_tag_migration.py -k "plan or fingerprint"` | 先失败（模块不存在）→ 实现纯函数 → 通过 |
| 4.2 预览与备份 | `pytest -q tests/test_tag_migration.py -k preview` | 通过；预览前后点库文件逐字节相同 |
| 4.3 确认迁移 | `pytest -q tests/test_tag_migration.py` | 14 passed。覆盖：指纹不一致 409 STALE_PLAN 且不写入；备份失败 500 BACKUP_FAILED 且不写入；无变化不写备份；归档点不迁移；迁移后历史保留旧标签 |
| 4 全量 | `cd backend && ./venv/Scripts/python -m pytest -q tests` | 787 passed |

实现选择（规格未明确，记录在此）：
- 归档点不参与迁移（归档点不能修改，与点库规则一致）。
- 含未知标签的点，未知标签从点上移走，因此它同时出现在 `mapped`（from/to）和 `pending` 中。
- 备份失败返回 500 `BACKUP_FAILED`，原因只给异常类型名，不给路径。

### 检查点 3（演示数据副本）

在 `scratchpad/tag-cp/data` 上执行（复制自 `backend/data/user_demo_001.json`，`DATA_DIR` 指向副本，未改动 `backend/data`）：
1. 先迁移到点库（10 个点，9 个不变）；人为给第一个点加入别名“数据驱动”和未知标签“区块链”（模拟归一规则上线前的数据）。
2. 预览：1 个点映射（`数据驱动、区块链` → `数据分析`），待归位 1 条（区块链，1 个点），不变 9 个；预览前后文件未变。
3. 确认：200，迁移 1 个点，待归位 1 条，备份 `user_demo_001-20261215T024459701964Z.json`。
4. 重复确认同一指纹：409 STALE_PLAN。
5. 迁移后该点标签为 `数据分析`，版本 2，历史动作为 `migrate`、`tag_migration`；清单显示区块链 1 个点。

## 任务 5（文档与回归）

| 任务 | 命令或检查 | 结果 |
|---|---|---|
| 5.1 API 文档 | 新增 `backend/API.md` 第 14 节（6 个接口、错误码、两处有意的行为变化） | `/api/tags` 出现 7 次 |
| 5.1 前端 | `git diff 954e33e..HEAD -- frontend` | 无改动。本变更没有前端接入，`frontend/src/types/` 与 api-client 不需要同步 |
| 5.2 全量测试 | `cd backend && ./venv/Scripts/python -m pytest -q tests` | 787 passed（基线 720，新增 67） |
| 5.2 编译 | `python -m compileall -q app tests` | 通过 |
| 5.2 数据目录 | `git status --short backend/data` | 无输出，`backend/data` 未改动 |
| 5.2 LLM 客户端 | 在 `tag_vocabulary/`、`routes/tags.py`、`point_library/` 中搜索 `OpenAI(`、`AsyncOpenAI(`、`chat.completions` | 0 处 |
