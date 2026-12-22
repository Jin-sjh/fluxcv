# 验证记录：remove-legacy-experience-chain

任务起点提交：`af9e97e`（阶段 3 产物提交；阶段 4 从此提交开始）

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `git status --porcelain backend/tests/test_point_migration.py` → `D`；被删文件不再被测试收集 | 通过 | 整文件删除（259 行），无其他文件引用该模块的用例 |
| 1.2 | 套件收集结果中无 `test_experience_add_list_delete`、`test_migration_normalizes_tags_and_records_pending` | 通过 | 两用例连同 EXPERIENCE fixture、迁移 payload 一并删除 |
| 1.3 | 改写用例随套件运行 | 通过 | `test_structure_api_hint_before_migration` → `test_structure_api_hint_when_point_library_empty`（纯空库场景，`POINT_LIBRARY_EMPTY` 断言不变）；`test_characterization.py` 档案断言去 `experiences`；`test_resume_profile.py` 删迁移与 `experiences` 断言 |
| 1.4 | `./venv/Scripts/python -m pytest -q tests/test_legacy_cleanup.py tests/test_characterization.py tests/test_tag_library_writes.py tests/test_resume_structure.py tests/test_resume_profile.py` | 符合预期（红） | `LEGACY_REQUESTS` 加 4 条（migrate、GET/POST experience、DELETE experience/{id}）、`LEGACY_ROUTE_PATHS` 加 3 条路径并补 DELETE 分支；5 项失败（4 条新 404 断言 + 路由表断言，当前端点仍在，身份门先返回 403），其余 138 项通过——迁移端点删除后转绿 |
| 1.5 | 同上命令 | 通过 | 8 个测试文件的 fixture 已清理 `"experiences": []` 与 `"migrated_experience_ids": []`，运行 138 passed |

## 规格一致性

<待阶段 5 由 vr-spec-verify 填写。>

## 回归验证

<待阶段 5 填写。失败项逐个对照测试基线，标明是新增还是历史遗留。>

## 审查

<待阶段 5 由独立审查填写。>

## QA

<待阶段 5 填写。>

## 验收条件

<待阶段 5 逐条对照 proposal.md 验收 1–10 填写证据。>

## 未覆盖的范围

<待阶段 5 填写。>

## 交付

变更说明：<待阶段 6 填写。>

| 步骤 | 状态 | 链接或说明 |
|---|---|---|
| 正式规格已同步 | | |
| PR | | |
| 合并 | | |
| 发布 | | |
| 发布后验证 | | |

本任务记下的范围外问题：无
