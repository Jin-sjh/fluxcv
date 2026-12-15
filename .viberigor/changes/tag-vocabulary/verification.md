# Verification

## 任务验证

| 任务 | 命令 | 结果 |
|---|---|---|
| 1.1 词表数据与启动校验 | `cd backend && ./venv/Scripts/python -m pytest -q tests/test_tag_vocabulary.py` | 10 passed（先写测试，导入失败→占位→断言失败→实现） |
| 1.1 | `cd backend && ./venv/Scripts/python -m pytest -q tests` | 730 passed（基线 720 + 新增 10） |
| 1.2 标签归一函数 | `pytest -q tests/test_tag_normalize.py` | 先写测试（导入失败）→ 实现 → 10 passed。一处期望修正：“内部  工具”与“内部工具”不同（归一只折叠空白为单个空格，不删除），测试按设计改为折叠后的比较 |
| 1.3 能力域查询 | `pytest -q tests/test_tag_vocabulary.py -k domain` | 先 3 failed（函数不存在）→ 实现 → 通过 |
| 1–1.3 全量 | `cd backend && ./venv/Scripts/python -m pytest -q tests` | 743 passed |
