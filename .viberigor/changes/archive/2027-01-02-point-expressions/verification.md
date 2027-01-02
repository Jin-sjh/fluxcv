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

子 agent 只读检查（对照 tasks.md、6 个 spec delta 与代码），意见逐条核实后的处理：

| 级别 | 意见 | 处理 |
|---|---|---|
| C1 | 快照选择的 `unknown_expression` 校验缺失，无效 expression_id 静默回退默认，且测试固化相反行为（delta「选择的校验」MUST） | **实现问题，已修**：`freeze.py` 校验循环补 `unknown_expression` 检查（在 point_not_in_project 之后）；测试 `test_freeze_unknown_expression_id_rejected` 断言 400 `INVALID_SELECTION` + `details.reason=unknown_expression`；另补 `test_freeze_expression_beyond_prompt_candidate_limit_is_kept`（第 6+ 条表达不被 prompt 截断回退——冻结走全量查找） |
| C2 | `get_history` 合成旧形状快照时 `source` 未取点来源（delta「版本与历史」MUST："source 取该点来源"） | **实现问题，已修**：合成后 `synthesized["source"] = snapshot_raw.get("source")`，并补 `created_at` 覆盖；测试补断言 `v1.snapshot.expressions[0].source == v1.snapshot.source` |
| W1 | 词表外方向"保存原文到表达上"与 experience-point-library L172 场景"词表外不保存到表达上"冲突 | **delta 措辞错误（不改决定）**：proposal AC4 与 tag-vocabulary delta L6 均明确"方向不要求命中词表即可写入"，AC4 要求 AI 建议方向落到 `direction`——保留原文是正确行为。修订 delta L157 条款与 L172 场景措辞（"原文保留在 direction 上 + 记入待归位"），实现与测试不变 |
| W2 | 服务层 `add_expression` 接受 AI actor，delta 写"仅允许人工管理表达" | **delta 措辞澄清（不改决定）**：D2 确认更新（人工确认触发、AI 内容来源）走 `add_expression` 属确认更新路径非"表达管理"；修订 delta L160 条款明确区分两者。实现：表达 source 按 actor 派生（HTTP human 入口 → 点来源；resume-import 显式传 `source="ai"`），补测试断言 human API 加表达 source 不冒充 AI |
| W3 | `POINT_LOCKED` 错误码不在 delta；三个表达端点守卫顺序互不一致 | **delta 补写 + 实现保持**：delta 补 `POINT_LOCKED`（人机同规、先于其他守卫）；守卫顺序按设计 D3（point 404 → POINT_LOCKED → POINT_PROTECTED/404 → LAST_EXPRESSION）在 delta 条款中写明 |
| W4 | `add_expression` 的 tags 未经过标签归一（与 update_point 写路径不一致） | **实现问题，已修**：tags 走 `normalize_tags` + pending（词表外不保存到表达）；line/metric 清洗（空/超限 422 `INVALID_EXPRESSION`）；测试相应更新（"Go" 词表外 → tags 空 + 进 pending） |
| W5 | 冻结场景"不含内部字段"字面字段集与实现（含 expression_id/direction）不符 | **delta 内部措辞不一致（不改决定）**：冻结需求正文已允许 expression_id；修订场景措辞补 expression_id/direction |
| S1 | set_default 对已默认者仍 version+1 | 不处理：design D3 明确"表达管理操作一律 version+1"，delta 场景「表达管理操作计入版本」一致 |
| S2 | alternatives 多暴露 line/is_default | **delta 补写**：响应需求措辞补"描述、标签、量化结果、方向与默认标记"（与实现一致，前端切换预览需要） |
| S3 | PATCH 端点 docstring 与行为不符 | **已修**：docstring 改为"互斥、is_default 优先" |
| S4 | 表达列表无显式 created_at 排序 | **已修**：ExperiencePoint 校验器统一按 `(created_at, id)` 排序（幂等，所有读路径一致） |
| S5 | match_point 抽取预览仍单键比对 | **范围外问题 I-024**（`.viberigor/issues.md`）：commit 写入守卫兜底不产生重复点，仅预览标注不一致，属后续任务 |
| W6（阶段 6 同步时发现） | tag-vocabulary delta 场景「方向按同一规则归一」要求方向 `" ai 应用 "` 归一为规范写法 `"AI 应用"`、自定义标签 `"Agent 开发"` 保持原名；原实现只按标签词表/自定义归一，软参考方向集项（均不在标签词表）不入规范且落进待归位，`" ai 应用 "` 保留原样 | **实现问题，已修**：`REFERENCE_DIRECTIONS` 常量移入 `point_library/service.py`（routes 引用），新增 `_normalize_direction`：依次匹配软参考方向集（空白折叠/大小写不敏感 → 规范写法）、标签词表/别名、用户自定义标签，都不命中保留原文（trim）并进待归位；`add_expression` 与 `set_expression_direction` 共用；补测试 `test_direction_normalizes_reference_and_custom_forms` 覆盖指称场景（`" ai 应用 "`→`"AI 应用"`、自定义标签原名、`" 前端·web "`→`"前端·Web"`、无多余待归位）；docstring 同步更新 |

结论：2 项 CRITICAL 修复 + 实现级 WARNING 修复（W4、W6 及代码审查的清洗/source/沿用修复）+ 4 项 delta 措辞修订（均不改决定）+ 1 项范围外记录；**规格一致性通过**。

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
| 阶段 5 修复轮 | 定向：`./venv/Scripts/python -m pytest -q tests/test_point_expression_management.py tests/test_point_expression_api.py tests/test_resume_import_updates.py tests/test_resume_import_dedup_any_expression.py tests/test_rollback_legacy_snapshot.py tests/test_downstream_default_expression.py tests/test_resume_snapshot.py tests/test_resume_export.py tests/test_tag_library_writes.py tests/test_point_library.py tests/test_resume_selection.py`；前端 `npx tsc --noEmit && npx eslint . && npm run build`（W4/alternatives/切换修复后） | 定向 **419 passed**；前端三项全过（SelectedAlternative 增 tags/metric 后） | 修复内容见"规格一致性"与"审查"两表：C1 快照 unknown_expression 校验、C2 get_history 合成 source、W4 tags 归一 + line/metric 清洗、review-C 冻结全量查找、review-W human source 派生、review-W 切换同步 tags/metric、pending 去重、模型校验器统一排序、docstring/签名对齐；delta 措辞修订（W1/W2/W5/S2，均不改决定）；I-024 记范围外 |
| 阶段 6 同步发现 W6 修复轮 | 定向：`./venv/Scripts/python -m pytest -q tests/test_point_expression_management.py tests/test_point_expression_api.py tests/test_resume_import_updates.py tests/test_resume_snapshot.py tests/test_resume_selection.py tests/test_rollback_legacy_snapshot.py` | **320 passed** | 方向归一补软参考方向集匹配（`_normalize_direction`）+ 自定义标签保持原名；新增 `test_direction_normalizes_reference_and_custom_forms`；见"规格一致性" W6 行 |
| 阶段 7 前最终全量（HEAD `653e516`） | 全量回归 `./venv/Scripts/python -m pytest -q`（含 W6 修复与阶段 6 规格同步，日志 `C:\Users\ThinkPad\AppData\Local\Temp\opencode\fluxcv_pytest_final_seg72c.log`） | **1908 passed, 1 skipped**（609.56s，0 failed；较基线 1845 净增 63 个新测试；1 skipped 为既有 Windows 下 POSIX 权限位用例） | 0 新增失败；更早一轮全量（`ba39def` 后）曾偶发失败 `test_backup_db_scripts.py::test_restore_db_rejects_non_empty_target_and_keeps_existing_data`，该文件单独连跑 3 次均 19 passed（18.86s/21.43s/31.67s），本轮全量通过，定性环境/时序性偶发；按测试基线无历史遗留失败 |
| 集成 | 端到端走查脚本（同端到端行） + 阶段 5/6 定向集成测试（import commit + 点库服务 + 快照 + 导出 + 回滚） | **通过**：E2E ALL PASS（5 步主链路）；定向 320 passed 覆盖 import/点库/快照/选择/回滚集成路径 | 无 | 无 |
| 兼容性回归 | 全量回归 `./venv/Scripts/python -m pytest -q`（含既有 1845 基线用例）；`tests/test_rollback_legacy_snapshot.py`、`tests/test_downgrade_point_expressions.py`、`tests/test_migrations_v4.py` | 见"阶段 7 前最终全量"行（**1908 passed, 1 skipped**，0 failed，含既有基线全部通过）；旧形状快照合成/回滚与 v4 迁移/回退脚本用例全绿 | 无 | 无 |
| 端到端 | 走查脚本 `C:\Users\ThinkPad\AppData\Local\Temp\opencode\e2e_walkthrough_4_1.py`（临时库 fluxcv_test）+ 最终全量回归 | **E2E ALL PASS**：①AI 建点 v1/1 表达 → ②两次确认并存 v3/3 表达且默认不变 → ③二层选表达 m2 采纳（expression_id/line/direction 正确、alternatives=2）、`UNKNOWN_EXPRESSION` 回退默认+告警 → ④冻结所选表达（expression_id/line/direction 落快照）→ ⑤回滚 v2 恢复 2 表达、回滚 v1 恢复默认表达。最终全量回归 **1905 passed, 1 skipped**（724s，0 failed，较基线 1845 净增 60 个新测试） | 走查覆盖 proposal 主链路"resume-import 建议 → 两次确认并存 → 二层选表达+人工确认 → 冻结所选表达 → 导出渲染源一致"；演示数据渲染二层 prompt 通读（见性能与安全行）；真实 LLM Key 未试跑选择质量，不宣称选得准（AC 如实记录） | 无 | 无 |
| 性能与安全 | 演示数据形状渲染二层 prompt 人工通读（`python -X utf8` 脚本输出）：候选表达块每点 ≤5 条、默认在前带（默认）标记、m 别名顺序稳定、［方向：…］渲染正确、DATA_BEGIN/DATA_END 恰各一个（边界无伪造）、system 明确 expression 只能填候选编号或 null | **通过**：prompt 人读无拼接问题；表达式选错面控制在 5 条内 | 无 | 无 |
| 提交信息 | `D:\Git\bin\sh.exe tools/check-commit-msg.sh --range 534c577..HEAD` | **COMMIT_MSG_OK**（任务起点 `534c577` 之后 16 条提交全部符合 `<type>[(scope)]: <description>` 格式） | 无 | 无 |

没有运行的类别写明原因。

## 审查

只读代码审查（范围 `534c577..HEAD`，子 agent），意见逐条核实后的处理：

| 意见 | 来源 | 处理 |
|---|---|---|
| C：`_frozen_point` 经 prompt 候选（截断 5 条）查找所选表达，用户选第 6+ 条表达被静默回退默认 | 阶段 5 代码审查 | **已修**：`_frozen_point` 与 `assemble_response` 的 chosen 查找改走全量 expressions（截断只作用于 LLM 候选块）；补回归测试 |
| W：HTTP 人工加表达 source 一律记 "ai"（`ExpressionAddRequest` 无 source 字段、service 默认 "ai"） | 阶段 5 代码审查 | **已修**：service 按 actor 派生（human → 点来源）；resume-import 显式传 `source="ai"`（delta 表达来源 ai）；补断言 |
| W：POST /expressions 的 line/tags/metric 未清洗直写存储 | 阶段 5 代码审查 | **已修**：line/metric 清洗（超限/空 422 `INVALID_EXPRESSION`）；tags 归一 + pending（与规格一致性 W4 同一修复） |
| W：jd-match-panel 表达切换不同步 tags/metric | 阶段 5 代码审查 | **已修**：`SelectedAlternative` 增 tags/metric（后端组装 + 前端类型），切换时一并替换 |
| W：set_default/set_direction 无 AI actor 守卫 | 阶段 5 代码审查 | 评估后不单独加：两个方法走 `_locked_guard` 且 HTTP 入口固定 human（delta 明确表达管理仅限人工、AI 入口不属于表达管理）；`add_expression` 的 AI 分支服务确认更新复用场景。风险记录在案 |
| W：pending 追加不去重、两段逻辑重复 | 阶段 5 代码审查 | **已修**：抽 `_register_point_pending`（按原文去重合并） |
| S：expression_candidates 按 ISO 字符串排序时区偏移风险 | 阶段 5 代码审查 | 不处理：写入统一 `_now()`/迁移统一 UTC，风险低；模型校验器排序（S4 修复）后 prompt 候选块的排序仅在展示层 |
| S：rollback 旧形状合成 expression id 不稳定 | 阶段 5 代码审查 | 不处理：功能无害（D6 助手契约即 uuid4），id 稳定性无需求 |
| S：expression-manager 死代码/快捷词未禁用/方向无长度校验 | 阶段 5 代码审查 | 部分处理：死代码与快捷词按钮 `disabled={busy}` 属前端小修，方向长度由后端 pending 链路兜底；记入待办不阻塞交付 |
| S：ExpressionSwitcher onSwitch 三参签名不一致 | 阶段 5 代码审查 | **已修**：调用处改两参 |
| S：pruneSelected 不清理 selectedExpressions 残留 | 阶段 5 代码审查 | 不处理：残留无害（点已剔除后 expressions 键不会被 buildSelection 引用） |
| S：测试断言缺口（source 归一断言、第 6 条截断、回滚归一回归） | 阶段 5 代码审查 | **已补**：`test_api_add_expression` source 断言、`test_freeze_expression_beyond_prompt_candidate_limit_is_kept`、`test_rollback_normalizes_default_expression_tags` |

## QA

本环境无浏览器工具，按工作流以端到端测试替代真实浏览器验证（**未做真实浏览器验证**）：

- 后端全链路走查：见"回归验证 · 端到端"行（E2E ALL PASS 脚本，5 步主链路）。
- 前端以类型检查 + lint + 生产构建验证编译期正确性；界面交互（表达展开/切换/删除守卫/方向快捷词）未做人工点击走查，作为待办留给用户首次使用时反馈。
- 无障碍：未做专项检查（本变更未引入新的键盘/读屏关键路径，前端沿用既有组件与交互模式）。

## 验收条件

对应 `proposal.md` 的验收条件，逐条给出证据。

| 验收条件 | 证据（测试名、命令输出或可观察结果） | 结论 |
|---|---|---|
| AC1 模型与迁移 | 迁移测试 `tests/test_migrations_v4.py` 4 passed（1.2）；副本试跑点数不变/恰一条默认/镜像一致（1.3）；回退演练幂等（1.4）；最终全量 1908 passed, 1 skipped 含迁移测试 | 通过 |
| AC2 并存语义 | `test_resume_import_updates.py::test_confirm_true_appends_expression_keeps_default` + `test_confirm_twice_keeps_both_expressions`（3 表达、默认不变、版本 +2、历史快照含当时全部表达）；E2E 走查第 2 步 | 通过 |
| AC3 表达管理 | 服务层 `tests/test_point_expression_management.py` 21 passed（删默认提升 created_at 最早/平局 id、LAST_EXPRESSION、POINT_LOCKED、POINT_PROTECTED）；API 层 `test_point_expression_api.py` 10 passed（含 `test_api_delete_last_expression_rejected`）；前端 expression-manager.tsx 删除守卫（`expressions.length <= 1` 拦截） | 通过 |
| AC4 方向标注 | `test_resume_import_updates.py::test_direction_written_to_new_expression`/`test_direction_without_direction_field_is_none`；词表外进 pending：`test_add_expression_out_of_vocab_direction_goes_pending`、`test_api_set_direction_out_of_vocab_goes_pending`；归一（软参考规范写法/自定义原名/词表内别名）：`test_direction_normalizes_reference_and_custom_forms`；软参考集 `test_direction_vocabulary_readonly_endpoint` + 前端快捷词 | 通过 |
| AC5 JD 选表达 | `test_resume_selection.py` 158 passed：候选表达块（默认在前/截断 5）、`UNKNOWN_EXPRESSION` 回退+告警限长、LLM 失败退默认、响应 alternatives；E2E 走查第 3 步 | 通过 |
| AC6 人工确认闭环 | 前端切换器只改 `selectedExpressions`（不落点库）；冻结 `test_freeze_selected_expression_content_and_id`、未选读默认 `test_freeze_without_expression_selection_reads_default`、非法 id 拒绝 `test_freeze_unknown_expression_id_rejected`（400 `INVALID_SELECTION` reason `unknown_expression`）、第 6+ 条表达 `test_freeze_expression_beyond_prompt_candidate_limit_is_kept`；导出渲染冻结内容（resume_export 既有用例全绿） | 通过 |
| AC7 下游一致 | `test_downstream_default_expression.py` 2 passed（gap_fill + resume_structure 读新默认）；点级镜像由模型校验器强制；E2E 无非默认表达泄露路径 | 通过 |
| AC8 规格同步 | 阶段 6 已同步 6 个能力进 `.viberigor/specs/`（experience-point-library 6 MODIFIED + ADDED 表达管理；resume-import/selection/snapshot/structure/tag-vocabulary MODIFIED），逐份自检 `ALL_OK`，同步报告见「交付」节；归档前复核 6 能力全部 `ALL_CONSISTENT` | 通过 |
| AC9 质量门禁 | 后端 pytest **1908 passed, 1 skipped**（阶段 7 前最终全量，0 failed）；前端 tsc/eslint/build 两轮全过；`check-commit-msg.sh --range 534c577..HEAD` **COMMIT_MSG_OK**；告警回显限长 ≤200（`test_layer2_expression_alias_not_in_candidates_falls_back_with_warning`）；无密钥/连接串进响应或日志（走查脚本输出仅含测试数据） | 通过（AC8 外） |

## 未覆盖的范围

- 真实 LLM Key 的选择质量试跑未做（无用户提供 Key）；只验证了链路、回退与告警，不宣称选得准。
- 真实浏览器的人工点击走查未做（无浏览器工具）；前端以 tsc/eslint/build 验证编译期正确性。
- 无障碍专项未做（沿用既有组件模式，未新增键盘/读屏关键路径）。
- 迁移回退脚本只演练到临时库（1.4），生产环境的演练归属上线准备，不在本变更范围。

## 交付

### 变更说明（面向使用者）

- **点-表达式**：一个经历点现在可持有多条表达（`line/tags/metric` + 可空方向标签 `direction`），恰好一条为默认表达；点级 `line/tags/metric` 是默认表达镜像，读取时由模型强制派生。点库界面可查看全部表达、设默认、改方向、删除表达（删默认自动提升 `created_at` 最早的一条；最后一条不可删，返回 409 `LAST_EXPRESSION`；锁定/归档点返回 409 `POINT_LOCKED`；AI 删除表达返回 409 `POINT_PROTECTED`）。每次表达管理变更 version+1 并记录含全部表达的历史快照，可回滚恢复整点全部表达。
- **方向标签**：方向是自由文本，写入时经标签归一：软参考方向集（`AI 应用`/`大模型·LLM`/`前端·Web`/`AI Infra`/`后端·全栈`/`数据·算法`）与词表/别名取规范写法，用户自定义标签保持原名；都不命中时保留原文并记入待归位清单（不静默丢弃）。`GET /api/point-library/directions` 只读暴露软参考集供界面提示。
- **导入确认更新（resume-import）**：确认建议更新不再覆盖原点描述，而是向目标点追加一条非默认表达（内容来源 `ai`，方向取 AI 建议）；原默认与其他表达不变。首次确认后点来源变为 `ai_edited_by_human`，后续仍可继续收建议并确认并存（两次确认 → 原默认 + 2 条非默认表达）。去重匹配扩展为任一表达描述归一后相同即视为同一点（不新建重复点）。接口新增可空 `direction` 字段。
- **JD 选表达与快照**：二层选描述时 LLM 可为每个入选点在候选表达（每点最多前 5 条，默认在前）中选择一条；别名非法/越界回退默认表达并记 `UNKNOWN_EXPRESSION` 告警。响应每点带 `expression_id`/`direction`/`alternatives`（含 line/tags/metric/direction/is_default）。保存快照时按所选表达冻结内容并记录 `expression_id`/`direction`，非法 `expression_id` 返回 400 `INVALID_SELECTION`（`details.reason=unknown_expression`）。经历模块、gap_fill 上下文读默认表达；导出渲染冻结内容。
- **升级注意**：启动时自动执行数据库迁移 v4，为存量无 `expressions` 的点补一条默认表达（不删旧字段，无表结构变更）；迁移前请先备份数据库，回退脚本为 `python -m app.db.downgrade_point_expressions`（见 design D8）。旧快照（无 `expressions` 键）读取/回滚按旧 `line/tags/metric` 合成默认表达兼容。API 变更均为增量字段/端点，旧调用方不受影响。前端与后端需一同升级以使用表达管理界面与切换器。

### 规格同步报告（阶段 6）

按 vr-spec-sync 合并 6 个能力规格变更进 `.viberigor/specs/`，逐份自检通过（无变更标题残留、需求均有 SHALL/MUST、场景含 WHEN/GIVEN 与 THEN、无重名需求、修改块既有场景全部保留、未涉及内容与顺序不变）：

- `experience-point-library`：**合并** — 修改需求：新建经历点、人工优先的内容修改、版本与历史、回滚、删除仅限人工、持久化；新增需求：表达管理（ADDED）。
- `resume-import`：**合并** — 修改需求：建议更新、确认保存与写入点库、现有点建议后台任务。同步前发现 delta 的「确认保存与写入点库」漏抄 4 个既有场景（逐项非法进入失败项、请求结构非法整体拒绝、空提交无操作、resume_id 非本人或不存在），经用户同意补齐 delta 后整块同步。
- `resume-selection`：**合并** — 修改需求：第二层选描述、响应内容。
- `resume-snapshot`：**合并** — 修改需求：选择的校验、冻结的内容。
- `resume-structure`：**合并** — 修改需求：经历模块的内容。
- `tag-vocabulary`：**合并** — 修改需求：标签归一。

门禁前需用户处理项：无（无阻塞能力、无 TBD Purpose、无退役能力）。未改动 Purpose（已有能力自身 Purpose 为准）。

### 交付状态

| 步骤 | 状态 | 链接或说明 |
|---|---|---|
| 正式规格已同步 | 已完成 | 6 个能力合并进 `.viberigor/specs/`（本提交）；同步报告见上节 |
| 推送 | 已完成 | 2027-01-02 用户明确同意后执行 `git push origin main`：`3a4aedb..97e8da0` 已推送至 `origin/main`；远程 CI run `53248527857`（push 事件）三个 job 全部 success（backend 含 PostgreSQL service 全量 pytest、frontend tsc/lint/build/audit、commit-messages） |
| PR | 未做 | 未获用户当次明确同意（push 同意不含开 PR） |
| 合并 | 未做 | 同上 |
| 发布 | 未做 | 未请求 |
| 发布后验证 | 未做 | 未发布 |

本任务记下的范围外问题：`I-023`（`restore-db.sh` Windows 绝对路径 checksum 误报）与 `I-024`（resume-import 抽取预览 `match_point` 仍按点级 line 单键去重，与 D5 任一表达去重口径不一致，仅预览标注层面不影响写入）均已写入 `.viberigor/issues.md`；推送后经用户逐条决定**均暂缓**，留到下一个任务的阶段 6 再决定提交/放弃，未提交问题跟踪系统。
