# 验证记录：point-expressions

任务起点提交：`b291b17`（2026-12-31，阶段 4 开始前）

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | `cd backend && ./venv/Scripts/python -m pytest -q tests/test_point_expressions_helper.py` | 4 passed（1.04s） | 首跑 `ModuleNotFoundError` 确认会失败；测试库为 55600 临时 PG 实例（`FLUXCV_TEST_DATABASE_URL` 指向之） |
| 1.2 | `cd backend && ./venv/Scripts/python -m pytest -q tests/test_migrations_v4.py`；`./venv/Scripts/python -m app.db.migrate`；全量回归 `./venv/Scripts/python -m pytest -q`（后台，日志 `C:\Users\ThinkPad\AppData\Local\Temp\opencode\fluxcv-pytest-full-3.log`） | 定向 4 passed；migrate 输出 `schema version: 4`（契约不变）；全量 **1826 passed, 1 skipped**（485.92s） | 既有框架测试 5 文件硬编码 `== 3`/`[1,2,3]`/`schema version: 3` 已改 4 系，合成坏迁移补 4 元组第 4 位 `None`、版本号 4→5。首轮全量唯一失败 `test_config_loading.py::L388` 已定性为既有/环境失败：`config.py::_file_signature=(path, mtime_ns, size)`，循环末轮与 L387 连续同 size（45 字节）写入在本机 Windows 上 `st_mtime_ns` 不变致签名碰撞被误短路；诊断脚本 `C:\Users\ThinkPad\AppData\Local\Temp\opencode\cfgsig_diag.py` 连续 30 轮同 size 双写 27/30 碰撞；stash 掉全部未提交改动后隔离复跑仍失败，与 1.2 无关。修复：L387 写入 `DEFAULT_MODEL=second` → `DEFAULT_MODEL=second-model`（51 字节≠45），不改 app 行为；隔离两轮 12 passed，随后全量 0 failed |
| 1.3 | 演示副本试跑：临时库 `fluxcv_trial`（55600 实例）先建 `schema_migrations` 并只执行 v1–v3 SQL，插入 v3 形状 `point_libraries`（3 点：p1 human 有 metric、p2 human 无 metric、p3 ai 不同 `created_at`），再 `FLUXCV_DATABASE_URL=postgresql://postgres@127.0.0.1:55600/fluxcv_trial` 跑脚本 `C:\Users\ThinkPad\AppData\Local\Temp\opencode\fluxcv_trial_1_3.py` 补跑 v4 并核对 | **通过**：`latest_version=4`、`schema_migrations=[1,2,3,4]`；点数 3→3 不变；每点恰一条 `is_default=True`；`line/tags/metric` 旧字段保留且与默认表达镜像一致；默认表达 `source` 按点来源（p1/p2=human、p3=ai）、`created_at` 按点创建时间（p3=`2026-02-01`）覆盖；`failures=[]` | 脚本与报告在临时目录，业务代码无改动 |
| 1.4 | 单元：`cd backend && ./venv/Scripts/python -m pytest -q tests/test_downgrade_point_expressions.py`；演练（`fluxcv_trial` 临时库，55600 实例，辅助脚本 `C:\Users\ThinkPad\AppData\Local\Temp\opencode\fluxcv_trial_1_4.py`）：① dropdb/createdb 重建空库 → ② `python -m app.db.migrate` 升 v4（`schema version: 4`）→ ③ seed 3 点（p1 三表达：e-a 默认 human / e-b ai / e-c ai_edited_by_human；p2 单默认 e-d；p3 旧形状无 `expressions`）+ 折叠前快照 → ④ `tools/backup-db.sh`（产物 `backups/fluxcv-db-20270101T021330Z.dump` 21480B + `.sha256`）→ ⑤ `python -m app.db.downgrade_point_expressions` → ⑥ validate-collapsed → ⑦ 重复执行折叠（负例）→ ⑧ dropdb/createdb 重建空库 → ⑨ `tools/restore-db.sh backups/....dump <空库 URL>` → ⑩ `compare-restored` 对折叠前快照逐行比对 | **通过**：单元 5 passed；折叠输出 `downgraded 2 point(s); 2 expression(s) kept in dropped_expressions`；validate：p1 折叠（2 条非默认进 `dropped_expressions`、镜像=默认表达）、p2 折叠且不创建 `dropped_expressions` 空键、p3 原样跳过；负例重复执行输出 `downgraded 0 point(s); 0 expression(s)` 且库内状态不变（幂等）；恢复输出 `restored fluxcv-db-20270101T021330Z.dump`（checksum 校验通过）；`compare-restored: OK (restored row == pre-fold snapshot)` | checksum 首跑误报 `mismatch`：`DUMP` 传 Windows 绝对路径时 GNU sha256sum 输出行首加 `\` 转义前缀致 hash 多一个反斜杠；改相对路径后通过——已记范围外问题 I-023（restore-db.sh 健壮性），非本变更脚本逻辑错误。演练备份产物属临时文件，提交后清理，不进仓库 |
| 2.1 | 定向：`cd backend && ./venv/Scripts/python -m pytest -q tests/test_point_model_expressions.py tests/test_tag_routes.py tests/test_tag_migration.py tests/test_tag_library_writes.py tests/test_fixes_batch.py tests/test_resume_import_suggestion_tasks.py`；全量回归 `./venv/Scripts/python -m pytest -q`（后台，日志 `C:\Users\ThinkPad\AppData\Local\Temp\opencode\fluxcv_fullreg_2_1_green.log`） | 定向 83 passed（含 12 个模型新测试与 2 个新增回归测试 `test_resolve_keeps_default_expression_in_sync`/`test_confirm_migration_keeps_default_expression_in_sync`）；全量 **1845 passed, 1 skipped**（765.51s，0 failed，较基线 1826 净增 19 个新测试） | 实现：`PointExpression` + `ExperiencePoint` 双 `model_validator`（before 合成默认表达 D7 兼容、after 强制恰一条 `is_default` 并镜像 `line/tags/metric` D1）+ `PointCreate` 派生。服务写路径修复根因：`update_point`/`rollback` 改 payload 重建模式、新增 `_human_tag_edit` 统一 `resolve_pending_tag`/`confirm_tag_migration` 的默认表达同步（pydantic `model_copy` 与直改存储 JSON 均不触发校验器）。3 个既有测试 fake 同步修复：直改存储点级 `tags` 的 fake 必须同步默认表达（`test_tag_library_writes.py`/`test_tag_migration.py::_legacy_point`/`test_resume_import_suggestion_tasks.py`），否则镜像校验器在下次加载时把点级内容回退为默认表达值。测试库为 55600 临时 PG 实例（全新 `initdb` 集群 `fluxcv-pg55600`，trust 认证；旧 `fluxcv-pg-test` 数据目录缺 `PG_VERSION`/`postgresql.conf` 已弃用） |

## 规格一致性

待阶段 5 填写。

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

没有运行的类别写明原因。

## 审查

| 意见 | 来源 | 处理 |
|---|---|---|

## QA

待填写。

## 验收条件

对应 `proposal.md` 的验收条件，逐条给出证据。

| 验收条件 | 证据（测试名、命令输出或可观察结果） | 结论 |
|---|---|---|

## 未覆盖的范围

待填写。

## 交付

变更说明：待阶段 6 填写。

| 步骤 | 状态 | 链接或说明 |
|---|---|---|
| 正式规格已同步 | | |
| PR | | |
| 合并 | | |
| 发布 | | |
| 发布后验证 | | |

本任务记下的范围外问题：无（待阶段 4/5 期间更新）。
