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
| 2.0 | `pytest -q tests/test_legacy_cleanup.py tests/test_resume_snapshot.py`（锁定补齐后） | 符合预期（红） | 导入锁新增 2 项红（两模块当时仍存在）；snapshot 的 `source_experience_id` fixture 键删除后其用例全过；合计 7 failed / 153 passed |
| 2.1 | 重写后 `pytest -q tests/test_legacy_cleanup.py` + 路由表断言 | 通过 | `/api/experience` 仅剩 `POST /structure`；`/{user_id}/migrate` 路由删除，OpenAPI 路径表不再含 migrate |
| 2.2 | `python -c "import app.modules.point_library.migration"`、`python -c "import app.modules.data_entry.tagging_service"` | 通过（预期 ImportError） | 两模块已删除，ModuleNotFoundError |
| 2.3/2.4/2.5 | 全仓 grep 残留引用 | 通过 | 仅剩规格导入锁定两行与本变更自身的 pop；`ExperienceType` 全仓零引用确认后删除 |
| 2.4 | `pytest -q tests` 全量 | 通过 | 1355 passed + 1 skipped（基线 1375+1，差值为删除的迁移/旧经历用例）；`python -c "from app.main import app"` 正常导入；`_save_user_data` 已加 `pop("experiences", None)`，点库 `_load` 已 pop `migrated_experience_ids` |
| 2.6 | `Select-String` 5 个数据文件 grep `experiences` | 通过 | 计数 0；就地清理完成，无通用脚本 |
| 3.1 | 移除后 `npm run lint`、`npx tsc --noEmit`、`npm run build` | 通过 | `point-entry.tsx` 删迁移卡片、`handleMigrate`、`migrating/migrationError/migrationResult` 状态、`MigrationResult` 与 `apiClient.migratePoints` 引用，`Upload` 图标 import 清理 |
| 3.2 | 同上 | 通过 | `api-client.ts` 删 `migratePoints` 与 `MigrationResult` import；`types/index.ts` 删 `MigrationResult`、`StarExperience`、`Experience` 与 `UserProfile.experiences` |
| 3.3 | 同上 + grep 残留 | 通过 | `library-overview.tsx` 删「旧经历」统计行与空档案判定中的 `experiences` 条件；全前端 grep 无 `MigrationResult`/`migratePoints`/`experiences` 残留 |
| 3 Verify | `npm run lint`、`npx tsc --noEmit`、`npm run build` | 通过 | lint 0 错误 0 警告；tsc 退出码 0；build 退出码 0（静态路由 `/`、`/_not-found`、`/login`、`/register`、`/resumes`、`/workspace`）；`frontend/dist` 已还原 |
| 4.1/4.2 | `Select-String` 两文档 grep `/api/points/{user_id}/migrate`、`/api/experience/{user_id}`、`"experiences"`、`旧经历` | 通过 | 残留计数 0；API.md 删档案示例 `experiences`、旧经历 CRUD 条目段、旧经历模型说明段、structure 段与标签写入列举里的旧经历措辞；`项目说明文档.md` 删功能表行、存储表述与接口表两点；`POST /api/experience/structure` 两文档均保留 |
| 5.1 | `cd backend && ./venv/Scripts/python -m pytest -q tests` | 通过 | 1355 passed, 1 skipped（217.36s） |
| 5.2 | 前端 `npm run lint`、`npx tsc --noEmit`、`npm run build` 并还原 dist | 通过 | lint 0 错误 0 警告；tsc 退出码 0；build 退出码 0；`git restore`/`git clean` 还原 `frontend/dist` 后工作区只剩运行时数据未跟踪 |
| 5.3 | 隔离数据副本浏览器实测（Edge headless + Playwright，20 项断言） | 通过 | 20/20 PASS；详见「QA」节 |

**实现期规格修正（legacy-cleanup delta）**：`POST /api/points/{user_id}/migrate` 路径被保留的点详情路由 `/api/points/{user_id}/{point_id}`（GET/PATCH/DELETE）吸收，删除迁移路由后该 POST 返回 **405** 而非 404——同为端点不可用。已同步修正规格变更（Requirement 正文补 405 说明、拆出「迁移端点不可用」场景）与 `test_legacy_endpoint_returns_404` 的 migrate 分支断言；proposal 验收 1 的「返回 404」按此口径解释。

## 规格一致性

对照 7 份规格变更逐条核对实现与测试（vr-spec-verify 做法，主执行者直接做）：

- `experience-point-library` REMOVED「从旧经历迁移」：migrate 路由与 `migration.py` 已删，`MigrationResult`/`source_experience_id` 已删；点库无复制入口。一致。
- `core-workspace` REMOVED「旧档案迁移由用户触发」：`point-entry.tsx` 迁移卡片与 `handleMigrate` 已删。一致。
- `resume-library` MODIFIED：总览无「旧经历」统计项、空档案判定不依赖 `experiences`（`library-overview.tsx` 已删）；录入入口无迁移卡片；REMOVED 场景「旧档案迁移」。一致。
- `resume-structure` MODIFIED 场景「点库为空」：`test_structure_api_hint_when_point_library_empty` 纯空库、断言 `POINT_LIBRARY_EMPTY` 不变。一致。
- `user-profile` MODIFIED「读取档案」响应去 `experiences`、「删除用户」描述去旧经历：`profile_service.get_profile` 不再组装、`UserProfile` 无该字段、`delete_user` 无旧经历清理；「不存在的用户」场景不再断言 `experiences`。一致。
- `workspace-ai` MODIFIED：`POST /api/experience/structure` 为路由组唯一端点、无路由顺序防御、措辞「档案」；`experience.py` 仅 structure 一条路由，`test_experience_structure.py` 全套未改并通过。一致。
- `legacy-cleanup` MODIFIED：已删端点带会话 404、migrate POST 405（路径吸收，已在规格记录）、模块不可导入、`ExperienceService` 无旧读写、无 `TaggingService`；`test_legacy_cleanup.py` 三类断言齐备。一致。

结论：与规格一致，无 CRITICAL、无 WARNING。1 条 SUGGESTION：`tasks.md` 1.4 的 Verify 文案「3 条新断言」与实际新增 4 条端点断言不符，已改文案。

## 回归验证

失败项逐个对照测试基线，标明是新增还是历史遗留。

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|
| 静态检查 | 前端 `npm run lint`、`npx tsc --noEmit` | 通过（0 错误 0 警告 / tsc 退出码 0） | 无 | 无 |
| 单元 | 后端 `pytest -q tests` | 1355 passed, 1 skipped | 无 | 无（基线 1375+1，差值为删除的旧迁移/旧经历用例） |
| 集成 | 后端全量含路由/鉴权用例 | 通过 | 无 | 无 |
| 兼容性回归 | 档案响应键集合、点库读写、删除用户 | 通过（QA + 单测） | 无 | 无 |
| 端到端 | 隔离数据副本浏览器（Edge headless + Playwright） | 20/20 PASS | 无 | 无 |
| 性能与安全 | 未做专项 | 不适用 | — | 本次仅删除端点、缩小暴露面，无性能与安全面新增行为 |
| 提交信息 | `bash tools/check-commit-msg.sh --range 1971250..HEAD` | 退出码 0 | 无 | 无 |

## 审查

独立代码审查（子代理额度不足，主执行者直接做，全新视角逐项核对删除完整性/行为正确性/测试质量/数据清理/前端/规格一致性）：

| 意见 | 来源 | 处理 |
|---|---|---|
| CRITICAL：无 | 主执行者审查 | — |
| WARNING：无 | 主执行者审查 | — |
| SUGGESTION：`tasks.md` 1.4 Verify 文案「3 条新断言」与实际 4 条端点断言不符 | 主执行者审查 | 已修正文案为「新增断言」 |
| SUGGESTION：`test_legacy_cleanup.py` 对 migrate POST 断言 405 依赖 FastAPI 路径吸收；若将来在 `/{user_id}/{point_id}` 增加 POST 路由，该路径行为会变 | 主执行者审查 | 不改：路由表断言 `test_route_table_has_no_legacy_paths` 已独立锁定 migrate 路径不注册，双保险 |

核对记录：`_save_user_data` 的 `pop("experiences")` 只影响该键、其余键写入不变；点库 `_load` 的 `pop("migrated_experience_ids")` 作用在每次 `json.load` 新读入的 dict 上，只读路径不落盘；`delete_user` 仍分别删档案文件、点库、简历快照（各自 try）；5 个数据文件仅删 `experiences` 键、其余逐字段相等（脚本核对 removed=2/2/2/3/1，rest_equal 全 True）；`UserProfile(` 构造点（profile_service 两处、resume_structure 一处）均无 `experiences` 实参；`_add_project`/`create_project` 无 `source_experience_id` 实参；`test_experience_structure.py` 未改动；前端 4 文件无死导入（`Upload` 已移除，其余 import 仍在用）。

## QA

隔离环境：`backend/data` 副本复制到临时目录作 `DATA_DIR`；隔离后端 `127.0.0.1:8100`（`FLUXCV_JWT_SECRET`/`FLUXCV_ADMIN_TOKEN`/`CORS_ORIGINS` 临时注入）；前端 `next dev` 于 `127.0.0.1:3100`（`NEXT_PUBLIC_API_URL=http://127.0.0.1:8100`；3000 端口被无关 node 进程占用，未触碰）；Playwright（Edge headless）脚本注册新用户后走真实界面。**20/20 断言通过**：

| 检查 | 结果 |
|---|---|
| 注册并进入工作台；会话 token 与 userId 已保存 | PASS |
| 打开「功能」抽屉默认显示「简历信息库」 | PASS |
| 总览无「旧经历」行（新用户空档案态） | PASS |
| 页面无「旧档案迁移」/「迁移旧档案」 | PASS |
| 录入页无迁移卡片 | PASS |
| 录入项目 + 提交经历点，UI 提示「已保存到点库」 | PASS |
| API 点库含刚提交的点（count=1） | PASS |
| 总览（有数据后）仍无「旧经历」行 | PASS |
| AI 增强 → 导入抽取面板存在 | PASS |
| 导入抽取提交后优雅报错（「AI 服务调用失败，请稍后重试」，无崩溃） | PASS |
| 导入抽取失败不写点库（1 → 1） | PASS |
| 导入抽取失败不改档案（前后 JSON 相同） | PASS |
| `GET /api/experience/{uid}` → 404 | PASS |
| `POST /api/experience/{uid}` → 404 | PASS |
| `DELETE /api/experience/{uid}/{id}` → 404 | PASS |
| `POST /api/points/{uid}/migrate` → 405（路径被点详情路由吸收） | PASS |
| 档案响应无 `experiences` 字段（键集合核对） | PASS |
| 无前端未捕获异常 | PASS |

补充：隔离环境的 LLM 配置指向不可用端点，导入抽取的**成功预览路径未能在浏览器复现**；该契约由保留的 `tests/test_experience_structure.py` 全套通过覆盖（见「回归验证」）。测试账号与隔离数据在 `%TEMP%` 副本中，仓库数据未改动；`frontend/dist` 已还原。

## 验收条件

对应 `proposal.md` 的验收条件，逐条给出证据。

| 验收条件 | 证据（测试名、命令输出或可观察结果） | 结论 |
|---|---|---|
| 1. 录入面板不再显示迁移卡片；`POST /api/points/{user_id}/migrate` 不可用 | QA：录入页无迁移卡片；`POST /api/points/{uid}/migrate` → 405（路径被点详情路由吸收，规格变更已同步说明）；路由表断言 `test_route_table_has_no_legacy_paths` 无该路径 | 通过（404→405 口径已记录） |
| 2. `/api/experience` 仅保留 `POST /structure`，CRUD 端点 404 | QA：GET/POST/DELETE `/api/experience/*` → 404；`test_legacy_endpoint_returns_404`、路由表断言 | 通过 |
| 3. 档案响应不含 `experiences`；保存后文件无该键；5 个存量文件死键已清 | QA：档案响应键集合无 `experiences`；`_save_user_data` 显式 `pop`（`test_resume_profile.py` 通过）；5 文件 grep 计数 0（任务 2.6） | 通过 |
| 4. 总览不再显示「旧经历」行；空状态判定不依赖 `experiences` | QA：总览空档案态与有数据态均无「旧经历」；`library-overview.tsx` 空判定条件已删 | 通过 |
| 5. 导入抽取端到端可用，不写档案与点库 | QA：面板存在、抽取请求发出、失败优雅报错、失败后点库与档案 JSON 不变；失败路径因隔离环境 LLM 端点不可用；成功预览契约由 `test_experience_structure.py` 全套通过覆盖 | 通过（成功预览路径由测试覆盖） |
| 6. 标签归一与待归位不变 | `test_tag_library_writes.py`（删旧迁移用例后）、`test_tag_vocabulary*` 全绿 | 通过 |
| 7. 下游（结构/选点/补点/快照/导出）不变 | 全量 `pytest -q tests` 1355 passed, 1 skipped；相关行为用例保留未改 | 通过 |
| 8. 文档与规格同步 | 两文档 grep 残留 0（任务 4）；7 份规格变更已写入，阶段 6 合并正式规格 | 通过（正式规格待阶段 6 同步） |
| 9. 后端 pytest 全绿；前端 lint/tsc/build 0 错误并还原 dist | 任务 5.1/5.2 行；`frontend/dist` 已还原 | 通过 |
| 10. 隔离数据副本浏览器实测 | QA 20/20 PASS（录入无迁移卡片、总览无旧经历行、录入与导入抽取主链路正常） | 通过 |

## 未覆盖的范围

- 导入抽取的**成功预览与保存**未在浏览器实测（隔离环境无可用 LLM 端点）；由 `test_experience_structure.py` 与点库写入用例覆盖契约。
- 浏览器实测仅 Edge headless，未覆盖其他浏览器与移动端布局（本次改动不涉及布局）。
- 迁移端点 POST 返回 405 而非 404 属 FastAPI 路径吸收行为，已在规格变更记录；无外部调用方，不影响使用。

## 交付

变更说明：移除「旧档案迁移」功能与整条旧经历遗留链路——后端删除 `POST /api/points/{user_id}/migrate`、`/api/experience/{user_id}` CRUD、`migration.py`、`tagging_service.py`、`Experience`/`StarExperience`/`ExperienceType`/`MigrationResult`/`Project.source_experience_id`/`UserProfile.experiences` 与存储层旧经历读写；`POST /api/experience/structure` 原地保留。前端删除录入面板迁移卡片、`migratePoints` 与相关类型、总览「旧经历」行。存量 5 个用户数据文件的 `experiences` 死键就地清理。已删端点带会话返回 404（migrate 因路径被点详情路由吸收返回 405）。

**规格同步报告（阶段 6）**：动笔前先定性——4 份规格变更（resume-library、resume-structure、user-profile、workspace-ai）原为省略场景的简写并使用了非标准的「MODIFIED/REMOVED Scenarios」小节，按合并判定属阻塞；经用户决定「先补全规格变更再整体同步」，已把这 4 份重写为完整需求块（复制正式规格原块 + 应用声明的正文/场景改动 + 原样保留未提及场景），其余 3 份（experience-point-library、core-workspace 纯 REMOVED；legacy-cleanup 完整块）本就合格。同步结果：

| 能力 | 结果 | 需求操作 |
|---|---|---|
| experience-point-library | 合并 | 删除「从旧经历迁移」 |
| core-workspace | 合并 | 删除「旧档案迁移由用户触发」 |
| legacy-cleanup | 合并 | 修改「旧后端接口与旧模块已移除」（补 migrate/experience CRUD、405 说明、`point_library.migration` 与 `ExperienceService`/`TaggingService` 约束，新增「迁移端点不可用」场景） |
| resume-library | 合并 | 修改「信息库总览」（去旧经历统计）、修改「简历信息库录入入口」（去迁移卡片与「旧档案迁移」场景） |
| resume-structure | 合并 | 修改「点库为空时提示」（「还没迁移」→「点库为空」） |
| user-profile | 合并 | 修改「删除用户及其数据」（首句去旧经历）、修改「读取档案」（去 `experiences` 字段与两处场景措辞） |
| workspace-ai | 合并 | 修改「导入抽取接口契约」（structure 唯一端点、去顺序防御、旧档案→档案、「静态路由唯一命中」场景）、修改「导入预览编辑与保存」（旧档案→档案） |

自检：7 份正式规格无 `## ADDED/MODIFIED/...` 变更标题残留；各修改需求场景数与预期一致（信息库总览 6、录入入口 1、删除用户 7、读取档案 7、导入抽取契约 5、导入预览 5、点库为空 2、旧后端接口 3）；「从旧经历迁移」「旧档案迁移由用户触发」已从正式规格消失；无同名重复需求；规格变更未提及的内容与顺序保持不变。逐能力按「已同步」标准复比，7 份全部已同步。

| 步骤 | 状态 | 链接或说明 |
|---|---|---|
| 正式规格已同步 | 已完成 | 7 份能力合并进 `.viberigor/specs/`，自检通过 |
| PR | 未做 | 仓库无 PR 流程，直接 main |
| 合并 | 不适用 | — |
| 发布 | 未做 | 本地单机，无流水线 |
| 发布后验证 | 不适用 | — |

本任务记下的范围外问题：无
