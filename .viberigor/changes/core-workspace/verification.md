# 验证记录：核心工作区

任务起点提交：75f65c1

## 任务验证

每个任务完成时追加一行。只有这里有通过记录的任务才能在 `tasks.md` 里打勾。

| 任务 | 运行的命令或检查 | 结果 | 备注 |
|---|---|---|---|
| 1.1 | 回退模型与服务到 `75f65c1` 后运行 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_snapshot.py::test_model_create_accepts_missing_jd tests/test_resume_snapshot.py::test_create_without_jd_returns_201_with_empty_jd_fields tests/test_resume_snapshot.py::test_create_without_jd_or_title_uses_default_title`；恢复后同命令及 `tests/test_resume_snapshot.py` | 回退时 3 失败（缺 `jd` 的 ValidationError / 请求 422）；恢复后 3 通过，快照测试文件 100 通过 | 原提交的测试缺 `scenario` 导致 400，已在本任务内修正；新增测试覆盖“不带 JD 保存”与“不带 JD 且没给标题”两个场景。带 `jd` 的原有 422 等测试未改动（diff 只新增） |
| 1.2 | 仅把 `backend/app/modules/resume_snapshot/service.py` 回退到 `75f65c1`（保留模型改动），运行 `tests/test_resume_snapshot.py::test_model_create_accepts_missing_jd tests/test_resume_snapshot.py::test_create_without_jd_returns_201_with_empty_jd_fields` | 模型测试通过；接口测试失败：`AttributeError: 'NoneType' object has no attribute 'company'` | 证明类型放宽后测试走到服务层 |
| 1.3 | 恢复 `HEAD` 后运行上述 3 条测试及 `cd backend && ./venv/Scripts/python -m pytest -q tests/test_resume_snapshot.py` | 3 通过；快照测试文件 100 通过 | 带 `jd` 的创建、投递、同步、复制、删除等既有测试全部通过 |
| 1.4 | `grep -n "jd" backend/API.md`；`git diff -- backend/API.md` | 快照章节第 420 行说明 `text` 在提供 `jd` 时必填，第 425 行写明 `jd` 可省略且省略时三个字段为空字符串 | No test needed：只更新接口文档 |
| 1.5 | `cd backend && ./venv/Scripts/python -m pytest -q tests` | 828 通过、0 失败 | 改动前快照测试文件 97 + 新加 3 条；全量实际 828 通过。CP1 通过 |
| 2.1 | `cd frontend && npx tsc --noEmit`；`npm run lint` | tsc 退出码 0、0 个错误；lint 0 个错误，2 个既有警告（`chat/page.tsx`、`onboarding/page.tsx`），新增的 `types/index.ts` 无消息 | 按 `backend/app/models/point.py`、`resume_snapshot.py`、`resume_export.py` 手工对照新增类型；`ResumeCreateRequest.jd` 为可选 |
| 2.2 | `cd frontend && npx tsc --noEmit`；`npm run lint`；`grep -n "@router..." backend/app/routes/{point_library,resume_snapshot,resume_export}.py` 与 `grep -n "/api/points\|/api/resumes" frontend/src/lib/api-client.ts` | tsc 退出码 0、0 个错误；lint 0 个错误、2 个既有警告；URL 与路由逐一一致（点库前缀 `/api/points`，快照/导出前缀 `/api`） | 新增 10 个方法（项目/点/迁移、快照增删查列、导出），已有方法签名未改；`exportResumeSnapshot` 返回响应 `content` |
| 3.1 | `cd frontend && npx tsc --noEmit`；`npm run lint`；`cd frontend && npm run build`（之后还原并清理 `frontend/dist`） | tsc 退出码 0、0 个错误；lint 0 个错误、2 个既有警告，新文件 `workspace/page.tsx` 无消息；build 退出码 0，静态导出含 `/workspace` 路由 | 新页面 `frontend/src/app/workspace/page.tsx`，四个标签入口（`?tab=entry/select/snapshot/export`），各入口为空状态、无 AI 入口；未做真实浏览器访问，由静态构建产物确认路由生成 |
| 3.2 | `cd frontend && npx tsc --noEmit`；`npm run lint`；核对 `point-entry.tsx` 的请求体（`createProject` 全部字段、`createPoint` 的 `project_id`/`line`/`tags`/`metric`/`status: "confirmed"`）与 `backend/app/models/point.py` | tsc 退出码 0、0 个错误；lint 0 个错误、2 个既有警告，改动文件无消息 | 录入入口先建/选项目再提交点；失败保留输入并显示 `APIError.message`（含项目 404）；不写旧档案。实际写入点库的验证留到 4.1 演示数据副本上执行 |
| 3.3 | `cd frontend && npx tsc --noEmit`；`npm run lint`；`grep -n "migratePoints\|useEffect\|handleMigrate" workspace/{point-entry.tsx,page.tsx}` | tsc 退出码 0、0 个错误；lint 0 个错误、2 个既有警告；`migratePoints` 只在 `handleMigrate` 内，`point-entry.tsx` 无 `useEffect` | 按钮文案“迁移旧档案”，成功后显示 `projects_created`/`points_created`/`skipped_experiences` 并刷新点库；挂载时只有项目/点列表 GET，无迁移请求。真实网络记录留到 4.1 |
| 3.4 | `cd frontend && npx tsc --noEmit`；`npm run lint`；核对 `point-selector.tsx` 的可选状态集合与 `page.tsx` 的 `validSelectedIds` | tsc 退出码 0、0 个错误；lint 0 个错误、2 个既有警告 | 按项目分组展示点；`isSelectablePoint` 只允许 `confirmed`/`locked`，其他状态复选框 `disabled`；选择结果只保存点 id（不含 JD），由 `page.tsx` 传入快照入口。不填 JD 提交选择的实际验证在 3.5/4.1 |
| 3.5 | `cd frontend && npx tsc --noEmit`；`npm run lint`；核对 `snapshot-panel.tsx` 请求体（`title`/`scenario`/`selection`，无 `jd`）与 `backend/app/models/resume_snapshot.py`；核对默认标题生成（本地日期 + 当天快照数 + 1） | tsc 退出码 0、0 个错误；lint 0 个错误、2 个既有警告 | 新增 `workspace/snapshot-panel.tsx` 与 `page.tsx` 快照列表加载；创建请求不带 `jd`、带选定 `scenario`；标题留空用 `YYYY-MM-DD #N`，可修改；支持列表、查看详情（`getResumeSnapshot`）、确认后删除并刷新。真实 201 响应与标题结果在 4.1 副本上验证 |
| 3.6 | `cd frontend && npx tsc --noEmit`；`npm run lint`；核对 `export-panel.tsx` 的格式映射与 `api-client.exportResumeSnapshot` 返回值 | tsc 退出码 0、0 个错误；lint 0 个错误、2 个既有警告 | 新增 `workspace/export-panel.tsx` 并接入导出入口；`markup`→`.md`、`text`→`.txt`，Blob 内容直接使用接口返回的 `content`；只提供这两种格式，无 PDF/Word 入口。实际下载文件与响应逐字对比在 4.1 副本上验证 |
| 3.7 | `cd frontend && npx tsc --noEmit`；`npm run lint`；`cd frontend && npm run build`（之后还原并清理 `frontend/dist`）；`grep -rni "AI\|LLM\|JD 匹配\|智能" frontend/src/app/workspace` | tsc 退出码 0、0 个错误；lint 退出码 0、0 个错误、2 个既有警告（`chat/page.tsx`、`onboarding/page.tsx`），改动文件无消息；build 退出码 0，生成 `/workspace` 静态路由；grep 仅命中 `detail`/`main`/`wait` 等无关子串，无 AI 入口 | CP2 通过。已还原并清理 `frontend/dist`；`sh tools/check-commit-msg.sh --range 75f65c1..HEAD` 无错误输出 |

## 规格一致性

<`vr-spec-verify` 的汇总表、问题清单和结论。CRITICAL 写明如何修复；WARNING 写明已修复或留待用户确认的理由。检查不可用而改为手工检查时在这里注明。>

## 回归验证

失败项逐个对照测试基线，标明是新增还是历史遗留。

| 类别 | 命令 | 结果 | 新增失败 | 历史遗留 |
|---|---|---|---|---|
| 静态检查 | | | | |
| 单元 | | | | |
| 集成 | | | | |
| 兼容性回归 | | | | |
| 端到端 | | | | |
| 性能与安全 | | | | |
| 提交信息 | | | | |

没有运行的类别写明原因。

## 审查

| 意见 | 来源 | 处理 |
|---|---|---|

## QA

<实测的路径和结果。没有浏览器工具时写“未做真实浏览器验证”，并写明用什么代替。>

## 验收条件

对应 `proposal.md` 的验收条件，逐条给出证据。

| 验收条件 | 证据（测试名、命令输出或可观察结果） | 结论 |
|---|---|---|

## 未覆盖的范围

<没有验证到的行为、环境或数据，以及原因。>

## 交付

变更说明：<项目没有 CHANGELOG 时写在这里；有的话写“见 CHANGELOG”。>

| 步骤 | 状态 | 链接或说明 |
|---|---|---|
| 正式规格已同步 | | |
| PR | | |
| 合并 | | |
| 发布 | | |
| 发布后验证 | | |

本任务记下的范围外问题：<问题清单里的编号和当前状态；没有时写“无”。>
