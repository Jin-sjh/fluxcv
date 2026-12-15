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
