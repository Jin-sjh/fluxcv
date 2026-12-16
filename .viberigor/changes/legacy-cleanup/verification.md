# 验证记录：legacy-cleanup

任务起点提交：de98522

## 任务验证

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | 先运行 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_legacy_cleanup.py` 确认 23 项失败；实现后运行 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_legacy_cleanup.py tests/test_characterization.py tests/test_fixes_batch.py tests/test_llm_call_sites.py tests/test_llm_config_routes.py` → 71 passed；`cd backend && ./venv/Scripts/python -m pytest -q tests` → 950 passed, 1 skipped | 通过 | 删除旧路由/模块/缓存/模型，`test_legacy_cleanup.py` 覆盖 20 个旧路径 404、路由表无旧路径、旧模块不可导入；迁移 4 个指定测试；因旧路由删除导致 `test_admin_auth.py` 路由数阈值与 `test_resume_snapshot.py` 旧路由存在断言失败，同步改为 47 条路由阈值（≥40）与断言旧 `/api/resume/` 不存在（Files 外必要文件，已有说明） |
| 1.2 | 先运行 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_llm_purposes.py tests/test_legacy_cleanup.py` 确认 21 项失败；实现后运行 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_llm_purposes.py tests/test_llm_gateway.py tests/test_legacy_cleanup.py` → 86 passed；`cd backend && ./venv/Scripts/python -m pytest -q tests` → 970 passed, 1 skipped | 通过 | `llm_purposes.py` 仅保留 5 个用途；用途表测试参数化断言 5 个退役用途抛 `UnknownPurposeError`；`test_legacy_cleanup.py` 覆盖退役用途经 `structured`/`text`/`text_sync` 均拒绝、不建客户端且无用量记录；`test_llm_gateway.py` 旧用途样本迁移到 `connection_test`（同步温度 0、超时上限 30、退避环境变量改用连接测试用途） |
| 1.3 | 删除 `backend/API.md` 旧第 1–5 节，将剩余 6–14 节重编号为 1–9（含 14.1–14.6→9.1–9.6），用途表删除 5 个退役用途，交叉引用“第 9 节”改为“第 4 节”；人工核对章节编号与交叉引用；运行 `grep -nE "/api/(chat|jd/analyze|match/|resume/(generate|evaluate|export))|/api/optimization|/api/gap/(identify|questions|fill)|jd_analysis|gap_star|semantic_match|resume_tailor|optimization" backend/API.md` 无结果；补充检查旧路径/旧模块名/`Agent A`/`Agent B` 无结果 | 通过 | `No test needed`（仅文档更新，删除面行为由 1.1–1.2 测试覆盖）；章节标题为 1–7 与 8–9（9.1–9.6），仅剩保留用途 5 行 |
| 2.1 | 全仓检索确认待删 UI 基础组件仅被旧页面/旧组件引用后，删除旧页面目录、4 个旧专用组件与 6 个 UI 基础组件，首页 5 处链接改为 `/workspace`；运行 `cd frontend && npx tsc --noEmit` 与 `cd frontend && npm run lint` 均通过；检索 `frontend/src` 无 `/chat`、`/onboarding`、`/resume`、`/warehouse`、`/jd-input` 链接或 `router.push` 目标；清理 Lint 生成的 `frontend/dist` 缓存并核对 `git status --short -- frontend/dist` 为空 | 通过 | Files 外必要修改：`frontend/tsconfig.json` 在 `exclude` 增加 `.next`、`dist`（删除旧页面后已入库的 `frontend/dist/types/app/onboarding/page.ts` 与旧 `.next/types` 会让 `tsc` 报缺失模块）；首页保留原内容、按钮文案与 `ModelConfigModal`，工作区“返回首页”链接未改 |
| 2.2 | 精简 `api-client.ts` 删除旧方法及 `requestBlob`，保留健康检查、配置、`structureExperience`、点库、选点、新 `/api/gap-fill/*`、标签迁移、快照与 `exportResumeSnapshot`；重写 `storage.ts` 仅保留当前用户读写（`fluxcv_current_user` 与 `hasStorage`）；精简 `types/index.ts` 删除旧档案/聊天/JD/匹配/旧简历/优化类型并删除无引用 `types/api.ts`、`types/models.ts`；`experience-type.ts` 改引用 `ProjectType`；检索源码无旧 `apiClient` 方法、旧接口路径与旧类型垫片引用；运行 `npx tsc --noEmit`、`npm run lint`、`npm run build`（路由仅 `/`、`/_not-found`、`/workspace`），随后 `git restore --source=HEAD --worktree -- frontend/dist && git clean -fd -- frontend/dist`，`git status --short -- frontend/dist` 为空 | 通过 | 类型检查、Lint 与构建均通过；`storage.ts` 仅保留 `getCurrentUserId`/`setCurrentUserId`，不迁移或删除已有 localStorage 数据；`experience-type.ts` 的 `ExperienceType`、`EXPERIENCE_TYPE_OPTIONS`、`normalizeExperienceType` 导出与行为保持不变 |

## 规格一致性

待阶段 5 填写。

## 回归验证

待阶段 5 填写。

## 审查

待阶段 5 填写。

## QA

待阶段 5 填写。

## 验收条件

待阶段 5 填写。

## 未覆盖的范围

待阶段 5 填写。

## 交付

待阶段 6 填写。
