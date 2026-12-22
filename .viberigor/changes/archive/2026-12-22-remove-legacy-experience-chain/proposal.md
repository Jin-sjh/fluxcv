# Proposal

## Why

「旧档案迁移」把旧版 STAR 格式经历（profile 的 `experiences`）按行规则复制进点库。但如今没有任何入口再产生旧经历：录入面板直写点库、档案保存不发送 `experiences`、导入抽取（`/api/experience/structure`）只输出结构化结果不落库；认证改造（执行段 41）后所有新用户从零开始，不再有任何入口产生旧经历。存量侧核实：5 个入库用户文件仍残留共 10 条旧经历（`user_demo_001/002/003`、`user_fullstack_001`、`user_foauujth`），但迁移是它们唯一的转换路径，且产品方向已定从零开始录入、不回填旧数据——这些残留只是等待清理的死数据。迁移功能已无存在价值，存量残留随本变更就地清除。

连带地，旧经历链路（`GET/POST /api/experience/{user_id}`、`DELETE /api/experience/{user_id}/{experience_id}`、`ExperienceService` 读写方法、`UserProfile.experiences` 字段与存储层旧经历读写、`TaggingService` 按旧经历取标签）没有任何写入方和消费方，属于死链路。本次把迁移功能与整条旧经历链路一并移除，只保留导入抽取在用的 `POST /api/experience/structure`，简化数据模型与接口面。

## Classification

- **Type**: refactor（功能移除 / legacy cleanup）
- **Level**: L3（删除既有对外接口 `POST /api/points/{user_id}/migrate` 与 `/api/experience` CRUD、档案响应契约去掉 `experiences` 字段——改动对外契约；涉及后端多模块、前端、测试、规格与文档联动；无外部调用方，可回滚）

## What Changes

- **移除迁移功能**：
  - 后端：删除 `POST /api/points/{user_id}/migrate` 路由（`routes/point_library.py`）、`modules/point_library/migration.py`、`models/point.py` 的 `MigrationResult` 模型与 `Project.source_experience_id` 字段、点库默认数据里的 `migrated_experience_ids` 键、`service._add_project` 的 `source_experience_id` 参数。
  - 前端：删除录入面板的「旧档案迁移」卡片与 `handleMigrate` 逻辑（`point-entry.tsx`）、`api-client.ts` 的 `migratePoints` 方法、`types/index.ts` 的 `MigrationResult` 类型。
- **移除旧经历链路**（保留 `POST /api/experience/structure`）：
  - 后端：`routes/data_entry/experience.py` 删除 `GET/POST /api/experience/{user_id}` 与 `DELETE /api/experience/{user_id}/{experience_id}`；`experience_service.py` 删除 `get/add/update/delete_experience` 及配套 uuid 生成；删除 `tagging_service.py`（`extract_tags_from_experience`、`aggregate_user_skills` 仅服务旧经历，核实无调用方后整删）；`models/base.py` 删除 `Experience`、`StarExperience`、`ExperienceType` 与 `UserProfile.experiences` 字段；`profile_service.py` 响应不再组装 `experiences`；`database.py` 删除旧经历内存存储、文件加载/回写、`Database.get/add/update/delete_experience` 与 `delete_user` 中的旧经历清理；`exceptions.py` 删除 `ExperienceNotFoundException`（核实无其他引用后）。
  - 前端：`types/index.ts` 删除 `Experience`、`StarExperience` 类型与 `UserProfile.experiences`；`library-overview.tsx` 删除「旧经历」统计行及其空档案判定条件。
- **测试同步**：删除 `test_point_migration.py`、`test_characterization.py` 的旧经历 CRUD 特征测试、`test_tag_library_writes.py` 的迁移标签用例；调整 `test_resume_structure.py`「还没迁移」场景为「点库为空」；清理各测试 fixture 里的 `experiences` 键与迁移断言。
- **规格与文档同步**：正式规格移除/修改迁移与旧经历相关需求与场景（`experience-point-library`、`core-workspace`、`resume-library`、`user-profile`、`workspace-ai`、`resume-structure`）；`backend/API.md`、`项目说明文档.md` 移除对应端点与说明；阶段 7 更新架构文档与测试基线。
- **存量数据处置**：5 个入库用户数据文件（`user_demo_001/002/003`、`user_fullstack_001`、`user_foauujth`）的就地清理——直接编辑数据文件删除 `experiences` 死键，作为本次删除面的一部分，不提供通用迁移脚本；点库文件里残留的 `source_experience_id` 键不做批量清理——读取时被忽略，写回时自然消失。

## Existing Behavior To Preserve

- 导入抽取契约：`POST /api/experience/structure` 请求校验、结构化输出、「点库与档案不新增记录」（依据：`.viberigor/specs/workspace-ai/spec.md`、`backend/app/modules/data_entry/experience_service.py` 的 `structure_experience`）。
- 点库写入行为：录入点、标签写入归一化与待归位清单、状态流转、项目增删改（依据：`.viberigor/specs/experience-point-library/spec.md`、`tag-vocabulary/spec.md`）。
- 档案读写契约：`GET/POST /api/profile/{user_id}` 的空档案默认、部分更新、`default_scenario` 校验——仅响应不再含 `experiences`（依据：`.viberigor/specs/user-profile/spec.md`、`profile_service.py`）。
- 简历结构与下游链路：点库为空时 `POINT_LIBRARY_EMPTY` 语义、JD 匹配选点、缺口补点、快照冻结、导出（依据：`resume-structure`、`resume-selection`、`gap-fill`、`resume-snapshot`、`resume-export` 规格）。
- 认证与身份一致性：业务面 Bearer 会话、`ensure_own_identity` 403、运维面管理令牌（依据：`user-auth`、`api-access-control` 规格）。
- 简历信息库其余行为：总览其余统计行、档案编辑表单、录入面板其余交互、AI 增强四子功能（依据：`resume-library`、`core-workspace`、`workspace-ai` 规格）。

## Acceptance Criteria

1. 录入面板不再显示「旧档案迁移」卡片；`POST /api/points/{user_id}/migrate` 返回 404。
2. `/api/experience` 仅保留 `POST /api/experience/structure`；`GET/POST /api/experience/{user_id}`、`DELETE /api/experience/{user_id}/{experience_id}` 返回 404。
3. `GET /api/profile/{user_id}` 响应不含 `experiences` 字段；档案编辑保存后档案内容正确（`experiences` 不再出现在响应与回写文件中）；5 个存量用户数据文件的 `experiences` 死键已就地清除。
4. 简历信息库总览不再显示「旧经历」统计行；「档案还没有内容」空状态判定不再依赖 `experiences`。
5. 导入抽取端到端可用：结构化预览与保存行为与现状一致，不写入档案与点库。
6. 点库写入的标签归一化与待归位行为不变（`tag-vocabulary` 契约保留，与迁移无关的用例全绿）。
7. 简历结构、JD 匹配选点、缺口补点、快照、导出行为不变（相关规格场景全绿）。
8. 文档与规格同步：`API.md`、`项目说明文档.md` 无迁移/旧经历端点残留；正式规格移除/更新相关需求与场景。
9. 后端 `pytest -q tests` 全绿；前端 `npm run lint`、`npx tsc --noEmit`、`npm run build` 0 错误并还原 `frontend/dist`。
10. 隔离数据副本浏览器实测：录入页无迁移卡片、总览无旧经历行、录入与导入抽取主链路正常。

## Capabilities

### Modified Capabilities

- `experience-point-library`: REMOVED「从旧经历迁移」需求及其场景。
- `core-workspace`: REMOVED「旧档案迁移由用户触发」需求及其场景。
- `resume-library`: 「录入入口」需求去掉迁移卡片描述；「档案编辑与保存」场景措辞去掉 `experiences` 保持不变。
- `user-profile`: 「读取档案」响应契约去掉 `experiences`；「删除用户」措辞去掉旧经历清理。
- `workspace-ai`: 导入抽取路由顺序场景与「旧档案」措辞更新（动态 CRUD 路由删除后）。
- `resume-structure`: 「还没迁移」场景改为「点库为空」措辞。

## Impact

- 后端：`routes/point_library.py`、`routes/data_entry/experience.py`、`routes/data_entry/__init__.py`、`modules/point_library/{migration.py,service.py}`、`modules/data_entry/{experience_service.py,tagging_service.py,profile_service.py,__init__.py}`、`models/{base.py,point.py,__init__.py}`、`database.py`、`exceptions.py`；删除 `modules/point_library/migration.py`。
- 前端：`app/workspace/point-entry.tsx`、`app/workspace/library-overview.tsx`、`lib/api-client.ts`、`types/index.ts`。
- 测试：删除 `tests/test_point_migration.py`；调整 `test_characterization.py`、`test_resume_profile.py`、`test_resume_structure.py`、`test_tag_library_writes.py` 及各 fixture 的 `experiences` 键。
- 文档与规格：`backend/API.md`、`项目说明文档.md`；`.viberigor/specs/` 六个能力的规格变更；阶段 7 更新架构文档、`baseline.md`。
- 存量数据：就地清除 5 个用户数据文件的 `experiences` 死键（`user_demo_001/002/003`、`user_fullstack_001`、`user_foauujth`）；点库 `source_experience_id` 键读取时忽略、写回自然消失；无通用脚本。

## 假设

- `TaggingService`（`extract_tags_from_experience`、`aggregate_user_skills`）仅被迁移链路引用（工程评审已核实全仓仅 `data_entry/__init__.py` 导出引用，无其他调用方）。
- `Experience`、`StarExperience`、`ExperienceType`、`ExperienceNotFoundException` 仅被旧链路引用，随链路一并删除。
- `POST /api/experience/structure` 及导入抽取面板行为不变；`experience-type.ts` 的项目类型选项是点库共享资源，保留。
- 点库文件里已有 `source_experience_id` 的项目在 Pydantic 加载时忽略多余键，不做数据迁移。
- 规格中「还没迁移」类措辞统一改为「点库为空」口径，行为断言（`POINT_LIBRARY_EMPTY`）不变。
