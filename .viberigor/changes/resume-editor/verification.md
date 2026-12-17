# 验证记录：简历源码编辑与实时预览

任务起点提交：bb0588f

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_source.py` | 22 passed（0.62s）；首次运行 1 失败（纯文本顶层基本信息与 `#` 标题之间缺少空行），修正后全部通过 | 先写测试再实现 `source.py`；覆盖黄金源码/纯文本、默认标签与标题、模块顺序与未知模块跳过、净化转义、解析容错与括号反转义、行首记号 |
| 1.2 | 先运行新 `tests/test_resume_export.py`（旧实现 10 failed / 12 passed）；改模型与 `render.py` 后运行 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_export.py tests/test_resume_source.py` | 44 passed（3.80s） | 新增 `ResumeSnapshot.markup: Optional[str] = None`；`render.py` 改为 `markup` 非 null 原样返回、否则 `snapshot_to_source`，`text` 从同一份源码剥离；旧 front matter 生成代码删除；覆盖导出黄金文本、保存源码原样导出、旧记录无字段兼容、空快照与 HTTP 导出错误码 |

## 规格一致性

## 回归验证

失败项逐个对照测试基线，标明是新增还是历史遗留。

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|
| 静态检查 | | | | |
| 单元 | | | | |
| 集成 | | | | |
| 兼容性回归 | | | | |
| 端到端 | | | | |
| 性能与安全 | | | | |
| 提交信息 | | | | |

## 审查

| 意见 | 来源 | 处理 |
|---|---|---|

## QA

## 验收条件

对应 `proposal.md` 的验收条件，逐条给出证据。

| 验收条件 | 证据（测试名、命令输出或可观察结果） | 结论 |
|---|---|---|

## 未覆盖的范围

## 交付

变更说明：

| 步骤 | 状态 | 链接或说明 |
|---|---|---|
| 正式规格已同步 | | |
| PR | | |
| 合并 | | |
| 发布 | | |
| 发布后验证 | | |

本任务记下的范围外问题：无。
