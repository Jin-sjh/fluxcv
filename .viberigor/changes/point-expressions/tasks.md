# Tasks

## 1. CP1 数据迁移（D6/D7/D8）

- [x] 1.1 低层助手 `synthesize_default_expression`
  - Files: `backend/app/db/point_expressions.py`（新建）；`backend/tests/test_point_expressions_helper.py`（新建）
  - Steps: 写会失败的测试（旧形状点 dict → 合成一条 `is_default=True` 的默认表达，`id` 为 uuid4，`line/tags/metric` 取自旧字段，`expressions` 缺失才合成、已有则原样返回）→ 按 D1 形状实现 → 运行检查
  - Verify: `cd backend && ./venv/Scripts/python -m pytest -q tests/test_point_expressions_helper.py`
- [x] 1.2 版本 4 迁移 + `MIGRATIONS` 四元组解包
  - Files: `backend/app/db/migrations.py`；`backend/tests/test_migrations_v4.py`（新建）
  - Steps: 写会失败的测试（v4 幂等——执行两次结果一致、每点恰一条默认、旧字段镜像一致、`python -m app.db.migrate` 契约输出不变）→ `MIGRATIONS` 条目扩为 `(version, name, sql_statements, python_fn)`（`python_fn` 可空），循环解包同步扩展，旧 3 元组条目补 `None` → v4 的 `python_fn(connection)` 用 1.1 助手逐用户行、逐点补 `expressions`，旧键不删不改
  - Verify: `./venv/Scripts/python -m pytest -q tests/test_migrations_v4.py`；`./venv/Scripts/python -m app.db.migrate` 输出与既有契约一致
  - Depends on: 1.1
- [x] 1.3 CP1 演示副本试跑并向用户展示结果
  - Files: 无（在 `backend/data` 演示数据副本上操作）
  - Steps: 副本上执行版本 4 → 人工核对：点数不变、每点恰一条默认、旧字段镜像一致 → 向用户展示试跑结果，等 CP1 确认后再继续
  - Verify: 试跑核对清单三项全部通过且用户确认（记入 verification.md）
  - Depends on: 1.2
- [x] 1.4 回退脚本 `downgrade_point_expressions`（D8）+ 演练
  - Files: `backend/app/db/downgrade_point_expressions.py`（新建）；`backend/tests/test_downgrade_point_expressions.py`（新建）
  - Steps: 写会失败的测试（折叠默认表达回旧字段、非默认表达入 `dropped_expressions`、幂等——重复执行不二次折叠）→ 实现 → 在临时库按 postgres-storage 演练方法跑"备份（含 `.sha256`）→ 折叠 → 恢复到空库 → 逐行比对"，负例（重复执行）也跑
  - Verify: `./venv/Scripts/python -m pytest -q tests/test_downgrade_point_expressions.py`；演练结果记入 verification.md
  - Depends on: 1.2

## 2. CP2 并存语义与表达管理（D1/D2/D3/D4/D5）

- [x] 2.1 点模型：`PointExpression` + `ExperiencePoint.expressions` + 默认镜像校验
  - Files: `backend/app/models/point.py`；`backend/tests/test_point_model_expressions.py`（新建）
  - Steps: 写会失败的测试（恰一条默认不变量、点级 `line/tags/metric` 由默认表达派生、`PointCreate` 语义=建唯一默认表达、`PointUpdate` 语义=改默认表达）→ 按 D1 实现 `PointExpression` 与 `model_validator`
  - Verify: `./venv/Scripts/python -m pytest -q tests/test_point_model_expressions.py`
- [x] 2.2 点库服务：`add_expression` + 设默认/改方向/删除（D2/D3/D4）
  - Files: `backend/app/modules/point_library/service.py`；`backend/tests/test_point_expression_management.py`（新建）
  - Steps: 写会失败的测试（`add_expression`：非默认、`source="ai"`、方向经归一、version+1、历史快照含全部表达；`set_default`/`set_direction`：version+1+历史；删除：`LAST_EXPRESSION` 守卫、删默认按 `created_at` 最早提升、平局 id 字典序）→ 实现
  - Verify: `./venv/Scripts/python -m pytest -q tests/test_point_expression_management.py`
  - Depends on: 2.1
- [x] 2.3 表达管理端点 + 软参考方向集只读端点（D3/D4）
  - Files: `backend/app/routes/point_library.py`；`backend/tests/test_point_expression_api.py`（新建）
  - Steps: 写会失败的测试（`PATCH/DELETE /points/{id}/expressions/{expr_id}`、最后一条表达拒绝（`LAST_EXPRESSION`）、方向归一：词表内规范化/词表外走待归位-自定义不静默丢、软参考集只读端点返回固定六项且不参与校验、GET 点详情含 `expressions` 且旧字段仍在）→ 实现
  - Verify: `./venv/Scripts/python -m pytest -q tests/test_point_expression_api.py`
  - Depends on: 2.2
- [x] 2.4 resume-import 确认分支：并存写入 + 守卫放宽（D2）
  - Files: `backend/app/modules/resume_import/service.py`；`backend/app/modules/resume_import/matching.py`；`backend/tests/test_resume_import_suggestion_update.py`（或既有对应测试文件扩展）
  - Steps: 写会失败的测试（建议项含可空 `direction`、确认新增非默认表达且默认与其他表达不变、点 source 由 `ai` 变 `ai_edited_by_human` 后第二次建议与确认仍成功、`is_suggestable_point` 对 `ai_edited_by_human` 放行、冲突/ineligible 原语义保留）→ 确认分支改调 `add_expression`，守卫放宽 `source ∈ {ai, ai_edited_by_human}`
  - Verify: `./venv/Scripts/python -m pytest -q tests`（resume-import 相关用例全绿，无既有用例失败）
  - Depends on: 2.2
- [x] 2.5 去重匹配扩展到任意表达（D5）
  - Files: `backend/app/modules/point_library/service.py`（去重键处）；`backend/tests/test_resume_import_dedup_any_expression.py`（新建或扩展）
  - Steps: 写会失败的测试（新描述命中默认表达 `line_key`→同一现有点、命中非默认表达→同一现有点、都不命中→新建路径）→ 匹配键从 `(project_id, line_key(点.line))` 扩为与点任一表达 `line` 的 `line_key` 相等
  - Verify: `./venv/Scripts/python -m pytest -q tests/test_resume_import_dedup_any_expression.py`
  - Depends on: 2.2
- [x] 2.6 `rollback`/`get_history` 兼容旧形状快照（D7）
  - Files: `backend/app/modules/point_library/service.py`；`backend/tests/test_rollback_legacy_snapshot.py`（新建）
  - Steps: 写会失败的测试（回滚到只含 `line/tags/metric` 的旧快照：经 `synthesize_default_expression` 合成后内容一致、恰一条默认；`get_history` 对旧形状快照可读）→ 按 `"expressions" in 原始 dict` 判定分流
  - Verify: `./venv/Scripts/python -m pytest -q tests/test_rollback_legacy_snapshot.py`
  - Depends on: 2.1, 1.1
- [ ] 2.7 前端：点库表达管理 + 建议项方向展示
  - Files: `frontend/src/app/workspace/` 点库界面相关组件；resume-import 面板（建议项方向展示与可后补）
  - Steps: 界面列出该点全部表达（默认标记、方向、来源）→ 设默认/改方向/删除操作接 2.3 端点，最后一条删除被界面拒绝 → 建议更新项展示可空方向并可后补 → 跑前端检查
  - Verify: `cd frontend && npx tsc --noEmit && npx eslint . && npm run build`；按 2.3 场景手动走查一遍并记录
  - Depends on: 2.3, 2.4

## 3. CP3 二层选表达闭环（D9/D10）

- [ ] 3.1 二层 prompt 候选表达列表（D9）
  - Files: `backend/app/modules/resume_selection/prompts.py`；`backend/tests/`（resume-selection prompt 相关测试扩展）
  - Steps: 写会失败的测试（每入选点列出候选表达：默认在前、按 `created_at` 排序、每点 ≤5 条超出截断不报错；每条含稳定别名 + 方向 + `line/tags/metric` 摘要；渲染后 prompt 人读一遍记录）→ 实现
  - Verify: `./venv/Scripts/python -m pytest -q tests`（resume-selection 用例全绿）
  - Depends on: 2.1
- [ ] 3.2 校验兜底 + `KeptPoint.expression_id`（D9/D10）
  - Files: `backend/app/modules/resume_selection/validation.py`、`llm.py`（输出模型）；`backend/tests/`（resume-selection 校验测试扩展）
  - Steps: 写会失败的测试（表达别名合法→采用该表达；别名缺失→回退默认；别名不属于该点→回退默认 + `UNKNOWN_EXPRESSION` 告警且告警文本限长；既有 `UNKNOWN_POINT`/`POINT_NOT_IN_PROJECT`/`DUPLICATE_POINT` 用例不回归）→ LLM 输出模型每点增宽松 `expression`（`Any`），`validate_points` 扩展、`KeptPoint` 增 `expression_id`
  - Verify: `./venv/Scripts/python -m pytest -q tests`（resume-selection 用例全绿）
  - Depends on: 3.1
- [ ] 3.3 响应形状：所选表达 + `alternatives`（D9）
  - Files: `backend/app/modules/resume_selection/service.py`；`backend/tests/`（resume-selection 响应测试扩展）
  - Steps: 写会失败的测试（每入选点返回所选表达 `id/line/tags/metric/direction` + `alternatives`（该点其余表达带方向）；未选表达时读默认；LLM 整体失败沿用既有降级路径、每点表达退默认）→ 响应组装从所选表达取内容（替代 `k.ref.point` 直读）
  - Verify: `./venv/Scripts/python -m pytest -q tests`（resume-selection 用例全绿）
  - Depends on: 3.2
- [ ] 3.4 快照冻结所选表达 + 旧选择读默认（D10）
  - Files: `backend/app/modules/resume_snapshot/freeze.py`；`backend/tests/`（resume_snapshot 测试扩展）
  - Steps: 写会失败的测试（新选择快照含所选表达内容 + `expression_id`；旧选择/旧简历无 `expression_id` → 经 `synthesize_default_expression` 读默认表达、内容可读；导出与快照一致）→ `POINT_FIELDS` 扩 `expression_id`，内容取自所选表达
  - Verify: `./venv/Scripts/python -m pytest -q tests`（resume_snapshot/resume_export 用例全绿）
  - Depends on: 3.3
- [ ] 3.5 gap_fill 草稿 / resume-structure 经历模块读默认表达（D10/AC7）
  - Files: `backend/app/modules/gap_fill/`、`backend/app/modules/resume_structure/service.py`；`backend/tests/`（对应测试扩展）
  - Steps: 写会失败的测试（两处读取均取默认表达 `line/tags/metric`；点级旧字段仍可用、不回归）→ 读取路径显式走默认表达（经点级镜像即可，确认无路径直接读点级字段以外来源）
  - Verify: `./venv/Scripts/python -m pytest -q tests`（gap_fill/resume_structure 用例全绿）
  - Depends on: 2.1
- [ ] 3.6 前端：JD 选点界面表达切换器 + 确认闭环（D10）
  - Files: `frontend/src/app/` resume 选择面板相关组件
  - Steps: 每点表达切换器（当前选中 + 其余带方向标签）→ 切换只改本次选择（`expression_id`）、预览即时反映、不落点库不动已有简历 → 确认后才进简历（未确认的 LLM 选择不落简历）→ 跑前端检查
  - Verify: `cd frontend && npx tsc --noEmit && npx eslint . && npm run build`；按 D10 场景手动走查一遍并记录
  - Depends on: 3.3, 3.4

## 4. 端到端检查

- [ ] 4.1 全链路走查 + CP3 闭环验证
  - Files: 无（走查与记录）
  - Steps: 走通"resume-import 建议 → 两次确认更新并存 → JD 选点（二层选表达 + 人工确认）→ 保存简历（冻结所选表达）→ 导出一致"；在演示数据副本上渲染二层 prompt 人工通读；假 LLM 走通 `UNKNOWN_EXPRESSION` 回退与告警限长；用户提供真实 Key 则试跑选择质量并如实记录，未试跑不宣称选得准
  - Verify: 走查结果与 CP3 结论记入 verification.md，用户确认 CP3
  - Depends on: 3.6, 3.5
