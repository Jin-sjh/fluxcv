# Tasks

按「先测试改造 → 后端移除 → 前端移除 → 文档同步 → 全量验证」顺序执行；每个任务先写会失败的测试/观察点（red），再最小改动（green），再跑该任务的 Verify。

## 任务 1：测试改造与移除锁定（red-green）

- [x] **1.1 删整文件**：删除 `backend/tests/test_point_migration.py`
- [x] **1.2 删用例**：删 `test_characterization.py::test_experience_add_list_delete`、`test_tag_library_writes.py::test_migration_normalizes_tags_and_records_pending`
- [x] **1.3 改写**：`test_resume_structure.py::test_structure_api_hint_before_migration` 改为纯空库场景（不再先建旧经历，断言 `POINT_LIBRARY_EMPTY` 不变）；`test_characterization.py` 档案响应断言去 `experiences`；`test_resume_profile.py` 删迁移断言与 `experiences==[]` 断言
- [x] **1.4 移除锁定（red）**：往 `test_legacy_cleanup.py` 的 `LEGACY_REQUESTS`/`LEGACY_ROUTE_PATHS` 加入 `POST /api/points/{uid}/migrate`、`GET/POST /api/experience/{uid}`、`DELETE /api/experience/{uid}/{id}`，带有效会话断言 404；先跑该测试确认 3 条新断言红（当前端点仍在）
- [x] **1.5 机械清理**：删各 fixture 的 `"experiences": []`（`test_gap_fill.py`、`test_resume_selection.py`、`test_resume_snapshot.py`、`test_known_issue_fixes.py`、`test_characterization.py`、`test_resume_profile.py`、`test_resume_structure.py:278`）与 `test_tag_library_writes.py:42` 的 `"migrated_experience_ids": []`
- Verify：`pytest -q tests/test_legacy_cleanup.py` 3 条新断言红（迁移端点仍存在）；其余被改测试随任务 2 一起转绿

## 任务 2：后端移除（green）

- [x] **2.0 移除锁定补齐（design D5 落实，恢复时补录）**：`test_legacy_cleanup.py` 的 `test_legacy_module_is_not_importable` 参数表加入 `app.modules.point_library.migration`、`app.modules.data_entry.tagging_service`（先确认红）；删 `test_resume_snapshot.py:282` 的 `"source_experience_id": "old-1"` fixture 键
- [x] **2.1 路由**：重写 `routes/data_entry/experience.py` 只含 `POST /experience/structure`；`routes/point_library.py` 删 `POST /{user_id}/migrate` 路由及 import
- [x] **2.2 模块**：删 `modules/point_library/migration.py`；`modules/data_entry/tagging_service.py` 整文件删除；`experience_service.py` 瘦身（删 `get/add/update/delete_experience` 与 uuid 生成，保留 `structure_experience` 及校验辅助）；`modules/data_entry/__init__.py` 清理 `TaggingService` 导出
- [x] **2.3 模型**：`models/base.py` 删 `Experience`/`StarExperience`/`ExperienceType`/`UserProfile.experiences`；`models/point.py` 删 `Project.source_experience_id`/`MigrationResult`；`models/__init__.py` 清理导出
- [x] **2.4 存储与服务**：`database.py` 删旧经历内存存储、文件加载/回写、`get/add/update/delete_experience`、`delete_user` 旧经历清理；`_save_user_data` 显式 `user_profile.pop("experiences", None)`；`profile_service.py` 响应不再组装 `experiences`；`service.py` 删 `create_project/_add_project` 的 `source_experience_id` 参数、默认数据 `"migrated_experience_ids": []`、`_load` 处 `pop("migrated_experience_ids", None)`
- [x] **2.5 异常**：`exceptions.py` 删 `ExperienceNotFoundException`
- [x] **2.6 存量数据就地清理（design D9，恢复时补录）**：编辑 5 个入库用户文件删 `experiences` 死键（`backend/data/user_demo_001.json`、`user_demo_002.json`、`user_demo_003.json`、`user_fullstack_001.json`、`user_foauujth.json`）
- Verify：`pytest -q tests` 全绿（含任务 1 的 404 锁定与 2.0 的导入锁定转绿）；`python -c "import app.modules.point_library.migration"` 报 ImportError；`python -c "from app.main import app"` 正常导入；5 个数据文件 grep 无 `experiences` 残留

## 任务 3：前端移除

- [x] **3.1 录入面板**：`point-entry.tsx` 删「旧档案迁移」卡片、`handleMigrate`、`MigrationResult` 引用与 `useState<MigrationResult|null>`
- [x] **3.2 api-client 与类型**：`api-client.ts` 删 `migratePoints`；`types/index.ts` 删 `MigrationResult`、`Experience`、`StarExperience`、`UserProfile.experiences`
- [x] **3.3 总览**：`library-overview.tsx` 删「旧经历」统计行，空档案判定去掉 `experiences` 条件
- Verify：`npm run lint` 0 错误；`npx tsc --noEmit` 0 错误；`npm run build` 通过后 `git restore --source=HEAD --staged --worktree -- frontend/dist; git clean -fd -- frontend/dist` 还原

## 任务 4：文档同步

- [x] **4.1** `backend/API.md`：删旧经历 CRUD 端点条目、档案示例 `experiences`、「先调用迁移接口」「旧经历迁移」待归位措辞、旧经历模型说明段；删 `/migrate` 条目；保留 `/api/experience/structure`
- [x] **4.2** `项目说明文档.md`：功能表「旧经历迁移」行、存储说明、接口列表对应条目
- Verify：`grep -ri "migrate\|/api/experience/"` 两文档无已删端点残留（`/structure` 除外）

## 任务 5：全量回归与验收核对

- [x] **5.1** 后端全量：`pytest -q tests` 全绿
- [x] **5.2** 前端全量：lint/tsc/build 0 错误并还原 dist
- [x] **5.3** 隔离数据副本浏览器实测（验收 1/4/5/10）：录入页无迁移卡片、总览无旧经历行、导入抽取主链路正常、点库写入正常
- Verify：verification.md 逐条核对 proposal 验收 1–10 并记录证据
