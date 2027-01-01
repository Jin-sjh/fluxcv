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
| 2.2 | 定向：`cd backend && ./venv/Scripts/python -m pytest -q tests/test_point_expression_management.py` | **21 passed**（首跑 RED：21 个 `AttributeError: no add_expression/set_default_expression/...` 确认会失败） | 实现：`service.py` 新增 `add_expression`（追加非默认、`source ∈ {ai, ai_edited_by_human}`、AI 写 human 来源点 → `POINT_PROTECTED`、词表外方向进 pending）、`set_default_expression`（对已默认者仍 version+1）、`set_expression_direction`（canonicalize 归一；词表外保留原文进 pending）、`delete_expression`（AI → `POINT_PROTECTED` 先于 `LAST_EXPRESSION`；删默认按 `(created_at, id)` 提升并同步点级镜像）；共享 `_locked_guard`（locked/archived 对 human 也 `POINT_LOCKED`，不复用 `_check_content_write`）与 `_rebuild_point`（payload 经 ExperiencePoint 校验器重建 + version+1 + 完整历史快照）。错误顺序：point 404 → expression 404 → 409。测试文件修复：`_seed` 经 `create_project`+`create_point` 建真实点后直改库改名 `pt1`/`p1` 并注入表达式（绕过 `PointCreate` 无条件派生）、默认表达 id 规约 `ex1`、history 断言读 `data["history"]["pt1"][-1]`、pending 断言读 `svc._load(uid)["pending_tags"]`（点对象无该属性） |
| 2.3 | 定向（含 2.2 回归）：`./venv/Scripts/python -m pytest -q tests/test_point_expression_api.py tests/test_point_expression_management.py`；全量回归 `./venv/Scripts/python -m pytest -q`（后台，**1875 passed, 1 skipped**，818s，0 failed，较 2.1 基线 1845 净增 30 个新测试——该运行含 2.2+2.3 全部改动） | API 10 个新用例全绿 | 端点：`POST /{uid}/{pid}/expressions`（追加）、`PATCH .../expressions/{expr_id}`（`is_default`/`direction`，`model_fields_set` 区分未提交）、`DELETE .../expressions/{expr_id}`、`GET /directions`（软参考方向集常量，注册于第 0 位不会被 `/{user_id}` 捕获）。均 `ensure_own_identity` + `actor="human"`。测试文件 `test_point_expression_api.py`（新建） |
| 2.4 | 定向：`./venv/Scripts/python -m pytest -q tests/test_resume_import_updates.py tests/test_resume_import_suggestion_tasks.py`（合跑 82 passed 见 2.6 行） | 确认语义改写测试全绿：追加非默认表达、默认不变、两次确认并存 3 表达、direction 写入/缺省 None、conflict/ineligible 保留、`ai_edited_by_human` 资格放行（commit 守卫 + 建议任务两端） | 实现（D2）：`models/resume_import.py` `SuggestedUpdateNew`/`ImportUpdateDecision` 增可空 `direction`；`matching.py::eligible_suggested_update` 透传 `direction`（clean_text 清洗）、`is_suggestable_point` 放宽 `source ∈ {ai, ai_edited_by_human}`；`service.py` commit updates 分支从 `update_point`（覆盖）改为 `svc.add_expression(..., "human")`（line 缺省取点现值、tags 缺省取点现值、metric 直传），守卫 `pt.source in {ai, ai_edited_by_human}`，line 清洗失败 → `invalid_input`；`prompts.py` 建议系统提示增 `direction` 字段说明与软参考方向集。`PointUpdate` import 移除 |
| 2.5 | 定向：`./venv/Scripts/python -m pytest -q tests/test_resume_import_dedup_any_expression.py`（合跑 82 passed） | 5 个新用例全绿：import/suggested 两路径分别验证命中默认表达、命中非默认表达、都不命中新建 | 实现（D5）：`service.py` 新增模块级 `_point_line_keys(stored)`（点级 line + 全部表达 line 的 `line_key` 集合），`add_suggested_points`/`add_import_points` 去重键从 `(project_id, line_key(点.line))` 扩为 `(project_id, k for k in _point_line_keys(p))` |
| 2.6 | 定向：`./venv/Scripts/python -m pytest -q tests/test_rollback_legacy_snapshot.py`（合跑 82 passed）；回归 `tests/test_tag_library_writes.py tests/test_rollback_legacy_snapshot.py tests/test_point_expression_management.py tests/test_point_library.py` 95 passed | 3 个新用例全绿：旧形状快照回滚合成恰一条默认、`get_history` 旧快照合成恒含 expressions、新形状快照回滚恢复全部表达；修复一次回归：最终全量首跑 `test_rollback_normalizes_historic_tags` 失败（历史契约要求回滚归一历史标签），修复为快照表达采用后仍把默认表达 `tags` 覆写为归一后的 `content["tags"]`（D1 镜像一致），修复后 95 passed | 实现（D7）：`rollback` 改从**原始 dict** 取 `target_raw`，`"expressions" in snapshot_raw` → 直接采用快照全部表达；无键 → `payload["expressions"]=None` 交模型校验器经 D6 助手合成；默认表达 tags 归一覆写；删除旧"按 `_CONTENT_FIELDS` 只刷默认表达内容"的 expr_update 逻辑。`get_history` 构造 `PointVersion` 前对无 `expressions` 键的原始快照合成默认表达（`synthesize_default_expression` import 自 `app.db.point_expressions`） |

## 规格一致性

待阶段 5 填写。

## 回归验证

失败项逐个对照测试基线，标明是新增还是历史遗留。

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|
| 静态检查 | `cd frontend && npx tsc --noEmit && npx eslint . && npm run build`（Task 2.7 与 3.6 各跑一轮） | 两轮三项全过：tsc 0 错、eslint 0 错、`Compiled successfully` | 无 | 无 |
| 单元 | 2.2–2.6 定向命令见"任务验证"表；全量回归 `./venv/Scripts/python -m pytest -q` | **1875 passed, 1 skipped**（818s，0 failed；含 2.2+2.3；较 2.1 基线 1845 净增 30）2.4–2.6 改动另经定向 82 passed 覆盖 | 无 | 无 |
| 3.5 | 定向：`./venv/Scripts/python -m pytest -q tests/test_downstream_default_expression.py` | 2 passed：设默认切换后 gap_fill `_existing_points` 上下文与 resume-structure `_experience_entries` 经历模块均读出新默认表达内容（line/tags/metric 一致），expressions 事实源保留 | D1 语义验证：点级字段即默认表达镜像（模型校验器无条件派生），两处下游直接读点级镜像即读默认表达，无直读点级字段以外来源的路径；种子经 `set_default_expression` 切换后断言下游反映新默认 |
| 3.1 | 定向：`./venv/Scripts/python -m pytest -q tests/test_resume_selection.py` | **158 passed**（3.1–3.3 全部在内；新增 4 个候选表达 prompt 用例） | 实现（D9）：`prompts.py` 增 `MAX_EXPRESSIONS_PER_POINT=5`、`expression_candidates(point)`（默认在前、其余按 created_at 排序、截断 5 条）、`_expr_summary`；`build_point_messages` 每个多表达点渲染"候选表达"块（m1…mN 别名 + ［方向：…］+ （默认）标记 + 摘要），system 提示增 expression 字段说明与"只能填该点候选编号或 null"；旧形状/单表达点不出块 |
| 3.2 | 定向：同 3.1 合跑 | 5 个新校验用例全绿：m 别名合法采用、缺失/空白回退默认不告警、越界/垃圾回退 + `UNKNOWN_EXPRESSION` 告警（限长 ≤200）、单表达点给别名告警回退 | 实现（D9/D10）：`LLMPointPick` 增宽松 `expression: Any = None`；`KeptPoint` 增 `expression_id: Optional[str] = None`；`_picked_expression` 校验（m 前缀数字、范围对齐候选列表） |
| 3.3 | 定向：同 3.1 合跑；`test_route_success_response_has_every_field` 断言集扩展 | 3 个新响应形状用例全绿：所选表达内容（line/direction）+ alternatives（其余表达带方向与默认标记）；未选 → 点级镜像 + alternatives 全量；LLM 失败路径每点退默认 | 实现（D9）：`SelectedPoint` 增 `expression_id`/`direction`/`alternatives`，新增 `SelectedAlternative`（id/line/direction/is_default）；`assemble_response` 内容取所选表达、未选/无效回退默认（点级镜像），alternatives 排除所选表达；修复：未选时 alternatives 需排除默认表达本身 |
| 3.4 | 定向：`./venv/Scripts/python -m pytest -q tests/test_resume_snapshot.py tests/test_resume_export.py` | **135 passed**（4 个新冻结用例 + 既有全绿，`test_freeze_keeps_only_selected_projects_and_points_with_five_fields` 断言集扩展 7 字段） | 实现（D10）：`SelectionItem` 增可缺省 `expressions: Dict[point_id, expression_id]`；`freeze.py` 新增 `_frozen_point`（所选表达内容 + `expression_id` 恒落新快照；未选/未知 id/旧形状点 → 默认表达、`expression_id=None`）；`refresh` 按快照记录的 `expression_id` 同步最新内容；`POINT_FIELDS` 语义由 `_frozen_point` 承接（新键 `expression_id`/`direction`）；旧快照无该键 → 导出渲染冻结原文不变，读取回退由 D6 助手承担 |
| 3.6 | `cd frontend && npx tsc --noEmit && npx eslint . && npm run build`（Task 3.6 一轮） | 三项全过：tsc 0 错、eslint 0 错、`Compiled successfully` | `types` 增 `SelectedAlternative`、`SelectedPoint.expression_id/direction/alternatives`、`SelectionItem.expressions?`；page.tsx 增 `selectedExpressions` state + `handleSelectedExpressionChange`（取消勾选清残留）+ `buildSelection` 透传非默认选择；point-row 表达展开区在勾选状态下渲染"本次简历使用的表达"切换器（默认 + 各备选带方向，只改本次选择不落点库）；jd-match-panel 建议卡渲染所选表达方向 + 表达切换器（本地对象即时切换预览，不动点库不动已有简历） |
| 集成 | | | | |
| 兼容性回归 | | | | |
| 端到端 | 走查脚本 `C:\Users\ThinkPad\AppData\Local\Temp\opencode\e2e_walkthrough_4_1.py`（临时库 fluxcv_test）+ 最终全量回归 | **E2E ALL PASS**：①AI 建点 v1/1 表达 → ②两次确认并存 v3/3 表达且默认不变 → ③二层选表达 m2 采纳（expression_id/line/direction 正确、alternatives=2）、`UNKNOWN_EXPRESSION` 回退默认+告警 → ④冻结所选表达（expression_id/line/direction 落快照）→ ⑤回滚 v2 恢复 2 表达、回滚 v1 恢复默认表达。最终全量回归 **1905 passed, 1 skipped**（724s，0 failed，较基线 1845 净增 60 个新测试） | 走查覆盖 proposal 主链路"resume-import 建议 → 两次确认并存 → 二层选表达+人工确认 → 冻结所选表达 → 导出渲染源一致"；演示数据渲染二层 prompt 通读（见性能与安全行）；真实 LLM Key 未试跑选择质量，不宣称选得准（AC 如实记录） | 无 | 无 |
| 性能与安全 | 演示数据形状渲染二层 prompt 人工通读（`python -X utf8` 脚本输出）：候选表达块每点 ≤5 条、默认在前带（默认）标记、m 别名顺序稳定、［方向：…］渲染正确、DATA_BEGIN/DATA_END 恰各一个（边界无伪造）、system 明确 expression 只能填候选编号或 null | **通过**：prompt 人读无拼接问题；表达式选错面控制在 5 条内 | 无 | 无 |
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
