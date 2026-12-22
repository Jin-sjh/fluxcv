# Design

## 目标

按 `proposal.md` 移除「旧档案迁移」功能与整条旧经历遗留链路，保留 `POST /api/experience/structure` 与点库/档案/下游全部既有行为。对外契约变化：删除 4 个端点、1 个响应字段；无新增端点。

## Decisions

### D1 `POST /api/experience/structure` 原地保留，动态 CRUD 路由删除

- `routes/data_entry/experience.py` 重写为只含 `POST /experience/structure` 一个路由；`GET/POST /experience/{user_id}`、`DELETE /experience/{user_id}/{experience_id}` 删除。路由前缀与路径不变（`routes/__init__.py` 的挂载不变），导入抽取前端零改动。
- `ExperienceService` 瘦身为只含 `structure_experience` 及其校验辅助；`get/add/update/delete_experience`、配套 uuid 生成删除。`ExperienceStructureRequest/Response` 模型不变。
- 否决方案：把 structure 挪到 workspace-ai 路由组——扩大改动面、无收益，路径保持是硬约束（workspace-ai 规格契约）。
- 影响：`workspace-ai` 规格中「路由顺序」场景的前提（动态 `POST /{user_id}` 存在）消失，场景改写为「抽取路由唯一命中 POST」；路由顺序防御逻辑不再需要。

### D2 `UserProfile` 响应契约去掉 `experiences`

- `models/base.py` 删除 `Experience`、`StarExperience`、`ExperienceType` 与 `UserProfile.experiences` 字段；`profile_service.get_profile` 响应不再组装 `experiences`（`StarExperience` 仅被 `Experience` 引用，一并删）。
- 兼容性：Pydantic v2 默认忽略未知键，旧档案文件里的 `experiences` 键加载不受影响。`_save_user_data` 是对 `existing_data` 原地合并固定键（评审核实，非整体替换），因此实现时在 `_save_user_data` 显式 `user_profile.pop("experiences", None)`——存量文件的旧键在档案一次保存后收敛消失，与 D3 点库 pop 同一原则；不做批量数据迁移、不提供清理脚本。
- 前端同步：`types/index.ts` 删 `Experience`、`StarExperience`、`UserProfile.experiences`；`library-overview.tsx` 删「旧经历」统计行，空档案判定去掉 `experiences` 条件。

### D3 点库文件的迁移痕迹清理

- `models/point.py` 删 `Project.source_experience_id`（仅迁移写入）与 `MigrationResult`；`service.py` 删 `create_project/_add_project` 的 `source_experience_id` 参数、默认数据里的 `"migrated_experience_ids": []`。
- 兼容性：`Project(**p)` 逐个构造加载（评审核实），旧文件的 `source_experience_id` 键被忽略；该键在项目被重写时（`update_project` 经 `Project(**stored)` 重建）消失，纯点写入不重写 projects dict、旧键暂留——行为无害。`migrated_experience_ids` 在 `_load` 处显式 `pop`（`data.pop("migrated_experience_ids", None)`；`_save` 整体 dump，一次写路径后文件键收敛，只读路径不落盘）。不迁移存量数据。

### D4 已删端点的鉴权观察口径

- AuthGate（执行段 41 双层门）默认拒绝：无凭据请求已删端点 → 401（门在路由前）；带有效会话 → 404。回归用例与验收断言统一用「带有效会话 → 404」口径。
- 注意：`scopes/backend.md` 第 24 行仍描述 1.8 改造前的 `AdminTokenGate` 单门，已滞后于代码。本变更不新增路由，门控行为不变；该规则滞后记入 `.viberigor/issues.md` 范围外问题，不在本变更处理。

### D5 测试改造与移除锁定

- 整文件删除：`test_point_migration.py`。
- 用例删除：`test_characterization.py::test_experience_add_list_delete`、`test_tag_library_writes.py::test_migration_normalizes_tags_and_records_pending`。
- 用例改写：`test_resume_structure.py::test_structure_api_hint_before_migration` → 纯空库场景（不再先建旧经历，断言 `POINT_LIBRARY_EMPTY` 不变）；`test_characterization.py` 档案响应断言去掉 `experiences`；`test_resume_profile.py` 删迁移断言与 `experiences==[]` 断言。
- 用例新增（移除锁定）：带有效会话请求 `POST /api/points/{uid}/migrate`、`GET/POST /api/experience/{uid}`、`DELETE /api/experience/{uid}/{id}` → 404；落在现成的 `test_legacy_cleanup.py`（`LEGACY_REQUESTS`/`LEGACY_ROUTE_PATHS` 404+路由表机制），不新增文件。
- 机械清理：各测试 fixture 里 `"experiences": []` 键（`test_gap_fill.py`、`test_resume_selection.py`、`test_resume_snapshot.py`、`test_known_issue_fixes.py`、`test_characterization.py`、`test_resume_profile.py`、`test_resume_structure.py:278`）与 `test_tag_library_writes.py:42` 的 `"migrated_experience_ids": []` 残留。
- 保留不动：`test_experience_structure.py` 全套、`test_tag_vocabulary*`、`test_session_gate.py`、`test_admin_auth.py`、gap-fill/selection/snapshot/export 全部行为用例。

### D6 规格影响映射（阶段 3 写 delta）

| 能力 | 变更 |
|---|---|
| `experience-point-library` | REMOVED「从旧经历迁移」Requirement 及全部场景；写 delta 前 grep 该 spec 是否有其他迁移措辞（含点历史 action 是否枚举 `migrate`） |
| `core-workspace` | REMOVED「旧档案迁移由用户触发」Requirement 及场景 |
| `resume-library` | 「录入入口」去掉迁移卡片；「信息库总览」需求去掉旧经历数量统计与空状态判定中的 `experiences` 条件；「档案编辑与保存」场景按 D2 措辞更新 |
| `user-profile` | 「读取档案」响应契约去 `experiences`；「删除用户」措辞去旧经历；「依赖档案的其他接口（如迁移）也不返回 500」场景去掉迁移引用 |
| `workspace-ai` | 路由顺序场景按 D1 改写（动态 CRUD 删除后抽取路由唯一命中）；「旧档案」措辞改「档案」 |
| `resume-structure` | 「还没迁移」场景改「点库为空」（`POINT_LIBRARY_EMPTY` 断言不变） |
| `legacy-cleanup` | 新增已删端点（`/migrate`、`/api/experience` CRUD）的 404 场景（测试落在 `test_legacy_cleanup.py`） |
| `tag-vocabulary` | 不动（写入归一化与待归位和迁移无关） |

### D7 文档更新

- `backend/API.md`：删两个旧经历 CRUD 端点条目（现文档路径 `/api/profile/.../experiences` 本就与实际路由不符，一并消除）、档案示例中的 `experiences`、「先调用迁移接口」措辞、「旧经历迁移」写入待归位清单措辞、旧经历模型说明段；`/api/experience/structure` 与 `/migrate` 条目分别保留/删除。
- `项目说明文档.md`：功能表「旧经历迁移」行、存储说明、接口列表对应条目。
- 阶段 7：`architecture.md`（点库模块职责、路由表）、`overview.md`、`baseline.md` 同步。

## 接口契约影响分析（vr-interface-design）

**删除的对外契约**（全部为项目自有前端独占，无外部调用方；前端同变更内移除调用）：

| 契约 | 类型 | 破坏性 | 消费方 |
|---|---|---|---|
| `POST /api/points/{user_id}/migrate` | 端点删除 | 破坏 | `api-client.migratePoints`（同变更删除） |
| `GET /api/experience/{user_id}` | 端点删除 | 破坏 | 无（api-client 无对应方法） |
| `POST /api/experience/{user_id}` | 端点删除 | 破坏 | 无（仅测试 fixture 使用） |
| `DELETE /api/experience/{user_id}/{experience_id}` | 端点删除 | 破坏 | 无 |
| `GET /api/profile/{user_id}` 响应的 `experiences` 字段 | 字段删除 | 破坏 | 前端 `UserProfile` 类型与总览「旧经历」行（同变更删除） |

**保留契约**：`POST /api/experience/structure`（路径、请求/响应模型、错误码不变）；`GET/POST /api/profile/{user_id}` 除字段删除外不变；点库其余端点不变。

**错误码**：已删端点带会话访问 404（FastAPI 路由不存在），无凭据 401（AuthGate）；无新增错误语义。

**版本/迁移窗口**：不需要。单用户本地部署形态，前后端同仓同发布，无兼容窗口。

## 风险与回滚

- 最大风险：`experience.py` 重写破坏导入抽取。对策：`test_experience_structure.py` 全套保留 + 隔离副本浏览器实测导入链路（验收 5）。
- 次风险：档案响应字段删除影响其他读取方。占用面已核实仅 `library-overview.tsx` 消费 `experiences`，后端无其他组装点。
- 回滚：实现全部落在独立提交序列上，`git revert` 即可；无数据迁移、无不可逆操作。

## 工程评审

见 `review.md`（L3 要求，全新上下文子 agent 按「必须解决/建议解决/可以不管」分级）。
