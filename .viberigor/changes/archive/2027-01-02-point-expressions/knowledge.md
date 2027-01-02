---
modules: [backend/app/models, backend/app/modules/point_library, backend/app/modules/resume_import, backend/app/modules/resume_selection, backend/app/modules/resume_snapshot, backend/app/modules/resume_structure, backend/app/modules/tag_vocabulary, backend/app/db, backend/app/routes, frontend/workspace, workflow/spec-sync]
tags: [点-表达式, expressions, 默认表达, add_expression, 方向标签, 软参考方向集, tag-vocabulary, 待归位, 快照兼容, synthesize_default_expression, 迁移 v4, 回滚, 二层选表达, UNKNOWN_EXPRESSION, expression_id, 人工确认, JSONB 排序, 规格同步, delta 漏抄场景]
problem_type: 其他
---

# 经验记录：point-expressions

## 现象

- 经历点原只有一条 `line/tags/metric`。要扩展为一点多条按方向标签标注的表达，且确认 AI 建议更新从"覆盖"改为"追加并存"，默认表达不变、下游读取默认表达。
- 点库是单行 JSONB，对象/列表键序不保留；历史 `PointVersion` 快照和已冻结简历快照没有 `expressions` 键，新代码读取/回滚/导出必须兼容旧形状。
- 方向标注重用 tag-vocabulary 归一，但六个软参考方向（`AI 应用`/`大模型·LLM`/`前端·Web`/`AI Infra`/`后端·全栈`/`数据·算法`）都不在标签词表里：只按词表/自定义归一，会把 `" ai 应用 "` 保留原样并塞进待归位，违反 delta 场景「方向按同一规则归一」。
- 阶段 6 同步时发现 `resume-import` delta 的「确认保存与写入点库」整块只抄了 7 个场景，漏掉正式规格里 4 个既有场景（逐项非法进入失败项、请求结构非法整体拒绝、空提交无操作、resume_id 非本人或不存在）。
- 二层选表达时 LLM 候选每点最多 5 条（控制 token），若冻结/组装响应用同一截断列表查找所选表达，用户选了第 6+ 条会被静默回退默认。

## 根因

- 顺序依赖 JSONB 字段不可靠：表达列表的展示序与"删默认提升谁"必须落到可排序字段（`created_at`，服务层单调 `_now()`，平局比 `id`），并在模型层统一排序，所有读路径一致。
- 旧快照形状判定必须以**原始 dict** 为准（`"expressions" in raw`），不能让 pydantic 默认值掩盖"这是旧快照"；合成默认表达的逻辑必须单一事实源（低层 `app/db/point_expressions.py`，避免 `app.db` 反向 import `app.modules` 成环）。
- 方向归一与标签归一不是一个集合：方向先按软参考方向集（大小写/空白折叠后匹配，取规范写法且不进待归位），再按标签词表/别名、自定义标签（保持原名），都不命中保留 trim 原文并进待归位。常量 `REFERENCE_DIRECTIONS` 放 service 供 routes 引用，避免两处副本。
- 人工 API 加表达默认记 `source="ai"` 会把人工内容冒充 AI：source 按 actor 派生，只有 resume-import 确认路径显式传 `source="ai"`。
- 阶段 3 写 MODIFIED 块时只关注改动条款，容易漏抄未改动的既有场景；阶段 6 整块替换会静默删除场景，必须逐场景比对并在缺场景时停下问用户（delta 改动需用户许可）。
- 全量回归偶发失败 `test_backup_db_scripts.py::test_restore_db_rejects_non_empty_target_and_keeps_existing_data` 单文件连跑 3 次均通过（环境/时序性），不作为新增失败，但要在验证记录中留明证据。

## 失败的尝试

- 只按标签词表 + custom_tags 归一方向（阶段 5 实现）：软参考方向集项全部落入"词表外"分支，保留带空格的原文并进待归位；阶段 6 规格自检发现后改用 `REFERENCE_DIRECTIONS` 优先匹配。
- 用 prompt 候选列表（前 5 条）做冻结/响应组装查找：截断影响了非 LLM 路径（用户手动选第 6+ 条），改为全量 `expressions` 查找，截断只作用于 prompt 渲染。
- 快照保存遇未知 `expression_id` 静默回退默认且测试固化了该行为：与 delta「选择的校验」MUST 冲突；改为 400 `INVALID_SELECTION` + `details.reason=unknown_expression`（LLM 选别名无效仍回退默认 + `UNKNOWN_EXPRESSION` 告警，两者语义不同）。
- 直接整块替换 delta 同步正式规格而不做场景超集检查：会删掉 `resume-import` 4 个既有场景；停下问用户，获许可补回 delta 后再同步。
- 回滚时按 `_CONTENT_FIELDS` 只重建默认表达内容（旧逻辑）：丢非默认表达；改为原始快照含 `expressions` 时直接采用全部表达，旧快照合成一条默认表达，且默认表达 `tags` 仍按历史契约归一（回归 `test_rollback_normalizes_historic_tags` 抓到）。

## 有效的方案

- **模型（D1）**：`PointExpression {id,line,tags,metric,direction,is_default,source,created_at}`；`ExperiencePoint.expressions` 为事实源，点级 `line/tags/metric` 由 `model_validator` 从唯一默认表达派生，校验器按 `(created_at, id)` 排序。
- **迁移 v4（D6）**：`MIGRATIONS` 扩展 4 元组 `(version,name,sql,python)`，v4 Python 步骤逐点补默认表达（已有非空 `expressions` 跳过，幂等），`created_at` 用点 `created_at`、`source` 用点 `source`；先在演示数据副本试跑再确认（CP1）；回退脚本 `python -m app.db.downgrade_point_expressions` 折叠默认表达回旧字段、非默认入 `dropped_expressions`。
- **快照/历史/旧选择（D7/D10）**：统一 `synthesize_default_expression`；`get_history` 与回滚对无 `expressions` 键的原始快照合成默认表达并回填 `source`/`created_at`；旧选择无 `expression_id` 读默认表达。
- **表达管理（D3）**：`PATCH/DELETE /points/{id}/expressions/{expr_id}`；守卫顺序 point 404 → `POINT_LOCKED` →（删除）AI 入口 `POINT_PROTECTED` 先于 `LAST_EXPRESSION`；删默认自动提升 `created_at` 最早（平局 id 最小）的一条；每次操作 `version+1` 并写含全部表达的历史快照。
- **方向归一（D4 + W6）**：`_normalize_direction(direction, data)` 依次匹配 `REFERENCE_DIRECTIONS`（规范写法、不进待归位）、`canonicalize` 标签词表/别名、`custom_tags`（保持原名），都不命中保留 trim 原文并 `_register_point_pending`（按原文去重）；`add_expression` 与 `set_expression_direction` 共用；`GET /api/point-library/directions` 只读暴露参考集。
- **确认更新（D2/D5）**：守卫放宽为 `source ∈ {ai, ai_edited_by_human}`（含 `matching.is_suggestable_point`），确认走 `add_expression`（非默认、显式 `source="ai"`）；去重扩展为与任一表达 `line_key` 相同即同一点。
- **二层选表达（D9/D10）**：prompt 候选每点 ≤5 条默认在前；输出宽松 `expression` 字段 + `_picked_expression` 校验，非法回退默认并记限长 ≤200 的 `UNKNOWN_EXPRESSION`；响应带 `expression_id/direction/alternatives`（含 tags/metric/is_default）；前端切换只改本次选择，冻结所选表达（`expression_id`/`direction` 入快照）。
- **规格同步**：脚本逐能力解析需求块，先校验每个修改块是正式规格既有场景的超集（缺场景即失败停下），再从后往前整块替换 + 末尾追加新增块，最后自检（无 delta 标题、唯一 `## Requirements`、每需求含 SHALL/MUST 与 WHEN/THEN 场景、无重名需求、delta 块已逐字同步）。

## 验证证据

- 定向：`test_point_expression_management.py`（含 `test_direction_normalizes_reference_and_custom_forms`）、`test_point_expression_api.py`、`test_resume_import_updates.py`、`test_resume_snapshot.py`、`test_resume_selection.py`、`test_rollback_legacy_snapshot.py` 等合跑 **320 passed**；阶段 5 修复轮 11 文件 **419 passed**；迁移测试 `tests/test_migrations_v4.py` 4 passed、回退演练 `tests/test_downgrade_point_expressions.py` 全绿。
- 前端：`npx tsc --noEmit`、`npx eslint .`、`npm run build` 全过。
- E2E 走查脚本 5 步主链路 ALL PASS（AI 建点 → 两次确认并存 → 选表达 m2 + `UNKNOWN_EXPRESSION` 回退 → 冻结所选表达 → 回滚恢复 2 表达/默认表达）。
- 规格同步自检：6 份正式规格 `ALL_OK`（含 resume-import 补回 4 个既有场景后进行）。
- 提交信息：`tools/check-commit-msg.sh --range 534c577..HEAD` 退出 0。

## 预防

- 任何"多条子项"的列表顺序都落可排序字段并在模型层统一排序，测试避免依赖 JSONB 键序或同微秒时间并列。
- `app.db` 层助手只依赖 stdlib，需要与业务共享纯函数时放 `app/db/*.py`，不要反向 import `app.modules`。
- 区分"值集归一/软参考"与"受控词表"：参考集项写入应取规范写法且不落待归位；自定义标签保持原名；词表外保留原文并进待归位。
- LLM 候选窗口（截断/限条）只用于送 prompt，不得用于用户可选数据的校验或查找。
- 新增"表达/子资源"类删除接口时，先核对守卫顺序表并把每个错误码写进规格；AI 入口的写保护码先于业务约束码。
- 阶段 3 写 `MODIFIED` 规格块必须包含该需求的全部既有场景（只增不删）；阶段 6 同步前做超集检查，缺场景停下问用户并获许可后再改 delta。
- 旧形状兼容统一走单一合成助手与原始 dict 形状判定；旧快照读取/回滚、旧选择读取三类路径要分别有专门用例。
- 全量偶发失败先单独复跑留证，再判定是否环境性；验证记录写清全量最终结果与复验命令。
