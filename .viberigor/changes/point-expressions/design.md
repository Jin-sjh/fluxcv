# Design

## Context

本变更把经历点从"一条描述"扩展为"多条表达（expressions）"，并让确认更新从覆盖改为并存。关键事实与既有约定：

- **存储**：点库是 `point_libraries(user_id, data jsonb)` 单行 JSONB（archive `2026-12-28-postgres-storage`）。JSONB 不保留对象/列表键序；该项目已确立的做法是**顺序落到可排序字段、读取时显式排序**，服务层 `_now()` 保证同进程严格递增（避免同微秒并列）。表达列表的展示序与"删除默认时提升谁"都用 `created_at`（服务层单调时钟）排序，平局按 id 比较。
- **迁移机制**（archive `2026-12-28-postgres-storage`）：`backend/app/db/migrations.py` 的 `MIGRATIONS` 在 `pg_advisory_xact_lock(1719165814)` 单事务内逐条执行，版本记入 `schema_migrations`；"不修改已发布迁移，后续能力追加新版本"。当前最大版本 3，本变更追加版本 4。已发布迁移条目形如 `(version, name, sql_statements[])`，纯 SQL。
- **迁移前先在数据副本上试跑**（archive `2026-12-13-experience-point-library` 预防项）：改动现有数据结构的迁移，先在演示数据副本上试跑、看过结果再定规则，不凭字段定义推断。
- **LLM 输出契约**（archive `2026-12-14-two-layer-selection` 预防项）：响应模型对 LLM 输出宽松声明（`Any`）、由校验函数逐项判断；渲染出来的提示词要人读一遍；回显外部输入（LLM、用户）的告警文本要限长；真实 LLM 的选择质量必须用用户自己的 Key 试跑后才宣称，之前只验证链路。
- **既有代码位点**（阶段 2 事实核对）：
  - `backend/app/models/point.py`：`ExperiencePoint`（`line/tags/metric` 点级字段）、`PointVersion`、`PointCreate`、`PointUpdate`。
  - `backend/app/modules/point_library/service.py`：`_CONTENT_FIELDS=("project_id","line","tags","metric")`（L39）、`line_key` 去重键（L42）、去重键 `(project_id, line_key(line))`（L285/315）、`update_point`（L370）、`rollback`（L463，按 `_CONTENT_FIELDS` 从快照重建）、`resolve_pending_tag`（L545，点级补标签 + version+1）。
  - `backend/app/modules/resume_import/service.py`：确认更新分支 L366–401，复检 `pt.source=="ai"`、状态 ∈ {draft, suggested, confirmed}、`pt.version == expected_version` 后调 `update_point(actor="human", line/tags/metric)`。
  - `backend/app/modules/resume_selection/{prompts,validation}.py`：`build_point_messages`（L119，二层 prompt，逐点别名 + `line/tags/metric`）、`validate_points`（L124，`MALFORMED_ITEM`/`UNKNOWN_PROJECT`/`DUPLICATE_PROJECT`/`UNKNOWN_POINT`/`POINT_NOT_IN_PROJECT`/`DUPLICATE_POINT`）、`KeptPoint`（L104）。
  - `backend/app/modules/resume_snapshot/freeze.py`：`POINT_FIELDS = ("id","line","tags","metric","version")`（L18）——快照冻结的内容形状。
  - `backend/app/routes/point_library.py`：GET/POST/PATCH 直接 `response_model=ExperiencePoint`——接口形状约束。

## Goals / Non-Goals

**Goals:**

- 一个经历点可携带多条表达，每条表达独立持有 `line/tags/metric` 与方向标签，恰有一条默认。
- 确认更新新增表达而不是覆盖；旧表达不丢、可管理（设默认、改方向、删）。
- JD 二层选描述升级为"每点选一条最匹配 JD 方向的表达"，LLM 结果必须经界面人工确认才进简历。
- 下游读取（结构、快照、导出、补点草稿、点库展示）语义不变：读默认表达（或用户确认所选表达）。
- 数据迁移幂等、可试跑、有回退脚本；接口对旧字段保持兼容。

**Non-Goals:**

- 不建受控方向词表；方向是自由文本标签，仅复用既有标签归一机制与软性参考集。
- 不做"新描述覆盖旧描述"的替换分支；删除旧表达只能走点库表达管理。
- 不做场景级（实习/校招/社招）的方向选择；方向与场景正交。
- 不改版本/回滚机制本身：回滚仍是整点内容（含全部表达）回退。
- 不新增对外公开接口；只扩展内部接口字段与点库内的表达管理端点。

## Impact Analysis

- **Direct changes**:
  - `backend/app/models/point.py`：新增 `PointExpression` 模型；`ExperiencePoint` 增 `expressions` 并保留 `line/tags/metric` 镜像字段；`PointCreate/PointUpdate` 语义落到默认表达。
  - `backend/app/modules/point_library/service.py`：`_CONTENT_FIELDS` 扩 `expressions`；`update_point` 改"改默认表达"；新增表达管理操作（设默认/改方向/删）；去重匹配扩展到任意表达；`rollback` 读快照兼容旧形状。
  - `backend/app/routes/point_library.py`：新增表达管理端点；现有端点响应保持旧字段。
  - `backend/app/modules/resume_import/{service,matching,suggestion_tasks}.py`：建议项增 `direction`；确认更新改调 `add_expression`；`service.py` L373 确认守卫与 `matching.py` L159 建议资格判定均由 `source=="ai"` 放宽为 `source ∈ {ai, ai_edited_by_human}`（D2）。
  - `backend/app/modules/resume_selection/{prompts,validation,service}.py`：二层 prompt 带每点候选表达；输出增表达选择；校验增 `UNKNOWN_EXPRESSION` 类告警与回退默认。
  - `backend/app/modules/resume_snapshot/freeze.py`、`resume_structure`、`resume_export`、`gap_fill` 草稿路径：读取点描述统一走默认/所选表达。
  - `backend/app/db/migrations.py`：版本 4（数据迁移）；`MIGRATIONS` 条目统一 4 元组（含可选 `python(connection)` 步骤）、循环解包同步扩展（D6）；新增低层助手 `backend/app/db/point_expressions.py`（默认表达合成函数 + uuid4 id，D6/D7/D10 共用）。
  - `frontend/src/app/workspace/resume-import-panel.tsx`（确认更新区 + 方向展示）、点库界面（表达管理）、JD 选点界面（每点表达切换器）。
- **Upstream / downstream and interfaces**:
  - 内部 API：点 GET/POST/PATCH 响应继续含 `line/tags/metric`（默认表达镜像），新增 `expressions` 数组与 3 个表达管理端点；无删除、无改名。
  - LLM 契约：二层选描述输出增 `expression` 字段（宽松声明 + 校验函数兜底）；token 消耗走既有 llm-management 用途，不新增。
  - 下游读方：resume-structure / resume_snapshot / resume_export / gap_fill 改为从点读取"默认表达或所选表达"，输出形状（简历里的文字）不变。
- **Existing data and state**:
  - `point_libraries.data` 中每个点：`line/tags/metric` → 迁移为该点唯一默认表达；旧字段保留为镜像（兼容旧代码读法）。
  - `PointVersion` 历史快照：旧快照只有 `line/tags/metric`，回滚读取路径必须兼容两种形状。
  - 已保存简历的冻结快照（`resume_snapshots`）：旧快照冻结的是点级 `line`，读取/导出按既有冻结内容渲染，不回读点库，无需迁移。
- **规格同步（AC8，阶段 3 落 delta 的来源清单）**：
  - `experience-point-library/spec.md`：点模型与默认表达、新建经历点（L51 块）、人工优先的内容修改（L102 块）、删除仅限人工（L183 块，扩到表达级删除约束）、版本与历史、持久化（`expressions` 存储）。
  - `resume-import/spec.md`：建议更新（覆盖改并存）、现有点建议后台任务、确认保存与写入点库（写入表达；守卫放宽 `source ∈ {ai, ai_edited_by_human}` 入规格）。
  - `resume-selection/spec.md`：第二层选描述（按方向选表达）、响应内容（所选表达 + 其他表达 + 表达 id 校验）。
  - `resume-structure/spec.md`：经历模块内容（默认表达展示）。
  - `resume-snapshot/spec.md`：冻结的内容（冻结所选表达）、选择的校验（表达 id 校验）。
  - `tag-vocabulary/spec.md`：标签归一（direction 复用归一机制、软性参考方向集说明）。
  - 可验证检查（阶段 3 产出时执行、阶段 5 复核）：逐个 spec 文件 diff 核对——每个 MODIFIED 需求块**标题与既有场景逐条保留**（只增不删），新增场景与上述受影响块一一对应；六文件清单以本条与 proposal AC8/Modified Capabilities 交叉核对，无遗漏、无多余。

## Decisions

**D1 — `expressions` 是唯一事实源，`line/tags/metric` 保留为默认表达的镜像字段。**
`PointExpression = {id, line, tags, metric, direction(str|None), is_default(bool), source("human"|"ai"), created_at}`；`ExperiencePoint.expressions` 为事实源，点级 `line/tags/metric` 保留在模型上并由 pydantic `model_validator` 从唯一默认表达派生（存储路径上两者由服务层在同一事务内一致写入）。
- 放弃"删掉旧字段、响应只出 `expressions`"：`routes/point_library.py` 直接 `response_model=ExperiencePoint`，前端与既有调用方都读 `line/tags/metric`，删字段是接口破坏，与提案"接口兼容"矛盾。
- 放弃"仅靠服务层约定、不加模型约束"：多个写入路径（创建、更新、回滚、迁移）各自拼字段，漏一处就不一致；模型层校验把不变量收在一处，测试也能直接断言。
- `PointCreate` 的 `line/tags/metric` 语义 = 创建点并写入唯一默认表达；`PointUpdate` 的 `line/tags/metric` 语义 = 修改**默认表达**（沿用既有"点级编辑改的就是默认表达"的行为，旧调用方无感）。

**D2 — 确认更新 = `add_expression`，新表达不自动成为默认。**
resume-import 确认分支保留既有守卫框架，但 `pt.source=="ai"` 放宽为 `pt.source ∈ {ai, ai_edited_by_human}`（其余守卫不变：状态 ∈ {draft, suggested, confirmed}、`pt.version == expected_version`），然后调新的 `point_library.service.add_expression(...)`：追加一条 `is_default=False`、`source="ai"` 的表达（`direction` 取 AI 建议，经 D4 归一），`actor="human"`，`version+1` 并写版本历史（快照含全部表达）。
- 守卫放宽是必需的（阶段 2 评审发现）：首次确认更新后 `_source_after_human_write` 会把点 source 从 `ai` 变为 `ai_edited_by_human`，原 `pt.source=="ai"` 守卫使第二次建议与确认成为死路，与 AC2"两次确认更新产生两条并存表达"直接矛盾。`point_library._check_content_write` 只限制 `actor=="ai"` 的写入，人工 `add_expression` 不受限，放宽不触碰点库不变量。
- 连带放宽（评审发现，原清单遗漏）：`resume_import/matching.py` 的 `is_suggestable_point`（L159，建议资格判定 `point.source=="ai"`）同样改为 `point.source ∈ {ai, ai_edited_by_human}`，否则已有一条 AI 表达的现有点收不到新建议，D5 的并存路径断在半路。
- 放弃"新表达自动设为默认"：默认表达决定下游（结构/快照/补点草稿）展示什么；确认一次 JD 方向的更新就隐式改变所有下游展示，与"人工确认才生效"（提案 Q3=C）冲突。用户要某条表达成为日常展示，走 D3 的"设默认"显式操作。
- 放弃保留 `update_point` 覆盖语义作为另一分支：用户明确只要并存，不留替换分支（阶段 1 Q5）。
- 建议项形状增 `direction`（可空）；LLM 未给或失败为 `None`，确认时写空方向，界面可后补。

**D3 — 表达管理操作全部走点库服务，逐次 version+1 + 历史快照。**
新增四个服务操作与对应端点（点下子资源）：
- `GET` 点详情已含 `expressions`（无新端点）；
- `PATCH /points/{id}/expressions/{expr_id}`：`is_default`（设默认）与 `direction`（改方向，经 D4 归一）；
- `DELETE /points/{id}/expressions/{expr_id}`：守卫——该点仅一条表达时拒绝（`LAST_EXPRESSION`，前后端都拦）；删除默认表达时自动提升一条为默认，提升规则 = `created_at` 最早（服务层单调时钟，平局按 id 字典序）。
每个操作后 `version+1` 并写快照，符合既有"人工优先的内容修改"与版本规则；删除仅限人工（端点本身即人工入口），与"删除仅限人工"一致。版本口径沿用既有 `update_point`（按 `model_fields_set` 判断显式字段，不做值比较）：表达管理操作一律 version+1，不存在"内容相同不升版本"的特殊分支。
- 放弃"提升最近一条/最近改动的"：无法从数据稳定推导，且用户直觉是"留下的最老那条"；`created_at` 最早是数据可验证的确定规则（postgres-storage 教训：顺序必须落在可排序字段上）。
- 放弃"删默认不自动提升、留一个空默认状态"：违反"恰有一条默认"的不变量，下游读取要处理"无默认"分支，复杂度换不来收益。

**D4 — 方向标签复用 tag-vocabulary 归一机制，不建新词表。**
写入方向（确认更新时 AI 建议、界面编辑）时走与标签相同的归一路径：词表内规范化写法、词表外按自定义/待归位处理（不静默丢）；软性参考方向集 `["AI 应用", "大模型·LLM", "前端·Web", "AI Infra", "后端·全栈", "数据·算法"]` 作为后端常量经一个轻量只读端点暴露（点库管理面），前端据此渲染建议项；不参与校验、不强制。
- 连带修改（阶段 2 评审发现）：`resolve_pending_tag`（point_library service L545，现把归位后的目标标签追加到**点级** `point.tags`）D1 之后会与"点级 `line/tags/metric` 是默认表达镜像、`expressions` 是事实源"矛盾——直接写点级 `tags` 会造出镜像不一致。改为：把目标标签追加到该点**默认表达**的 `tags`（随后照 D1 刷新点级镜像），其余行为（关联点集合、跳过已归档/已含标签的点、`version+1`、记历史、删除待归位记录）保持不变。
- 放弃受控词表 + 白名单校验：阶段 1 已确认方向是自由标签，受控词表会逼用户迁就系统词汇。
- 放弃"direction 完全不走归一"：用户已确认"AI 建议方向时给个候选"，与标签体验一致，且能复用待归位/自定义的既有链路，成本最低。

**D5 — 去重匹配扩展到任意表达。**
resume-import 的现有点匹配键从 `(project_id, line_key(点.line))` 扩为：新描述与点的**任一**表达 `line` 的 `line_key` 相等即视为同一现有点（走建议更新/并存路径），不新建点。
- 放弃"只匹配默认表达"：一个点已有一条措辞 X 的表达时，再来一条措辞 X'（近似重复的另一写法）应当落到该点上继续并存，而不是建出一个新点——这与"同一段经历多种表达"的语义一致；也只匹配默认会让"默认恰好多出来自 AI 的表达"成为去重盲区。
- 这是行为变化点：原先"匹配到才建议更新"的判定口径变宽，回归范围按此覆盖（见 Regression Scope）。

**D6 — 版本 4 数据迁移：给迁移条目加可选 Python 步骤，逐点补 `expressions`。**
`MIGRATIONS` 条目统一扩展为 4 元组 `(version, name, sql_statements, python)`：`apply_migrations` 现有的**精确 3 元组解包**（`migrations.py` L209 `for version, name, statements in MIGRATIONS:`）同步扩为 4 元组解包；既有版本 1–3 补 `python=None`，v4 提供可调用对象。`python` 步骤签名 `python(connection)`，与 SQL 语句同处 advisory-lock 单事务内、在 SQL 之后执行、`schema_migrations` 记录之前落库，失败整体回滚，版本记录语义与既有版本一致。
版本 4 `point_expressions` 的 Python 步骤：遍历每个用户的点库行，对 `expressions` 缺失或为空的点，用其 `line/tags/metric` 构造唯一默认表达（`direction=None`、`source=点.source`、`created_at=点.created_at`、`is_default=true`，id 由下述共享助手生成），写回 `data`；旧字段原样保留（成为镜像）。幂等：已有非空 `expressions` 的整点跳过，重复执行不改动。
**共享助手**（评审发现的依赖方向修正）：id 生成不依赖既有模块——`app/db/ids.py` 只有 user id 校验（无 id 生成器）；业务侧生成器是 `point_library/service.py` 的 `_new_id()`（uuid4），但 `app.db` 不得反向 import `app.modules`（现有 app.db 只依赖 app.db.connection，且 app.models→app.services→app.db 会成环）。本变更新增低层助手 `app/db/point_expressions.py`（仅依赖 stdlib，不依赖 app.models/app.modules）：`synthesize_default_expression(line, tags, metric)` 直接构造 plain dict、`str(uuid.uuid4())` 生成 id（与 `_new_id()` 同语义）。D6 迁移、D7 回滚/历史合成、D10 旧选择回退全部调这一个函数，单一事实源。
- 放弃纯 SQL（`jsonb_set`/`jsonb_build_array` 嵌套手术）：要在 SQL 里逐点判断形状、生成 id、处理嵌套数组，可读性与可测试性差；Python 步骤拿到的是与业务代码相同的 dict，测试可直接断言结果形状。
- 放弃"助手放 point_library 服务层、迁移反向 import"：`app.db` 依赖 `app.modules` 会破坏现有单向依赖（app.db 只被 app.database/app.services/main 使用，从不 import 模块层），且 app.models 侧已存在经 app.services 回到 app.db 的依赖路径，反向即成环；放低层助手是唯一不引入环的位置。
- 放弃"代码里启动时懒迁移"：绕开 `schema_migrations` 版本记录，多进程/重启窗口内行为不可判，违反既有迁移约定（"不修改已发布迁移，后续能力追加新版本"）。
- 迁移前按 point-library 经验在 `backend/data` 演示数据副本上试跑并人工看过结果（见 Checkpoints CP1）。

**D7 — 版本快照与回滚兼容两种形状。**
新快照 `_CONTENT_FIELDS` 扩为 `("project_id","line","tags","metric","expressions")`（旧字段同时保留在快照里，保证 D8 的回退路径自足）。旧形状判定一律以**原始 dict** 为准（`"expressions" in 原始快照 dict`），不依赖模型默认值——模型层若有默认会掩盖"这是旧快照"的事实（阶段 2 评审发现）。合成统一调 D6 的低层助手 `synthesize_default_expression`（单一事实源）。
- 回滚路径（`rollback` L463，按 `_CONTENT_FIELDS` 从快照重建）：原始快照含 `expressions` → 直接采用；旧快照（无 `expressions` 键）→ 先对原始 dict 合成唯一默认表达再落点，随后照 D1 刷新点级镜像。
- 历史展示路径（`get_history` L458，现 `PointVersion(**h)` 直接构造）：评审发现的遗漏路径——旧快照缺 `expressions` 时展示/序列化会缺键。改为：构造前对原始 dict 做同样的形状判定与合成，保证 `get_history` 输出恒含 `expressions`。
- 放弃"迁移时改写全部历史快照"：快照数量无上限、改写历史等于第二次数据迁移，风险与收益不对等；读取时合成只在回滚与历史展示两条路径执行，且形状判断简单。

**D8 — 迁移回退 = 备份 + 折叠脚本。**
回退顺序：① `tools/backup-db.sh` 全库 dump + `.sha256`（既有安全契约）；② 运行回退脚本（新增 `backend/app/db/downgrade_point_expressions.py`，`python -m app.db.downgrade_point_expressions` 调用）：逐用户行，取默认表达写回 `line/tags/metric`，把被丢弃的非默认表达保留在 `data` 内的 `dropped_expressions` 数组（旧代码不读该键，无副作用；需要时可人工找回）；③ 代码回退到上一版本；④ 用既有 `tools/restore-db.sh` 或按 dump 验证。脚本自身幂等（已折叠的点跳过），执行前在临时库上演练并记录结果。
- 放弃"注册一个版本 3 的 down 迁移"：`MIGRATIONS` 是单调追加机制，没有 down 语义；把回退做成一次性脚本更贴合现有运维方式（备份/恢复脚本已成体系）。

**D9 — 二层选表达：prompt 带候选表达，输出宽松声明 + 校验函数兜底。**
`build_point_messages` 每个入选点列出候选表达（默认在前，按 `created_at` 排序；每点最多 5 条，超出的截断且不影响校验），每条给稳定别名 + 方向 + `line/tags/metric` 摘要。LLM 输出模型每点增 `expression`（宽松 `Any`）与可选理由；校验函数（`validate_points` 扩展）：表达别名合法 → 采用；别名缺失 → 回退默认；别名不属于该点 → 回退默认并记 `UNKNOWN_EXPRESSION` 告警（告警文本限长，遵守既有"回显限长"约定）。LLM 整体失败时沿用既有失败路径：选点结果可用、每点表达退默认（提案 AC5）。
响应形状：每入选点返回所选表达（id/line/tags/metric/direction）+ `alternatives`（该点其余表达，带方向），供界面切换。
- 放弃"LLM 直接改写/拼接描述"：与既有"响应内容全部取自点库"的原则一致——LLM 只做选择，不产内容。
- 放弃"无限传全部表达"：token 与注意力成本随表达数线性涨，且表达越多选错面越大；5 条上限 + 默认优先是经验折中，超出部分界面仍可切换（界面数据来自点库全量，不受 prompt 截断影响）。

**D10 — 界面与确认闭环：切换只影响本次选择，确认后才进简历。**
JD 选点界面每点一个表达切换器（当前选中 + 其余带方向标签），切换即时反映预览；切换与选择一样只存于本次选择对象（`KeptPoint` 增 `expression_id`），不落点库、不动已有简历。保存简历时冻结所选表达（`freeze.py` 的 `POINT_FIELDS` 扩 `expression_id`）；**旧简历/旧选择无 `expression_id` → 读默认表达**（合成调 D6 低层助手 `synthesize_default_expression`，与 D7 回滚/历史路径同一函数），保证历史数据可读。gap_fill 草稿、resume-structure 经历模块统一读默认表达（提案 AC7）。
- 放弃"切换即写点库（换默认）"：把"这次简历用哪条"与"点库默认展示用哪条"两个意图混在一个动作里，用户误触就污染点库状态；显式"设默认"才写点库。

## Compatibility

- **接口**：点库 GET/POST/PATCH 响应继续含 `line/tags/metric`（默认表达镜像，D1 模型校验保证一致性）；新增字段与端点均为增量，旧前端/调用方不改也能工作。
- **行为**：点级"编辑描述"（PointUpdate.line/tags/metric）从"改整点描述"变为"改默认表达"；对单表达点（迁移后绝大多数点的初始状态）两者完全等价。唯一可感知的行为变化是 D5 的去重匹配口径变宽（更多情况落入"建议更新"而非"新建点"），且该路径本来就是人工逐项确认，无静默写入。
- **数据**：迁移只增不改——旧字段原样保留为镜像，`expressions` 为新增键；`PointVersion` 旧快照不动，读取路径兼容（D7）；旧简历快照冻结内容不回读点库，天然兼容。
- **迁移窗口**：版本 4 在服务启动 `ensure_schema()` 时执行（既有机制）；执行完成后旧代码读旧字段仍得到一致值（镜像），即"新代码/旧代码都可读"。代码回退配合 D8 折叠脚本，不需要"新旧代码长期共存"的兼容窗口。
- **LLM 契约**：输出是超集（多一个可缺省字段），旧 prompt 渲染的演示数据对照读一遍（two-layer-selection 教训），确认候选表达块、别名、边界标记清洗无拼接问题。

## Regression Scope

- 点库全链路：创建/更新/状态转换/回滚/删除/版本历史（回滚到**迁移前**快照的合成路径必须有专门用例）。
- resume-import 全链路：去重（D5 新口径：命中默认表达、命中非默认表达、都不命中三类）、建议更新确认、expected_version 冲突、后台任务与陈旧结果防护。
- resume-selection：既有选点校验全部用例回归（`UNKNOWN_POINT`/`POINT_NOT_IN_PROJECT`/`DUPLICATE_POINT` 等），叠加新增 `UNKNOWN_EXPRESSION` 回退与告警限长用例；LLM 失败降级路径。
- resume-structure / resume_snapshot / resume_export / gap_fill：默认表达读取、旧选择（无 `expression_id`）读默认、新选择冻结所选表达、导出与快照一致。
- tag-vocabulary：既有归一/待归位/自定义路径不变，方向走同一路径的用例。
- 迁移：幂等（执行两次结果一致）、形状断言（恰一条默认、旧字段镜像一致）、`python -m app.db.migrate` 契约输出不变。
- JSONB 顺序教训（postgres-storage）：不新增依赖列表顺序或 `created_at` 并列的断言；表达列表顺序统一经服务层排序读出；同进程连续写用既有单调 `_now()`。

## Rollback

1. **迁移回退**（代码回退前）：`tools/backup-db.sh` 备份（含 `.sha256`）→ `python -m app.db.downgrade_point_expressions`（幂等，折叠默认表达回旧字段，非默认表达入 `dropped_expressions`）→ 代码回退到上一版本。
2. **演练**：在临时库（`initdb` 独立实例或测试库）按 postgres-storage 的演练方法执行一轮"备份 → 折叠 → 恢复到空库 → 逐行比对"，负例（重复执行折叠脚本）也跑，结果记入 verification.md。
3. **代码回退**：本变更的提交未合入远端前用本地回退；已合入后按正常 git 回退，配合 1 的脚本。
4. **不可回退项**：用户已确认进入简历的所选表达内容——简历快照是历史产物，回退代码不改变已冻结内容，属预期行为。

## Checkpoints

- **CP1 — 迁移先行确认**（D6 完成、进入 D2/D3 之前）：在 `backend/data` 演示数据副本上试跑版本 4，人工核对迁移结果（点数不变、每点恰一条默认、旧字段镜像一致），并向用户展示试跑结果后再继续。依据：point-library knowledge 预防项。
- **CP2 — 并存语义与表达管理**（D2/D3/D4/D5 完成之后）：走通"同一现有点两次确认更新产生两条并存表达 + 表达管理四操作 + 删除默认提升"的界面/接口演示，确认默认表达不变、下游展示不变（除用户显式设默认）。
- **CP3 — 二层选表达闭环**（D9/D10 完成、全量回归之前）：渲染后的二层 prompt 在演示数据副本上人工通读（two-layer-selection 教训）；假 LLM 走通 `UNKNOWN_EXPRESSION` 回退与告警；若用户提供真实 Key 则试跑选择质量并如实记录，未试跑则不宣称选得准。

## Risks / Trade-offs

- JSONB 单行重写放大并发窗口 → 单 worker uvicorn 约束沿用（既有假设），迁移在 advisory-lock 单事务内串行；不引入新并发路径。
- 迁移损坏点数据 → CP1 副本试跑 + 幂等 + D8 回退脚本 + 备份先行；迁移步骤本身只做"加键"，不删不改旧键。
- 默认表达被误切换影响下游展示 → 默认只随显式"设默认"变化（D2/D10）；确认更新不动默认。
- LLM 选错表达 → 强制人工确认（未确认不落简历）+ 界面全量表达可切换 + 回退默认兜底。
- prompt 随表达数增长变长、选错面增大 → 每点最多 5 条、默认在前（D9）；界面数据不受截断影响。
- 旧快照/旧选择的形状分叉长期存在 → 合成统一走 D6 低层助手 `synthesize_default_expression`（D7 回滚/历史、D10 旧选择共用），单一事实源；旧数据只读不改，风险面收敛在回滚与旧简历读取两条路径上。
- 去重口径变宽可能让用户觉得"为什么这个没新建点" → 该路径本来就逐项人工确认，确认时可看到命中的现有点；接受此取舍（D5）。

## Open Questions

- 无未决项：方向受控与否、并存/替换、LLM 辅助方式、评审嵌入位置、新表达是否自动默认等，均已在阶段 1 门禁确认或本设计 D2/D4/D10 给出唯一选择并写明放弃理由。
